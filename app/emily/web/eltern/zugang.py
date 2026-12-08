"""Parents' PIN: set up, log in and out, change, reset with the recovery code.

Everything else of the parents' area sits behind nur_eltern. Nothing in the parents' area returns the system
prompt, the PIN or the API key.
"""
from __future__ import annotations

import asyncio
import logging
import secrets

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from ...kontext import Fehler, Kontext
from ...pin import hash_pin, new_recovery_code, normalize_code, verify_pin
from ...profile import Profil
from ..abhaengig import kontext
from .modelle import LoginIn, PinAendernIn, PinNeuIn, ResetIn

log = logging.getLogger("emily.eltern")
router = APIRouter()

COOKIE = "emily_eltern"
MAX_FAILS = 5
LOCK_SECONDS = 300


def angemeldet(request: Request) -> bool:
    k = kontext(request)
    now = k.uhr.jetzt()
    sitzungen = k.eltern.sitzungen
    for tok in [t for t, bis in sitzungen.items() if bis < now]:
        del sitzungen[tok]
    return request.cookies.get(COOKIE, "") in sitzungen


def nur_eltern(request: Request) -> None:
    """Dependency of every route behind the PIN."""
    if not angemeldet(request):
        raise Fehler(401, "Bitte mit der PIN anmelden.")


def kind_fuer_eltern(request: Request, kind: str | None = Query(default=None)) -> Profil:
    """The child the parents look at (?kind=<id>); without it the first child."""
    k = kontext(request)
    if kind is None:
        return k.kinder.standard()
    p = k.profil(kind)
    if p is None:
        raise Fehler(404, "Dieses Kind gibt es nicht.")
    return p


ELTERN = [Depends(nur_eltern)]


def _gesperrt(k: Kontext) -> None:
    if k.eltern.gesperrt_bis > k.uhr.jetzt():
        raise Fehler(429, "Zu viele Versuche. Bitte in ein paar Minuten noch einmal.")


def _fehlversuch(k: Kontext) -> None:
    k.eltern.fehlversuche += 1
    if k.eltern.fehlversuche >= MAX_FAILS:
        k.eltern.fehlversuche = 0
        k.eltern.gesperrt_bis = k.uhr.jetzt() + LOCK_SECONDS


def _angemeldet_antwort(k: Kontext, body: dict) -> JSONResponse:
    """Response that opens a new parents' session (cookie valid for eltern_session_minutes)."""
    s = k.settings
    k.eltern.fehlversuche, k.eltern.gesperrt_bis = 0, 0.0
    token = secrets.token_urlsafe(32)
    k.eltern.sitzungen[token] = k.uhr.jetzt() + s.eltern_session_minutes * 60
    resp = JSONResponse(body)
    resp.set_cookie(COOKIE, token, httponly=True, samesite="strict", secure=s.cookie_secure,
                    path=s.base_path + "/api/eltern", max_age=s.eltern_session_minutes * 60)
    return resp


async def _neue_pin_und_code(k: Kontext, pin: str) -> str:
    """Store a new PIN together with a new recovery code; returns the code (shown once, never stored)."""
    code = new_recovery_code()
    pin_h, code_h = await asyncio.gather(asyncio.to_thread(hash_pin, pin),
                                         asyncio.to_thread(hash_pin, normalize_code(code)))
    k.pins.save(pin_h, code_h)
    return code


@router.get("/api/eltern/status")
async def eltern_status(request: Request):
    pins = kontext(request).pins
    return {"eingerichtet": bool(pins.pin_hash()), "angemeldet": angemeldet(request),
            "code_vorhanden": bool(pins.code_hash())}


@router.post("/api/eltern/einrichten")
async def einrichten(body: PinNeuIn, request: Request):
    """First start: set the PIN in the browser. Only possible while no PIN exists at all."""
    k = kontext(request)
    async with k.eltern.pin_lock:
        if k.pins.pin_hash():
            raise Fehler(409, "Es gibt schon eine PIN.")
        code = await _neue_pin_und_code(k, body.pin)
    k.eltern.sitzungen.clear()
    log.info("eltern_pin eingerichtet")
    return _angemeldet_antwort(k, {"ok": True, "code": code})


@router.post("/api/eltern/zuruecksetzen")
async def zuruecksetzen(body: ResetIn, request: Request):
    """PIN forgotten: the recovery code sets a new PIN. The used code is replaced by a new one."""
    k = kontext(request)
    _gesperrt(k)
    code_h = k.pins.code_hash()
    given = normalize_code(body.code)
    ok = bool(code_h) and len(given) == 20 and await asyncio.to_thread(verify_pin, given, code_h)
    if not ok:
        _fehlversuch(k)
        log.info("eltern_reset ok=0")
        raise Fehler(401, "Der Wiederherstellungscode stimmt nicht.")
    async with k.eltern.pin_lock:
        code = await _neue_pin_und_code(k, body.pin)
    k.eltern.sitzungen.clear()  # every device has to log in again with the new PIN
    log.info("eltern_reset ok=1")
    return _angemeldet_antwort(k, {"ok": True, "code": code})


@router.post("/api/eltern/pin", dependencies=ELTERN)
async def pin_aendern(body: PinAendernIn, request: Request):
    """Change the PIN (current PIN required). A new recovery code on request, or if none exists yet."""
    k = kontext(request)
    _gesperrt(k)
    if not await asyncio.to_thread(verify_pin, body.alt, k.pins.pin_hash()):
        _fehlversuch(k)
        raise Fehler(401, "Die bisherige PIN stimmt nicht.")
    async with k.eltern.pin_lock:
        if body.neuer_code or not k.pins.code_hash():
            code: str | None = await _neue_pin_und_code(k, body.neu)
        else:
            k.pins.save(await asyncio.to_thread(hash_pin, body.neu))
            code = None
    k.eltern.sitzungen.clear()
    log.info("eltern_pin geaendert")
    return _angemeldet_antwort(k, {"ok": True, "code": code})


@router.post("/api/eltern/login")
async def login(body: LoginIn, request: Request):
    k = kontext(request)
    stored = k.pins.pin_hash()
    if not stored:
        raise Fehler(503, "Es ist noch keine Eltern-PIN eingerichtet.")
    _gesperrt(k)
    # scrypt is slow on purpose; run it off the event loop.
    if not await asyncio.to_thread(verify_pin, body.pin, stored):
        _fehlversuch(k)
        log.info("eltern_login ok=0")
        raise Fehler(401, "Die PIN stimmt nicht.")
    log.info("eltern_login ok=1")
    return _angemeldet_antwort(k, {"ok": True})


@router.post("/api/eltern/logout")
async def logout(request: Request):
    k = kontext(request)
    k.eltern.sitzungen.pop(request.cookies.get(COOKIE, ""), None)
    resp = JSONResponse({"ok": True})
    resp.delete_cookie(COOKIE, path=k.settings.base_path + "/api/eltern")
    return resp
