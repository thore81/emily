"""Built-in courses for Englisch (first foreign language) by school type and grade, with progress.

The content lives in lehrplaene.json (with a date "stand"). An update downloaded by the parents is kept in the
data volume and used while it is newer than the built-in file. Oriented on the RLP Lehrplan Englisch
Sekundarstufe I (one plan for all school types, with levels) and the usual order of topics; not the official
wording.

Progress per grade and building block (Baustein, keyed by its title so that updates may reorder blocks):
sessions, last date, date completed, number of repetitions and exercise results. The parents can play an old
block again as a repetition; after it the course returns to the current block on its own.
"""
from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

from .store import _lock, _read, _write

ANLAESSE_PRO_SITZUNG = 2
FORMAT = "emily-lehrplaene"
EINGEBAUT = Path(__file__).resolve().parent / "lehrplaene.json"
_DATUM = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ERGEBNISSE = ("richtig", "teilweise", "falsch")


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
            if b["titel"] in titel:
                return f"Klasse {k}: Titel „{b['titel']}“ doppelt."
            titel.add(b["titel"])
            bs.append({"titel": b["titel"].strip(), **felder})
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
            u = e.get("uebungen") if isinstance(e.get("uebungen"), dict) else {}
            sauber[titel] = {"sitzungen": _zahl(e.get("sitzungen")), "zuletzt": _datum_oder_none(e.get("zuletzt")),
                             "abgeschlossen": _datum_oder_none(e.get("abgeschlossen")),
                             "wiederholt": _zahl(e.get("wiederholt")),
                             "festigung": _datum_oder_none(e.get("festigung")),
                             "uebungen": {x: _zahl(u.get(x)) for x in ERGEBNISSE}}
        if sauber:
            out[k] = sauber
    return out


class LehrplanStore:
    """Position {"aktiv", "schulform", "klasse", "baustein", "schritt"}, an optional repetition
    {"baustein", "schritt"} (same grade) and the progress per grade and block."""

    POSITION = {"aktiv": True, "schulform": "gymnasium", "klasse": 5, "baustein": 0, "schritt": 0}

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
        w = data.get("wiederholung")
        out["wiederholung"] = None
        if (isinstance(w, dict) and isinstance(w.get("baustein"), int) and 0 <= w["baustein"] < len(liste)
                and w["baustein"] != out["baustein"]):
            s = w.get("schritt") if isinstance(w.get("schritt"), int) else 0
            out["wiederholung"] = {"baustein": w["baustein"],
                                   "schritt": s if 0 <= s < len(liste[w["baustein"]]["anlaesse"]) else 0}
        out["fortschritt"] = bereinige_fortschritt(data.get("fortschritt"))
        return out

    def save(self, values: dict) -> None:
        daten = {k: values.get(k, v) for k, v in self.POSITION.items()}
        daten["wiederholung"] = values.get("wiederholung")
        daten["fortschritt"] = bereinige_fortschritt(values.get("fortschritt"))
        with _lock:
            _write(self.path, daten)

    def setze(self, aktiv: bool, schulform: str, klasse: int, baustein: int) -> dict:
        """Parents' choice. A different block or grade starts at its first conversation starter
        and ends a running repetition."""
        pos = self.get()
        gleich = (schulform, klasse, baustein) == (pos["schulform"], pos["klasse"], pos["baustein"])
        pos.update(aktiv=aktiv, schulform=schulform, klasse=klasse, baustein=baustein)
        if not gleich:
            pos["schritt"] = 0
            pos["wiederholung"] = None
        self.save(pos)
        return self.get()

    # ---- progress ----

    @staticmethod
    def _eintrag(pos: dict, titel: str) -> dict:
        return pos["fortschritt"].setdefault(str(pos["klasse"]), {}).setdefault(titel, _neuer_eintrag())

    def aktiver_baustein(self, pos: dict | None = None) -> tuple[int, int, bool]:
        """(index, schritt, is_repetition) of the block the child practises now."""
        pos = pos or self.get()
        if pos["wiederholung"]:
            return pos["wiederholung"]["baustein"], pos["wiederholung"]["schritt"], True
        return pos["baustein"], pos["schritt"], False

    def wiederholen(self, baustein: int | None) -> dict:
        """Play an old block again (None ends the repetition). The current position stays."""
        pos = self.get()
        liste = self.katalog.bausteine(pos["klasse"])
        if baustein is None:
            pos["wiederholung"] = None
        elif 0 <= baustein < len(liste) and baustein != pos["baustein"]:
            pos["wiederholung"] = {"baustein": baustein, "schritt": 0}
        else:
            raise ValueError("Diesen Baustein kann man nicht wiederholen.")
        self.save(pos)
        return self.get()

    def weiter(self, tag: date) -> dict:
        """After a finished session: count it for the block practised, then move on. A repetition ends after
        its conversation starters, then the course is back at the current block. A block is completed when
        its last starters were done; after the last block of the grade it starts again from the beginning."""
        pos = self.get()
        if not pos["aktiv"]:
            return pos
        liste = self.katalog.bausteine(pos["klasse"])
        idx, schritt, wdh = self.aktiver_baustein(pos)
        b = liste[idx]
        e = self._eintrag(pos, b["titel"])
        e["sitzungen"] += 1
        e["zuletzt"] = tag.isoformat()
        schritt += ANLAESSE_PRO_SITZUNG
        fertig = schritt >= len(b["anlaesse"])
        if wdh:
            if fertig:
                e["wiederholt"] += 1
                pos["wiederholung"] = None
            else:
                pos["wiederholung"]["schritt"] = schritt
        elif fertig and not e.get("festigung") and not e["abgeschlossen"] and (
                sum(e["uebungen"].values()) < MIN_UEBUNGEN or quote(e["uebungen"]) < FESTIGUNG_QUOTE):
            e["festigung"] = tag.isoformat()  # one more session on the last starters, then it moves on
            pos["schritt"] = max(0, len(b["anlaesse"]) - ANLAESSE_PRO_SITZUNG)
        elif fertig:
            e["abgeschlossen"] = e["abgeschlossen"] or tag.isoformat()
            pos["baustein"] = (idx + 1) % len(liste)
            pos["schritt"] = 0
        else:
            pos["schritt"] = schritt
        self.save(pos)
        return self.get()

    def uebung(self, ergebnisse: list[tuple[str, str]]) -> None:
        """Exercise results of the child count for the block practised right now."""
        ergebnisse = [e for _, e in ergebnisse if e in ERGEBNISSE]
        if not ergebnisse:
            return
        pos = self.get()
        if not pos["aktiv"]:
            return
        idx, _, _ = self.aktiver_baustein(pos)
        e = self._eintrag(pos, self.katalog.bausteine(pos["klasse"])[idx]["titel"])
        for x in ergebnisse:
            e["uebungen"][x] += 1
        self.save(pos)


# ---------------------------------------------------------------------------
# Prompt text (section 14)

def format_lehrplan(pos: dict | None, katalog: Katalog | None) -> str:
    if not pos or not pos.get("aktiv") or katalog is None:
        return "(aus)"
    form = katalog.schulformen.get(pos.get("schulform")) or next(iter(katalog.schulformen.values()))
    liste = katalog.bausteine(pos.get("klasse", 5))
    w = pos.get("wiederholung")
    idx, schritt = (w["baustein"], w["schritt"]) if w else (pos["baustein"], pos["schritt"])
    b = liste[idx]
    heute = b["anlaesse"][schritt:schritt + ANLAESSE_PRO_SITZUNG]
    teile = [f"Schulform: {form['name']}, Klasse {pos.get('klasse', 5)}. {form['niveau']}".strip()]
    if w:
        teile.append(f"WIEDERHOLUNG von Baustein {idx + 1}: {b['titel']}. Das Kind kennt ihn schon: frisch und "
                     f"spielerisch wiederholen, nicht neu einführen. Danach geht es mit Baustein "
                     f"{pos['baustein'] + 1} ({liste[pos['baustein']]['titel']}) weiter.")
    else:
        teile.append(f"Baustein {idx + 1} von {len(liste)}: {b['titel']}")
    teile += [
        "Heute dran: " + " | ".join(heute),
        "Wortschatz: " + ", ".join(b["wortschatz"]),
        "Grammatik: " + "; ".join(b["grammatik"]),
    ]
    if b["redemittel"]:
        teile.append("Redemittel: " + " / ".join(b["redemittel"]))
    if schritt > 0:
        teile.append("Schon besprochen: " + " | ".join(b["anlaesse"][:schritt]))
    frueher = [x["titel"] for x in liste[:pos["baustein"]] if x is not b]
    if frueher:
        teile.append("Frühere Bausteine (zum Wiederholen): " + ", ".join(frueher[-3:]))
    return "\n".join(teile)


def heute_dran(pos: dict | None, katalog: Katalog | None) -> dict | None:
    """Today's topics, words and grammar of the active block, for concrete runtime hints (None if off)."""
    if not pos or not pos.get("aktiv") or katalog is None:
        return None
    liste = katalog.bausteine(pos.get("klasse", 5))
    w = pos.get("wiederholung")
    idx, schritt = (w["baustein"], w["schritt"]) if w else (pos["baustein"], pos["schritt"])
    b = liste[idx]
    return {"anlaesse": b["anlaesse"][schritt:schritt + ANLAESSE_PRO_SITZUNG] or b["anlaesse"][:1],
            "woerter": b["wortschatz"][:8], "grammatik": b["grammatik"][:2]}
