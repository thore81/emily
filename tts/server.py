"""Local speech output (Piper), four voices: EN (British) and DE, each female (w) and male (m).
The app picks w or m from the character's gender. Internal only: no published port.

Text in, WAV out. Nothing is stored; only timings are logged.
"""
from __future__ import annotations

import io
import logging
import os
import time
import sys
import wave
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("tts")

VOICE_DIR = Path(os.environ.get("TTS_VOICE_DIR", "/models/piper"))
VOICES = {
    ("w", "en"): os.environ.get("TTS_VOICE_EN", "en_GB-cori-medium"),
    ("w", "de"): os.environ.get("TTS_VOICE_DE", "de_DE-kerstin-medium"),
    ("m", "en"): os.environ.get("TTS_VOICE_EN_M", "en_GB-alan-medium"),
    ("m", "de"): os.environ.get("TTS_VOICE_DE_M", "de_DE-thorsten-medium"),
}
LENGTH_SCALE = float(os.environ.get("TTS_LENGTH_SCALE", "1.1"))  # >1 = a little slower, easier for children

_voices: dict = {}


class SpeakIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    lang: str = Field(pattern="^(en|de)$")
    stimme: str = Field(default="w", pattern="^(w|m)$")
    text: str = Field(min_length=1, max_length=600)


def download() -> None:
    """Run once by the 'modelle' init service (the only one with internet access)."""
    from piper_tts.download_voices import download_voice

    VOICE_DIR.mkdir(parents=True, exist_ok=True)
    for name in set(VOICES.values()):
        if not (VOICE_DIR / f"{name}.onnx").exists():
            download_voice(name, VOICE_DIR)


def load_voices() -> None:
    from piper_tts import PiperVoice

    loaded = {}
    for key, name in VOICES.items():
        if name not in loaded:
            loaded[name] = PiperVoice.load(VOICE_DIR / f"{name}.onnx")
        _voices[key] = loaded[name]


@asynccontextmanager
async def lifespan(_app):
    load_voices()
    yield


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/healthz")
def healthz():
    return {"ok": len(_voices) == len(VOICES)}


@app.post("/speak")
def speak(body: SpeakIn):
    voice = _voices.get((body.stimme, body.lang))
    if voice is None:
        return JSONResponse({"fehler": "stimme"}, status_code=503)
    from piper_tts import SynthesisConfig

    t0 = time.perf_counter()
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wav:
        voice.synthesize_wav(body.text, wav, syn_config=SynthesisConfig(length_scale=LENGTH_SCALE))
    log.info("tts ms=%d lang=%s stimme=%s", (time.perf_counter() - t0) * 1000, body.lang, body.stimme)
    return Response(buf.getvalue(), media_type="audio/wav")


if __name__ == "__main__" and sys.argv[1:] == ["download"]:
    download()
