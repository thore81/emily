"""„Mein Bereich“: what a child sets for itself. Only its avatar; everything else stays with the parents."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict, Field

from ..kontext import Fehler
from ..profile import AVATARE, Profil
from .abhaengig import kind, sitzung

router = APIRouter()


class AvatarIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    avatar: str | None = Field(default=None, max_length=20)  # None: the first letter of the name


def mein_kind(request: Request, p: Profil = Depends(kind)) -> Profil:
    """The child itself, not the parents trying the page in the demo."""
    sess = sitzung(request, p)
    if sess is not None and sess.demo:
        raise Fehler(403, "Das geht im Demo-Modus nicht.")
    return p


def _mein(p: Profil) -> dict:
    return {"name": p.name, "avatar": p.avatar(), "avatare": [{"id": a, "name": n} for a, n in AVATARE.items()]}


@router.get("/api/mein")
async def mein(p: Profil = Depends(mein_kind)):
    return _mein(p)


@router.post("/api/mein/avatar")
async def avatar_waehlen(body: AvatarIn, p: Profil = Depends(mein_kind)):
    if body.avatar is not None and body.avatar not in AVATARE:
        raise Fehler(422, "Dieses Bild gibt es nicht.")
    p.einstellungen.save({"avatar": body.avatar})
    return _mein(p)
