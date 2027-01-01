"""Level lists A1 to C2 (Niveau-Listen): reading and checking a word file, and the layers of the lists.

Like filter lists in an ad blocker: loaded sources below, the parents' own entries above. An own entry adds a word,
changes one or switches it off; loading a source again never touches it.

Rules (docs/referenzen/wortschatz-ger-stufen.md):
* the key is always word plus part of speech ("book" noun A1, "book" verb A2), as written ("March" is not "march");
* every entry stands only in its lowest level; a higher level includes the lower ones;
* a level is never guessed: without one the entry is "nicht eingestuft" (stufe "");
* without a German meaning an entry is not active;
* the lists are complete: a word unfit for children is kept, but locked until the parents release it ("frei").

A file is foreign text: size, characters and length are limited, and private data and text that looks like an
instruction to the model are refused, with the line number. The school's words of a child act at once, so there
unfit words are refused too. Nothing of the level lists reaches the child yet.
"""
from __future__ import annotations

import csv
import io
import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path

from .ausgabe import ist_unpassend
from .privacy import PRIVAT, filter_text, looks_like_manipulation
from .store import _lock, _read, _write

STUFEN = ("A1", "A2", "B1", "B2", "C1", "C2")
OHNE_STUFE = "nicht eingestuft"
UNBESTIMMT = "unbestimmt"  # part of speech not known; still part of the key
WORTARTEN = ("noun", "verb", "adjective", "adverb", "pronoun", "determiner", "preposition", "conjunction", "number",
             "interjection", "phrase", UNBESTIMMT)
# German names, as the pages show them
WORTART_NAME = {"noun": "Nomen", "verb": "Verb", "adjective": "Adjektiv", "adverb": "Adverb", "pronoun": "Pronomen",
                "determiner": "Begleiter", "preposition": "Präposition", "conjunction": "Konjunktion",
                "number": "Zahl", "interjection": "Ausruf", "phrase": "Wendung", UNBESTIMMT: ""}
_WORTART_NAMEN = {
    "n": "noun", "nomen": "noun", "substantiv": "noun", "hauptwort": "noun", "v": "verb", "adj": "adjective",
    "adjektiv": "adjective", "adv": "adverb", "pron": "pronoun", "pronomen": "pronoun", "artikel": "determiner",
    "begleiter": "determiner", "prep": "preposition", "präposition": "preposition", "conj": "conjunction",
    "konjunktion": "conjunction", "zahl": "number", "zahlwort": "number", "ausruf": "interjection",
    "interjektion": "interjection", "wendung": "phrase", "ausdruck": "phrase", "redewendung": "phrase",
}
AKTIONEN = ("neu", "aendern", "aus", "frei")  # frei: released by the parents; counts in a backup only
_AKTION_NAMEN = {"": "neu", "ändern": "aendern"}

# The sources that may be loaded, each in a file of its own with version and licence.
QUELLEN = {
    "cefrj": {"name": "CEFR-J Vocabulary Profile", "version": "1.5", "stufen": ("A1", "A2", "B1", "B2"),
              "lizenz": "Copyright Tono Laboratory, TUFS. Kostenlos nutzbar mit Quellenangabe."},
    "octanove": {"name": "Octanove Vocabulary Profile", "version": "1.0", "stufen": ("C1", "C2"),
                 "lizenz": "CC BY-SA 4.0, Octanove Labs"},
}

SPALTEN = ("aktion", "wort", "wortart", "stufe", "de", "thema")
_SPALTEN_NAMEN = {"en": "wort", "englisch": "wort", "word": "wort", "deutsch": "de", "bedeutung": "de",
                  "niveau": "stufe", "level": "stufe", "pos": "wortart"}
MAX_BYTES = 1024 * 1024
MAX_ZEILEN = 10_000  # rows of one file
MAX_EINTRAEGE = 15_000  # own entries altogether
MAX_SCHULWOERTER = 2000  # Schulstoff of one child
_PAKET = 2500  # rows of a backup checked at once (stays below MAX_BYTES)
MAX_LAENGE = 60  # like the learning memory (store.WiederholStore)

_BUCHSTABE = r"A-Za-zÀ-ÖØ-öø-ÿŒœ"
# The first character is a letter or digit, so a spreadsheet does not take the cell for a formula. Short forms ("'re")
# and endings ("-herzig") may begin with their mark.
_WORT = re.compile(rf"(?=.*[{_BUCHSTABE}])(?:['’](?=[{_BUCHSTABE}]))?[{_BUCHSTABE}0-9][{_BUCHSTABE}0-9 '’.,!?/()&…-]*")
_DEUTSCH = re.compile(rf"(?=.*[{_BUCHSTABE}0-9])(?:-(?=[a-zäöüß]+(?:[ ,;]|$)))?"
                      rf"[{_BUCHSTABE}0-9(„][{_BUCHSTABE}0-9 '’.,:;!?/()&„“”\"…%–-]*")
_ADRESSE = re.compile(r"\bwww\.|//", re.IGNORECASE)

Schluessel = tuple[str, str]  # (word as written, part of speech)


class DateiFehler(Exception):
    """The file as a whole cannot be read; the text is for the parents."""


@dataclass
class Gelesen:
    eintraege: list[dict] = field(default_factory=list)  # {"zeile", and the columns (SPALTEN)}
    fehler: list[dict] = field(default_factory=list)  # {"zeile", "text"}
    hinweise: list[dict] = field(default_factory=list)


def schluessel(e: dict) -> Schluessel:
    return e["wort"], e["wortart"]


def _rang(stufe: str) -> int:
    """Order of the levels; without a level last."""
    return STUFEN.index(stufe) if stufe in STUFEN else len(STUFEN)


# ---------- reading a file ----------

def _dekodiere(roh: bytes) -> tuple[str, bool]:
    """(text, True if it was not UTF-8). German Excel saves CSV in the Windows character set."""
    if len(roh) > MAX_BYTES:
        raise DateiFehler("Die Datei ist zu groß (höchstens 1 MB).")
    if roh[:2] in (b"\xff\xfe", b"\xfe\xff") or b"\x00" in roh:
        raise DateiFehler("Das ist keine CSV-Datei. Bitte in Excel als „CSV UTF-8“ speichern.")
    try:
        return roh.decode("utf-8-sig"), False
    except UnicodeDecodeError:
        try:
            return roh.decode("cp1252"), True
        except UnicodeDecodeError:
            raise DateiFehler("Die Zeichen der Datei sind nicht lesbar. Bitte als „CSV UTF-8“ speichern.") from None


def _spalten(kopf: list[str]) -> list[str]:
    namen = [" ".join(x.split()).lower() for x in kopf]
    return [_SPALTEN_NAMEN.get(x, x) for x in namen]


def _feld(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text or "").split()).replace("’", "'")


def _pruefe_text(text: str, was: str, muster: re.Pattern, sperrliste: Iterable[str]) -> str | None:
    """The reason why this text is refused, or None. The reason never repeats the text."""
    if len(text) > MAX_LAENGE:
        return f"{was} ist zu lang (höchstens {MAX_LAENGE} Zeichen)."
    if not muster.fullmatch(text) or _ADRESSE.search(text):
        return f"{was} enthält unerlaubte Zeichen."
    if looks_like_manipulation(text):
        return f"{was} sieht aus wie eine Anweisung und nicht wie eine Vokabel."
    if PRIVAT in filter_text(text, sperrliste):
        return f"{was} enthält private Angaben oder einen Namen von der Sperrliste."
    return None


def pruefe_eintrag(roh: dict[str, str], sperrliste: Iterable[str]) -> dict | str:
    """One row (all SPALTEN) as an entry, or the reason why it is refused."""
    z = {x: _feld(roh[x]) for x in SPALTEN}
    aktion = z["aktion"].lower()
    aktion = _AKTION_NAMEN.get(aktion, aktion)
    if aktion not in AKTIONEN:
        return "Die Aktion muss „neu“, „aendern“ oder „aus“ sein."
    if not z["wort"]:
        return "Das englische Wort fehlt."
    wortart = z["wortart"].lower().rstrip(".")
    wortart = _WORTART_NAMEN.get(wortart, wortart)
    if wortart and wortart not in WORTARTEN:
        return "Die Wortart ist unbekannt. Möglich sind zum Beispiel noun, verb oder adjective."
    stufe = "" if z["stufe"].lower() == OHNE_STUFE else z["stufe"].upper()
    if stufe and stufe not in STUFEN:
        return "Die Stufe muss zwischen A1 und C2 liegen."
    for text, was, muster in ((z["wort"], "Das englische Wort", _WORT), (z["de"], "Die deutsche Bedeutung", _DEUTSCH),
                              (z["thema"], "Das Thema", _DEUTSCH)):
        if text and (grund := _pruefe_text(text, was, muster, sperrliste)):
            return grund
    return {"aktion": aktion, "wort": z["wort"], "wortart": wortart, "stufe": stufe, "de": z["de"],
            "thema": z["thema"], "gesperrt": _unpassend(z)}


def _unpassend(e: dict) -> bool:
    return ist_unpassend("\n".join((e["wort"], e["de"], e["thema"])))


def lies_csv(roh: bytes, sperrliste: Iterable[str] = (), sicherung: bool = False) -> Gelesen:
    """Read and check a word file. Bad rows are listed with their line number, the good ones remain.
    An empty part of speech stays empty here: ``Wortlisten.vorschau`` knows the other entries. Only a backup of this
    family (sicherung) may release words; in a file from anywhere else "frei" means "neu"."""
    text, windows = _dekodiere(roh)
    sperrliste = list(sperrliste)
    erste = next((z for z in text.splitlines() if z.strip()), "")
    trenner = max(";\t,", key=erste.count)  # equal counts: the semicolon
    out = Gelesen()
    if windows:
        out.hinweise.append({"zeile": 1, "text": "Die Datei ist nicht in UTF-8 gespeichert. Bitte prüfe die Umlaute."})
    leser = csv.reader(io.StringIO(text, newline=""), delimiter=trenner, strict=True)
    spalten: list[str] | None = None
    zeilen = 0
    try:
        for felder in leser:
            if not any(x.strip() for x in felder):
                continue
            if spalten is None:
                spalten = _spalten(felder)
                if spalten.count("wort") != 1 or len(set(spalten) & set(SPALTEN)) != sum(x in SPALTEN for x in spalten):
                    raise DateiFehler("Die erste Zeile muss die Spalten nennen, zum Beispiel: " + ";".join(SPALTEN))
                if fremd := [x for x in spalten if x and x not in SPALTEN]:
                    out.hinweise.append({"zeile": leser.line_num,
                                         "text": f"{len(fremd)} unbekannte Spalten werden nicht benutzt."})
                continue
            zeilen += 1
            if zeilen > MAX_ZEILEN:
                raise DateiFehler(f"Die Datei hat zu viele Zeilen (höchstens {MAX_ZEILEN}).")
            if len(felder) > len(spalten) and any(x.strip() for x in felder[len(spalten):]):
                out.fehler.append({"zeile": leser.line_num, "text": "Die Zeile hat mehr Felder als die Kopfzeile."})
                continue
            werte = dict.fromkeys(SPALTEN, "")
            werte.update({s: x for s, x in zip(spalten, felder, strict=False) if s in SPALTEN})
            e = pruefe_eintrag(werte, sperrliste)
            if isinstance(e, str):
                out.fehler.append({"zeile": leser.line_num, "text": e})
            else:
                if e["aktion"] == "frei" and not sicherung:
                    e["aktion"] = "neu"
                out.eintraege.append({"zeile": leser.line_num, **e})
    except csv.Error:
        raise DateiFehler(f"Zeile {leser.line_num} ist nicht lesbar. Oft fehlt ein Anführungszeichen.") from None
    if spalten is None:
        raise DateiFehler("Die Datei ist leer.")
    return out


def als_csv(eintraege: Iterable[dict]) -> str:
    """Entries as a word file; reading it again gives the same entries."""
    puffer = io.StringIO()
    w = csv.writer(puffer, delimiter=";", lineterminator="\n")
    w.writerow(SPALTEN)
    for e in eintraege:
        aktion = "aus" if e.get("aus") else "frei" if e.get("frei") else "neu"
        w.writerow([aktion, e["wort"], e["wortart"], e.get("stufe") or "", e.get("de") or "",
                    e.get("thema") or ""])
    return puffer.getvalue()


# ---------- the school's words of one child ----------

def schulliste(vokabeln: list[dict], gelesen: Gelesen) -> tuple[dict, list[dict]]:
    """A word file for the Schulstoff of one child: (report, new list). Only word and meaning count here. New words go
    to the top in the order of the file, because the first ones are practised first; "aus" takes a word out."""
    alt = {v["en"].lower(): v for v in vokabeln}
    neu: dict[str, dict] = {}
    bericht: dict = {"neu": [], "geaendert": [], "entfernt": [], "unveraendert": 0, "fehler": list(gelesen.fehler),
                     "hinweise": list(gelesen.hinweise)}
    for z in gelesen.eintraege:
        k = z["wort"].lower()
        zeigen = {"wort": z["wort"], "de": z["de"]}
        if z["gesperrt"]:
            bericht["fehler"].append({"zeile": z["zeile"], "text": "Gesperrt: Das passt nicht in eine App für Kinder."})
        elif z["aktion"] == "aus":
            if alt.pop(k, None) or neu.pop(k, None):
                bericht["entfernt"].append(zeigen)
            else:
                bericht["fehler"].append({"zeile": z["zeile"], "text": "Dieses Wort steht nicht in der Schulliste."})
        elif k in neu:  # the same word as noun and verb: one entry with both meanings
            e = neu[k]
            if z["de"] and z["de"] not in e["de"].split("; "):
                beide = f"{e['de']}; {z['de']}" if e["de"] else z["de"]
                if len(beide) <= MAX_LAENGE:
                    e["de"] = beide
                else:
                    text = "Das Wort steht mehrfach in der Datei, es gilt die erste Bedeutung."
                    bericht["hinweise"].append({"zeile": z["zeile"], "text": text})
        elif k not in alt:
            neu[k] = {"en": z["wort"], "de": z["de"]}
        elif z["de"] and z["de"] != alt[k].get("de"):
            alt[k] = {**alt[k], "de": z["de"]}
            bericht["geaendert"].append(zeigen)
        else:
            bericht["unveraendert"] += 1
    bericht["neu"] = [{"wort": e["en"], "de": e["de"]} for e in neu.values()]
    bericht["fehler"].sort(key=lambda x: x["zeile"])
    return bericht, [*neu.values(), *alt.values()]


# ---------- the layers ----------

def _niedrigste(eintraege: Iterable[dict]) -> dict[Schluessel, dict]:
    """Each key once, in its lowest level; a meaning found in a higher one is kept."""
    out: dict[Schluessel, dict] = {}
    for e in eintraege:
        k = schluessel(e)
        alt = out.get(k)
        if alt is None:
            out[k] = dict(e)
            continue
        unten, oben = (e, alt) if _rang(e["stufe"]) < _rang(alt["stufe"]) else (alt, e)
        out[k] = {**unten, "de": unten.get("de") or oben.get("de") or "",
                  "thema": unten.get("thema") or oben.get("thema") or ""}
    return out


class Wortlisten:
    """The family's level lists: one file per loaded source and the parents' own entries (folder wortlisten/)."""

    def __init__(self, data_dir: Path):
        self.ordner = data_dir / "wortlisten"
        self._gelesen: tuple[tuple, list[dict]] | None = None  # state of the files, the entries

    # ---- files ----

    def _quelle_datei(self, quelle: str) -> Path:
        if quelle not in QUELLEN:  # never a path from outside
            raise KeyError(quelle)
        return self.ordner / f"quelle_{quelle}.json"

    def setze_quelle(self, quelle: str, eintraege: Iterable[dict], stand: str) -> int:
        """Replace one source. Own entries stay. Returns the number of entries."""
        pfad = self._quelle_datei(quelle)
        liste = [{x: e.get(x) or "" for x in ("wort", "wortart", "stufe", "de", "thema")}
                 for e in _niedrigste(eintraege).values()]
        info = QUELLEN[quelle]
        with _lock:
            _write(pfad, {"quelle": quelle, "name": info["name"], "version": info["version"],
                          "lizenz": info["lizenz"], "stand": stand, "eintraege": liste})
        return len(liste)

    def entferne_quelle(self, quelle: str) -> None:
        with _lock:
            self._quelle_datei(quelle).unlink(missing_ok=True)

    def quellen_stand(self) -> dict[str, dict]:
        """The loaded sources: number of entries and the day they were loaded."""
        out = {}
        for q in QUELLEN:
            daten = _read(self._quelle_datei(q), {})
            if isinstance(daten, dict) and daten.get("eintraege"):
                out[q] = {"eintraege": len(daten["eintraege"]), "stand": daten.get("stand")}
        return out

    def _quellen(self) -> dict[Schluessel, dict]:
        alle: list[dict] = []
        for q in QUELLEN:
            daten = _read(self._quelle_datei(q), {})
            liste = daten.get("eintraege") if isinstance(daten, dict) else None
            alle += [{**e, "quelle": q} for e in liste or []]
        return _niedrigste(alle)

    def _eigene(self) -> dict[Schluessel, dict]:
        daten = _read(self.ordner / "eigene.json", [])
        return {schluessel(e): e for e in daten} if isinstance(daten, list) else {}

    def _schreibe_eigene(self, eigene: dict[Schluessel, dict]) -> None:
        _write(self.ordner / "eigene.json", list(eigene.values()))

    # ---- reading ----

    def _stand(self) -> tuple:
        out = []
        for pfad in (self.ordner / "eigene.json", *(self._quelle_datei(q) for q in QUELLEN)):
            try:
                s = pfad.stat()
                out.append((s.st_mtime_ns, s.st_size))
            except OSError:
                out.append((0, 0))
        return tuple(out)

    def alle(self) -> list[dict]:
        """Every entry as it counts now, by level and word, for reading only. zustand: aktiv, ohne_bedeutung, aus or
        gesperrt. Built again only after a change: checking ten thousand words takes a while."""
        stand = self._stand()
        if self._gelesen is None or self._gelesen[0] != stand:
            self._gelesen = (stand, self._baue())
        return self._gelesen[1]

    def _baue(self) -> list[dict]:
        quellen, eigene = self._quellen(), self._eigene()
        out = []
        for k in quellen.keys() | eigene.keys():
            unten, oben = quellen.get(k), eigene.get(k)
            e = {"wort": (unten or oben or {})["wort"], "wortart": k[1]}
            for x in ("stufe", "de", "thema"):
                e[x] = (oben or {}).get(x) or (unten or {}).get(x) or ""
            # the rules against unfit words may have grown since the entry was stored
            e["frei"] = bool((oben or {}).get("frei"))
            e["zustand"] = ("gesperrt" if not e["frei"] and _unpassend(e)
                            else "aus" if (oben or {}).get("aus") else "aktiv" if e["de"] else "ohne_bedeutung")
            e["quelle"] = unten["quelle"] if unten else "eigene"
            e["angepasst"] = oben is not None
            out.append(e)
        out.sort(key=lambda e: (_rang(e["stufe"]), e["wort"].lower(), e["wortart"], e["wort"]))
        return out

    def aktive(self, bis: str) -> list[dict]:
        """The active words up to this level, the lower levels included. Words without a level never belong here."""
        return [e for e in self.alle() if e["zustand"] == "aktiv" and _rang(e["stufe"]) <= STUFEN.index(bis)]

    # ---- own entries ----

    def vorschau(self, gelesen: Gelesen, stufe: str | None = None) -> dict:
        """What taking over the file would do; nothing is written. {"neu", "geaendert", "abgeschaltet": entries,
        "unveraendert": number, "fehler", "hinweise": rows}. stufe: the level of new words that name none."""
        return self._abgleich(gelesen, stufe)[0]

    def uebernehmen(self, gelesen: Gelesen, stufe: str | None = None) -> dict:
        """Take over the good rows of a file as own entries. Returns the same as the preview."""
        with _lock:
            bericht, eigene = self._abgleich(gelesen, stufe)
            if len(eigene) > MAX_EINTRAEGE:
                raise DateiFehler(f"Das sind zu viele eigene Einträge (höchstens {MAX_EINTRAEGE}).")
            self._schreibe_eigene(eigene)
        return bericht

    def _abgleich(self, gelesen: Gelesen, stufe: str | None) -> tuple[dict, dict[Schluessel, dict]]:
        quellen, eigene = self._quellen(), self._eigene()
        arten: dict[str, set[str]] = {}
        formen: dict[str, set[str]] = {}  # the ways a word is written
        for wort, art in quellen.keys() | eigene.keys():
            arten.setdefault(wort, set()).add(art)
            formen.setdefault(wort.lower(), set()).add(wort)
        fehler, hinweise = list(gelesen.fehler), list(gelesen.hinweise)
        bericht: dict[Schluessel, str] = {}
        in_datei: dict[Schluessel, dict] = {}
        for z in gelesen.eintraege:
            wort = z["wort"]
            andere = formen.get(wort.lower(), set()) - {wort}
            if z["aktion"] != "neu" and wort not in arten and len(andere) == 1:
                wort = next(iter(andere))  # change "Cat": only "cat" can be meant
            art = z["wortart"]
            if not art:  # the key always has a part of speech: take the known one, never guess between two
                bekannt = arten.get(wort, set())
                if UNBESTIMMT in bekannt:
                    bekannt = {UNBESTIMMT}
                if len(bekannt) > 1:
                    fehler.append({"zeile": z["zeile"],
                                   "text": "Die Wortart fehlt. Bekannt sind: " + ", ".join(sorted(bekannt)) + "."})
                    continue
                art = next(iter(bekannt), UNBESTIMMT)
            k = (wort, art)
            unten, alt = quellen.get(k), eigene.get(k)
            if z["aktion"] != "neu" and unten is None and alt is None:
                fehler.append({"zeile": z["zeile"], "text": "Dieses Wort steht in keiner Liste."})
                continue
            if unten is None and alt is None and not z["stufe"]:
                z = {**z, "stufe": stufe or ""}
            if z["aktion"] == "neu" and andere and wort not in arten:
                hinweise.append({"zeile": z["zeile"], "text": "Das Wort steht auch in anderer Schreibweise (groß oder "
                                                              "klein) in den Listen. Beide bleiben."})
            vorher = in_datei.get(k)
            if vorher is not None:
                hinweise.append({"zeile": z["zeile"], "text": "Der Eintrag steht mehrfach in der Datei."})
                if z["aktion"] == vorher["aktion"] == "neu" and z["stufe"] and vorher["stufe"]:
                    z = {**z, "stufe": min(z["stufe"], vorher["stufe"], key=_rang)}
            in_datei[k] = z
            basis = alt or {"wort": (unten or z)["wort"], "wortart": art, "stufe": "", "de": "", "thema": ""}
            neu = {**basis, **{x: z[x] or basis.get(x) or "" for x in ("stufe", "de", "thema")},
                   "aus": z["aktion"] == "aus"}
            if z["aktion"] == "frei":
                neu["frei"] = True
            elif not neu.get("frei") and _unpassend(neu):
                hinweise.append({"zeile": z["zeile"], "text": "Das Wort kommt in die Liste, bleibt aber gesperrt, bis "
                                                              "du es freigibst."})
            # what the source says anyway is no own entry: a later update of the source then counts
            if unten is not None:
                for x in ("stufe", "de", "thema"):
                    if neu[x] == unten.get(x):
                        neu[x] = ""
                if not neu["aus"] and not neu.get("frei") and not any(neu[x] for x in ("stufe", "de", "thema")):
                    if eigene.pop(k, None) is None:
                        bericht.setdefault(k, "unveraendert")
                    else:  # an own change or a switched-off word is back to what the source says
                        bericht[k] = "geaendert"
                    continue
            if alt is not None and neu == {**basis, "aus": bool(basis.get("aus"))}:
                bericht.setdefault(k, "unveraendert")
                continue
            bericht[k] = ("abgeschaltet" if neu["aus"] else "neu" if unten is None and (alt is None or
                          bericht.get(k) == "neu") else "geaendert")
            eigene[k] = neu
            arten.setdefault(wort, set()).add(art)
            formen.setdefault(wort.lower(), set()).add(wort)

        def zeigen(was: str) -> list[dict]:
            return [{x: eigene.get(k, {}).get(x) or quellen.get(k, {}).get(x) or ""
                     for x in ("wort", "wortart", "stufe", "de", "thema")} for k, v in bericht.items() if v == was]
        fehler.sort(key=lambda x: x["zeile"])
        hinweise.sort(key=lambda x: x["zeile"])
        return ({"neu": zeigen("neu"), "geaendert": zeigen("geaendert"), "abgeschaltet": zeigen("abgeschaltet"),
                 "unveraendert": sum(v == "unveraendert" for v in bericht.values()),
                 "fehler": fehler, "hinweise": hinweise}, eigene)

    def zuruecksetzen(self, wort: str, wortart: str) -> bool:
        """Drop one own entry: the source counts again, a word of the parents' own is gone."""
        with _lock:
            eigene = self._eigene()
            if eigene.pop((wort, wortart), None) is None:
                return False
            self._schreibe_eigene(eigene)
        return True

    # ---- backup ----

    def sicherung(self) -> str:
        """The own entries as a word file. The sources are not in a backup: they can be loaded again."""
        return als_csv(self._eigene().values())

    @staticmethod
    def pruefe_sicherung(text: object, sperrliste: Iterable[str] = ()) -> list[dict] | None:
        """Own entries from a backup, checked like an uploaded file. None: this is no word file. Single rows the
        rules refuse (a name that is on the Sperrliste by now) are left out, they must not stop a restore."""
        if not isinstance(text, str):
            return None
        teile = text.split("\n", 1)  # a backup may hold more rows than one uploaded file
        zeilen = teile[1].splitlines() if len(teile) == 2 else []
        if len(zeilen) > MAX_EINTRAEGE:
            return None
        out: dict[Schluessel, dict] = {}
        for i in range(0, max(1, len(zeilen)), _PAKET):
            try:
                g = lies_csv("\n".join([teile[0], *zeilen[i:i + _PAKET]]).encode(), sperrliste,
                             sicherung=True)
            except DateiFehler:
                return None
            for e in g.eintraege:
                e = {**{x: e[x] for x in ("wort", "stufe", "de", "thema")}, "wortart": e["wortart"] or UNBESTIMMT,
                     "aus": e["aktion"] == "aus", **({"frei": True} if e["aktion"] == "frei" else {})}
                out[schluessel(e)] = e
        return list(out.values())

    def ersetze_eigene(self, eintraege: list[dict]) -> None:
        with _lock:
            self._schreibe_eigene({schluessel(e): e for e in eintraege})
