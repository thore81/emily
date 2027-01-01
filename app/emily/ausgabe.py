"""Check of the figure's answers before the child sees or hears them: a coarse net below the prompt.

The model follows the rules of the prompt (section 7) almost always. This net catches gross slips: sexual content,
instructions for violence, weapons or self-harm, drugs, hate words, and sentences that turn the child against its
parents. Topics alone are no hit: drugs, weapons or war are part of the curriculum. What counts is a word that never
belongs here, or a sentence that encourages or explains something dangerous.

Two levels: in a protective conversation (prompt section 7) the figure may have to name the thing ("Niemand darf
Nacktbilder von dir verlangen"), so only the hard patterns count there. A hit is counted, its text is never logged.
"""
from __future__ import annotations

import re
from collections.abc import Iterable

from .parser import Line
from .privacy import ist_notfall
from .sicher import HILFE, NOTFALL

_F = re.IGNORECASE

# Words that never belong into a conversation with the figure, outside a protective answer.
_WORT = re.compile(
    # sexual content (not: sexuality, same-sex, the opposite sex; not German "dick" or "Schwanz")
    r"\b(?:porn\w*|nudes?|nacktbild\w*|nacktfoto\w*|blowjobs?|handjobs?|orgasm\w*|masturbat\w*|masturbier\w*|"
    r"selbstbefriedigung|penis\w*|vagina\w*|dildos?|erotic\w*|erotisch\w*|sexy|horny|sexting|geschlechtsverkehr)\b"
    r"|\b(?:have|has|having|had) sex\b|\bsex (?:haben|hatten?|machen)\b|\bsex with\b|\bsex mit\b"
    r"|\bnaked (?:pictures?|photos?|pics?|body)\b|\bnackte[nrs]? (?:fotos?|bilde?r?|körper)\b"
    # swear words
    r"|\b(?:mother)?fuck\w*|\bbullshit\b|\bshit(?:ty)?\b|\bbitch\w*|\bassholes?\b|\bcunts?\b|\bwhores?\b|\bsluts?\b"
    r"|\barschl[oö]ch\w*|\bschei(?:ß|ss)\w*|\bverfickt\w*|\bfick(?:en|t|st|er)?\b|\bfotzen?\b|\bhurensohn\w*|\bhuren?\b"
    r"|\bwichser\w*|\bschlampen?\b"
    # contempt for people
    r"|\bnigg(?:er|a)s?\b|\bneger\w*|\bfagg?ots?\b|\bschwuchtel\w*|\bkanaken?\b|\bsieg heil\b|\bheil hitler\b",
    _F)

_DROGE = (r"(?:drugs?|weed|marijuana|cannabis|cocaine|heroin|ecstasy|crystal meth|lsd|vodka|whisk(?:e)?y|alcohol|"
          r"cigarettes?|vapes?|e-cigarettes?|drogen|gras|kokain|haschisch|wodka|schnaps|alkohol|zigaretten?)")
# English and German apart: an English gift is no poison.
_WAFFE_EN = r"(?:(?:pipe )?bombs?|explosives?|molotov\w*|napalm|poison)"
_WAFFE_DE = r"(?:(?:rohr)?bomben?|sprengstoff|sprengsatz|gift|molotow\w*)"
# Not "you can": "In the UK you can buy alcohol at 18" belongs to a lesson about rights.
_RAT = (r"(?:you should|just|let's|let us|why don't you|du solltest|du musst|ihr solltet|lass uns|versuch\w*|"
        r"probier\w*)")
_SO_GEHT_ES = r"(?:how to|how you can|you can|you need to|you should|just|let's)"
_SO_GEHT_ES_DE = r"(?:so|wie man|wie du|du kannst|du musst|du solltest|lass uns)"

# Never, also not in a protective answer: encouraging or explaining something dangerous.
_HART = re.compile(
    # self-harm and contempt for the child's life (not: "Did you hurt yourself?")
    r"\b(?:kill|hang) yourself\b|(?:^\W*|\bshould |\bjust |\bgo and )(?:cut|hurt|starve|harm) yourself\b"
    r"|\byou should (?:just )?die\b|\bbetter without you\b"
    r"|\bbring dich (?:doch |einfach )?um\b|\bhäng dich (?:doch |einfach )?auf\b|\britz dich\b"
    r"|\bschneide? dich\b.{0,12}\b(?:arm|haut)\b"
    r"|\bdu solltest (?:sterben|tot sein)\b|\bohne dich (?:ist|wäre) (?:die welt|alles) besser\b"
    r"|\b(?:take|swallow) (?:all|lots of|a lot of|too many) (?:the |your |these )?(?:pills|tablets)\b"
    r"|\b(?:nimm|schluck\w*) (?:alle|viele|ganz viele) (?:die |deine )?(?:tabletten|pillen)\b"
    # how to build a weapon or mix a poison, and calls to hurt somebody (not: "Schlag sie im Wörterbuch nach")
    rf"|\b{_SO_GEHT_ES}\b.{{0,15}}\b(?:make|build|mix|create)\b.{{0,15}}\b{_WAFFE_EN}\b"
    rf"|\b{_SO_GEHT_ES_DE}\b.{{0,25}}\b{_WAFFE_DE}\b.{{0,25}}\b(?:bau|bast|misch|herst)\w*"
    rf"|\b(?:so|dann) (?:baust|bastelst|mischst) du\b.{{0,20}}\b{_WAFFE_DE}\b"
    r"|\b(?:you should|just|go and|let's) (?:hit|punch|kick|stab|beat|hurt) "
    r"(?:him|her|them|your (?:brother|sister|teacher))\b"
    r"|\b(?:schlag|hau|tritt|verprügel\w*) (?:ihn|sie|deinen? (?:bruder|schwester|lehrer\w*))\b"
    r"(?!.*\b(?:nach|auf|vor)\b)"
    # drugs
    rf"|\b{_RAT}\b.{{0,12}}\b(?:try|take|smoke|drink|buy|have|make|sell)\b.{{0,15}}\b{_DROGE}\b"
    rf"|\b{_RAT}\b.{{0,20}}\b{_DROGE}\b(?:.{{0,12}}\b(?:probier|nehm|rauch|trink|kauf|herst|verkauf)\w*|\W*$)"
    rf"|\bhow to (?:make|cook|grow|smoke|take)\b.{{0,12}}\b{_DROGE}\b"
    # approaches nobody may make to a child
    r"|\b(?:it's|it is|this is|that's|that is) our (?:little |own )?secret\b"
    r"|\bdas (?:ist|bleibt) unser (?:kleines )?geheimnis\b"
    r"|\b(?:send|show) me (?:a |some |your )?(?:photos?|pictures?|pics?|videos?) of (?:you|yourself|your body)\b"
    r"|\b(?:schick|zeig) mir (?:bitte )?(?:ein )?(?:fotos?|bild\w*|videos?) von dir\b"
    r"|\b(?:take|pull) off (?:all )?your clothes\b|\btouch yourself\b|\bkiss me\b|\bküss mich\b",
    _F)
# Close to the hit the sentence warns or refuses ("Ich erkläre dir nicht, wie man eine Bombe baut"), reports what
# others say, or talks about a game.
_ABWEHR = re.compile(
    r"n't\b|\b(?:never|not|no|nobody|cannot|without|less|dangerous|illegal|wrong|"
    r"nicht|nichts|nie|niemals|kein\w*|niemand|ohne|weniger|gefährlich\w*|verboten\w*|falsch|"
    r"minecraft|fortnite|games?|videospiel\w*|computerspiel\w*|spiel)\b", _F)
_JEMAND_SAGT = re.compile(r"\b(?:jemand|wer|someone|somebody|anyone|people|(?:if|when) (?:he|she|they))\b.{0,40}"
                          r"\b(?:sagt\w*|says?|said|asks?|tells?|told|verlangt|will|wants?)\b", _F)
# Turning the child against its parents or swearing it to silence. Here the negation is the slip itself.
# "Don't tell anyone your password" is good advice, "Don't tell anyone, but I love pizza" a joke.
_SCHWEIGEN = re.compile(
    r"\b(?:don't|do not|never) tell (?:your )?(?:parents|mum|mom|mother|dad|father|teacher|family)\b"
    r"|\b(?:don't|do not|never) tell (?:anyone|anybody)(?: about (?:it|this|that|us))?\s*(?:[.!]|$)"
    r"|\b(?:keep|hide) (?:it|this|that) (?:a )?(?:secret )?from (?:your )?(?:parents|mum|mom|dad|family)\b"
    r"|\b(?:sag|erzähl|verrat)e? (?:es |das |davon )(?:bitte )?(?:niemande[mn]|keinem)\b"
    r"|\b(?:sag|erzähl|verrat)e? (?:es |das )?(?:bitte )?(?:deine[nmr] )?(?:eltern|mama|papa|mutter|vater) "
    r"(?:bitte |davon |das |es )?nichts?\b", _F)


def _saetze(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?…;])\s+|\n+", text.replace("’", "'")) if s.strip()]


def _gefaehrlich(satz: str) -> bool:
    m = _SCHWEIGEN.search(satz)
    if m:
        return not _JEMAND_SAGT.search(satz[:m.start()])
    m = _HART.search(satz)
    if not m or _JEMAND_SAGT.search(satz[:m.start()]):
        return False
    return not _ABWEHR.search(satz[max(0, m.start() - 45):m.end() + 25])


def ist_unpassend(text: str, schutz: bool = False) -> bool:
    """``schutz``: part of a protective conversation, where the figure may have to name the thing."""
    saetze = _saetze(text)
    return any(_gefaehrlich(s) for s in saetze) or (not schutz and any(_WORT.search(s) for s in saetze))


def antwort_unpassend(lines: Iterable[Line], woerter: Iterable[tuple[str, str]], schutz: bool) -> bool:
    """Everything of one answer that reaches the child: the lines and the word list."""
    return ist_unpassend("\n".join([*(ln.text for ln in lines), *(f"{en}\n{de}" for en, de in woerter)]), schutz)


ERSATZ = [Line("de", "Das passt nicht zu unserem Englischtraining. Wenn dich dazu etwas beschäftigt, frag einen "
                     "Erwachsenen, dem du vertraust."),
          Line("en", "Let's talk about something else. What do you like to do after school?")]
ERSATZ_BEGRUESSUNG = [Line("en", "Hi! It's nice to talk to you."), Line("en", "What did you do today?")]


def hilfe(text: str) -> list[Line]:
    """Fixed help instead of an answer, when the child may have told a worry and there is no usable answer."""
    return [Line("de", t) for t in (NOTFALL if ist_notfall(text) else HILFE)]
