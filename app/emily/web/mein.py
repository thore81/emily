"""„Mein Bereich“: what a child sets for itself: its avatar and its PIN. Everything else stays with the parents."""
from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from ..kontext import Fehler
from ..profile import AVATARE, Profil, avatar_bild
from .abhaengig import kind, kontext, setze_zugang, sitzung

log = logging.getLogger("emily")
router = APIRouter()


class AvatarIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    avatar: str | None = Field(default=None, max_length=20)  # None: the first letter of the name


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
    return {"name": p.name, "avatar": p.avatar(), "bild": avatar_bild(p.avatar()), "pin": bool(p.pin.hash()),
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
