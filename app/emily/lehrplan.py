"""Built-in courses for Englisch (first foreign language) by school type and grade, with progress.

The content lives in lehrplaene.json (with a date "stand"). An update downloaded by the parents is kept in the
data volume and used while it is newer than the built-in file. Oriented on the RLP Lehrplan Englisch
Sekundarstufe I (one plan for all school types, with levels) and the usual order of topics; not the official
wording.

Progress per grade and building block (Baustein, keyed by its title so that updates may reorder blocks):
sessions, last date, date completed, number of repetitions and exercise results. The parents can play an old
block again as a repetition; after it the course returns to the current block on its own.

The journey (Reisekarte): "klasse" is the stage the child travels in, "schulklasse" the grade at school (set by
the parents). After the last block of a stage comes the look back (Reiserückblick, internally "check"): a fixed
set of words and grammar from the whole stage, each asked from memory. Each item counts on its own and only its
last result counts: a mistake resets nothing, the item simply comes again, as often as needed. When at least
RUECKBLICK_QUOTE of the items were right the last time, the journey goes on to the next stage, at most one
school year ahead (the parents may switch the lead off); at that limit the stage is played again on a higher
level (Extratour). The child never sees numbers or rows; the parents do.

Every stage starts with station 0 (Startpunkt, internally "einordnung"): a short conversation in which the figure
places the child's language level roughly (stufen.py, prompt section 14). It does not move the course; once done
it stays on the map and can be played again to adjust the level.
"""
from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path
from typing import Any

from .store import _lock, _read, _write
from .stufen import STUFEN, erwartete_stufe, mit_ger, naechste, stufe_aus

ANLAESSE_PRO_SITZUNG = 2
FORMAT = "emily-lehrplaene"
EINGEBAUT = Path(__file__).resolve().parent / "lehrplaene.json"
_DATUM = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ERGEBNISSE = ("richtig", "teilweise", "falsch")
RUECKBLICK_WOERTER = 14  # look back at the end of a stage: words from all its blocks ...
RUECKBLICK_GRAMMATIK = 6  # ... and grammar topics
RUECKBLICK_QUOTE = 0.95  # share of items right at their last try; with 20 items one may still be open
VORZIEHEN_MIN = 8  # a block with at least this many exercises, all right, is done before its last starters


# ---------------------------------------------------------------------------
# Catalogue (the course content)

def _texte(werte, max_anzahl: int, max_laenge: int, min_anzahl: int = 1) -> list[str] | None:
    if not isinstance(werte, list) or not (min_anzahl <= len(werte) <= max_anzahl):
        return None
    out = []
    for w in werte:
        if not isinstance(w, str) or not w.strip() or len(w) > max_laenge:
            return None
        out.append(w.strip())
    return out


VORSTELLEN_KLASSE = 5  # a downloaded course file cannot allow the personal questions anywhere else


def _bedeutungen(werte, wortschatz: list[str]) -> dict[str, str] | None:
    """German meanings of a block's words (optional): {english word of the block: German meaning}."""
    if not isinstance(werte, dict) or len(werte) > len(wortschatz):
        return None
    out = {}
    for en, de in werte.items():
        if en not in wortschatz or not isinstance(de, str) or not de.strip() or len(de) > 60:
            return None
        out[en] = de.strip()
    return out


def pruefe_katalog(data) -> dict | str:
    """Strict check of a course file (built-in or downloaded). Returns the cleaned data or an error text."""
    if not isinstance(data, dict) or data.get("format") != FORMAT or data.get("version") != 1:
        return "Das ist keine EMILY-Lehrplandatei."
    stand = data.get("stand")
    if not isinstance(stand, str) or not _DATUM.match(stand):
        return "Das Stand-Datum fehlt."
    try:
        date.fromisoformat(stand)
    except ValueError:
        return "Das Stand-Datum ist ungültig."
    klassen_roh = data.get("klassen")
    if not isinstance(klassen_roh, dict) or not (1 <= len(klassen_roh) <= 13):
        return "Die Klassenstufen fehlen."
    klassen: dict[int, list[dict]] = {}
    for k, liste in klassen_roh.items():
        if not (isinstance(k, str) and k.isdigit() and 1 <= int(k) <= 13):
            return "Ungültige Klassenstufe."
        if not isinstance(liste, list) or not (1 <= len(liste) <= 30):
            return f"Klasse {k}: ungültige Bausteinliste."
        bs, titel = [], set()
        for b in liste:
            if not isinstance(b, dict) or not isinstance(b.get("titel"), str) or not (1 <= len(b["titel"]) <= 80):
                return f"Klasse {k}: Baustein ohne gültigen Titel."
            felder = {"anlaesse": _texte(b.get("anlaesse"), 10, 200), "wortschatz": _texte(b.get("wortschatz"), 30, 60),
                      "grammatik": _texte(b.get("grammatik"), 8, 200),
                      "redemittel": _texte(b.get("redemittel"), 8, 120, min_anzahl=0)}
            if any(v is None for v in felder.values()):
                return f"Klasse {k}, „{b['titel']}“: ungültige Inhalte."
            bedeutungen = _bedeutungen(b.get("bedeutungen", {}), felder["wortschatz"] or [])
            if bedeutungen is None:
                return f"Klasse {k}, „{b['titel']}“: ungültige deutsche Bedeutungen."
            if b["titel"] in titel:
                return f"Klasse {k}: Titel „{b['titel']}“ doppelt."
            titel.add(b["titel"])
            bs.append({"titel": b["titel"].strip(), **felder, "bedeutungen": bedeutungen})
            # The block about introducing oneself: only there may the figure ask for age and country (prompt section 8).
            if b.get("vorstellen") is True and int(k) == VORSTELLEN_KLASSE:
                bs[-1]["vorstellen"] = True
        klassen[int(k)] = bs
    sf_roh = data.get("schulformen")
    if not isinstance(sf_roh, dict) or not (1 <= len(sf_roh) <= 10):
        return "Die Schulformen fehlen."
    schulformen = {}
    for sid, sf in sf_roh.items():
        if not (isinstance(sid, str) and re.fullmatch(r"[a-z_]{2,20}", sid) and isinstance(sf, dict)):
            return "Ungültige Schulform."
        name, niveau, ks = sf.get("name"), sf.get("niveau", ""), sf.get("klassen")
        if not (isinstance(name, str) and 1 <= len(name) <= 60 and isinstance(niveau, str) and len(niveau) <= 300):
            return f"Schulform {sid}: Name oder Niveau ungültig."
        if not (isinstance(ks, list) and ks and all(isinstance(x, int) and x in klassen for x in ks)):
            return f"Schulform {sid}: Klassenstufen ohne Inhalt."
        schulformen[sid] = {"name": name, "niveau": niveau, "klassen": sorted(set(ks))}
    hinweis = data.get("hinweis", "")
    return {"format": FORMAT, "version": 1, "stand": stand,
            "hinweis": hinweis if isinstance(hinweis, str) and len(hinweis) <= 500 else "",
            "schulformen": schulformen, "klassen": klassen}


class Katalog:
    def __init__(self, daten: dict, quelle: str):
        self.stand: str = daten["stand"]
        self.hinweis: str = daten["hinweis"]
        self.schulformen: dict[str, dict] = daten["schulformen"]
        self.klassen: dict[int, list[dict]] = daten["klassen"]
        self.quelle = quelle  # "eingebaut" | "aktualisiert"

    def bausteine(self, klasse: int) -> list[dict]:
        return self.klassen.get(klasse) or self.klassen[min(self.klassen)]

    def als_json(self) -> dict:
        return {"format": FORMAT, "version": 1, "stand": self.stand, "hinweis": self.hinweis,
                "schulformen": self.schulformen, "klassen": {str(k): v for k, v in self.klassen.items()}}


def _lies(path: Path) -> dict | str:
    try:
        return pruefe_katalog(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return "nicht lesbar"


def lade_katalog(data_dir: Path) -> Katalog:
    """Built-in course file, or the downloaded update in the data volume if it is valid and newer."""
    eingebaut = _lies(EINGEBAUT)
    if isinstance(eingebaut, str):
        raise RuntimeError(f"lehrplaene.json: {eingebaut}")
    update = _lies(data_dir / "lehrplaene.json")
    if isinstance(update, dict) and update["stand"] > eingebaut["stand"]:
        return Katalog(update, "aktualisiert")
    return Katalog(eingebaut, "eingebaut")


def speichere_update(data_dir: Path, daten: dict) -> None:
    with _lock:
        _write(data_dir / "lehrplaene.json", Katalog(daten, "aktualisiert").als_json())


def sitzungen_fuer(baustein: dict) -> int:
    return -(-len(baustein["anlaesse"]) // ANLAESSE_PRO_SITZUNG)


# ---------------------------------------------------------------------------
# Position and progress

def _neuer_eintrag() -> dict:
    return {"sitzungen": 0, "zuletzt": None, "abgeschlossen": None, "wiederholt": 0, "festigung": None,
            "uebungen": {e: 0 for e in ERGEBNISSE}}


# A block is only completed when it sits (mastery learning): with fewer than MIN_UEBUNGEN results or a
# quote below FESTIGUNG_QUOTE the last conversation starters get one more session ("Festigung").
FESTIGUNG_QUOTE = 0.7
MIN_UEBUNGEN = 3


def quote(u: dict) -> float | None:
    n = sum(u.get(x, 0) for x in ERGEBNISSE)
    return (u.get("richtig", 0) + 0.5 * u.get("teilweise", 0)) / n if n else None


def _datum_oder_none(v) -> str | None:
    if isinstance(v, str) and _DATUM.match(v):
        try:
            date.fromisoformat(v)
            return v
        except ValueError:
            return None
    return None


def _zahl(v, hoch: int = 100000) -> int:
    return v if isinstance(v, int) and not isinstance(v, bool) and 0 <= v <= hoch else 0


def bereinige_fortschritt(roh) -> dict:
    """Progress from a file or a backup: only known fields, only sane values."""
    out: dict[str, dict] = {}
    if not isinstance(roh, dict):
        return out
    for k, bloecke in list(roh.items())[:13]:
        if not (isinstance(k, str) and k.isdigit() and 1 <= int(k) <= 13 and isinstance(bloecke, dict)):
            continue
        sauber = {}
        for titel, e in list(bloecke.items())[:30]:
            if not (isinstance(titel, str) and 1 <= len(titel) <= 80 and isinstance(e, dict)):
                continue
            u = e.get("uebungen")
            u = u if isinstance(u, dict) else {}
            sauber[titel] = {"sitzungen": _zahl(e.get("sitzungen")), "zuletzt": _datum_oder_none(e.get("zuletzt")),
                             "abgeschlossen": _datum_oder_none(e.get("abgeschlossen")),
                             "wiederholt": _zahl(e.get("wiederholt")),
                             "festigung": _datum_oder_none(e.get("festigung")),
                             "uebungen": {x: _zahl(u.get(x)) for x in ERGEBNISSE}}
        if sauber:
            out[k] = sauber
    return out


def rueckblick_inhalte(katalog: Katalog, klasse: int) -> list[dict]:
    """The items of the look back: words taken in turn from every block, grammar spread over the stage."""
    liste = katalog.bausteine(klasse)
    woerter: list[str] = []
    j = 0
    while len(woerter) < RUECKBLICK_WOERTER and any(j < len(b["wortschatz"]) for b in liste):
        for b in liste:
            if j < len(b["wortschatz"]) and b["wortschatz"][j] not in woerter and len(woerter) < RUECKBLICK_WOERTER:
                woerter.append(b["wortschatz"][j])
        j += 1
    alle = list(dict.fromkeys(g for b in liste for g in b["grammatik"][:1]))
    n = min(RUECKBLICK_GRAMMATIK, len(alle))
    grammatik = [alle[round(i * (len(alle) - 1) / max(n - 1, 1))] for i in range(n)] if n else []
    return ([{"art": "vokabel", "inhalt": w, "stand": None} for w in woerter]
            + [{"art": "grammatik", "inhalt": g, "stand": None} for g in dict.fromkeys(grammatik)])


def rueckblick_stand(c: dict) -> dict:
    """Counts for the parents: items in all, right at their last try, asked at least once."""
    inh = c.get("inhalte") or []
    return {"gesamt": len(inh), "richtig": sum(i["stand"] == "richtig" for i in inh),
            "gefragt": sum(i["stand"] is not None for i in inh)}


def _check_sauber(c, katalog: Katalog, klasse: int) -> dict | None:
    if not isinstance(c, dict):
        return None
    inhalte = rueckblick_inhalte(katalog, klasse)
    alt = {(i.get("art"), i.get("inhalt")): i.get("stand") for i in c.get("inhalte") or [] if isinstance(i, dict)}
    for i in inhalte:  # older files (a row of right answers) start the look back afresh
        i["stand"] = alt.get((i["art"], i["inhalt"])) if alt.get((i["art"], i["inhalt"])) in ERGEBNISSE else None
    return {"inhalte": inhalte, "sitzungen": _zahl(c.get("sitzungen")),
            "bestanden": _datum_oder_none(c.get("bestanden"))}


def _neuer_check(katalog: Katalog, klasse: int) -> dict:
    return {"inhalte": rueckblick_inhalte(katalog, klasse), "sitzungen": 0, "bestanden": None}


class LehrplanStore:
    """Position {"aktiv", "schulform", "klasse" (stage of the journey), "baustein", "schritt", "schulklasse",
    "vorsprung"}, an optional repetition {"klasse", "baustein", "schritt"} (this or an earlier stage), the stage
    check, Extratour, the stages passed and the progress per grade and block."""

    POSITION: dict[str, Any] = {"aktiv": True, "schulform": "gymnasium", "klasse": 5, "baustein": 0, "schritt": 0}
    REISE: dict[str, Any] = {
        "schulklasse": None, "vorsprung": True, "check": None, "extratour": False, "angekommen": None, "geschafft": {},
        "eingeordnet": {},
    }

    def __init__(self, data_dir: Path, katalog: Katalog):
        self.path = data_dir / "lehrplan.json"
        self.katalog = katalog

    # ---- reading and writing ----

    def get(self) -> dict:
        data = _read(self.path, {})
        if not isinstance(data, dict):
            data = {}
        kat = self.katalog
        out = dict(self.POSITION)
        if out["schulform"] not in kat.schulformen:
            out["schulform"] = next(iter(kat.schulformen))
        if isinstance(data.get("aktiv"), bool):
            out["aktiv"] = data["aktiv"]
        if data.get("schulform") in kat.schulformen:
            out["schulform"] = data["schulform"]
        erlaubt = kat.schulformen[out["schulform"]]["klassen"]
        out["klasse"] = data["klasse"] if data.get("klasse") in erlaubt else (5 if 5 in erlaubt else erlaubt[0])
        liste = kat.bausteine(out["klasse"])
        if isinstance(data.get("baustein"), int) and 0 <= data["baustein"] < len(liste):
            out["baustein"] = data["baustein"]
        if isinstance(data.get("schritt"), int) and 0 <= data["schritt"] < len(liste[out["baustein"]]["anlaesse"]):
            out["schritt"] = data["schritt"]
        # journey: older files have none of this (school grade = stage, lead allowed)
        sk = data.get("schulklasse")
        out["schulklasse"] = sk if isinstance(sk, int) and not isinstance(sk, bool) and 1 <= sk <= 13 else out["klasse"]
        out["vorsprung"] = data["vorsprung"] if isinstance(data.get("vorsprung"), bool) else True
        out["check"] = _check_sauber(data.get("check"), kat, out["klasse"])
        out["extratour"] = data.get("extratour") is True and out["check"] is None
        an = data.get("angekommen")
        out["angekommen"] = an if an in kat.klassen and an < out["klasse"] else None
        out["geschafft"] = _je_klasse(data.get("geschafft"))
        out["eingeordnet"] = _je_klasse(data.get("eingeordnet"))
        w = data.get("wiederholung")
        out["wiederholung"] = None
        if isinstance(w, dict) and isinstance(w.get("baustein"), int):
            wk = w.get("klasse", out["klasse"])
            if wk in kat.klassen and wk <= out["klasse"]:
                wl = kat.bausteine(wk)
                eigener = wk == out["klasse"] and w["baustein"] == out["baustein"] and out["check"] is None
                if 0 <= w["baustein"] < len(wl) and not eigener:
                    s = w["schritt"] if isinstance(w.get("schritt"), int) else 0
                    out["wiederholung"] = {"klasse": wk, "baustein": w["baustein"],
                                           "schritt": s if 0 <= s < len(wl[w["baustein"]]["anlaesse"]) else 0}
        out["fortschritt"] = bereinige_fortschritt(data.get("fortschritt"))
        return out

    def save(self, values: dict) -> None:
        daten = {k: values.get(k, v) for k, v in self.POSITION.items()}
        daten.update({k: values.get(k, v) for k, v in self.REISE.items()})
        daten["wiederholung"] = values.get("wiederholung")
        daten["fortschritt"] = bereinige_fortschritt(values.get("fortschritt"))
        with _lock:
            _write(self.path, daten)

    def setze(self, aktiv: bool, schulform: str, klasse: int, baustein: int, schulklasse: int | None = None,
              vorsprung: bool | None = None) -> dict:
        """Parents' choice. A different block or stage starts at its first conversation starter and ends a
        running repetition and stage check. Without a school grade it is the stage (as before the journey)."""
        pos = self.get()
        gleich = (schulform, klasse, baustein) == (pos["schulform"], pos["klasse"], pos["baustein"])
        pos.update(aktiv=aktiv, schulform=schulform, klasse=klasse, baustein=baustein)
        if schulklasse is not None:
            pos["schulklasse"] = schulklasse
        elif not gleich:
            pos["schulklasse"] = klasse
        if vorsprung is not None:
            pos["vorsprung"] = vorsprung
        if not gleich:
            pos.update(schritt=0, wiederholung=None, check=None, extratour=False, angekommen=None)
        elif pos["extratour"] and str(pos["klasse"]) in pos["geschafft"] and self.darf_weiter(pos):
            self._naechste_etappe(pos)  # e.g. a new school year: the stage already passed opens the next one
        self.save(pos)
        return self.get()

    # ---- journey ----

    def darf_weiter(self, pos: dict) -> bool:
        """May the journey go on to the next stage? At most one school year ahead, none if switched off."""
        naechste = pos["klasse"] + 1
        grenze = pos["schulklasse"] + (1 if pos["vorsprung"] else 0)
        return naechste in self.katalog.schulformen[pos["schulform"]]["klassen"] and naechste <= grenze

    @staticmethod
    def _naechste_etappe(pos: dict) -> None:
        pos.update(angekommen=pos["klasse"], klasse=pos["klasse"] + 1, baustein=0, schritt=0, wiederholung=None,
                   check=None, extratour=False)

    def angekommen_gesehen(self) -> None:
        """The map showed "you have arrived" once; a station was chosen."""
        pos = self.get()
        if pos["angekommen"] is not None:
            pos["angekommen"] = None
            self.save(pos)

    # ---- progress ----

    @staticmethod
    def _eintrag(pos: dict, titel: str, klasse: int | None = None) -> dict:
        k = str(klasse or pos["klasse"])
        return pos["fortschritt"].setdefault(k, {}).setdefault(titel, _neuer_eintrag())

    def aktiver_baustein(self, pos: dict | None = None) -> tuple[int, int, bool]:
        """(index, schritt, is_repetition) of the block the child practises now."""
        pos = pos or self.get()
        if pos["wiederholung"]:
            return pos["wiederholung"]["baustein"], pos["wiederholung"]["schritt"], True
        return pos["baustein"], pos["schritt"], False

    @staticmethod
    def im_check(pos: dict) -> bool:
        return pos.get("check") is not None and not pos.get("wiederholung")

    @staticmethod
    def einordnung_offen(pos: dict) -> bool:
        """Station 0 of this stage was not played yet (a new stage, or data from before station 0)."""
        return bool(pos.get("aktiv")) and str(pos.get("klasse")) not in (pos.get("eingeordnet") or {})

    def eingeordnet_am(self, tag: date) -> None:
        """Station 0 was played: the stage goes on with its first block (or where it was)."""
        pos = self.get()
        pos["eingeordnet"][str(pos["klasse"])] = tag.isoformat()
        self.save(pos)

    def wiederholen(self, baustein: int | None, klasse: int | None = None) -> dict:
        """Play an old block again, of this or an earlier stage (None ends the repetition). The position stays."""
        pos = self.get()
        k = klasse or pos["klasse"]
        if baustein is None:
            pos["wiederholung"] = None
        elif (k in self.katalog.klassen and k <= pos["klasse"] and 0 <= baustein < len(self.katalog.bausteine(k))
              and (k != pos["klasse"] or baustein != pos["baustein"] or pos["check"] is not None)):
            pos["wiederholung"] = {"klasse": k, "baustein": baustein, "schritt": 0}
        else:
            raise ValueError("Diesen Baustein kann man nicht wiederholen.")
        self.save(pos)
        return self.get()

    def weiter(self, tag: date) -> dict:
        """After a finished session: count it for the block practised, then move on. A repetition ends after
        its conversation starters, then the course is back at the current block. A block is completed when
        its last starters were done, or earlier when all of at least VORZIEHEN_MIN exercises were right. After
        the last block of a stage comes the stage check; in the Extratour the stage starts again."""
        pos = self.get()
        if not pos["aktiv"]:
            return pos
        if self.im_check(pos):
            c = pos["check"]
            c["sitzungen"] += 1
            if c["bestanden"]:
                pos["geschafft"][str(pos["klasse"])] = c["bestanden"]
                if self.darf_weiter(pos):
                    self._naechste_etappe(pos)
                else:  # at the limit: the same stage on a higher level
                    pos.update(check=None, extratour=True, baustein=0, schritt=0)
            self.save(pos)
            return self.get()
        idx, schritt, wdh = self.aktiver_baustein(pos)
        k = pos["wiederholung"]["klasse"] if wdh else pos["klasse"]
        liste = self.katalog.bausteine(k)
        b = liste[idx]
        e = self._eintrag(pos, b["titel"], k)
        e["sitzungen"] += 1
        e["zuletzt"] = tag.isoformat()
        schritt += ANLAESSE_PRO_SITZUNG
        n = sum(e["uebungen"].values())
        vorziehen = n >= VORZIEHEN_MIN and e["uebungen"]["richtig"] == n  # 100 %: no need for the rest
        fertig = schritt >= len(b["anlaesse"]) or vorziehen
        if wdh:
            if fertig:
                e["wiederholt"] += 1
                pos["wiederholung"] = None
            else:
                pos["wiederholung"]["schritt"] = schritt
        elif fertig and not e.get("festigung") and not e["abgeschlossen"] and (
                n < MIN_UEBUNGEN or (quote(e["uebungen"]) or 0.0) < FESTIGUNG_QUOTE):
            e["festigung"] = tag.isoformat()  # one more session on the last starters, then it moves on
            pos["schritt"] = max(0, len(b["anlaesse"]) - ANLAESSE_PRO_SITZUNG)
        elif fertig:
            e["abgeschlossen"] = e["abgeschlossen"] or tag.isoformat()
            pos["schritt"] = 0
            if idx + 1 < len(liste):
                pos["baustein"] = idx + 1
            elif pos["extratour"]:
                pos["baustein"] = 0
            else:
                pos["check"] = _neuer_check(self.katalog, pos["klasse"])
        else:
            pos["schritt"] = schritt
        self.save(pos)
        return self.get()

    def uebung(self, ergebnisse: list[tuple[str, str]], tag: date | None = None, ziel: dict | None = None) -> None:
        """Exercise results of the child count for the block practised right now if the item asked (ziel) belongs
        to it: a repeated old word says nothing about the block. In the look back at the end of a stage the item
        keeps its last result; nothing else is reset."""
        werte = [e for _, e in ergebnisse if e in ERGEBNISSE]
        if not werte:
            return
        pos = self.get()
        if not pos["aktiv"]:
            return
        if self.im_check(pos):
            c = pos["check"]
            item = next((i for i in c["inhalte"] if ziel and (i["art"], i["inhalt"]) == (ziel.get("art"),
                                                                                        ziel.get("inhalt"))), None)
            if item is None or c["bestanden"]:
                return
            item["stand"] = werte[0]
            st = rueckblick_stand(c)
            if st["gesamt"] and st["richtig"] >= st["gesamt"] * RUECKBLICK_QUOTE - 1e-9:
                c["bestanden"] = (tag or date.today()).isoformat()  # the journey goes on after the session
            self.save(pos)
            return
        idx, _, wdh = self.aktiver_baustein(pos)
        k = pos["wiederholung"]["klasse"] if wdh else pos["klasse"]
        b = self.katalog.bausteine(k)[idx]
        if not ziel or ziel.get("inhalt", "").lower() not in {x.lower() for x in (
                b["wortschatz"] if ziel.get("art") == "vokabel" else b["grammatik"])}:
            return
        e = self._eintrag(pos, b["titel"], k)
        for x in werte:
            e["uebungen"][x] += 1
        self.save(pos)


# ---------------------------------------------------------------------------
# Prompt text (section 14)

def _je_klasse(g) -> dict:
    """{"<grade>": "<date>"} for stages passed or placed."""
    return {k: v for k, v in g.items() if isinstance(k, str) and k.isdigit() and 1 <= int(k) <= 13
            and _datum_oder_none(v)} if isinstance(g, dict) else {}


def _thema(b: dict) -> str:
    """A block's topic outside the block itself: never the one that asks the child about itself."""
    return b["anlaesse"][1 if b.get("vorstellen") and len(b["anlaesse"]) > 1 else 0]


def einordnung_themen(pos: dict, katalog: Katalog) -> list[str]:
    """Topics for station 0: the first conversation starter of the stage's first blocks."""
    return [_thema(b) for b in katalog.bausteine(pos.get("klasse", 5))][:3]


def einordnung_heute(pos: dict, katalog: Katalog) -> dict:
    """Station 0 for the runtime hints: its first topic opens the conversation (EINSTIEG), no exercise material."""
    return {"anlaesse": einordnung_themen(pos, katalog)[:1], "woerter": [], "grammatik": [], "bedeutungen": {}}


def einordnung_start(pos: dict, stufe: str | None) -> str:
    """Where station 0 starts: one level below the grade's usual one, or the child's level if that is higher."""
    start = naechste(erwartete_stufe(pos.get("klasse", 5), pos.get("schulform", "gymnasium")), -1)
    if stufe in STUFEN and STUFEN.index(stufe) > STUFEN.index(start):
        return stufe
    return start


def arbeitsstufe(pos: dict, stufe: str | None) -> str:
    """The level the conversation works on. Until station 0 of the stage is played, a lower level from older
    sessions does not hold the child back (e.g. S2 from before the placement for a pupil of grade 13): the
    start of station 0 is the floor, also for repetitions and free practice. Without a Lernstand: the grade's."""
    if stufe not in STUFEN:
        return stufe_aus(pos)
    if pos.get("aktiv") and str(pos.get("klasse")) not in (pos.get("eingeordnet") or {}):
        return einordnung_start(pos, stufe)
    return stufe


def format_einordnung(pos: dict, katalog: Katalog, stufe: str | None) -> str:
    """Station 0 of a stage (prompt section 14): a rough placement of the child's level, in conversation."""
    klasse = pos.get("klasse", 5)
    form = katalog.schulformen.get(pos.get("schulform", "")) or next(iter(katalog.schulformen.values()))
    erwartet = erwartete_stufe(klasse, pos.get("schulform", "gymnasium"))
    bisher = stufe if stufe in STUFEN else None
    start = einordnung_start(pos, bisher)
    liste = katalog.bausteine(klasse)
    anlaesse = einordnung_themen(pos, katalog)
    grammatik = [b["grammatik"][0] for b in liste if b["grammatik"]][:4]
    return "\n".join([
        f"Schulform: {form['name']}, Klasse {klasse}. {form['niveau']}".strip(),
        "EINORDNUNG (Station 0 der Etappe, Startpunkt): Ein kurzes Gespräch, in dem du grob einordnest, wie gut "
        f"das Kind gerade Englisch versteht und spricht. Üblich zu Beginn dieser Klasse: Stufe {mit_ger(erwartet)}. "
        f"Bisherige Stufe: {mit_ger(bisher) if bisher else 'noch keine'}.",
        f"So gehst du vor: Beginne auf Stufe {mit_ger(start)}. Jede deiner Fragen gehört zu einer Stufe, und du "
        "sprichst selbst auf dieser Stufe (Abschnitt 5). Antwortet das Kind sicher, in ganzen Sätzen und mit wenigen "
        "Fehlern, ist deine nächste Frage eine Stufe höher; tut es sich schwer (viel Deutsch, sehr kurz, versteht "
        "nicht), eine Stufe tiefer. Mehrere Stufen nach oben oder unten sind erlaubt. Achte auf Wortschatz und "
        "Grammatik der Klasse, Satzlänge und Zusammenhang, Zeiten, Nebensätze und typische Fehler.",
        "Kein Druck: Sag nie Test, Prüfung, Einstufung, Stufe oder Niveau; für das Kind ist es ein Gespräch zum "
        "Start der Etappe. Keine Übung mit Lösung, keine sichtbare Korrektur (nur Recast), Lob sparsam.",
        "Am Ende der Sitzung (Lernstandsdatei, Abschnitt 10) ist aktuelle_stufe die höchste Stufe, auf der das Kind "
        "sicher geantwortet hat, auch mehrere Stufen über oder unter der bisherigen; stufenwechsel_begruendung "
        "nennt in einem Satz, was du beobachtet hast.",
        "Gesprächsthemen zur Auswahl: " + " | ".join(anlaesse),
        "Grammatik der Klasse (Beispiele): " + "; ".join(grammatik),
    ])


def _check_inhalt(pos: dict, katalog: Katalog) -> dict:
    """Look back: topics from all blocks of the stage (a different pair each session) and the items still open,
    those never asked first."""
    liste = katalog.bausteine(pos.get("klasse", 5))
    c = pos.get("check") or {}
    n = c.get("sitzungen", 0)
    anlaesse = [_thema(b) for b in liste]
    start = (n * 2) % len(anlaesse) if anlaesse else 0
    offen = sorted((i for i in c.get("inhalte") or [] if i["stand"] != "richtig"), key=lambda i: i["stand"] is not None)
    return {"anlaesse": (anlaesse[start:] + anlaesse[:start])[:2],
            "woerter": [i["inhalt"] for i in offen if i["art"] == "vokabel"],
            "grammatik": [i["inhalt"] for i in offen if i["art"] == "grammatik"], "check": True,
            "bedeutungen": {en: de for b in liste for en, de in b.get("bedeutungen", {}).items()}}


def _heutiger(pos: dict | None, katalog: Katalog | None) -> dict | None:
    """The block practised now, current or repeated; None without the course and in the look back at a stage."""
    if not pos or not pos.get("aktiv") or katalog is None:
        return None
    w = pos.get("wiederholung")
    if pos.get("check") is not None and not w:
        return None
    return katalog.bausteine(w["klasse"] if w else pos.get("klasse", 5))[w["baustein"] if w else pos["baustein"]]


def stellt_sich_vor(pos: dict | None, katalog: Katalog | None) -> bool:
    """Figure and child introduce themselves today: "How old are you?" and "Where are you from?" are allowed."""
    b = _heutiger(pos, katalog)
    return bool(b and b.get("vorstellen"))


def vorstellen_beginnt(pos: dict | None, katalog: Katalog | None) -> bool:
    """The first session of that block: the app says once what to think of (VORSTELLEN_HINWEIS)."""
    return (stellt_sich_vor(pos, katalog) and pos is not None and not pos.get("wiederholung")
            and not pos.get("extratour") and pos.get("schritt", 0) == 0)


def format_lehrplan(pos: dict | None, katalog: Katalog | None) -> str:
    if not pos or not pos.get("aktiv") or katalog is None:
        return "(aus)"
    form = katalog.schulformen.get(pos.get("schulform", "")) or next(iter(katalog.schulformen.values()))
    liste = katalog.bausteine(pos.get("klasse", 5))
    teile = [f"Schulform: {form['name']}, Klasse {pos.get('klasse', 5)}. {form['niveau']}".strip()]
    w = pos.get("wiederholung")
    if pos.get("check") is not None and not w:
        c = _check_inhalt(pos, katalog)
        teile += [
            f"REISERÜCKBLICK: Das Kind hat alle {len(liste)} Bausteine dieser Etappe geschafft und schaut mit dir "
            "auf die ganze Etappe zurück. Die Übungen fragen gemischt Wörter und Grammatik der Etappe ab, aus dem "
            "Gedächtnis, ohne die Lösung vorher zu nennen. Kein Druck: keine Prüfung, keine Noten, kein Wort von "
            "bestehen, durchfallen oder Punkten, und zähle nie mit (nicht „noch zwei“, nicht „drei richtig“). "
            "Was noch nicht klappt, kommt einfach später noch einmal.",
            "Gesprächsthemen heute: " + " | ".join(c["anlaesse"]),
            "Wortschatz der Etappe: " + ", ".join(c["woerter"][:12]),
            "Grammatik der Etappe: " + "; ".join(c["grammatik"][:4]),
        ]
        return "\n".join(teile)
    wliste = katalog.bausteine(w["klasse"]) if w else liste
    idx, schritt = (w["baustein"], w["schritt"]) if w else (pos["baustein"], pos["schritt"])
    b = wliste[idx]
    heute = b["anlaesse"][schritt:schritt + ANLAESSE_PRO_SITZUNG]
    if w and w["klasse"] != pos.get("klasse", 5):
        teile.append(f"WIEDERHOLUNG aus einer früheren Etappe (Klasse {w['klasse']}), Baustein {idx + 1}: "
                     f"{b['titel']}. Das Kind kennt ihn schon: frisch und spielerisch wiederholen, nicht neu "
                     "einführen; die Sprache darf dem heutigen Stand entsprechen.")
    elif w:
        teile.append(f"WIEDERHOLUNG von Baustein {idx + 1}: {b['titel']}. Das Kind kennt ihn schon: frisch und "
                     f"spielerisch wiederholen, nicht neu einführen. Danach geht es mit Baustein "
                     f"{pos['baustein'] + 1} ({liste[pos['baustein']]['titel']}) weiter.")
    else:
        teile.append(f"Baustein {idx + 1} von {len(liste)}: {b['titel']}")
        if pos.get("extratour"):
            teile.append("EXTRATOUR: Das Kind hat diese Etappe schon geschafft und spielt sie auf höherer Stufe: "
                         "längere und freiere Sätze, weniger Hilfe und weniger Deutsch, schwierigere Varianten der "
                         "Grammatik, Wörter mit verwandten Wörtern verbinden.")
    teile += [
        "Heute dran: " + " | ".join(heute),
        "Wortschatz: " + ", ".join(b["wortschatz"]),
        "Grammatik: " + "; ".join(b["grammatik"]),
    ]
    if b["redemittel"]:
        teile.append("Redemittel: " + " / ".join(b["redemittel"]))
    # Privacy (prompt section 8): vocabulary like "age" or "live" must not turn into personal questions.
    if b.get("vorstellen"):
        teile.append("VORSTELLEN: Ihr stellt euch gegenseitig vor. Nur in diesem Baustein darfst du das Kind "
                     "\"How old are you?\" und \"Where are you from?\" fragen, jede Frage "
                     "höchstens einmal. Land oder Region reicht. "
                     "Sag zuerst selbst den Satz, den das Kind braucht, über dich (dein Alter, \"I'm from Germany.\", "
                     "keinen Ort). Möchte das Kind nicht antworten, ist das völlig in Ordnung: Frag nicht "
                     "nach, sondern nimm eine erfundene Person. Tabu bleiben Nachname, Wohnort "
                     "(kein \"Where do you live?\"), Straße, Schule, "
                     "Telefonnummer, Geburtsdatum und Fotos. Frag auch nicht, woher die Familie kommt.")
    else:
        teile.append("Alter, Wohnort, Adresse und Telefonnummer übst du nur an erfundenen Personen, nie am Kind "
                     "(kein \"How old are you?\", kein \"Where are you from?\", kein \"Where do you live?\").")
    if schritt > 0:
        teile.append("Schon besprochen: " + " | ".join(b["anlaesse"][:schritt]))
    gleiche_etappe = not w or w["klasse"] == pos.get("klasse", 5)
    frueher = [x["titel"] for x in liste[:pos["baustein"]] if x is not b] if gleiche_etappe else []
    if frueher:
        teile.append("Frühere Bausteine (zum Wiederholen): " + ", ".join(frueher[-3:]))
    return "\n".join(teile)


def heute_dran(pos: dict | None, katalog: Katalog | None) -> dict | None:
    """Today's topics, words and grammar of the active block, for concrete runtime hints (None if off)."""
    if not pos or not pos.get("aktiv") or katalog is None:
        return None
    w = pos.get("wiederholung")
    if pos.get("check") is not None and not w:
        return _check_inhalt(pos, katalog)
    liste = katalog.bausteine(w.get("klasse", pos.get("klasse", 5)) if w else pos.get("klasse", 5))
    idx, schritt = (w["baustein"], w["schritt"]) if w else (pos["baustein"], pos["schritt"])
    b = liste[idx]
    return {"anlaesse": b["anlaesse"][schritt:schritt + ANLAESSE_PRO_SITZUNG] or b["anlaesse"][:1],
            "woerter": list(b["wortschatz"]), "grammatik": list(b["grammatik"]),
            "bedeutungen": dict(b.get("bedeutungen", {}))}


def wort_im_katalog(katalog: Katalog, wort: str) -> tuple[str, str] | None:
    """(English, German) of a word anywhere in the curricula, asked in either language."""
    w = wort.lower()
    for bausteine in katalog.klassen.values():
        for b in bausteine:
            for en, de in b.get("bedeutungen", {}).items():
                if w in (en.lower(), *(x.strip().lower() for x in re.split(r"[,;/]", de))):
                    return en, de
    return None


def gelernte_bedeutungen(pos: dict | None, katalog: Katalog | None) -> list[dict]:
    """Words with a German meaning from the blocks of the current stage the child has met, for the Vokabel-Abfrage:
    the blocks before the current one, and the current one once its first conversation step is done. Later blocks
    are not asked: retrieval needs words the child has met (a new child has none yet)."""
    if not pos or not pos.get("aktiv") or katalog is None:
        return []
    liste = katalog.bausteine(pos.get("klasse", 5))
    begonnen = 1 if pos.get("schritt", 0) > 0 else 0
    bis = len(liste) if pos.get("check") is not None else min(len(liste), pos.get("baustein", 0) + begonnen)
    return [{"en": en, "de": de} for b in liste[:bis] for en, de in b.get("bedeutungen", {}).items()]
