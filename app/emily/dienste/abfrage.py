"""Vokabel-Abfrage rounds: in memory only, never what the child said.

The German voice gives a word, the child says or types it in English, the figure answers with a fixed sentence.
Speech recognition only, no Claude, no points for the child. The rules of a round are in emily.abfrage.
"""
from __future__ import annotations

import logging
import secrets
from dataclasses import dataclass, field

from .. import abfrage
from ..ausgabe import ist_unpassend
from ..kontext import Fehler, Kontext
from ..lehrplan import gelernte_bedeutungen
from ..privacy import filter_text
from ..profile import Profil
from . import listen

log = logging.getLogger("emily.abfrage")

RUNDEN = 5  # rounds kept in memory at the same time (several devices)
PAUSE = 1800  # a round nobody answered for this many seconds is dropped


@dataclass
class AbfrageRunde:
    profil: str  # the child the round belongs to
    fragen: list[dict]
    woerter: list[str]  # the round's English words, as a hint for the speech recognition
    liste: bool = False  # words of a level list: their state lies in Profil.listen
    demo: bool = False  # parents trying it out: nothing is stored, no time counted
    nr: int = 0  # current question
    satz: str = ""  # the figure's last answer (for its voice)
    gezaehlt: set = field(default_factory=set)  # words whose first answer of this round went to the memory
    last_tick: float = 0.0

    def frage(self) -> dict | None:
        if self.nr >= len(self.fragen):
            return None
        f = self.fragen[self.nr]
        return {"nr": self.nr, "de": f["de"], "wortart": f.get("wortart", ""), "hinweis": f.get("hinweis", "")}

    @property
    def fertig(self) -> bool:
        return self.nr >= len(self.fragen)


class AbfrageRunden:
    def __init__(self) -> None:
        self._r: dict[str, AbfrageRunde] = {}

    def neu(self, r: AbfrageRunde) -> str:
        while len(self._r) >= RUNDEN:  # the oldest round goes
            self._r.pop(min(self._r, key=lambda x: self._r[x].last_tick))
        rid = secrets.token_urlsafe(12)
        self._r[rid] = r
        return rid

    def hole(self, rid: str, jetzt: float) -> AbfrageRunde | None:
        for x in [x for x, r in self._r.items() if jetzt - r.last_tick > PAUSE]:
            self._r.pop(x, None)
        return self._r.get(rid)

    def __len__(self) -> int:
        return len(self._r)


def vorrat_des_kindes(k: Kontext, p: Profil) -> list[dict]:
    """All words the child may be asked: Vokabelbuch, Schulstoff and the course words it has reached (with a
    German meaning only)."""
    buch = p.wiederholung.buch()
    return abfrage.vorrat(buch["ueben"] + buch["sicher"], p.lernstoff.get().get("vokabeln", []),
                          gelernte_bedeutungen(p.lehrplan.get(), k.katalog),
                          p.wiederholung.mit_bedeutung())


def _anzahl(p: Profil) -> int:
    try:
        return max(5, min(50, int(p.einstellungen.get().get("abfrage_anzahl") or abfrage.ANZAHL_STANDARD)))
    except (TypeError, ValueError):
        return abfrage.ANZAHL_STANDARD


def starte(k: Kontext, p: Profil, demo: bool) -> tuple[str, AbfrageRunde]:
    """A round with the child's own words."""
    woerter = vorrat_des_kindes(k, p)
    if not woerter:
        raise Fehler(404, "Noch keine Wörter da. Frag im Gespräch nach Wörtern, dann kommen sie in dein "
                          "Vokabelbuch. Oder deine Eltern tragen Schulstoff ein.")
    gedaechtnis = p.wiederholung.bekannte_woerter()
    schule = [en for v in p.lernstoff.get()["vokabeln"]
              if (en := " ".join(str(v.get("en") or "").lower().split())) not in gedaechtnis]
    fragen = abfrage.runde(woerter, p.wiederholung.sitzt(), _anzahl(p), zuerst=p.wiederholung.zuerst_fragen(),
                           schule=schule)
    return _neue_runde(k, p, demo, fragen)


def starte_liste(k: Kontext, p: Profil, demo: bool, stufe: str, wortart: str, thema: str) -> tuple[str, AbfrageRunde]:
    """A round from one level list, or from all of them, only with levels the parents switched on for the child."""
    frei = listen.freie_stufen(p)
    if not frei or stufe not in (*frei, listen.ALLE):
        raise Fehler(403, "Diese Stufe ist nicht freigeschaltet. Deine Eltern können das im Elternbereich tun.")
    fragen = listen.fragen(k, p, _anzahl(p), stufe, wortart, thema)
    if not fragen:
        raise Fehler(404, "In dieser Liste sind noch keine Wörter zum Üben.")
    return _neue_runde(k, p, demo, fragen, liste=True)


def _neue_runde(k: Kontext, p: Profil, demo: bool, fragen: list[dict], liste: bool = False) -> tuple[str, AbfrageRunde]:
    fragen = listen.mit_gleichen(k, fragen)
    hinweis = list({f["en"]: 1 for f in fragen})
    secrets.SystemRandom().shuffle(hinweis)
    r = AbfrageRunde(profil=p.id, fragen=fragen, woerter=hinweis, liste=liste, demo=demo, last_tick=k.uhr.jetzt())
    return k.abfragen.neu(r), r


def offen(k: Kontext, rid: str) -> tuple[AbfrageRunde, Profil]:
    """The running round with its child. The daily limit does not apply: practising words is always possible."""
    r = k.abfragen.hole(rid, k.uhr.jetzt())
    p = k.profil(r.profil) if r is not None else None
    if r is None or p is None or r.fertig:
        raise Fehler(404, "Diese Runde ist vorbei.")
    return r, p


def merken(p: Profil, r: AbfrageRunde, en: str) -> dict:
    """The child taps a word of the round: a word of the figure's sentences, or a word it was asked (only once it
    answered, so the open question gives nothing away). Returns the pair and whether it is new in the Vokabelbuch."""
    if r.demo:
        raise Fehler(403, "Das geht im Demo-Modus nicht.")
    en = en.strip().replace("’", "'").lower()
    wort = next((f for f in r.fragen[:r.nr] if f["en"].lower() == en), None)
    paar = (wort["en"], wort["de"]) if wort else (en, abfrage.GLOSSAR[en]) if en in abfrage.GLOSSAR else None
    if paar is None:
        raise Fehler(404, "Dieses Wort kenne ich nicht.")
    if ist_unpassend("\n".join(paar)):  # released by the parents for the lists; the Vokabelbuch reaches the figure
        raise Fehler(403, "Dieses Wort bleibt hier in der Abfrage.")
    neu = not p.wiederholung.im_buch(paar[0])
    p.wiederholung.buch_aufnehmen(*paar)
    return {"en": paar[0], "de": paar[1], "neu": neu}


def bewerte(r: AbfrageRunde, gehoert: str) -> str:
    f = r.fragen[r.nr]
    return abfrage.bewerte(gehoert, f["en"], f["auch"])


def schritt(k: Kontext, p: Profil, r: AbfrageRunde, ergebnis: str, gehoert: str) -> dict:
    """Score the current question, answer in English, move on. A word that was not right comes again later in
    the round. Only the first answer to a word in a round goes to the memory: it is the real retrieval, a second
    try right after the correction is practice."""
    r.last_tick = k.uhr.jetzt()  # practising words never counts towards the daily limit
    wort = r.fragen[r.nr]
    kennung = wort.get("id", wort["en"])
    if not r.demo and kennung not in r.gezaehlt:
        r.gezaehlt.add(kennung)
        if r.liste:
            listen.merke_ergebnis(p, wort, abfrage.FUERS_GEDAECHTNIS[ergebnis])
        else:
            p.wiederholung.ergebnis("vokabel", wort["en"], abfrage.FUERS_GEDAECHTNIS[ergebnis], de=wort["de"])
    if ergebnis == "auch":  # next time the child knows which word is meant
        wort = {**wort, "hinweis": listen.anfang(wort["en"])}
    if ergebnis != "richtig":
        r.fragen = abfrage.nochmal(r.fragen, r.nr, wort)
    r.satz = abfrage.satz(ergebnis, wort["en"])
    r.nr += 1
    log.info("abfrage ergebnis=%s", ergebnis)  # never the words themselves
    return {"ergebnis": ergebnis, "gehoert": filter_text(gehoert, k.sperrliste()) if gehoert else "",
            "en": wort["en"], "form": abfrage.form(wort["en"]), "satz": r.satz, "frage": r.frage(), "fertig": r.fertig,
            "ende_satz": abfrage.ENDE if r.fertig else ""}
