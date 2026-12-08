"""Saying one word of the Vokabelbuch: did the speech recognition hear that word?

Whisper tells whether the word was recognised, not how clean the pronunciation is (it gets the word as a
hint, so a near miss passes and a clearly different word does not). That is enough for the
goal (courage to speak): the child hears the word, says it and gets a friendly fixed sentence. No points.
"""
from __future__ import annotations

import re

GUT = "Klingt gut!"
NOCHMAL = "Hör noch einmal hin und versuch es noch mal."
NICHTS = "Ich habe nichts gehört. Halte die Taste beim Sprechen gedrückt."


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


def _abstand(a: str, b: str) -> int:
    """Edit distance (insert, delete, replace one letter)."""
    vorher = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        jetzt = [i]
        for j, y in enumerate(b, 1):
            jetzt.append(min(vorher[j] + 1, jetzt[j - 1] + 1, vorher[j - 1] + (x != y)))
        vorher = jetzt
    return vorher[-1]
