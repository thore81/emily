"""The child's map (Reisekarte): stations, a short look back, speaking to choose where to go."""
from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response

from ..dienste import zeit
from ..dienste.sprache import stimme
from ..kontext import Fehler
from ..privacy import filter_text
from ..profile import Profil
from ..reise import KARTE_SAETZE, karte, karte_hinweis, karte_wahl
from ..speech import SpeechError
from .abhaengig import NICHT_BEREIT_TTS, erkenne_kurz, kind, kontext, lies_audio

log = logging.getLogger("emily")
router = APIRouter()

KARTE_AUDIO_PATH = "/api/karte/sprache"  # speaking on the map: recognition only


def _zeilen(satz: str) -> list[dict]:
    return [{"lang": lang, "text": t} for lang, t in KARTE_SAETZE[satz]]


@router.get("/api/karte")
async def karte_api(request: Request, p: Profil = Depends(kind)):
    """The child's map: stage of the grade, stations and a short look back (learning content only)."""
    k = kontext(request)
    # "Wörter in deiner Sammlung" = the child's Vokabelbuch, the same words it sees there
    buch = p.wiederholung.buch()
    kk = karte(p.lehrplan.get(), k.katalog, len(buch["ueben"]) + len(buch["sicher"]))
    # what the map says when it opens; many words waiting: the figure recommends the Vokabel-Abfrage
    vokabeln = p.wiederholung.vokabeln_empfehlen()
    satz = "angekommen" if kk["angekommen"] else "vokabeln" if vokabeln else "begruessung"
    return {**kk, "vokabeln": vokabeln, "satz": satz, "zeilen": _zeilen(satz)}


@router.post(KARTE_AUDIO_PATH)
async def karte_sprache(request: Request, p: Profil = Depends(kind)):
    """The child says on the map where to go. Only speech recognition, no Claude: the answer is matched
    against "weiter", a number, a station title or free practice; the reply is a fixed sentence."""
    k = kontext(request)
    audio, ctype = await lies_audio(request)
    if zeit.zeit_um(k, p):
        raise Fehler(403, zeit.ENDE_TEXT, ende=True)
    kk = karte(p.lehrplan.get(), k.katalog)
    text, ms = await erkenne_kurz(k, audio, ctype, kontext_text=karte_hinweis(kk))
    satz, wahl = karte_wahl(text, kk)
    log.info("karte_sprache stt_ms=%d satz=%s", ms, satz)  # never the words themselves
    return {"gehoert": filter_text(text, k.sperrliste()), "satz": satz, "wahl": wahl, "zeilen": _zeilen(satz)}


@router.get("/api/karte/ton/{satz}/{n}")
async def karte_ton(satz: str, n: int, request: Request, p: Profil = Depends(kind)):
    """Speech for line n of a fixed map sentence, in the figure's voice. Made once, then kept in memory."""
    k = kontext(request)
    zeilen = KARTE_SAETZE.get(satz)
    if zeilen is None or not 0 <= n < len(zeilen):
        raise Fehler(404, "Nicht gefunden.")
    try:
        wav = await k.toene.ton(k.speech, *zeilen[n], stimme(p.charakter.get()))
    except SpeechError:
        raise Fehler(503, NICHT_BEREIT_TTS) from None
    return Response(wav, media_type="audio/wav")
