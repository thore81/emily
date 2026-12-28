"""The child's Vokabelbuch: a view on the learning memory (words it asked about or the parents put there)."""
from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field

from .. import aussprache
from ..dienste.sprache import stimme
from ..kontext import Fehler
from ..privacy import filter_text
from ..profile import Profil
from ..speech import SpeechError
from .abhaengig import NICHT_BEREIT_TTS, erkenne_wort, kind, kontext, lies_audio, sitzung

log = logging.getLogger("emily")
router = APIRouter()

VOKABEL_AUDIO_PATH = "/api/vokabel/sprechen"  # saying one word of the Vokabelbuch: recognition only
UNBEKANNT = "Dieses Wort kenne ich nicht."


class VokabelIn(BaseModel):
    """A word of the Vokabelbuch (child page: taken from the session's word list)."""
    model_config = ConfigDict(extra="forbid")
    en: str = Field(min_length=1, max_length=60)
    de: str = Field(default="", max_length=60)


def _bekanntes_wort(request: Request, p: Profil, en: str) -> str:
    """Only words the child has (Vokabelbuch or this session's word list) can be heard and said: the speech
    output never reads arbitrary text."""
    en = (en or "").strip().lower()
    buch = p.wiederholung.buch()
    sess = sitzung(request, p)
    for w in buch["ueben"] + buch["sicher"] + (sess.woerter if sess else []):
        if w["en"].lower() == en:
            return w["en"]
    raise Fehler(404, UNBEKANNT)


@router.get("/api/vokabelbuch")
async def vokabelbuch(p: Profil = Depends(kind)):
    """The child's Vokabelbuch: words to practise and words that sit securely (learning content only)."""
    return p.wiederholung.buch()


@router.post("/api/vokabelbuch/aufnehmen")
async def vokabelbuch_aufnehmen(body: VokabelIn, request: Request, p: Profil = Depends(kind)):
    """Put a word (back) in the Vokabelbuch: a word that sits, or a word of this session's word list."""
    gd = p.wiederholung
    en = body.en.strip().lower()
    if any(w["en"].lower() == en for w in gd.buch()["sicher"]):
        gd.buch_aufnehmen(body.en, gd.bedeutung(body.en))  # a word that sits: practise it again
        return gd.buch()
    sess = sitzung(request, p)
    paar = next((w for w in (sess.woerter if sess else []) if w["en"].lower() == en), None)
    if paar is None or sess is None or sess.demo:
        raise Fehler(404, UNBEKANNT)
    gd.buch_aufnehmen(paar["en"], paar["de"])
    return gd.buch()


@router.post("/api/vokabelbuch/entfernen")
async def vokabelbuch_entfernen(body: VokabelIn, p: Profil = Depends(kind)):
    """The child may take a word off once it sits securely."""
    if not p.wiederholung.buch_entfernen(body.en):
        raise Fehler(409, "Dieses Wort übst du noch.")
    return p.wiederholung.buch()


@router.get("/api/vokabel/ton")
async def vokabel_ton(en: str, request: Request, p: Profil = Depends(kind)):
    """One English word, spoken in the figure's English voice (to listen to as often as the child likes)."""
    k = kontext(request)
    wort = _bekanntes_wort(request, p, en)
    try:
        wav = await k.toene.ton(k.speech, "en", wort, stimme(p.charakter.get()))
    except SpeechError:
        raise Fehler(503, NICHT_BEREIT_TTS) from None
    return Response(wav, media_type="audio/wav")


@router.post(VOKABEL_AUDIO_PATH)
async def vokabel_sprechen(en: str, request: Request, p: Profil = Depends(kind)):
    """The child says one word of its Vokabelbuch. Only speech recognition (English), no Claude, no points:
    a fixed friendly sentence, with a tip if the word was clearly read the German way (emily.aussprache).
    Nothing is stored and the word's progress does not change."""
    k = kontext(request)
    audio, ctype = await lies_audio(request)
    wort = _bekanntes_wort(request, p, en)
    # The word as a hint: without it Whisper misses even well-said short words ("dog" -> "OK"); with it a near
    # miss passes ("dock"), a different word does not ("Tuesday" for "Thursday").
    einzeln = aussprache.einzelwort(wort)
    schrift = await k.speech.lautschrift(einzeln) if einzeln and einzeln not in aussprache.WOERTER else []
    tr = await erkenne_wort(k, audio, ctype, f"Say the word: {wort}.", "en", aussprache.NICHTS,
                            laute=aussprache.laute(wort, schrift))
    urteil = aussprache.beurteile(tr.text, wort, tr.laut)
    # never the words themselves
    log.info("vokabel_sprechen stt_ms=%d gut=%s tipp=%s laut=%s", tr.ms, urteil.gut, urteil.tipp, tr.laut)
    return {"gehoert": filter_text(tr.text, k.sperrliste()), "gut": urteil.gut, "tipp": urteil.tipp,
            "satz": urteil.satz}
