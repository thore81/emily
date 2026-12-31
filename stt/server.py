"""Local speech recognition (faster-whisper). Internal only: no published port.

Audio arrives as bytes, is decoded in memory to 16 kHz mono PCM with PyAV and passed as an array.
PyAV brings its own FFmpeg libraries, so no ffmpeg program is needed (Docker and Windows alike). It is called
directly, not through faster_whisper.decode_audio, which passes an argument newer PyAV versions reject.
Nothing is written to disk; the bytes are dropped after recognition. Only timings are logged.

With STT_LAUTE=an a second, small model (laute.py) also tells for a single word whether it sounds right or was read
the German way. The app sends the sounds of the word (header x-laute); without the setting nothing changes.

Every choice is "<model>" (processor) or "<model>@cuda" (graphics unit). The graphics unit is used only where
STT_MODELS_CUDA names models (the Jetson image, stt/Dockerfile.jetson); everywhere else nothing changes.
"""
from __future__ import annotations

import asyncio
import io
import json
import logging
import os
import sys
import time
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import unquote

import av
import laute
import numpy as np
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from faster_whisper.vad import VadOptions

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("stt")

CUDA = "@cuda"


def _liste(name: str, standard: str) -> list[str]:
    return [m.strip() for m in os.environ.get(name, standard).split(",") if m.strip()]


# All choices the parents may make in the parents' area. All are downloaded and kept loaded.
MODELS_CPU = _liste("STT_MODELS", "base,small")
MODELS_CUDA = _liste("STT_MODELS_CUDA", "")  # empty = no graphics unit
CUDA_COMPUTE = os.environ.get("STT_CUDA_COMPUTE", "float16")
CHOICES = MODELS_CPU + [m + CUDA for m in MODELS_CUDA]
MODEL = os.environ.get("STT_MODEL", "small")  # default; the parents can switch per request
if MODEL not in CHOICES:
    MODEL = MODEL.removesuffix(CUDA)
    if MODEL not in CHOICES:
        CHOICES.append(MODEL)
        MODELS_CPU.append(MODEL)
LANGUAGE = os.environ.get("STT_LANGUAGE", "") or None  # empty = auto-detect (multilingual models only)
THREADS = int(os.environ.get("STT_THREADS", "4"))
MODEL_DIR = os.environ.get("STT_MODEL_DIR", "/models/whisper")
LAUTE = os.environ.get("STT_LAUTE", "").strip().lower() == "an"  # check of the sounds of single words
LAUT_DIR = Path(MODEL_DIR).parent / "laute"
LAUT_MAX_SECONDS = 5.0  # one word; longer recordings are not checked
MAX_BYTES = 4 * 1024 * 1024
KONTEXT_MAX = 300  # characters of conversation context (header x-kontext)
MAX_SECONDS = 125.0  # longest answer in a conversation (app/emily/stufen.py) plus a little; the rest is cut off
FENSTER = 30.0  # Whisper hears 30 seconds at a time
SR = 16000

_models: dict = {}
_laute: dict = {}


def download() -> None:
    """Run once by the 'modelle' init service (the only one with internet access)."""
    from faster_whisper import download_model
    for name in dict.fromkeys(MODELS_CPU + MODELS_CUDA):
        download_model(name, cache_dir=MODEL_DIR)
    if LAUTE:
        laute.laden(LAUT_DIR)


def choice(wanted: str) -> str:
    """The choice to use for a request: a choice this service does not offer (e.g. "small@cuda" from the
    backup of a Jetson) falls back to the same model on the processor, else to the default."""
    if wanted in CHOICES:
        return wanted
    return wanted.removesuffix(CUDA) if wanted.removesuffix(CUDA) in CHOICES else MODEL


def model(name: str = MODEL):
    if name not in _models:
        from faster_whisper import WhisperModel
        if name.endswith(CUDA):
            _models[name] = WhisperModel(name.removesuffix(CUDA), device="cuda", compute_type=CUDA_COMPUTE,
                                         download_root=MODEL_DIR, local_files_only=True)
        else:
            _models[name] = WhisperModel(name, device="cpu", compute_type="int8", cpu_threads=THREADS,
                                         download_root=MODEL_DIR, local_files_only=True)
    return _models[name]


VAD = {"threshold": 0.35}  # quiet children's voices: default 0.5 cuts too much
# The child practises English with a German accent; Whisper then often guesses German and
# transcribes (or even translates) the English sentence into German. German only counts
# when Whisper is quite sure (real German: 0.95+, English with a strong accent: 0.7-0.85).
DE_SICHER = 0.9


def sprache(audio: np.ndarray, name: str) -> tuple[str, float, float]:
    """Detect en or de once, biased towards English. Returns (language, p_en, p_de)."""
    if not model(name).model.is_multilingual:
        return "en", 1.0, 0.0  # e.g. small.en
    _lang, _p, alle = model(name).detect_language(audio, vad_filter=True, vad_parameters=VadOptions(**VAD))
    p = dict(alle)
    p_en, p_de = p.get("en", 0.0), p.get("de", 0.0)
    return ("de" if p_de >= DE_SICHER else "en"), p_en, p_de


def run(audio: np.ndarray, language: str, name: str, kontext: str = "") -> str:
    # The context (Emily's last English line, words being practised) helps with accented English.
    # Only for English: an English prompt pushes German speech towards an English translation.
    segments, _info = model(name).transcribe(
        audio, language=language, beam_size=1, vad_filter=True, condition_on_previous_text=False,
        initial_prompt=(kontext or None) if language == "en" else None,
        vad_parameters=VAD,
        # Beyond one window the time marks tell where the next one starts; without them words at the seam get lost.
        without_timestamps=len(audio) <= FENSTER * SR, max_new_tokens=200,  # per window; with the context below 448
    )
    return " ".join(s.text.strip() for s in segments).strip()


@asynccontextmanager
async def lifespan(_app):
    for name in CHOICES:
        model(name)
    if LAUTE:
        try:
            _laute["modell"] = laute.Lautmodell(LAUT_DIR, THREADS)
        except Exception as e:  # e.g. not downloaded yet: speech recognition works without it
            log.warning("laute_nicht_bereit type=%s", type(e).__name__)
    yield


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


def decode(data: bytes) -> np.ndarray:
    """Browser recording (WebM/Opus, Ogg, MP4/AAC, WAV) -> 16 kHz mono float32, at most MAX_SECONDS."""
    teile, n = [], 0
    with av.open(io.BytesIO(data), mode="r") as container:
        stream = next((s for s in container.streams if s.type == "audio"), None)
        if stream is None:
            raise ValueError("decode")
        resampler = av.AudioResampler(format="s16", layout="mono", rate=SR)
        for frame in container.decode(stream):
            for f in resampler.resample(frame):
                teile.append(f.to_ndarray().reshape(-1))
                n += f.samples
            if n > MAX_SECONDS * SR:
                break
        else:
            teile.extend(f.to_ndarray().reshape(-1) for f in resampler.resample(None))
    if not teile:
        raise ValueError("decode")
    return np.concatenate(teile)[:int(MAX_SECONDS * SR)].astype(np.float32) / 32768.0


def pruefe_laute(audio: np.ndarray, kopf: str) -> dict | None:
    """Margin and fit (laute.py) for the sounds in the header x-laute: [accepted, German readings]. None = not checked:
    the word is recognised as usual."""
    modell = _laute.get("modell")
    if not kopf or modell is None or len(audio) > LAUT_MAX_SECONDS * SR:
        return None
    try:
        gut, lesarten = json.loads(unquote(kopf))
        abstand, passung = modell.bewerte(audio, gut, lesarten)
    except Exception as e:
        log.warning("laute_error type=%s", type(e).__name__)
        return None
    return {"abstand": round(abstand, 2), "passung": round(passung, 2)}


@app.get("/healthz")
def healthz():
    return {"ok": all(m in _models for m in CHOICES), "modelle": CHOICES, "standard": MODEL,
            "laute": "modell" in _laute}


@app.post("/transcribe")
async def transcribe(request: Request):
    data = await request.body()
    if not data or len(data) > MAX_BYTES:
        return JSONResponse({"fehler": "groesse"}, status_code=413)
    t0 = time.perf_counter()
    try:
        audio = await asyncio.to_thread(decode, data)
    except Exception:
        return JSONResponse({"fehler": "format"}, status_code=415)
    finally:
        del data
    seconds = len(audio) / SR
    if seconds < 0.3:
        return {"text": "", "sprache": None, "sekunden": round(seconds, 2)}
    name = choice(request.headers.get("x-modell", ""))
    p_en = p_de = None
    vorgabe = request.headers.get("x-sprache", "")
    if vorgabe in ("en", "de"):  # the app knows the language (one English word of the Vokabelbuch)
        lang = vorgabe
    elif LANGUAGE is None:
        lang, p_en, p_de = await asyncio.to_thread(sprache, audio, name)
    else:
        lang = LANGUAGE
    kontext = unquote(request.headers.get("x-kontext", ""))[:KONTEXT_MAX]
    text = await asyncio.to_thread(run, audio, lang, name, kontext)
    laut = await asyncio.to_thread(pruefe_laute, audio, request.headers.get("x-laute", ""))
    del audio
    log.info("stt ms=%d audio_s=%.1f lang=%s p_en=%s p_de=%s kontext=%d model=%s",
             (time.perf_counter() - t0) * 1000, seconds, lang, p_en and round(p_en, 2), p_de and round(p_de, 2),
             len(kontext), name)
    return {"text": text, "sprache": lang, "sekunden": round(seconds, 2), "laute": laut}


if __name__ == "__main__" and sys.argv[1:] == ["download"]:
    download()
