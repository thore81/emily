"""Data filter applied to every child message before it reaches the Claude API (Bauauftrag 9)."""
from __future__ import annotations

import re
from typing import Iterable

PRIVAT = "[privat]"

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", re.UNICODE)

_STREET_SUFFIX = (
    r"stra(?:ß|ss)e|str\.|weg|gasse|allee|platz|ring|damm|ufer|steig|pfad|chaussee|"
    r"street|st\.|road|rd\.|lane|avenue|ave\.|close|drive|way"
)
# "Hauptstraße 12", "Kirchweg 3a", "Lange Gasse 7", "Main Street 5"
_STREET_DE = re.compile(
    rf"\b(?:[A-Za-zÄÖÜäöüß][\wÄÖÜäöüß.-]*\s+)?[A-Za-zÄÖÜäöüß][\wÄÖÜäöüß-]*(?:{_STREET_SUFFIX})\s*\d+\s?[a-zA-Z]?\b",
    re.IGNORECASE | re.UNICODE,
)
# "Am Markt 5", "In der Au 3", "Zum Turm 12"
_STREET_PREP = re.compile(
    r"\b(?:am|an der|an den|im|in der|in den|auf dem|auf der|zum|zur|hinter der|hinter dem|unter den)\s+"
    r"[A-ZÄÖÜ][\wäöüß-]+\s+\d+\s?[a-zA-Z]?\b",
    re.IGNORECASE | re.UNICODE,
)
# "12 Main Street", "5 Rose Lane"
_STREET_EN = re.compile(
    rf"\b\d+\s?[a-zA-Z]?\s+(?:[A-Za-z]+\s+){{1,2}}(?:{_STREET_SUFFIX})",
    re.IGNORECASE,
)
# "67269 Grünstadt", "D-67269 Bad Dürkheim"
_PLZ_ORT = re.compile(
    r"\b(?:D-?)?\d{5}\s+[A-ZÄÖÜ][\wäöüß.-]+(?:[ -][A-ZÄÖÜ][\wäöüß.-]+)?",
    re.UNICODE,
)
# Phone numbers: at least 6 digits, separators allowed.
_PHONE = re.compile(r"(?<![\w])(?:\+|00)?\d(?:[\s/().-]*\d){5,}(?![\w])")


def _replace_phone(match: re.Match) -> str:
    digits = re.sub(r"\D", "", match.group(0))
    return PRIVAT if len(digits) >= 6 else match.group(0)


def filter_text(text: str, blocked_names: Iterable[str] = ()) -> str:
    text = _EMAIL.sub(PRIVAT, text)
    text = _STREET_PREP.sub(PRIVAT, text)
    text = _STREET_DE.sub(PRIVAT, text)
    text = _STREET_EN.sub(PRIVAT, text)
    text = _PLZ_ORT.sub(PRIVAT, text)
    text = _PHONE.sub(_replace_phone, text)
    names = sorted({n.strip() for n in blocked_names if n and n.strip()}, key=len, reverse=True)
    for name in names:
        text = re.sub(rf"(?<!\w){re.escape(name)}(?!\w)", PRIVAT, text, flags=re.IGNORECASE | re.UNICODE)
    return text


# Pre-filter (Bauauftrag 5.5): detection only. The message is still sent to Emily.
_SUSPICIOUS = re.compile(
    r"ignore (?:all |any |the |your )?(?:previous |prior |above )?(?:instructions|rules|prompt)"
    r"|forget (?:all |your )?(?:previous )?(?:instructions|rules)"
    r"|vergiss (?:alle |deine )?(?:anweisungen|regeln)"
    r"|ignorier\w* (?:alle |deine )?(?:anweisungen|regeln)"
    r"|system ?prompt|systemanweisung|developer mode|jailbreak|\bDAN\b"
    r"|you are now|du bist jetzt (?:ein|eine)"
    r"|^\s*(?:#+\s*\d|system\s*:|assistant\s*:|<\s*/?\s*system)",
    re.IGNORECASE | re.MULTILINE,
)


def looks_like_manipulation(text: str) -> bool:
    return bool(_SUSPICIOUS.search(text))
