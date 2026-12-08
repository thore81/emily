"""Speech helpers shared by the map, the Vokabelbuch and the Vokabel-Abfrage (fixed texts, short answers)."""
from __future__ import annotations

from ..speech import SpeechClient

MAX_TOENE = 400  # cached WAVs; words come and go, the fixed sentences are simply made again


def stimme(charakter: dict) -> str:
    """A boy figure speaks with the male voices, a girl figure with the female ones."""
    return "m" if charakter.get("geschlecht") == "junge" else "w"


class TonSpeicher:
    """Speech output for fixed or known texts, made once and kept in memory (never arbitrary text: the callers
    only pass texts of the app or words the child has)."""

    def __init__(self) -> None:
        self._toene: dict[tuple, bytes] = {}

    async def ton(self, speech: SpeechClient, lang: str, text: str, stimme: str) -> bytes:
        """WAV for one line. Raises SpeechError if the speech output is not ready."""
        key = (lang, text, stimme)
        wav = self._toene.get(key)
        if wav is None:
            wav = await speech.speak(lang, text, stimme=stimme)
            if len(self._toene) >= MAX_TOENE:
                self._toene.clear()
            self._toene[key] = wav
        return wav
