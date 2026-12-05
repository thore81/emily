"""Local speech recognition (faster-whisper). Internal only: no published port.

Audio arrives as bytes, is decoded by ffmpeg in memory to 16 kHz mono PCM and passed as an array.
Nothing is written to disk; the bytes are dropped after recognition. Only timings are logged.
"""
from __future__ import annotations

import asyncio
import logging
import os
import subprocess
import sys
import time
from contextlib import asynccontextmanager

import numpy as np
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("stt")

MODEL = os.environ.get("STT_MODEL", "small")  # default; the parents can switch per request
# All models that may be chosen in the parents' area. All are downloaded and kept loaded.
MODELS = [m.strip() for m in os.environ.get("STT_MODELS", "base,small").split(",") if m.strip()]
if MODEL not in MODELS:
    MODELS.append(MODEL)
LANGUAGE = os.environ.get("STT_LANGUAGE", "") or None  # empty = auto-detect (multilingual models only)
THREADS = int(os.environ.get("STT_THREADS", "4"))
MODEL_DIR = os.environ.get("STT_MODEL_DIR", "/models/whisper")
MAX_BYTES = 2 * 1024 * 1024
MAX_SECONDS = 30.0
SR = 16000

_models: dict = {}


def download() -> None:
    """Run once by the 'modelle' init service (the only one with internet access)."""
    from faster_whisper import download_model
    for name in MODELS:
        download_model(name, cache_dir=MODEL_DIR)


def model(name: str = MODEL):
    if name not in _models:
        from faster_whisper import WhisperModel
        _models[name] = WhisperModel(name, device="cpu", compute_type="int8", cpu_threads=THREADS,
                                     download_root=MODEL_DIR, local_files_only=True)
    return _models[name]


ALLOWED = {"en", "de"}


def run(audio: np.ndarray, language: str | None, name: str) -> tuple[str, str]:
    segments, info = model(name).transcribe(
        audio, language=language, beam_size=1, vad_filter=True, condition_on_previous_text=False,
        vad_parameters={"threshold": 0.35},  # quiet children's voices: default 0.5 cuts too much
        without_timestamps=True, max_new_tokens=120,  # 300 characters are far below 120 tokens
    )
    return " ".join(s.text.strip() for s in segments).strip(), info.language


@asynccontextmanager
async def lifespan(_app):
    for name in MODELS:
        model(name)
    yield


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


def decode(data: bytes) -> np.ndarray:
    proc = subprocess.run(
        ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-i", "pipe:0",
         "-t", str(MAX_SECONDS + 1), "-ac", "1", "-ar", str(SR), "-f", "s16le", "pipe:1"],
        input=data, capture_output=True, timeout=20, check=False,
    )
    if proc.returncode != 0:
        raise ValueError("decode")
    return np.frombuffer(proc.stdout, np.int16).astype(np.float32) / 32768.0


@app.get("/healthz")
def healthz():
    return {"ok": all(m in _models for m in MODELS), "modelle": MODELS, "standard": MODEL}


@app.post("/transcribe")
async def transcribe(request: Request):
    data = await request.body()
    if not data or len(data) > MAX_BYTES:
        return JSONResponse({"fehler": "groesse"}, status_code=413)
    t0 = time.perf_counter()
    try:
        audio = decode(data)
    except Exception:
        return JSONResponse({"fehler": "format"}, status_code=415)
    finally:
        del data
    seconds = len(audio) / SR
    if seconds > MAX_SECONDS:
        return JSONResponse({"fehler": "dauer"}, status_code=413)
    if seconds < 0.3:
        return {"text": "", "sprache": None, "sekunden": round(seconds, 2)}
    name = request.headers.get("x-modell", "")
    name = name if name in MODELS else MODEL
    text, lang = await asyncio.to_thread(run, audio, LANGUAGE, name)
    if LANGUAGE is None and lang not in ALLOWED:
        # only English or German are expected; anything else is a misdetection
        text, lang = await asyncio.to_thread(run, audio, "en", name)
    del audio
    log.info("stt ms=%d audio_s=%.1f lang=%s model=%s", (time.perf_counter() - t0) * 1000, seconds, lang, name)
    return {"text": text, "sprache": lang, "sekunden": round(seconds, 2)}


if __name__ == "__main__" and sys.argv[1:] == ["download"]:
    download()
