"""The child's safety page: its fixed text. Open without a child or PIN, nothing is counted."""
from __future__ import annotations

from fastapi import APIRouter, Request

from .. import sicher
from ..store import DEFAULT_CHARAKTER
from .abhaengig import kind_oder_none

router = APIRouter()


@router.get("/api/sicher")
async def sicher_text(request: Request):
    """With the figure of the child using this browser, before the choice with the default figure."""
    p = kind_oder_none(request)
    figur = p.charakter.get() if p is not None else DEFAULT_CHARAKTER
    return {"name": figur["name"], "geschlecht": figur["geschlecht"], "abschnitte": sicher.abschnitte(figur)}
