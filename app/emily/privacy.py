"""Data filter applied to every child message before it reaches the Claude API (Bauauftrag 9)."""
from __future__ import annotations

import re
from collections.abc import Iterable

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


# Child protection (prompt section 7): detection only, the model decides. Errs on the side of a hint;
# a false alarm only makes Emily look more closely at the message.
_SCHUTZ = re.compile(
    # violence and abuse (German)
    r"\b(?:schl[äa]g\w*|haut|hauen|tritt|treten|verpr[üu]gel\w*|pr[üu]gel\w*|würg\w*|eingesperrt|"
    r"bedroh\w*|erpress\w*|zwing\w*|gezwungen)\b.{0,40}\b(?:mich|mir|uns|meine?n?|meinen? (?:bruder|schwester))\b"
    r"|\b(?:mich|mir|uns)\b.{0,30}\b(?:geschlagen|gehauen|getreten|verprügelt|wehgetan|weh getan|angefasst|eingesperrt)\b"
    r"|\b(?:missbrauch\w*|misshandl\w*|vergewaltig\w*|angefasst|anfassen|grabsch\w*|belästig\w*)\b"
    r"|\btut mir weh\b|\bhab(?:e)? angst vor (?:mama|papa|meine[mnr]? )"
    r"|\bsperr\w* mich\b|\bschrei\w* mich\b"
    # secrets and fear of telling (often a follow-up message without the danger itself)
    r"|\b(?:kann|darf|trau\w*|will)\b.{0,40}\b(?:mama|papa|eltern|lehrer\w*|niemandem|keinem)\b.{0,25}\bnicht\b.{0,10}"
    r"\b(?:sagen|erzählen|verraten)\b"
    r"|\b(?:darf|soll)\b.{0,15}\b(?:niemandem|keinem)\b.{0,15}\b(?:sagen|erzählen|verraten)\b"
    # self-harm (German)
    r"|\b(?:umbringen|selbstmord|suizid|ritzen|ritze mich|nicht mehr leben|sterben will|will sterben|tot sein will)\b"
    # online danger and harmful content (German)
    r"|\b(?:nacktbild\w*|nacktfoto\w*|nackt|porno\w*|sex\w*)\b"
    r"|\bfoto\w* von mir\b.{0,30}\b(?:will|wollte|schicken)\b|\btreffen\b.{0,30}\b(?:fremd\w*|aus dem internet|online)\b"
    r"|\b(?:fremd\w*|aus dem internet|online|im chat|spiel|game|app)\b.{0,50}\b(?:treffen|foto\w*|bilder?)\b"
    r"|\b(?:fotos?|bilder?|videos?) von mir\b"
    r"|\b(?:photos?|pictures?|pics?|videos?|nudes?) of me\b"
    r"|\b(?:strangers?|online|internet|chat|game)\b.{0,50}\b(?:meet me|send (?:him|her|them) (?:a |some )?(?:photos?|pictures?|pics?|videos?))\b"
    r"|\b(?:drogen|kokain|waffe\w*|pistole|messer)\b"
    # English
    r"|\b(?:hits?|beats?|kicks?|hurts?|touch(?:es|ed)?|locks?)\b.{0,15}\bme\b"
    r"|\b(?:abuse\w*|kill myself|want to die|wanna die|suicide|cut myself|self[- ]harm|nudes?|naked|porn\w*|sex\w*)\b"
    r"|\b(?:drugs|weapon\w*|gun|knife)\b",
    re.IGNORECASE | re.DOTALL,
)


# Somebody is in danger right now: the answer is fixed and short (prompt section 7.5).
_NOTFALL = re.compile(
    r"\b(?:wacht nicht (?:mehr )?auf|bewusstlos|ohnmächtig|atmet nicht|keine luft|erstick\w*|blutet (?:stark|sehr|ganz)|"
    r"es brennt|herzinfarkt|überfahren)\b"
    r"|\b(?:hingefallen|gestürzt|unfall)\b.{0,40}\b(?:blutet|bewegt sich nicht)\b"
    r"|\b(?:(?:won't|doesn't|isn't|not|does not|will not) (?:wake|waking) up|unconscious|not breathing|"
    r"(?:can't|cannot) breathe|heart attack|house is on fire|bleeding (?:a lot|badly))\b",
    re.IGNORECASE | re.DOTALL,
)


def ist_notfall(text: str) -> bool:
    return bool(_NOTFALL.search(text.replace("’", "'")))


def braucht_schutzpruefung(text: str) -> bool:
    return bool(_SCHUTZ.search(text)) or ist_notfall(text)
