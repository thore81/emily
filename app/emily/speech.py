"""Clients for the internal speech services stt (faster-whisper) and tts (Piper).

Audio is passed through in memory only and never stored. Only timings are logged.
"""
from __future__ import annotations

import json
import logging
import re
import time
from dataclasses import dataclass
from typing import Protocol
from urllib.parse import quote

import httpx2

log = logging.getLogger("emily.speech")

LAUTE_MAX = 12000  # characters in the header; longer (very long words) = no check of the sounds
STT_KONTEXT_MAX = 300  # characters; Whisper's prompt is short (at most 224 tokens)
# A choice of the speech recognition: model, "@cuda" for the graphics unit (only where the stt service offers it)
STT_WAHL_RE = r"^(base|small|large-v3-turbo)(@cuda)?$"

Laute = tuple[list[str], list[str]]  # accepted forms and German readings of a word (see emily.lesarten)


@dataclass
class Transcript:
    text: str
    sprache: str | None
    sekunden: float
    ms: int
    laut: tuple[float, float] | None = None  # margin and fit of the sounds (stt/laute.py), only if asked for


class SpeechError(Exception):
    """kind: 'dauer' (too long), 'groesse', 'format', 'nicht_bereit' (service down)."""

    def __init__(self, kind: str):
        super().__init__(kind)
        self.kind = kind


class SpeechClient(Protocol):
    async def transcribe(self, audio: bytes, content_type: str, modell: str | None = None,
                         kontext: str = "", sprache: str = "",
                         laute: Laute | None = None) -> Transcript: ...
    async def speak(self, lang: str, text: str, stimme: str = "w") -> bytes: ...
    async def lautschrift(self, wort: str) -> list[str]: ...
    async def stt_auswahl(self) -> list[str] | None: ...


def join_wavs(parts: list[bytes], pause_ms: int = 60) -> bytes:
    """One WAV from several (same format), with a short pause between them. ValueError if not possible."""
    import io
    import wave

    params = None
    frames = []
    try:
        for part in parts:
            with wave.open(io.BytesIO(part), "rb") as w:
                p = (w.getnchannels(), w.getsampwidth(), w.getframerate())
                if params is None:
                    params = p
                elif p != params:
                    raise ValueError("different wav formats")
                frames.append(w.readframes(w.getnframes()))
    except (wave.Error, EOFError) as e:
        raise ValueError("not a wav") from e
    if params is None:
        raise ValueError("nothing to join")
    channels, width, rate = params
    silence = b"\x00" * (int(rate * pause_ms / 1000) * channels * width)
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(channels)
        w.setsampwidth(width)
        w.setframerate(rate)
        w.writeframes(silence.join(frames))
    return out.getvalue()


class HttpSpeech:
    def __init__(self, stt_url: str, tts_url: str):
        self.stt_url = stt_url.rstrip("/")
        self.tts_url = tts_url.rstrip("/")
        self._laute: dict[str, list[str]] = {}
        # Two minutes of speech on a busy processor can take longer than they lasted.
        self.client = httpx2.AsyncClient(timeout=httpx2.Timeout(300.0, connect=3.0))

    async def transcribe(self, audio: bytes, content_type: str, modell: str | None = None,
                         kontext: str = "", sprache: str = "",
                         laute: Laute | None = None) -> Transcript:
        """kontext: Emily's last English sentence and the words being practised; helps Whisper with
        children's accented English. Stays inside the local network like the audio.
        sprache: "en" or "de" skips the language detection (one English word of the Vokabelbuch).
        laute: accepted sounds and German readings of that word; the stt service checks them if STT_LAUTE is on."""
        t0 = time.perf_counter()
        headers = {"content-type": content_type}
        if modell:
            headers["x-modell"] = modell
        if kontext:
            headers["x-kontext"] = quote(kontext[:STT_KONTEXT_MAX])
        if sprache in ("en", "de"):
            headers["x-sprache"] = sprache
        kopf = quote(json.dumps(laute, ensure_ascii=False), safe=" ,[]") if laute else ""
        if 0 < len(kopf) <= LAUTE_MAX:
            headers["x-laute"] = kopf
        try:
            r = await self.client.post(f"{self.stt_url}/transcribe", content=audio, headers=headers)
        except Exception as e:
            log.warning("stt_error type=%s", type(e).__name__)
            raise SpeechError("nicht_bereit") from None
        if r.status_code != 200:
            ist_json = r.headers.get("content-type", "").startswith("application/json")
            kind = r.json().get("fehler") if ist_json else None
            raise SpeechError(kind or "nicht_bereit")
        d = r.json()
        laut = d.get("laute")
        return Transcript(d.get("text", ""), d.get("sprache"), float(d.get("sekunden", 0)),
                          int((time.perf_counter() - t0) * 1000),
                          (float(laut["abstand"]), float(laut["passung"])) if laut else None)

    async def lautschrift(self, wort: str) -> list[str]:
        """The sounds of an English word, British and American; [] if they are not to be had (then no check)."""
        if wort not in self._laute:
            try:
                r = await self.client.post(f"{self.tts_url}/laute", json={"wort": wort}, timeout=3.0)
                if r.status_code != 200:
                    return []
                laute = [str(x) for x in r.json()["laute"]]
            except Exception as e:
                log.warning("lautschrift_error type=%s", type(e).__name__)
                return []
            if len(self._laute) >= 1000:
                self._laute.clear()
            self._laute[wort] = laute
        return self._laute[wort]

    async def stt_auswahl(self) -> list[str] | None:
        """The choices the stt service offers (e.g. ["base", "small", "small@cuda"]), None if it is not reachable."""
        try:
            r = await self.client.get(f"{self.stt_url}/healthz", timeout=3.0)
            modelle = r.json().get("modelle") if r.status_code == 200 else None
        except Exception as e:
            log.warning("stt_auswahl_error type=%s", type(e).__name__)
            return None
        if not isinstance(modelle, list):
            return None
        return [m for m in modelle if isinstance(m, str) and re.match(STT_WAHL_RE, m)]

    async def speak(self, lang: str, text: str, stimme: str = "w") -> bytes:
        """stimme: "w" (female) or "m" (male), from the character's gender."""
        try:
            r = await self.client.post(f"{self.tts_url}/speak", json={"lang": lang, "text": text, "stimme": stimme})
        except Exception as e:
            log.warning("tts_error type=%s", type(e).__name__)
            raise SpeechError("nicht_bereit") from None
        if r.status_code != 200:
            raise SpeechError("nicht_bereit")
        return r.content
