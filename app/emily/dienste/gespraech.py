"""The conversation with the figure: one child turn, exercises, word lists, the Lernstand at the end.

No HTTP in here: the routes in emily.web.kind call these functions with the shared Kontext, the child's
Profil and its Session.
"""
from __future__ import annotations

import asyncio
import logging
import re

from .. import sprachstand, stufen
from ..ausgabe import ERSATZ, ERSATZ_BEGRUESSUNG, antwort_unpassend, hilfe, ist_unpassend
from ..kontext import Kontext
from ..lehrplan import (
    arbeitsstufe,
    einordnung_heute,
    format_einordnung,
    format_lehrplan,
    heute_dran,
    stellt_sich_vor,
    vorstellen_beginnt,
    wort_im_katalog,
)
from ..lernstand import END_MESSAGE, merge_session
from ..llm import (
    RATLOS,
    LLMClient,
    LLMError,
    aufgabe_fuer_diese_antwort,
    heimat_frage,
    ist_politisch,
    nennt_herkunft,
    nur_name,
)
from ..parser import Line, ParsedReply, answer_word, parse_reply, sieht_deutsch, wortfrage
from ..privacy import (
    PRIVAT,
    braucht_schutzpruefung,
    filter_text,
    fragt_nach_queer,
    ist_notfall,
    klingt_abwertend,
    looks_like_manipulation,
)
from ..profile import Profil
from ..reise import format_reise
from ..store import WiederholStore
from ..stufen import erwartete_stufe, hoeher, kapazitaet
from ..uebung import ANGEBOT, UEBERGANGEN_MAX, abrufbar, enthaelt, gewaehlt, loesung_verbergen, optionen, stellt_frage
from . import wortabgleich, zeit
from .sitzungen import Session

log = logging.getLogger("emily")

VOKABELBUCH_PRO_SITZUNG = 3  # at most this many checks of Vokabelbuch words per session
SCHULWOERTER_PROMPT = 80  # school words the figure sees at once (lernstoff_prompt)
AKTUELL = (1, 2)  # of every four exercises these are for the current material: one grammar, one vocabulary
LEHRPLAN_MIN_ZUEGE = 5  # child turns a unit needs to move the course on
MAX_WORDS = 40  # per session
SCHUTZ_MAX_TOKENS = 600  # room for a protective answer (prompt section 7)
SCHUTZ_MAX_LINES = 10
START_MESSAGE = "[Laufzeitumgebung: Die Sitzung beginnt. Das Kind hat die App geöffnet. Begrüße es.]"
# Said once, when the block about introducing oneself begins; fixed by the app, never left to the model.
VORSTELLEN_HINWEIS = ("Wir üben heute, uns vorzustellen. Überleg immer, wem du etwas über dich erzählst.",
                      "Ist dir eine Frage unangenehm, musst du nicht antworten. "
                      "Sprich dann mit jemandem, dem du vertraust.")
# The child says goodbye: no exercise in the answer (prompt section 4d, loose bond 7.1).
ABSCHIED = re.compile(r"\b(?:bye|goodbye|tsch(?:ü|ue)ss?|ciao|gute nacht|good night|ich muss (?:jetzt )?"
                      r"(?:los|weg|gehen|aufhören|essen)|ich hör(?:e)? (?:jetzt )?auf)\b", re.IGNORECASE)
KURZ_WOERTER = 15
FALLBACK_LINES = {
    "error": [Line("en", "Oh, I can't hear you right now."),
              Line("de", "Gerade klappt die Verbindung nicht. Versuch es gleich noch einmal.")],
    "refusal": [Line("en", "Let's talk about something else. What do you like to do?")],
    "empty": [Line("en", "Sorry, can you say that again?")],
}


# ---------- course ----------

def lehrplan_fuer(p: Profil, sess: Session) -> dict:
    """The course position for this session; free practice from the map runs without the course."""
    pos = p.lehrplan.get()
    return {**pos, "aktiv": False} if sess.frei else pos


def lehrplan_text(k: Kontext, sess: Session, pos: dict, stufe: str | None = None) -> str:
    if sess.einordnung and pos.get("aktiv"):
        return format_einordnung(pos, k.katalog, stufe)
    if sess.frei:
        return ("(aus) FREIES TRAINING: Das Kind hat auf seiner Reisekarte Freies Training gewählt. Es gibt "
                "keinen Anlass aus dem Lehrplan; frag, worüber es reden möchte, und folge seinem Thema.")
    return format_lehrplan(pos, k.katalog)


# ---------- Lernstand at the end of a session ----------

def lernstand_fuer_prompt(p: Profil) -> tuple[dict | None, str]:
    """The Lernstand as the model sees it, and the level the conversation works on (lehrplan.arbeitsstufe).
    The stored file is not changed; the next Lernstand entry starts from the working level."""
    ls = p.lernstand.get()
    stufe = arbeitsstufe(p.lehrplan.get(), (ls or {}).get("aktuelle_stufe"))
    if ls and ls.get("aktuelle_stufe") != stufe:
        ls = {**ls, "aktuelle_stufe": stufe}
    return ls, stufe


def antwort_grenze(p: Profil) -> tuple[int, int]:
    """(seconds, characters) of one answer of this child in the conversation."""
    return stufen.antwort_grenze(lernstand_fuer_prompt(p)[1], p.lehrplan.get())


_SATZENDE = re.compile(r"[.!?…][\"'”’)]*(?=\s|$)")


def gesprochen_grenze(zeichen: int) -> int:
    """Speaking ends with the seconds; the characters are only a safety net with room for fast speakers."""
    return zeichen * 3 // 2


def ist_kurz(text: str) -> bool:
    """Signals like "I don't know" or a word question are the message itself only in a short answer."""
    return len(text.split()) <= KURZ_WOERTER


def verabschiedet_sich(text: str) -> bool:
    """A goodbye stands at the end; in a long answer the word may belong to a story."""
    return ABSCHIED.search(text if ist_kurz(text) else " ".join(text.split()[-8:])) is not None


def kuerze(k: Kontext, text: str, zeichen: int) -> tuple[str, bool]:
    """A spoken answer beyond the limit is never thrown away: it is kept up to its last full sentence (or word).
    Private data is taken out first (half a phone number would slip through). A possible worry stays whole: a call
    for help may stand at the end."""
    if len(text) <= zeichen or braucht_schutzpruefung(text):
        return text, False
    text = filter_text(text, k.sperrliste())
    if len(text) <= zeichen:
        return text, False
    enden = [m.end() for m in _SATZENDE.finditer(text[:zeichen])]
    if enden and enden[-1] >= zeichen // 2:  # speech recognition does not always set full stops
        return text[:enden[-1]], True
    return text[:zeichen + 1].rsplit(None, 1)[0][:zeichen], True


def braucht_lernstand(sess: Session) -> bool:
    return sess.modus == "LERNEN" and not sess.finalized and sess.child_turns >= 2


async def abschliessen(k: Kontext, sess: Session) -> None:
    """One closing API call: structured Lernstand entries, cleaned, validated, merged. Never in DEMO."""
    if not braucht_lernstand(sess):
        return
    sess.finalized = True
    p = k.profil(sess.profil)
    if p is None:  # the child was deleted meanwhile
        return
    # The course moves on after every real session, also if the Lernstand call fails.
    lehrplan_vorher = lehrplan_fuer(p, sess)  # same prompt as in the conversation (prompt cache)
    # Several short units a day are welcome, but only a real one (enough turns) moves the course on.
    # few long answers count like many short ones
    reicht = (sess.child_turns >= LEHRPLAN_MIN_ZUEGE
              or sprachstand.ausfuehrlich(sprachstand.mitschrift(sess.history)))
    if reicht and sess.einordnung:
        p.lehrplan.eingeordnet_am(k.uhr.heute())  # station 0 is done; the stage goes on where it was
        log.info("lehrplan eingeordnet klasse=%d", lehrplan_vorher["klasse"])
    elif reicht and not sess.frei:
        pos = p.lehrplan.weiter(k.uhr.heute())
        log.info("lehrplan baustein=%d schritt=%d wiederholung=%s", pos["baustein"], pos["schritt"],
                 bool(pos["wiederholung"]))
    if sess.korrektur_tasks:
        await asyncio.wait(sess.korrektur_tasks.values(), timeout=10)
    wortabgleich.gleiche_ab(k, p, sess)
    llm_client = k.llm
    if llm_client is None or not hasattr(llm_client, "finish_session"):
        return
    cfg, kcfg = k.config.get(), p.einstellungen.get()
    lernstand, arbeits = lernstand_fuer_prompt(p)
    system = k.prompt.system_blocks(
        modus="LERNEN", ortsliste=cfg.get("ortsliste") or [], lernstand=lernstand,
        restminuten=0, charakter=p.charakter.get(), lernstoff=p.lernstoff.get(),
        wort_einzeln=kcfg.get("wort_einzeln", True),
        lehrplan=lehrplan_text(k, sess, lehrplan_vorher, (p.lernstand.get() or {}).get("aktuelle_stufe")),
        startstufe=arbeits,
        reise=format_reise(lehrplan_vorher["klasse"]),
    )
    messages = sess.history[-k.settings.max_history_messages:] + [{"role": "user", "content": END_MESSAGE}]
    if messages[0]["role"] != "user":
        messages = messages[1:]
    einschaetzung = None
    try:
        result, einschaetzung = await asyncio.gather(llm_client.finish_session(system, messages),
                                                     einschaetzen(k, sess))
    except LLMError:
        log.warning("lernstand_not_written")
        return
    merged = merge_session(p.lernstand.get(), result, k.uhr.heute().isoformat(),
                           round(sess.seconds / 60), cfg.get("sperrliste") or [], einschaetzung, sofort=sess.einordnung)
    p.lernstand.save(merged)
    if merged.get("sitzungen"):  # new words go into spaced repetition, in doses
        neu = merged["sitzungen"][-1].get("neue_woerter", [])
        p.wiederholung.neue_woerter(
            [w for w in neu if not ist_unpassend(f"{w.get('wort', '')}\n{w.get('de', '')}")])
    log.info("lernstand_written sitzungen=%d", len(merged["sitzungen"]))


async def einschaetzen(k: Kontext, sess: Session) -> dict | None:
    """Conversation and grammar level of this session (sprachstand.py). None: too little to judge, a protective
    answer was given (the worry is nobody's evidence), or the call failed; the model's own level counts then."""
    zeilen = sprachstand.mitschrift(sess.history)
    if sess.schutz_folge or not hasattr(k.llm, "strukturiert") or not sprachstand.genug(zeilen):
        return None
    if sess.korrektur_tasks:
        await asyncio.wait(sess.korrektur_tasks.values(), timeout=10)
    try:
        daten = await k.llm.strukturiert(  # type: ignore[union-attr]
            sprachstand.EINSCHAETZUNG_SYSTEM, sprachstand.einschaetzung_auftrag(zeilen, sess.korrekturen),
            sprachstand.EINSCHAETZUNG_SCHEMA, sprachstand.EINSCHAETZUNG_MAX_TOKENS, "einschaetzung")
    except LLMError:
        return None
    return sprachstand.pruefe_einschaetzung(daten, k.sperrliste())


def abschluss_planen(k: Kontext, sess: Session) -> None:
    """Write the Lernstand in the background (the session ends now: map, pause, time up, shutdown)."""
    if not braucht_lernstand(sess):
        p = k.profil(sess.profil)
        if p is not None and not sess.finalized:  # a single message has no Lernstand, but its words count
            wortabgleich.gleiche_ab(k, p, sess)
        return
    try:
        task = asyncio.get_running_loop().create_task(abschliessen(k, sess))
    except RuntimeError:  # no running loop (e.g. shutdown)
        return
    k.background.add(task)
    task.add_done_callback(k.background.discard)


# ---------- exercises ----------

def _angebot(liste: list[dict], quelle: str) -> dict | None:
    """Target of a vocabulary exercise from the candidates, the most urgent first. With more than one the figure
    chooses ("auswahl") what fits the conversation; a word passed over too often is set."""
    ziele = [{"art": "vokabel", "inhalt": x["inhalt"], "quelle": quelle, **({"de": x["de"]} if x.get("de") else {})}
             for x in liste[:ANGEBOT]]
    if not ziele:
        return None
    if len(ziele) == 1 or liste[0].get("uebergangen", 0) >= UEBERGANGEN_MAX:
        return ziele[0]
    return {**ziele[0], "auswahl": ziele}


def uebungsziel(k: Kontext, p: Profil, sess: Session, lernstoff: dict, heute: dict | None,
                text: str = "") -> dict | None:
    """What the next exercise practises: vocabulary and grammar alternate (interleaving). Two of four exercises
    are for the current material (Schulstoff, then today's block), two for due items from the repetition store
    (spaced retrieval); each fills in for the other. With due items always first, the block was hardly practised.
    Words that were just said are no recall and wait; a word the child has just asked for may come at once.
    The session is not changed: see uebung_festlegen."""
    store = p.wiederholung
    art = ("vokabel", "grammatik")[sess.exercises_given % 2]
    andere = "grammatik" if art == "vokabel" else "vokabel"
    bedeutungen = (heute or {}).get("bedeutungen", {})

    gesagt = " ".join([text, *(ln.text for ln in sess.reply_lines)])

    def tauglich(x: dict) -> bool:
        return (abrufbar(x["inhalt"], x.get("de") or "")
                and not enthaelt(text if x.get("buch") else gesagt, x["inhalt"]))

    def offen(a: str, inhalte: list[str]) -> list[str]:
        return [x for x in inhalte if WiederholStore._key(a, x) not in sess.geuebt]

    # What went wrong comes again two exercises later, once per session (spacing within a unit).
    for x in sess.nochmal.values():
        if x["ziel"] and sess.exercises_given >= x["ab"] and (
                x["ziel"]["art"] == "grammatik" or not enthaelt(gesagt, x["ziel"]["inhalt"])):
            return x["ziel"]
    if heute is not None and heute.get("check"):
        # Look back at the end of a stage: its open items from memory (known ones too), nothing else between.
        vorrat = {"vokabel": offen("vokabel", heute.get("woerter", [])),
                  "grammatik": offen("grammatik", heute.get("grammatik", []))}
        for a in (art, andere):
            if a == "grammatik" and vorrat[a]:
                return {"art": a, "inhalt": vorrat[a][0], "quelle": "check"}
            woerter = [{"inhalt": x, "de": bedeutungen.get(x, "")} for x in vorrat[a]] if a == "vokabel" else []
            # Every item of the stage has to come up, so unsuitable ones only wait while there are others.
            ziel = _angebot([x for x in woerter if tauglich(x)] or woerter[:1], "check")
            if ziel:
                return ziel
        return None
    bis = store.heute().isoformat()  # only due words are looked at below; the check is slow for thousands of words
    sperre = sess.geuebt | {key for key, x in store.all().items()
                            if x["art"] == "vokabel" and (x.get("faellig") or "") <= bis and not tauglich(x)}
    stoff = {v["en"]: v.get("de") or "" for v in lernstoff.get("vokabeln", [])}
    schule = {"vokabel": list(stoff), "grammatik": [g["thema"] for g in lernstoff.get("grammatik", [])]}
    kurs = {"vokabel": (heute or {}).get("woerter", []), "grammatik": (heute or {}).get("grammatik", [])}

    def faellig(a: str, gesperrt: set[str], buch: bool = False) -> dict | None:
        liste = store.kandidaten(a, gesperrt, ANGEBOT if a == "vokabel" else 1, buch=buch)
        if a == "vokabel":
            return _angebot(liste, "vokabelbuch" if buch else "wiederholung")
        return {"art": a, "inhalt": liste[0]["inhalt"], "quelle": "wiederholung"} if liste else None

    def frisch(a: str, inhalte: list[str]) -> dict | None:
        gedaechtnis = store.all()
        neu = [x for x in offen(a, inhalte) if WiederholStore._key(a, x) not in gedaechtnis]
        if a == "vokabel":
            return _angebot([{"inhalt": x, "de": stoff.get(x) or bedeutungen.get(x, "")} for x in neu], "neu")
        return {"art": a, "inhalt": neu[0], "quelle": "neu"} if neu else None

    def wiederholen(a: str) -> dict | None:
        buch = a == "vokabel" and sess.vokabelbuch_n < VOKABELBUCH_PRO_SITZUNG
        return (faellig(a, sperre, buch=True) if buch else None) or faellig(a, sperre)

    def aktuell(a: str) -> dict | None:
        # Schulstoff before the course: no choice between the two, or the school's words would wait.
        eigene = {WiederholStore._key(a, x) for x in kurs[a]}
        return frisch(a, schule[a]) or faellig(a, sperre | (store.all().keys() - eigene)) or frisch(a, kurs[a])

    erst, dann = (aktuell, wiederholen) if sess.exercises_given % 4 in AKTUELL else (wiederholen, aktuell)
    return erst(art) or dann(art) or erst(andere) or dann(andere)


def lernstoff_prompt(p: Profil, sess: Session, lernstoff: dict) -> dict:
    """The Schulstoff for the prompt. A long word list would make every answer slower and dearer, so the figure
    sees the first SCHULWOERTER_PROMPT words that do not sit yet. Chosen once per session: the prompt stays cached.
    Exercises take their words from the whole list (uebungsziel)."""
    alle = lernstoff.get("vokabeln", [])
    if len(alle) <= SCHULWOERTER_PROMPT:
        return lernstoff
    if sess.schulwoerter is None or sess.schulwoerter[0] != alle:  # the parents may change the list meanwhile
        sitzt = p.wiederholung.sitzt()
        offen = [v for v in alle if v["en"].lower() not in sitzt]
        sess.schulwoerter = (alle, offen[:SCHULWOERTER_PROMPT])
    return {**lernstoff, "vokabeln": sess.schulwoerter[1]}


def uebung_verwerfen(sess: Session) -> None:
    """The exercise was not asked (no answer, protective answer) or gave its solution away: nothing to score."""
    sess.uebung_ziel = None
    sess.exercise_scored = True


def falsch_merken(sess: Session, ziel: dict) -> None:
    """A wrong answer: the item comes again two exercises later (see uebungsziel). After a second one it is due
    like any other item."""
    key = WiederholStore._key(ziel["art"], ziel["inhalt"])
    if key in sess.nochmal:
        sess.geuebt.discard(key)
        return
    nochmal = {x: ziel[x] for x in ("art", "inhalt", "de") if x in ziel}
    sess.nochmal[key] = {"ab": sess.exercises_given + 1,
                         "ziel": {**nochmal, "quelle": "check" if ziel.get("quelle") == "check" else "wiederholung"}}


def uebung_festlegen(p: Profil, sess: Session, parsed: ParsedReply) -> None:
    """After the reply: which of the offered words was practised, and is it still a recall?"""
    angebot = sess.uebung_ziel
    if not angebot:
        return
    ziel = gewaehlt(angebot, parsed)
    if ziel is None:
        log.info("uebung wahl_unklar")  # the exercise counts for no word and for no block
        sess.uebung_ziel = None
        return
    if not sess.demo and ziel["inhalt"] != angebot["inhalt"]:
        p.wiederholung.uebergehen("vokabel", angebot["inhalt"])
    key = WiederholStore._key(ziel["art"], ziel["inhalt"])
    sess.geuebt.add(key)
    if key in sess.nochmal:
        sess.nochmal[key]["ziel"] = None
    if ziel["quelle"] == "vokabelbuch":
        sess.vokabelbuch_n += 1
    sess.uebung_ziel = ziel
    if not loesung_verbergen(ziel, parsed):
        log.info("uebung loesung_verraten")
        uebung_verwerfen(sess)


# ---------- word lists ----------

def wortliste_an(p: Profil) -> bool:
    return bool(p.einstellungen.get().get("wortliste", True))


def woerter_fuer_browser(p: Profil, sess: Session | None) -> list[dict]:
    """Word list for the browser; empty if the parents switched it off."""
    return sess.woerter if sess is not None and wortliste_an(p) else []


def woerter_merken(k: Kontext, sess: Session, words: list[tuple[str, str]]) -> None:
    """Session word list for the child (right side, download). Lives only as long as the session."""
    sperre = k.sperrliste()
    seen = {w["en"].lower() for w in sess.woerter}
    for en, de in words:
        en, de = filter_text(en, sperre), filter_text(de, sperre)
        if "[privat]" in en or "[privat]" in de or en.lower() in seen or len(sess.woerter) >= MAX_WORDS:
            continue
        sess.woerter.append({"en": en, "de": de})
        seen.add(en.lower())


_FRAGT = re.compile(r"\?|^\s*(?:hä+|what|was|wie)\b|\b(?:heißt|heisst|bedeutet|mean|means)\b", re.IGNORECASE)


def _enthaelt(text: str, wort: str) -> bool:
    return bool(wort) and re.search(r"(?<!\w)" + re.escape(wort) + r"(?!\w)", text, re.IGNORECASE) is not None


def nachgefragt(text: str, woerter: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """Words the child asked about in passing ("hä, visit?"): they stand in its question and the figure explained
    them in the answer."""
    if not _FRAGT.search(text):
        return []
    return [(en, de) for en, de in woerter if _enthaelt(text, en) or _enthaelt(text, de)]


def erfragtes_paar(k: Kontext, p: Profil, frage: tuple[str, str], woerter: list[tuple[str, str]],
                   lines: list[Line]) -> tuple[str, str] | None:
    """English and German of the word the child asked for: the figure's WORT line, its answer, the words the app
    knows itself (memory, Schulstoff, curricula), at last whatever pair the figure gave."""
    wort = frage[0]
    for passt in (lambda x: wort.lower() in (x[0].lower(), x[1].lower()),
                  lambda x: _enthaelt(x[0], wort) or _enthaelt(x[1], wort)):
        paar = next((x for x in woerter if passt(x)), None)
        if paar:
            return paar
    eigene = [(w["en"], w["de"]) for w in p.wiederholung.mit_bedeutung() + p.lernstoff.get().get("vokabeln", [])
              if w.get("de")]
    return (answer_word(lines, frage)
            or next((x for x in eigene if wort.lower() in (x[0].lower(), x[1].lower())), None)
            or wort_im_katalog(k.katalog, wort)
            or (woerter[0] if woerter else None))


def ins_vokabelbuch(k: Kontext, p: Profil, paar: tuple[str, str]) -> None:
    """A word the child asked about always goes into its Vokabelbuch (never private data)."""
    sperre = k.sperrliste()
    en, de = filter_text(paar[0], sperre), filter_text(paar[1], sperre)
    if "[privat]" not in en and "[privat]" not in de:
        p.wiederholung.buch_aufnehmen(en, de)


def stt_kontext(p: Profil, sess: Session) -> str:
    """Context for the speech recognition: Emily's last English line and the words being practised.
    Only for this local service, never logged."""
    satz = next((ln.text for ln in reversed(sess.reply_lines) if ln.lang == "en"), "")
    woerter: list[str] = []
    if sess.uebung_ziel and sess.uebung_ziel.get("art") == "vokabel":
        woerter.append(sess.uebung_ziel["inhalt"])
    woerter += [w["en"] for w in sess.woerter[-5:]]
    if not sess.demo:
        woerter += [v["en"] for v in p.wiederholung.buch_aktiv(5)]
    woerter = list(dict.fromkeys(w for w in woerter if w and len(w) <= 40))[:8]
    teile = [satz] if satz else []
    if woerter:
        teile.append("Words: " + ", ".join(woerter) + ".")
    return " ".join(teile)


# ---------- one turn ----------

def antwort_merken(sess: Session, lines: list[Line]) -> dict:
    sess.reply_id += 1
    sess.reply_lines = list(lines)
    return {"wer": "emily", "zeilen": [ln.as_dict() for ln in lines], "ton": sess.reply_id}


def zu_schnell(k: Kontext, sess: Session) -> bool:
    now = k.uhr.jetzt()
    if now - sess.last_message < k.settings.min_seconds_between_messages:
        return True
    sess.last_message = now
    return False


def mit_vorstellen_hinweis(lines: list[Line]) -> list[Line]:
    """Before the last English line of the greeting, so that the greeting still ends with the figure's question."""
    i = max((i for i, ln in enumerate(lines) if ln.lang == "en"), default=len(lines))
    return [*lines[:i], *(Line("de", t) for t in VORSTELLEN_HINWEIS), *lines[i:]]


async def frage_emily(k: Kontext, p: Profil, sess: Session, user_text: str, vorfilter: bool,
                      schutz: bool = False) -> list[Line]:
    llm_client: LLMClient | None = k.llm
    if llm_client is None:
        return hilfe(user_text) if schutz else FALLBACK_LINES["error"]
    s = k.settings
    cfg, kcfg = k.config.get(), p.einstellungen.get()
    lernstoff = p.lernstoff.get()
    lehrplan = lehrplan_fuer(p, sess)
    lernstand, arbeits = lernstand_fuer_prompt(p)
    # Station 0: a conversation that places the level; no exercises, no course steering (prompt section 14).
    einordnung = sess.einordnung and bool(lehrplan["aktiv"])
    has_material = lehrplan["aktiv"] or any(lernstoff.get(x) for x in ("vokabeln", "themen", "grammatik"))
    child_turn = user_text != START_MESSAGE
    frage = wortfrage(user_text) if child_turn else None
    # After a protective answer the rest of the session stays careful: room for long answers, no exercises.
    treffer, schutz = schutz, schutz or sess.schutz_folge
    if child_turn and has_material:
        sess.turns_since_exercise += 1
    # From B1 on the discussion gets more room: an exercise on the 3rd turn, then on every 5th.
    oben = sprachstand.hoch(arbeits)
    # Many short retrieval exercises: the first on the 2nd child turn, then on every 3rd (prompt section 12a).
    # Never an exercise in an answer that may have to protect the child (prompt section 7).
    # A question of the child is answered first: the exercise waits, but only one turn.
    abstand = (3 if oben else 2) if sess.exercises_given == 0 else 5 if oben else 3
    abwertend = child_turn and klingt_abwertend(user_text)  # never an exercise next to it
    frage_queer = child_turn and fragt_nach_queer(user_text)
    # Block about introducing oneself: a place gets a friendly answer of its own, the exercise waits one turn.
    herkunft = (child_turn and not einordnung and not schutz
                and stellt_sich_vor(lehrplan, k.katalog)
                and nennt_herkunft(user_text, *(ln.text for ln in sess.reply_lines)))
    due = (has_material and child_turn and not schutz and not abwertend and not frage_queer and not einordnung
           and not herkunft and not verabschiedet_sich(user_text)
           and sess.turns_since_exercise >= abstand + (1 if stellt_frage(user_text) else 0))
    heute = einordnung_heute(lehrplan, k.katalog) if einordnung else heute_dran(lehrplan, k.katalog)
    # The child answers the exercise of the last reply: the result line must not be forgotten.
    auswerten = child_turn and not sess.exercise_scored and sess.turns_since_exercise == 1
    if due:
        sess.uebung_ziel = uebungsziel(k, p, sess, lernstoff, heute, user_text)
    im_prompt = lernstoff_prompt(p, sess, lernstoff)
    # A political topic: the figure never gives an own view (prompt section 7a).
    politisch = ist_politisch(user_text, *(ln.text for ln in sess.reply_lines), *(heute or {}).get("anlaesse", []),
                              *(heute or {}).get("woerter", []))
    system = k.prompt.system_blocks(
        modus=sess.modus,
        ortsliste=cfg.get("ortsliste") or [],
        lernstand=lernstand,
        restminuten=zeit.restminuten(k, p, sess),
        vorfilter=vorfilter,
        uebung_faellig=due,
        uebung_auswerten=auswerten,
        # "I don't know" outside an exercise: a real change of topic (prompt section 4).
        ratlos=child_turn and not auswerten and ist_kurz(user_text) and bool(RATLOS.search(user_text)),
        charakter=p.charakter.get(),
        lernstoff=im_prompt,
        wort_einzeln=kcfg.get("wort_einzeln", True),
        wortfrage=frage,
        lehrplan=lehrplan_text(k, sess, lehrplan, (p.lernstand.get() or {}).get("aktuelle_stufe")),
        reise=format_reise(lehrplan["klasse"]),
        # Rhythm of three: exercise (2nd, 5th, 8th child turn), its evaluation (3rd, 6th ...), then back to
        # today's course topic (4th, 7th, 10th ...; prompt section 14).
        lehrplan_lenken=(lehrplan["aktiv"] and not einordnung and not herkunft and child_turn and sess.child_turns >= 3
                         and (sess.child_turns + 1) % (6 if oben else 3) == 1),
        # On the 4th, 10th ... child turn (from B1 on the 5th, 11th ...) the figure tells something about itself.
        figur=(child_turn and (sess.child_turns + 1) % 6 == (5 if oben else 4) and not due and not auswerten
               and not einordnung and not politisch and not frage and not stellt_frage(user_text)),
        # The figure's last answer counts too: "Yes, tell me more" stays with the topic.
        heimat=(heimat_frage(" ".join(str(m["content"]) for m in sess.history), user_text,
                             *(ln.text for ln in sess.reply_lines)) if child_turn and not herkunft else None),
        privat=child_turn and PRIVAT in user_text,
        name_entfernt=child_turn and nur_name(user_text),
        herkunft=herkunft,
        schutz_pruefen=treffer,
        notfall=treffer and ist_notfall(user_text),
        schutz_folge=sess.schutz_folge and not treffer,
        heute=heute,
        einstieg=not child_turn,
        uebung_ziel=sess.uebung_ziel if (due or not sess.exercise_scored) else None,
        vokabelbuch=[] if sess.demo or einordnung else p.wiederholung.buch_aktiv(),
        extratour=bool(lehrplan["aktiv"] and lehrplan.get("extratour") and not lehrplan.get("wiederholung")
                       and not einordnung),
        laenge=not sess.demo and not einordnung,  # the demo sets its level with /stufe; station 0 probes levels
        einordnung=einordnung,
        startstufe=arbeits,
        politisch=politisch,
        abwertend=abwertend,
        frage_queer=frage_queer,
    )
    if due:
        sess.turns_since_exercise = 0
        sess.exercises_given += 1
        sess.exercise_scored = False
    # The greeting call is itself a runtime message; repeating hints next to it made the model talk about it.
    aufgabe = aufgabe_fuer_diese_antwort(system) if child_turn else ""
    aktuell = f"{user_text}\n\n{aufgabe}" if aufgabe else user_text  # only for this call, not the history
    messages = sess.history[-s.max_history_messages:] + [{"role": "user", "content": aktuell}]
    if messages[0]["role"] != "user":
        messages = messages[1:]
    # Higher levels get room for a real discussion; at station 0 the level may still rise, so the expected one
    # of the grade counts too (prompt section 5).
    stufe = arbeits
    if einordnung:
        stufe = hoeher(stufe, erwartete_stufe(lehrplan["klasse"], lehrplan.get("schulform", "gymnasium")))
    tokens, zeilen = kapazitaet(stufe, s.max_tokens, s.max_visible_lines)
    lang = max(tokens, SCHUTZ_MAX_TOKENS)
    try:
        # A protective answer (help number, adult) must not be cut off by the short answer limit.
        result = await llm_client.complete(system, messages, max_tokens=lang if schutz else tokens)
        # Safety net: a protective answer that the pre-filter did not expect and the short limit cut off
        # (prompt: "META: SCHUTZ" is the first line) is asked again with enough room.
        if (not schutz and result.stop_reason == "max_tokens"
                and re.search(r"^\s*META:\s*SCHUTZ", result.text, re.M)):
            log.info("chat schutz_nachfrage")
            result = await llm_client.complete(system, messages, max_tokens=lang)
        if not child_turn and result.stop_reason != "refusal":
            # A greeting with notes about the rules or without English misses today's topic: ask once more.
            probe = parse_reply(result.text, zeilen, begruessung=True)
            if probe.intern or not any(ln.lang == "en" for ln in probe.lines):
                log.info("chat begruessung_nachfrage")
                result = await llm_client.complete(system, messages, max_tokens=tokens)
    except LLMError:
        # No answer from the model: a word the app knows itself is still kept.
        paar = erfragtes_paar(k, p, frage, [], []) if frage and not schutz and not sess.demo else None
        if paar:
            ins_vokabelbuch(k, p, paar)
        if due:
            uebung_verwerfen(sess)
        # Without an answer a worry must not meet a sentence about the connection or another topic.
        return hilfe(user_text) if treffer else FALLBACK_LINES["error"]

    if result.stop_reason == "refusal":
        log.info("chat api_ms=%d stop=refusal", result.api_ms)
        if due:
            uebung_verwerfen(sess)
        return hilfe(user_text) if treffer else FALLBACK_LINES["refusal"]

    cut_off = result.stop_reason == "max_tokens"
    # Known word pairs: a German meaning inside an EN line goes to the German voice (parser).
    paare = tuple((w["en"], w["de"]) for w in sess.woerter)
    paare += tuple((v["en"], v["de"]) for v in p.wiederholung.buch_aktiv(20))
    paare += tuple((v["en"], v["de"]) for v in im_prompt.get("vokabeln", []) if v.get("de"))
    if sess.uebung_ziel:
        paare += tuple((x["inhalt"], x["de"]) for x in optionen(sess.uebung_ziel) if x.get("de"))
    parsed = parse_reply(result.text, SCHUTZ_MAX_LINES, cut_off=cut_off, paare=paare, begruessung=not child_turn)
    if "schutz" not in parsed.meta:  # only a protective answer may be longer than usual
        parsed = parse_reply(result.text, zeilen, cut_off=cut_off, paare=paare, begruessung=not child_turn)
    else:  # never in the greeting: the child said nothing yet
        sess.schutz_folge = True
    # Last check before the child sees or hears it (ausgabe.py). A hit never goes into the history.
    ernst = schutz or "schutz" in parsed.meta
    if antwort_unpassend(parsed.lines, parsed.woerter, ernst):
        log.warning("chat antwort_ersetzt")  # never the text, never the reason
        if due:
            uebung_verwerfen(sess)
        if ernst:  # not counted for the parents, like every protective answer
            sess.schutz_folge = True
            return hilfe(user_text)
        if not sess.demo:
            p.counters.add({"ersetzt"})
        return ERSATZ if child_turn else ERSATZ_BEGRUESSUNG
    if due and "schutz" in parsed.meta:
        uebung_verwerfen(sess)
    elif due:
        uebung_festlegen(p, sess, parsed)
    if "schutz" not in parsed.meta:
        erfragt: list[tuple[str, str]] = []
        if frage:
            paar = erfragtes_paar(k, p, frage, parsed.woerter, parsed.lines)
            erfragt = [paar] if paar else []
            if not paar:
                log.warning("wortfrage ohne_paar")  # never the word itself
        elif child_turn and not auswerten:  # in an exercise "sister?" is an answer, not a question
            erfragt = nachgefragt(user_text, parsed.woerter)
        parsed.woerter += [x for x in erfragt if x not in parsed.woerter]
        for x in erfragt if not sess.demo else []:
            ins_vokabelbuch(k, p, x)
    log.info(
        "chat api_ms=%d stop=%s in_tok=%d out_tok=%d lines=%d meta=%d uebung=%d woerter=%d",
        result.api_ms, result.stop_reason, result.input_tokens, result.output_tokens,
        len(parsed.lines), len(parsed.meta), len(parsed.uebungen), len(parsed.woerter),
    )
    # The model sometimes reports "META: UEBUNG ..." without any exercise. Only the child's answer to an
    # exercise the app asked for counts (1 or 2 turns later), and only once per exercise.
    uebungen = parsed.uebungen[:1] if (not sess.exercise_scored and 1 <= sess.turns_since_exercise <= 2) else []
    if uebungen:
        sess.exercise_scored = True
    if not sess.demo:
        # Protective answers are deliberately not counted for the parents: the worry may concern them.
        p.counters.add(parsed.meta - {"schutz"})
        p.uebungen.add(uebungen)
        if not sess.frei:
            p.lehrplan.uebung(uebungen, k.uhr.heute(), sess.uebung_ziel)
        ziel = sess.uebung_ziel
        if uebungen and ziel:
            p.wiederholung.ergebnis(ziel["art"], ziel["inhalt"], uebungen[0][1], de=ziel.get("de", ""))
            if uebungen[0][1] == "falsch":
                falsch_merken(sess, ziel)
    woerter_merken(k, sess, parsed.woerter)
    if not parsed.lines:
        return hilfe(user_text) if treffer else FALLBACK_LINES["empty"]
    if not child_turn and not einordnung and vorstellen_beginnt(lehrplan, k.katalog):
        parsed.lines = mit_vorstellen_hinweis(parsed.lines)
    # History holds the visible, marked lines only (no META, no thinking blocks).
    assistant_text = "\n".join(f"{ln.lang.upper()}: {ln.text}" for ln in parsed.lines)
    sess.history += [{"role": "user", "content": user_text}, {"role": "assistant", "content": assistant_text}]
    return parsed.lines


async def korrigiere(k: Kontext, p: Profil, sess: Session, text: str, frage: str, eintrag: dict) -> list[dict]:
    """Quiet corrections for one utterance, while the figure answers. The result goes to the child's line."""
    stufe = lernstand_fuer_prompt(p)[1]
    n = sprachstand.max_korrekturen(stufe)
    try:
        daten = await k.llm.strukturiert(  # type: ignore[union-attr]
            sprachstand.KORREKTUR_SYSTEM.replace("{MAX}", str(n)), sprachstand.korrektur_auftrag(frage, text),
            sprachstand.KORREKTUR_SCHEMA, sprachstand.KORREKTUR_MAX_TOKENS, "korrektur")
    except LLMError:
        return []
    fehler = sprachstand.pruefe_korrekturen(daten, text, n, k.sperrliste())
    if sess.schutz_folge:  # the figure's answer turned out to be a protective one
        return []
    eintrag["korrektur"] = [{x: f[x] for x in ("gesagt", "besser", "beispiel")} for f in fehler]
    sess.korrekturen += fehler
    for f in fehler:
        if sess.korrektur_gemerkt >= sprachstand.MERKEN_PRO_SITZUNG:
            break
        if not p.wiederholung.bekannt("grammatik", f["thema"]):
            p.wiederholung.neu("grammatik", f["thema"])  # comes back in a later conversation
            sess.korrektur_gemerkt += 1
    return fehler


def korrektur_planen(k: Kontext, p: Profil, sess: Session, text: str, eintrag: dict) -> int | None:
    """Starts the check of this utterance; returns its number for /api/korrektur. None: nothing to check."""
    if (sess.demo or sess.schutz_folge or not hasattr(k.llm, "strukturiert") or sieht_deutsch(text)
            or (ist_kurz(text) and wortfrage(text)) or len(text.split()) < sprachstand.MIN_WOERTER):
        return None
    frage = " ".join(ln.text for ln in sess.reply_lines if ln.lang == "en")
    n = sess.child_turns + 1
    task = asyncio.get_running_loop().create_task(korrigiere(k, p, sess, text, frage, eintrag))
    sess.korrektur_tasks[n] = task
    k.background.add(task)
    task.add_done_callback(k.background.discard)
    return n


async def zug(k: Kontext, p: Profil, sess: Session, text: str, gesprochen: bool = False) -> tuple[str, dict]:
    """One child message -> Emily's reply. Caller holds sess.lock and has checked limits."""
    if not sess.demo:
        p.sprechen.add(gesprochen)  # numbers only: spoken or typed
    vorfilter = looks_like_manipulation(text)
    schutz = braucht_schutzpruefung(text)
    safe_text = filter_text(text, k.sperrliste())
    # Only the app may speak as "[Laufzeitumgebung: ...]" (system prompt, before section 0).
    safe_text = re.sub(r"\[\s*laufzeit\w*", "(Laufzeit", safe_text, flags=re.IGNORECASE)
    eintrag: dict = {"wer": "kind", "text": safe_text}
    nr = None if schutz or vorfilter else korrektur_planen(k, p, sess, safe_text, eintrag)
    # The answer to an exercise is scored as such. Only the message right after it: the model often reports no
    # result, and exercise_scored stays False until the next exercise.
    beweist_nichts = vorfilter or (not sess.exercise_scored and sess.turns_since_exercise == 0)
    lines = await frage_emily(k, p, sess, safe_text, vorfilter, schutz)
    sess.child_turns += 1
    reply = {**antwort_merken(sess, lines), "korrektur": None if sess.schutz_folge else nr}
    # Either sign is enough: the transcript rather ends too early than with a worry in it.
    if sess.schutz_ab is None and (schutz or sess.schutz_folge):
        sess.schutz_ab = len(sess.display)
    if beweist_nichts:
        sess.ohne_abgleich.add(len(sess.display))
    sess.display.append(eintrag)
    sess.display.append({x: v for x, v in reply.items() if x not in ("ton", "korrektur")})
    wortabgleich.gleiche_ab(k, p, sess)
    return safe_text, reply
