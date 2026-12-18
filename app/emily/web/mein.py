"""„Mein Bereich“: what a child sets for itself: its avatar, what the avatar wears, and its PIN. Everything
else stays with the parents."""
from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field

from .. import kleidung
from ..dienste.sprache import stimme
from ..kontext import Fehler
from ..privacy import filter_text
from ..profile import AVATARE, Profil, avatar_bild
from ..speech import SpeechError
from .abhaengig import NICHT_BEREIT_TTS, erkenne_kurz, kind, kontext, lies_audio, setze_zugang, sitzung

log = logging.getLogger("emily")
router = APIRouter()

KLEIDER_AUDIO_PATH = "/api/mein/kleidung/sprache"  # saying what to wear: recognition only


class AvatarIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    avatar: str | None = Field(default=None, max_length=20)  # None: the first letter of the name


class KleiderTextIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=1, max_length=120)


class AusziehenIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    platz: str = Field(max_length=20)


class PinIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    alt: str | None = Field(default=None, max_length=12)  # needed as soon as there is a PIN
    neu: str | None = Field(default=None, max_length=12)  # None: without a PIN from now on


def mein_kind(request: Request, p: Profil = Depends(kind)) -> Profil:
    """The child itself, not the parents trying the page in the demo."""
    sess = sitzung(request, p)
    if sess is not None and sess.demo:
        raise Fehler(403, "Das geht im Demo-Modus nicht.")
    return p


def _mein(p: Profil) -> dict:
    return {"name": p.name, **p.avatar_daten(), "pin": bool(p.pin.hash()),
            "schrank": {"offen": p.avatar() in kleidung.ANZIEHBAR, "an": p.kleidung(), "teile": kleidung.liste(),
                        "fuer": [AVATARE[a][1] for a in kleidung.ANZIEHBAR]},
            "avatare": [{"id": a, "name": n, "bild": avatar_bild(a)} for a, (_, n) in AVATARE.items()]}


@router.get("/api/mein")
async def mein(p: Profil = Depends(mein_kind)):
    return _mein(p)


@router.post("/api/mein/avatar")
async def avatar_waehlen(body: AvatarIn, p: Profil = Depends(mein_kind)):
    if body.avatar is not None and body.avatar not in AVATARE:
        raise Fehler(422, "Dieses Bild gibt es nicht.")
    p.einstellungen.save({"avatar": body.avatar})
    return _mein(p)


def _anziehen(p: Profil, text: str) -> dict:
    if p.avatar() not in kleidung.ANZIEHBAR:
        raise Fehler(409, "Für dieses Bild gibt es noch keinen Kleiderschrank.")
    r = kleidung.verstehe(text, p.kleidung())
    if r["geaendert"]:
        p.einstellungen.save({"kleidung": r["an"]})
    return {"satz": r["satz"], "tipp": r["tipp"], "mein": _mein(p)}


@router.post("/api/mein/kleidung/text")
async def kleidung_text(body: KleiderTextIn, p: Profil = Depends(mein_kind)):
    return _anziehen(p, body.text)


@router.post(KLEIDER_AUDIO_PATH)
async def kleidung_sprache(request: Request, p: Profil = Depends(mein_kind)):
    """The child says what its avatar should wear. Speech recognition and fixed rules, no Claude; nothing counted."""
    k = kontext(request)
    audio, ctype = await lies_audio(request)
    text, ms = await erkenne_kurz(k, audio, ctype, kontext_text=kleidung.HINWEIS_STT, sprache="en")
    r = _anziehen(p, text)
    log.info("kleidung_sprache stt_ms=%d", ms)  # never the words themselves
    return {**r, "gehoert": filter_text(text, k.sperrliste())}


@router.post("/api/mein/kleidung/aus")
async def kleidung_aus(body: AusziehenIn, p: Profil = Depends(mein_kind)):
    """Taking something off needs no English: one tap."""
    p.einstellungen.save({"kleidung": {x: t for x, t in p.kleidung().items() if x != body.platz}})
    return _mein(p)


@router.get("/api/mein/kleidung/ton")
async def kleidung_ton(teil: str, request: Request, p: Profil = Depends(mein_kind)):
    """The sentence for one piece, in the figure's English voice."""
    if teil not in kleidung.TEILE:
        raise Fehler(404, "Nicht gefunden.")
    k = kontext(request)
    try:
        wav = await k.toene.ton(k.speech, "en", kleidung.wunsch(teil), stimme(p.charakter.get()))
    except SpeechError:
        raise Fehler(503, NICHT_BEREIT_TTS) from None
    return Response(wav, media_type="audio/wav")


@router.post("/api/mein/pin")
async def pin_setzen(body: PinIn, request: Request, p: Profil = Depends(mein_kind)):
    """Set, change or remove the own PIN. Other browsers that were open for this child are closed."""
    if body.neu is not None and not (len(body.neu) == 4 and body.neu.isascii() and body.neu.isdigit()):
        raise Fehler(422, "Deine PIN braucht genau 4 Ziffern.")
    await kontext(request).kinder_zugang.setze(p, body.alt, body.neu)
    log.info("kinder_pin gesetzt=%d", body.neu is not None)
    resp = JSONResponse(_mein(p))
    setze_zugang(request, resp, p)
    return resp
