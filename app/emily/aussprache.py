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


def _norm(text: str) -> str:
    text = text.lower().replace("’", "'")
    text = re.sub(r"^to\s+", "", text)  # "to visit" -> "visit"
    return " ".join(re.sub(r"[^a-z' ]+", " ", text).split())


def klingt_wie(gehoert: str, wort: str) -> bool:
    """True if the recognised text contains the word, or comes very close to it (small slips of Whisper)."""
    g, w = _norm(gehoert), _norm(wort)
    if not g or not w:
        return False
    if re.search(rf"(?<![a-z']){re.escape(w)}(?![a-z'])", g):
        return True
    # a near miss of the recognition: spaces ("grand ma") and, for longer words, one letter ("color")
    kandidaten = [g.replace(" ", "")] + g.split()
    ziel = w.replace(" ", "")
    return any(k == ziel or (len(ziel) >= 4 and _abstand(k, ziel) <= 1) for k in kandidaten)


def _abstand(a: str, b: str) -> int:
    """Edit distance (insert, delete, replace one letter)."""
    vorher = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        jetzt = [i]
        for j, y in enumerate(b, 1):
            jetzt.append(min(vorher[j] + 1, jetzt[j - 1] + 1, vorher[j - 1] + (x != y)))
        vorher = jetzt
    return vorher[-1]
