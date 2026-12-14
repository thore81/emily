"""The family's children: list, add, order, rename, reset the PIN, delete (each with its own data)."""
from __future__ import annotations

import logging

from fastapi import APIRouter, Request

from ...kontext import Fehler
from ...profile import ID_RE, MAX_PROFILE
from ..abhaengig import kontext
from .modelle import KinderReihenfolgeIn, KindNameIn
from .zugang import ELTERN

log = logging.getLogger("emily.eltern")
router = APIRouter(dependencies=ELTERN)


def _liste(request: Request) -> dict:
    return {"kinder": kontext(request).kinder.fuer_eltern(), "max": MAX_PROFILE}


def _id(kind: str) -> str:
    if not ID_RE.match(kind):
        raise Fehler(404, "Dieses Kind gibt es nicht.")
    return kind


@router.get("/api/eltern/kinder")
async def kinder(request: Request):
    return _liste(request)


@router.post("/api/eltern/kinder")
async def kind_anlegen(body: KindNameIn, request: Request):
    p = kontext(request).kinder.anlegen(body.name)
    if isinstance(p, str):
        raise Fehler(422, p)
    log.info("kind angelegt")
    return {**_liste(request), "neu": p.id}


@router.post("/api/eltern/kinder/reihenfolge")
async def kinder_sortieren(body: KinderReihenfolgeIn, request: Request):
    fehler = kontext(request).kinder.sortieren(body.kinder)
    if fehler:
        raise Fehler(409, fehler)
    return _liste(request)


@router.post("/api/eltern/kinder/{kind}/name")
async def kind_umbenennen(kind: str, body: KindNameIn, request: Request):
    fehler = kontext(request).kinder.umbenennen(_id(kind), body.name)
    if fehler:
        raise Fehler(422, fehler)
    return _liste(request)


@router.post("/api/eltern/kinder/{kind}/pin-zuruecksetzen")
async def kind_pin_zuruecksetzen(kind: str, request: Request):
    """The child forgot its PIN: its area is open again until the child sets a new one."""
    k = kontext(request)
    p = k.profil(_id(kind))
    if p is None:
        raise Fehler(404, "Dieses Kind gibt es nicht.")
    k.kinder_zugang.zuruecksetzen(p)
    log.info("kinder_pin zurueckgesetzt")
    return _liste(request)


@router.post("/api/eltern/kinder/{kind}/loeschen")
async def kind_loeschen(kind: str, request: Request):
    """Deletes the child with all its data (Lernstand, Lernweg, words, school material, usage). No undo."""
    k = kontext(request)
    if k.profil(_id(kind)) is not None and len(k.kinder.liste()) > 1:
        k.sessions.verwerfe_profil(kind)  # no Lernstand is written into a deleted folder
    fehler = k.kinder.loeschen(kind)
    if fehler:
        raise Fehler(422, fehler)
    k.kinder_zugang.schliesse_alle(kind)
    log.info("kind geloescht")
    return _liste(request)
