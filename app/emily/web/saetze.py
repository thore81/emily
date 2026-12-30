""""Meine Sätze von heute" on the closing page (rules in emily.dienste.saetze). Does not count as time."""
from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field

from ..dienste import saetze
from ..dienste.sprache import stimme
from ..kontext import Fehler
from ..privacy import filter_text
from ..profile import Profil
from ..speech import SpeechError
from .abhaengig import NICHT_BEREIT_TTS, erkenne_kurz, kind, kontext, lies_audio, sitzung

log = logging.getLogger("emily")
router = APIRouter()

SAETZE_AUDIO_PATH = "/api/saetze/sprache"  # the child says the better sentence: recognition only


class SatzIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    nr: int = Field(ge=0, le=20)


class VersuchIn(SatzIn):
    text: str = Field(min_length=1, max_length=300)


def _sitzung(request: Request, p: Profil):
    return saetze.pruefe_sitzung(kontext(request), p, sitzung(request, p))


@router.post("/api/saetze/start")
async def saetze_start(request: Request, p: Profil = Depends(kind)):
    return {"saetze": await saetze.starte(kontext(request), _sitzung(request, p))}


@router.post("/api/saetze/text")
async def saetze_text(body: VersuchIn, request: Request, p: Profil = Depends(kind)):
    text = " ".join(body.text.split())
    if not text:
        raise Fehler(422, "Schreib den Satz auf Englisch.")
    return saetze.versuch(p, _sitzung(request, p), body.nr, text)


@router.post(SAETZE_AUDIO_PATH)
async def saetze_sprache(nr: int, request: Request, p: Profil = Depends(kind)):
    """No hint for the recognition: it would lean towards the right sentence."""
    k = kontext(request)
    sess = _sitzung(request, p)
    audio, ctype = await lies_audio(request)
    text, ms = await erkenne_kurz(k, audio, ctype, sprache="en")
    log.info("saetze_sprache stt_ms=%d", ms)  # never the words themselves
    return {**saetze.versuch(p, sess, nr, text), "gehoert": filter_text(text, k.sperrliste())}


@router.post("/api/saetze/vorschlag")
async def saetze_vorschlag(body: SatzIn, request: Request, p: Profil = Depends(kind)):
    return saetze.zeige(_sitzung(request, p), body.nr)


@router.get("/api/saetze/ton")
async def saetze_ton(nr: int, request: Request, p: Profil = Depends(kind)):
    """The suggestion in the figure's English voice. Not cached: it is the child's own sentence."""
    text = saetze.satz_zum_hoeren(_sitzung(request, p), nr)
    try:
        wav = await kontext(request).speech.speak("en", text, stimme=stimme(p.charakter.get()))
    except SpeechError:
        raise Fehler(503, NICHT_BEREIT_TTS) from None
    return Response(wav, media_type="audio/wav")
