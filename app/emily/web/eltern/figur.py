"""The figure of one child: built-in Emily or Aaron, or an own character. Each child has its own."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from ...kontext import Fehler
from ...profile import Profil
from ...store import VORLAGEN
from ..abhaengig import kontext
from .modelle import CharakterIn, FigurResetIn, VorlageIn, charakter_werte
from .zugang import ELTERN, kind_fuer_eltern

router = APIRouter(dependencies=ELTERN)


@router.get("/api/eltern/charakter")
async def charakter_get(p: Profil = Depends(kind_fuer_eltern)):
    return {**p.charakter.get(), "vorlagen": VORLAGEN}


@router.post("/api/eltern/charakter")
async def charakter_set(body: CharakterIn, request: Request, p: Profil = Depends(kind_fuer_eltern)):
    werte = charakter_werte(body, p.charakter.get()["name"])
    if isinstance(werte, str):
        raise Fehler(422, werte)
    p.charakter.save(werte)
    kontext(request).sessions.drop_profil(p.id)  # a running conversation still has the old name: start fresh
    return {"ok": True, "beschreibung": werte["beschreibung"]}


def _vorlage(p: Profil, vorlage: str) -> None:
    if vorlage == "emily":
        p.charakter.reset()  # the default, stored as "no own character"
    else:
        p.charakter.save(VORLAGEN[vorlage])


@router.post("/api/eltern/charakter/standard")
async def charakter_standard(body: VorlageIn, request: Request, p: Profil = Depends(kind_fuer_eltern)):
    """Switch to a built-in character: Emily (the default) or Aaron."""
    _vorlage(p, body.vorlage)
    kontext(request).sessions.drop_profil(p.id)
    return {"ok": True, **p.charakter.get()}


@router.post("/api/eltern/figur/zuruecksetzen")
async def figur_zuruecksetzen(body: FigurResetIn, request: Request, p: Profil = Depends(kind_fuer_eltern)):
    """Back to the start for this child: built-in character, and on request without the shared history (the
    child's Lernstand: what the figure remembers). Course progress, school material, settings and usage stay."""
    k = kontext(request)
    if body.lernstand:
        k.sessions.verwerfe_profil(p.id)  # end without writing: the Lernstand is deleted right now
        p.lernstand.delete()
    else:
        k.sessions.drop_profil(p.id)
    _vorlage(p, body.vorlage)
    return {"ok": True, "lernstand_geloescht": body.lernstand, **p.charakter.get()}
