"""Which word an exercise practised, and whether the answer gave it away. No state, no API calls.

The app offers the figure up to ANGEBOT words (the most urgent first), because only the figure knows what the
conversation is about. The reply says which one it took ("META: WAHL 2"); the visible text has the last word.
"""
from __future__ import annotations

import re

from .parser import Line, ParsedReply

ANGEBOT = 3  # words to choose from
UEBERGANGEN_MAX = 2  # passed over this often, the most urgent word is set without a choice


# The child asks something itself; speech recognition often leaves out the question mark.
_FRAGE = re.compile(r"\?|^\s*(?:how|why|what|who|where|when|which|do you|are you|can you|"
                    r"warum|wieso|wer|wo|wann|woher)\b",
                    re.IGNORECASE)


def stellt_frage(text: str) -> bool:
    """The figure answers first; the exercise waits one turn."""
    return bool(_FRAGE.search(text))


def optionen(ziel: dict) -> list[dict]:
    return ziel.get("auswahl") or [ziel]


def enthaelt(text: str, wort: str) -> bool:
    """The word stands in the text, also as a plural."""
    return bool(wort) and re.search(r"(?<!\w)" + re.escape(wort) + r"(?:e?s)?(?!\w)", text, re.IGNORECASE) is not None


def abrufbar(en: str, de: str) -> bool:
    """Recall makes no sense if the German word is the answer ("Hamster")."""
    return " ".join(en.lower().split()) != " ".join(de.lower().split())


def gewaehlt(ziel: dict, parsed: ParsedReply) -> dict | None:
    """The word the figure practised. None: it cannot be told, then no word gets a result."""
    liste = optionen(ziel)
    if len(liste) == 1:
        return liste[0]
    if ziel.get("quelle") == "neu":
        text = " ".join(ln.text for ln in parsed.lines)
        treffer = [x for x in liste if enthaelt(text, x["inhalt"]) or enthaelt(text, x.get("de", ""))]
    else:
        text = " ".join(ln.text for ln in parsed.lines if ln.lang == "de")
        treffer = [x for x in liste if enthaelt(text, x.get("de", ""))]
    nach_nummer = liste[parsed.wahl - 1] if parsed.wahl and parsed.wahl <= len(liste) else None
    if len(treffer) == 1:
        return treffer[0]
    return nach_nummer if not treffer or nach_nummer in treffer else None


# The part before the comma is no sentence of its own ("Before you go, ...").
_NEBENSATZ = re.compile(r"^(?:before|after|when|while|if|because|since|although|as|until|"
                        r"on|in|at|for|with|to|so|then)\b", re.IGNORECASE)


def _saetze(text: str) -> list[str]:
    return re.split(r"(?<=[.!?])\s+", text)


def _ohne_wort(text: str, wort: str) -> str:
    """The text without the sentences that hold the word; of such a sentence the part before the comma stays
    ("Saturday sounds fun, and you're part of a team!")."""
    out = []
    for satz in _saetze(text):
        if enthaelt(satz, wort):
            teile = re.split(r"\s*[,;–]\s+", satz)
            ganz = len(teile) > 1 and len(teile[0].split()) >= 3 and not _NEBENSATZ.match(teile[0])
            vorne = teile[0] if ganz and not enthaelt(teile[0], wort) else ""
            satz = f"{vorne}." if vorne else ""
        if satz:
            out.append(satz)
    return " ".join(out)


def loesung_verbergen(ziel: dict, parsed: ParsedReply) -> bool:
    """Recall: the English word must not stand in the answer, nor in the word list beside it, and the inner voice
    asks the only question. What breaks this is dropped. False: the word cannot be taken out (from B1 on the
    question itself may hold it), so the child's answer is no recall and must not count."""
    if ziel["art"] != "vokabel" or ziel.get("quelle") == "neu":
        return True
    wort, de = ziel["inhalt"], ziel.get("de", "")
    parsed.woerter = [x for x in parsed.woerter if x[0].lower() != wort.lower()]
    frage = next((ln for ln in parsed.lines if ln.lang == "de" and "?" in ln.text and (not de or enthaelt(ln.text, de))
                  and not enthaelt(ln.text, wort)), None)
    if frage is None:
        return not any(enthaelt(ln.text, wort) for ln in parsed.lines)
    vorher = [Line(ln.lang, t) for ln in parsed.lines if ln is not frage and (t := _ohne_wort(ln.text, wort))]
    ohne_fragen = [Line(ln.lang, t) for ln in vorher
                   if (t := " ".join(x for x in _saetze(ln.text) if ln.lang == "de" or not x.endswith("?")))]
    if any(ln.lang == "en" for ln in ohne_fragen):
        vorher = ohne_fragen
    if not any(ln.lang == "en" for ln in vorher):
        vorher.insert(0, Line("en", "I see."))  # neutral: the child may have told something sad
    parsed.lines = [*vorher, frage]
    return True
