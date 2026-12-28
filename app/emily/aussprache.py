"""Saying one word of the Vokabelbuch: did the speech recognition hear that word?

Whisper tells whether the word was recognised, not how clean the pronunciation is (it gets the word as a
hint, so a near miss passes and a clearly different word does not). That is enough for the
goal (courage to speak): the child hears the word, says it and gets a friendly fixed sentence. No points.

The stt service can also check the sounds of a single word (setting STT_LAUTE, a trial): was it read the German way
("knife" with k)? Then the child gets a tip. The sounds come from aussprache_woerter.json (with a tip that says what to
change) or, for all other words, from emily.lesarten. An accent is fine. When in doubt there is no tip and the speech
recognition decides alone. "Klingt gut!" is only said when the sounds were checked; otherwise the word was understood.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from . import lesarten

GUT = "Klingt gut!"
VERSTANDEN = "Ich habe „{wort}“ verstanden."  # recognised, but nobody checked how it sounded
DEUTSCH = "Das klang noch etwas deutsch."  # the tip for words without one of their own
NOCHMAL = "Hör noch einmal hin und versuch es noch mal."
NICHTS = "Ich habe nichts gehört. Halte die Taste beim Sprechen gedrückt."
FAST = "Fast! {tipp} Hör noch einmal hin und versuch es noch mal."

# Measured on 28.12.2026 with 90 recordings of one adult (versuche/aussprache): a tip for 2 of 50 good recordings and
# for 22 of 40 German readings; with automatic readings 1 of 50 and 20 of 40. Children's voices are not measured yet.
TIPP_AB = -3.0  # margin below this: the German reading fits clearly better
LOB_AB = 1.0  # margin above this: praise for the sound; between 0 and this the word only counts as understood
PASST_AB = -8.0  # fit below this: probably another word, the sounds say nothing

WOERTER = {w["wort"]: w for w in json.loads(Path(__file__).with_name("aussprache_woerter.json").read_text("utf-8"))}


@dataclass(frozen=True)
class Urteil:
    gut: bool
    satz: str
    tipp: bool = False  # the sentence says what to change


_ARTIKEL = re.compile(r"^(?:to|a|an|the)\s+")


def _norm(text: str) -> str:
    text = str(text or "").lower().replace("’", "'")
    text = re.sub(r"\([^)]*\)", " ", text)  # "(to) swim" -> "swim"
    text = " ".join(re.sub(r"[^a-z' ]+", " ", text).split())
    return _ARTIKEL.sub("", text)


def varianten(wort: str) -> list[str]:
    """Accepted forms of a word: "mum / mom", "big, large" -> each one; articles and "to" do not count."""
    out = []
    for teil in re.split(r"[/;,]", str(wort or "")):
        n = _norm(teil)
        if n and n not in out:
            out.append(n)
    return out


def vergleiche(gehoert: str, wort: str) -> str:
    """One rule for saying a word (Vokabelbuch) and the Vokabel-Abfrage.

    richtig: the word (or one of its forms) is in what was heard, also without spaces ("ice cream").
    fast: one letter off, for words of four letters or more ("colour"/"color"); shorter words are often
    other words with one letter changed (cat, cut, hat). falsch: anything else."""
    g = _norm(gehoert)
    if not g:
        return "falsch"
    woerter = g.split()
    fast = False
    for v in varianten(wort):
        if re.search(rf"(?<![a-z']){re.escape(v)}(?![a-z'])", g) or g.replace(" ", "") == v.replace(" ", ""):
            return "richtig"
        ziel, n = v.replace(" ", ""), len(v.split())
        stuecke = {"".join(woerter[i:i + n]) for i in range(max(1, len(woerter) - n + 1))} | {g.replace(" ", "")}
        if len(ziel) >= 4 and any(_abstand(s, ziel) <= 1 for s in stuecke):
            fast = True
    return "fast" if fast else "falsch"


def klingt_wie(gehoert: str, wort: str) -> bool:
    """Saying a word of the Vokabelbuch: recognised, or a near miss of the recognition."""
    return vergleiche(gehoert, wort) != "falsch"


def _eintrag(wort: str) -> dict | None:
    """The word in the list; a word with several forms ("big, large") is not checked."""
    formen = varianten(wort)
    return WOERTER.get(formen[0]) if len(formen) == 1 else None


def einzelwort(wort: str) -> str | None:
    """The word to look up for the sounds: only one form ("to visit" -> "visit") and one word."""
    formen = varianten(wort)
    return formen[0] if len(formen) == 1 and re.fullmatch(r"[a-z]{2,30}", formen[0]) else None


def laute(wort: str, lautschrift: list[str]) -> tuple[list[str], list[str]] | None:
    """Accepted sounds and German readings for the stt service, None if there is nothing to check."""
    if e := _eintrag(wort):
        return [e["ipa"]], [e["lesart"]["ipa"]]
    einzeln = einzelwort(wort)
    return lesarten.formen(einzeln, lautschrift) if einzeln else None


def beurteile(gehoert: str, wort: str, laut: tuple[float, float] | None) -> Urteil:
    """laut: margin and fit from the stt service, None if the sounds were not checked."""
    if laut and laut[1] > PASST_AB:
        if laut[0] < TIPP_AB:
            e = _eintrag(wort)
            return Urteil(False, FAST.format(tipp=e["lesart"]["tipp"] if e else DEUTSCH), tipp=True)
        if laut[0] > 0:
            # also when the speech recognition did not understand the short word
            return Urteil(True, GUT if laut[0] > LOB_AB else VERSTANDEN.format(wort=wort))
    return Urteil(True, VERSTANDEN.format(wort=wort)) if klingt_wie(gehoert, wort) else Urteil(False, NOCHMAL)


def _abstand(a: str, b: str) -> int:
    """Edit distance (insert, delete, replace one letter)."""
    vorher = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        jetzt = [i]
        for j, y in enumerate(b, 1):
            jetzt.append(min(vorher[j] + 1, jetzt[j - 1] + 1, vorher[j - 1] + (x != y)))
        vorher = jetzt
    return vorher[-1]
