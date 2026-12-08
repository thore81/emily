"""Parents' area: PIN login, overview, settings, school material, worksheet analysis, character.

Everything here sits behind the parents' PIN (hash in the data volume, or in .env for older installations). Nothing in here is reachable for the child
without the PIN, and nothing returns the system prompt.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import secrets
import time
from datetime import date

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from .config import Settings
from . import store as store_mod
from . import llm as llm_mod
from .llm import LLMError
from .pin import hash_pin, new_recovery_code, normalize_code, verify_pin
from .privacy import filter_text
from .bausteinblatt import BlattCache, auftrag, bereinige, schluessel
from .blatt import baustein_blatt
from .lehrplan import Katalog, pruefe_katalog, sitzungen_fuer, speichere_update
from .lernstand import clean_file
from .store import VORLAGEN, PinStore, today
from .version import lade as lade_version

log = logging.getLogger("emily.eltern")

COOKIE = "emily_eltern"
MAX_FAILS = 5
EXPORT_FORMAT = "emily-sicherung"
EXPORT_VERSION = 1
MAX_IMPORT_BYTES = 2 * 1024 * 1024
LOCK_SECONDS = 300
NAME_RE = re.compile(r"^[A-Za-zÄÖÜäöüßÀ-ÿ][A-Za-zÄÖÜäöüßÀ-ÿ \-]{0,19}$")

Short = Field(min_length=1, max_length=80)


class LoginIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    pin: str = Field(max_length=12)


NewPin = Field(pattern=r"^[0-9]{4,12}$")


class PinNeuIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    pin: str = NewPin


class ResetIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: str = Field(max_length=40)
    pin: str = NewPin


class PinAendernIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    alt: str = Field(max_length=12)
    neu: str = NewPin
    neuer_code: bool = False


class ApiKeyIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    key: str = Field(pattern=r"^sk-ant-[A-Za-z0-9_\-]{20,250}$")


class EinstellungenIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tageslimit_min: int = Field(ge=1, le=30)
    untertitel_standard: bool
    ortsliste: list[str] = Field(max_length=30)
    sperrliste: list[str] = Field(max_length=50)
    stt_modell: str = Field(default="small", pattern="^(base|small)$")
    wort_einzeln: bool = True
    wortliste: bool = True
    modell: str | None = Field(default=None, pattern=r"^claude-(haiku|sonnet|opus)-5-5$")
    abfrage_anzahl: int = Field(default=20, ge=5, le=50)


class AusnahmeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    heute: bool


class Vokabel(BaseModel):
    model_config = ConfigDict(extra="forbid")
    en: str = Short
    de: str = Field(default="", max_length=80)


class Grammatik(BaseModel):
    model_config = ConfigDict(extra="forbid")
    thema: str = Short
    hinweis: str = Field(default="", max_length=160)


class LernstoffIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    vokabeln: list[Vokabel] = Field(max_length=80)
    themen: list[str] = Field(max_length=20)
    grammatik: list[Grammatik] = Field(max_length=10)


class LehrplanIn(BaseModel):
    """Position as chosen by the parents (the combination is checked against the course file)."""
    model_config = ConfigDict(extra="forbid")
    aktiv: bool
    schulform: str = Field(default="gymnasium", pattern=r"^[a-z_]{2,20}$")
    klasse: int = Field(default=5, ge=1, le=13)  # stage of the journey
    baustein: int = Field(ge=0, le=50)
    schulklasse: int | None = Field(default=None, ge=1, le=13)  # grade at school (None: same as klasse)
    vorsprung: bool | None = None  # journey may be one school year ahead


class LehrplanSicherungIn(LehrplanIn):
    """Course state in a backup: position, repetition and progress (cleaned by the store)."""
    schritt: int = Field(default=0, ge=0, le=20)
    wiederholung: dict | None = None
    fortschritt: dict = Field(default_factory=dict)
    check: dict | None = None  # journey: stage check, Extratour, arrival, stages passed (cleaned by the store)
    extratour: bool = False
    angekommen: int | None = Field(default=None, ge=1, le=13)
    geschafft: dict = Field(default_factory=dict)


class WiederholungIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    baustein: int | None = Field(default=None, ge=0, le=50)


class VokabelElternIn(BaseModel):
    """A word of the child's Vokabelbuch; de is needed only to add a new word."""
    model_config = ConfigDict(extra="forbid")
    en: str = Field(min_length=1, max_length=60)
    de: str = Field(default="", max_length=60)


class UpdateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    stand: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")


MAX_LEHRPLAN_BYTES = 1024 * 1024


def hole_lehrplan(url: str) -> dict | str:
    """Downloads a course file (https only, at most 1 MB) and checks it. Returns the cleaned data or an error."""
    import urllib.request
    if not url.startswith("https://"):
        return "Keine gültige Update-Adresse eingestellt."
    req = urllib.request.Request(url, headers={"User-Agent": "EMILY-Lehrplan-Update"})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:  # noqa: S310 (https checked above)
            roh = resp.read(MAX_LEHRPLAN_BYTES + 1)
    except Exception as e:  # network errors, HTTP errors
        log.warning("lehrplan_update type=%s", type(e).__name__)
        return "Die Lehrpläne konnten gerade nicht abgerufen werden."
    if len(roh) > MAX_LEHRPLAN_BYTES:
        return "Die Lehrplandatei ist zu groß."
    try:
        return pruefe_katalog(json.loads(roh.decode("utf-8")))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return "Die Lehrplandatei ist kein gültiges JSON."


def vergleiche_kataloge(alt: Katalog, neu: dict) -> list[str]:
    """Short summary of what changes, per grade."""
    out = []
    for k in sorted(set(alt.klassen) | set(neu["klassen"])):
        a = {b["titel"]: b for b in alt.klassen.get(k, [])}
        n = {b["titel"]: b for b in neu["klassen"].get(k, [])}
        dazu = [t for t in n if t not in a]
        weg = [t for t in a if t not in n]
        geaendert = [t for t in n if t in a and n[t] != a[t]]
        teile = []
        if dazu:
            teile.append("neu: " + ", ".join(dazu))
        if weg:
            teile.append("entfällt: " + ", ".join(weg))
        if geaendert:
            teile.append(f"{len(geaendert)} überarbeitet")
        if teile:
            out.append(f"Klasse {k}: " + "; ".join(teile))
    alt_sf, neu_sf = set(alt.schulformen), set(neu["schulformen"])
    if neu_sf - alt_sf:
        out.append("Neue Schulformen: " + ", ".join(neu["schulformen"][x]["name"] for x in sorted(neu_sf - alt_sf)))
    return out


class VorlageIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    vorlage: str = Field(default="emily", pattern="^(emily|aaron)$")


class FigurResetIn(VorlageIn):
    lernstand: bool = False


class CharakterIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=2, max_length=20)
    geschlecht: str = Field(pattern="^(maedchen|junge)$")
    beschreibung: str = Field(min_length=20, max_length=2500)


def _clean_list(items: list[str], max_len: int) -> list[str]:
    out = []
    for item in items:
        item = " ".join(str(item).split())[:max_len]
        if item and item not in out:
            out.append(item)
    return out


def adressen(base_path: str) -> list[str]:
    """Addresses for other devices, from .env (EMILY_HOST_IP, EMILY_HOST_NAMES, HTTPS_PORT). Read-only."""
    port = os.environ.get("HTTPS_PORT", "443").strip() or "443"
    suffix = "" if port == "443" else f":{port}"
    hosts = [os.environ.get("EMILY_HOST_IP", "").strip(), *os.environ.get("EMILY_HOST_NAMES", "").split()]
    return [f"https://{h}{suffix}{base_path}/" for h in hosts if h and h not in ("127.0.0.1", "localhost")]


def _einstellungen_werte(body: EinstellungenIn) -> dict:
    return {
        "tageslimit_min": body.tageslimit_min,
        "untertitel_standard": body.untertitel_standard,
        "ortsliste": _clean_list(body.ortsliste, 160),
        "sperrliste": _clean_list(body.sperrliste, 40),
        "stt_modell": body.stt_modell,
        "wort_einzeln": body.wort_einzeln,
        "wortliste": body.wortliste,
        "modell": body.modell if body.modell in llm_mod.MODELLE else None,
        "abfrage_anzahl": body.abfrage_anzahl,
    }


def _lernstoff_werte(body: LernstoffIn) -> dict:
    vok, seen = [], set()
    for v in body.vokabeln:
        en, de = " ".join(v.en.split()), " ".join(v.de.split())
        if en.lower() not in seen:
            seen.add(en.lower())
            vok.append({"en": en, "de": de})
    return {
        "vokabeln": vok,
        "themen": _clean_list(body.themen, 80),
        "grammatik": [{"thema": " ".join(g.thema.split()), "hinweis": " ".join(g.hinweis.split())}
                      for g in body.grammatik],
    }


def _charakter_werte(body: CharakterIn, alt: str) -> dict | str:
    """Cleaned character, or an error text for the parents."""
    name = " ".join(body.name.split())
    if not NAME_RE.match(name):
        return "Der Name darf nur Buchstaben, Leerzeichen und Bindestriche enthalten."
    text = body.beschreibung.replace("\r\n", "\n").strip()
    # The description must not be able to close the persona block or look like a section heading.
    if re.search(r"</?\s*persona", text, re.IGNORECASE) or re.search(r"^\s*#\s*\d", text, re.MULTILINE):
        return "Bitte keine Abschnittsüberschriften wie „# 7“ und keine <persona>-Marken verwenden."
    # A renamed figure must not keep the old name in its description (two names confuse the model).
    for old in ({alt} | {v["name"] for v in VORLAGEN.values()}) - {name}:
        text = re.sub(rf"\b{re.escape(old)}(?=s?\b)", name, text)
    return {"name": name, "geschlecht": body.geschlecht, "beschreibung": text}


def register_eltern(app: FastAPI, s: Settings, *, set_child_cookie, usage_today, limit_today) -> None:
    sessions: dict[str, float] = {}  # token -> expiry (absolute, 15 minutes after login)
    fails = {"count": 0, "until": 0.0}  # shared by login, PIN change and recovery code
    pins = app.state.pins = PinStore(s.data_dir, s.pin_hash)
    app.state.hole_lehrplan = hole_lehrplan  # replaced in tests
    pin_lock = asyncio.Lock()

    def authorised(request: Request) -> bool:
        now = time.time()
        for tok in [k for k, v in sessions.items() if v < now]:
            del sessions[tok]
        return request.cookies.get(COOKIE, "") in sessions

    def denied() -> JSONResponse:
        return JSONResponse({"fehler": "Bitte mit der PIN anmelden."}, status_code=401)

    def sperrliste() -> list[str]:
        return app.state.config.get().get("sperrliste") or []

    @app.get("/eltern")
    async def eltern_seite():
        return FileResponse(s.static_dir / "eltern.html")

    def locked() -> JSONResponse | None:
        if fails["until"] > time.time():
            return JSONResponse({"fehler": "Zu viele Versuche. Bitte in ein paar Minuten noch einmal."}, status_code=429)
        return None

    def failed() -> None:
        fails["count"] += 1
        if fails["count"] >= MAX_FAILS:
            fails.update(count=0, until=time.time() + LOCK_SECONDS)

    def logged_in(body: dict) -> JSONResponse:
        """Response that opens a new parents' session (cookie valid for eltern_session_minutes)."""
        fails.update(count=0, until=0.0)
        token = secrets.token_urlsafe(32)
        sessions[token] = time.time() + s.eltern_session_minutes * 60
        resp = JSONResponse(body)
        resp.set_cookie(COOKIE, token, httponly=True, samesite="strict", secure=s.cookie_secure,
                        path=s.base_path + "/api/eltern", max_age=s.eltern_session_minutes * 60)
        return resp

    async def new_pin_and_code(pin: str) -> str:
        """Store a new PIN together with a new recovery code; returns the code (shown once, never stored)."""
        code = new_recovery_code()
        pin_h, code_h = await asyncio.gather(asyncio.to_thread(hash_pin, pin),
                                             asyncio.to_thread(hash_pin, normalize_code(code)))
        pins.save(pin_h, code_h)
        return code

    @app.get("/api/eltern/status")
    async def eltern_status(request: Request):
        return {"eingerichtet": bool(pins.pin_hash()), "angemeldet": authorised(request),
                "code_vorhanden": bool(pins.code_hash())}

    @app.post("/api/eltern/einrichten")
    async def einrichten(body: PinNeuIn):
        """First start: set the PIN in the browser. Only possible while no PIN exists at all."""
        async with pin_lock:
            if pins.pin_hash():
                return JSONResponse({"fehler": "Es gibt schon eine PIN."}, status_code=409)
            code = await new_pin_and_code(body.pin)
        sessions.clear()
        log.info("eltern_pin eingerichtet")
        return logged_in({"ok": True, "code": code})

    @app.post("/api/eltern/zuruecksetzen")
    async def zuruecksetzen(body: ResetIn):
        """PIN forgotten: the recovery code sets a new PIN. The used code is replaced by a new one."""
        if (r := locked()) is not None:
            return r
        code_h = pins.code_hash()
        given = normalize_code(body.code)
        ok = bool(code_h) and len(given) == 20 and await asyncio.to_thread(verify_pin, given, code_h)
        if not ok:
            failed()
            log.info("eltern_reset ok=0")
            return JSONResponse({"fehler": "Der Wiederherstellungscode stimmt nicht."}, status_code=401)
        async with pin_lock:
            code = await new_pin_and_code(body.pin)
        sessions.clear()  # every device has to log in again with the new PIN
        log.info("eltern_reset ok=1")
        return logged_in({"ok": True, "code": code})

    @app.post("/api/eltern/pin")
    async def pin_aendern(request: Request, body: PinAendernIn):
        """Change the PIN (current PIN required). A new recovery code on request, or if none exists yet."""
        if not authorised(request):
            return denied()
        if (r := locked()) is not None:
            return r
        if not await asyncio.to_thread(verify_pin, body.alt, pins.pin_hash()):
            failed()
            return JSONResponse({"fehler": "Die bisherige PIN stimmt nicht."}, status_code=401)
        async with pin_lock:
            if body.neuer_code or not pins.code_hash():
                code = await new_pin_and_code(body.neu)
            else:
                pins.save(await asyncio.to_thread(hash_pin, body.neu))
                code = None
        sessions.clear()
        log.info("eltern_pin geaendert")
        return logged_in({"ok": True, "code": code})

    @app.post("/api/eltern/login")
    async def login(body: LoginIn):
        stored = pins.pin_hash()
        if not stored:
            return JSONResponse({"fehler": "Es ist noch keine Eltern-PIN eingerichtet."}, status_code=503)
        if (r := locked()) is not None:
            return r
        # scrypt is slow on purpose; run it off the event loop.
        ok = await asyncio.to_thread(verify_pin, body.pin, stored)
        if not ok:
            failed()
            log.info("eltern_login ok=0")
            return JSONResponse({"fehler": "Die PIN stimmt nicht."}, status_code=401)
        log.info("eltern_login ok=1")
        return logged_in({"ok": True})

    @app.post("/api/eltern/logout")
    async def logout(request: Request):
        sessions.pop(request.cookies.get(COOKIE, ""), None)
        resp = JSONResponse({"ok": True})
        resp.delete_cookie(COOKIE, path=s.base_path + "/api/eltern")
        return resp

    @app.get("/api/eltern/uebersicht")
    async def uebersicht(request: Request):
        if not authorised(request):
            return denied()
        cfg = app.state.config.get()
        lernstand = app.state.lernstand.get()
        return {
            "heute": today(s.tz).isoformat(),
            "minuten_heute": int(usage_today() // 60),
            "limit_heute": limit_today(),
            "ausnahme_heute": cfg.get("ausnahme_datum") == today(s.tz).isoformat(),
            "nutzung": app.state.usage.last_days(30),
            "zaehler": app.state.counters.last_days(30),
            "uebungen": app.state.uebungen.last_days(30),
            "sprechen": app.state.sprechen.last_days(30),
            "wiederholung": app.state.wiederholung.uebersicht(),
            "stufe": (lernstand or {}).get("aktuelle_stufe"),
            "adressen": adressen(s.base_path),
            "version": _version_antwort(s),
            "lernstand": lernstand,
            "einstellungen": {**{k: cfg[k] for k in ("untertitel_standard", "ortsliste", "sperrliste", "wort_einzeln", "wortliste", "abfrage_anzahl")},
                              "tageslimit_min": cfg.get("tageslimit_min") or s.default_daily_minutes,
                              "stt_modell": cfg.get("stt_modell") or s.stt_default,
                              "modell": cfg.get("modell"), "modell_standard": s.model},
        }

    @app.get("/api/eltern/bericht")
    async def bericht(request: Request):
        """Report from the Lernstand (last 30 days): words, help needed, exercises, sessions."""
        if not authorised(request):
            return denied()
        return build_report(app.state.lernstand.get(), app.state.uebungen.last_days(30), today(s.tz))

    @app.post("/api/eltern/einstellungen")
    async def einstellungen(body: EinstellungenIn, request: Request):
        if not authorised(request):
            return denied()
        app.state.config.save(_einstellungen_werte(body))
        return {"ok": True}

    @app.post("/api/eltern/ausnahme")
    async def ausnahme(body: AusnahmeIn, request: Request):
        if not authorised(request):
            return denied()
        app.state.config.save({"ausnahme_datum": today(s.tz).isoformat() if body.heute else None})
        return {"ok": True}

    @app.get("/api/eltern/lernstand/export")
    async def lernstand_export(request: Request):
        if not authorised(request):
            return denied()
        data = app.state.lernstand.get() or {}
        return Response(
            json.dumps(data, ensure_ascii=False, indent=2),
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="lernstand-{date.today().isoformat()}.json"'},
        )

    @app.post("/api/eltern/lernstand/loeschen")
    async def lernstand_loeschen(request: Request):
        if not authorised(request):
            return denied()
        app.state.lernstand.delete()
        return {"ok": True}

    @app.post("/api/eltern/lernstand/import")
    async def lernstand_import(request: Request):
        """Replace the Lernstand with an exported file, checked like the Lernstand in a backup."""
        if not authorised(request):
            return denied()
        data = await _lies_json(request)
        if isinstance(data, JSONResponse):
            return data
        try:
            lernstand = clean_file(data, sperrliste())
        except Exception:  # jsonschema.ValidationError and malformed values
            lernstand = None
        if lernstand is None:
            return JSONResponse({"fehler": "Das ist keine gültige Lernstand-Datei."}, status_code=422)
        app.state.lernstand.save(lernstand)
        app.state.sessions.drop_all()
        return {"ok": True, "sitzungen": len(lernstand.get("sitzungen", [])), "stufe": lernstand["aktuelle_stufe"]}

    @app.post("/api/eltern/demo")
    async def demo(request: Request):
        """Opens the chat in MODUS DEMO: no time limit, never writes Lernstand or counters."""
        if not authorised(request):
            return denied()
        app.state.sessions.drop(request.cookies.get("emily_sid"))
        sess = app.state.sessions.create(modus="DEMO")
        resp = JSONResponse({"ok": True})
        set_child_cookie(resp, sess)
        return resp

    # ---------- school material ----------

    @app.get("/api/eltern/lernstoff")
    async def lernstoff_get(request: Request):
        if not authorised(request):
            return denied()
        return app.state.lernstoff.get()

    @app.post("/api/eltern/lernstoff")
    async def lernstoff_set(body: LernstoffIn, request: Request):
        if not authorised(request):
            return denied()
        app.state.lernstoff.save(_lernstoff_werte(body))
        return {"ok": True}

    # ---------- built-in course: choice, progress, repetition, worksheets, updates ----------

    def _feedback(kat: Katalog) -> dict:
        from urllib.parse import quote
        alter = (today(s.tz) - date.fromisoformat(kat.stand)).days
        titel = "Lehrpläne aktualisieren"
        text = (f"Die Lehrpläne in EMILY haben den Stand {kat.stand} (älter als 12 Monate). "
                "Bitte prüfen, ob es neue Lehrpläne gibt, und die Datei app/emily/lehrplaene.json aktualisieren.")
        url = f"{s.feedback_url}?title={quote(titel)}&body={quote(text)}" if s.feedback_url.startswith("https://") else ""
        mail = f"mailto:{s.feedback_mail}?subject={quote(titel)}&body={quote(text)}" if s.feedback_mail else ""
        return {"aktiv": alter > 365, "alter_tage": alter, "url": url, "mail": mail}

    def _lehrplan_antwort() -> dict:
        kat: Katalog = app.state.katalog
        cache = BlattCache(s.data_dir).vorhanden()
        return {
            **app.state.lehrplan.get(),
            "stand": kat.stand, "quelle": kat.quelle, "hinweis": kat.hinweis,
            "update_moeglich": s.lehrplan_url.startswith("https://"),
            "feedback": _feedback(kat),
            "schulformen": {k: {"name": v["name"], "klassen": v["klassen"]} for k, v in kat.schulformen.items()},
            "klassen": {k: [{"titel": b["titel"], "anlaesse": b["anlaesse"], "wortschatz": b["wortschatz"],
                             "grammatik": b["grammatik"], "sitzungen": sitzungen_fuer(b),
                             "blatt": schluessel(k, b) in cache} for b in liste]
                        for k, liste in kat.klassen.items()},
        }

    @app.get("/api/eltern/lehrplan")
    async def lehrplan_get(request: Request):
        if not authorised(request):
            return denied()
        return _lehrplan_antwort()

    @app.post("/api/eltern/lehrplan")
    async def lehrplan_set(body: LehrplanIn, request: Request):
        if not authorised(request):
            return denied()
        kat: Katalog = app.state.katalog
        sf = kat.schulformen.get(body.schulform)
        if sf is None or body.klasse not in sf["klassen"] or body.baustein >= len(kat.bausteine(body.klasse)):
            return JSONResponse({"fehler": "Diese Auswahl gibt es nicht."}, status_code=422)
        app.state.lehrplan.setze(body.aktiv, body.schulform, body.klasse, body.baustein, body.schulklasse,
                                 body.vorsprung)
        return {"ok": True, **_lehrplan_antwort()}

    @app.post("/api/eltern/lehrplan/wiederholung")
    async def lehrplan_wiederholung(body: WiederholungIn, request: Request):
        """Play an old block again; afterwards the course returns to the current block. None ends it."""
        if not authorised(request):
            return denied()
        try:
            app.state.lehrplan.wiederholen(body.baustein)
        except ValueError as e:
            return JSONResponse({"fehler": str(e)}, status_code=422)
        return {"ok": True, **_lehrplan_antwort()}

    def _woerter_antwort() -> dict:
        """All words of the learning memory; Schulstoff words not practised yet are listed too."""
        gd = app.state.wiederholung
        woerter = gd.woerter()
        bekannt = {w["en"].lower() for w in woerter}
        schulstoff = {v["en"].lower() for v in app.state.lernstoff.get().get("vokabeln", [])}
        for w in woerter:
            w["schulstoff"] = w["en"].lower() in schulstoff
        noch_nicht = [{"en": v["en"], "de": v.get("de", ""), "box": 0, "sitzt": False, "buch": False,
                       "richtig": 0, "falsch": 0, "faellig": False, "zuletzt": None, "schulstoff": True}
                      for v in app.state.lernstoff.get().get("vokabeln", []) if v["en"].lower() not in bekannt]
        return {"woerter": woerter + noch_nicht, "sitzt_ab": store_mod.SITZT_AB}

    @app.get("/api/eltern/woerter")
    async def woerter(request: Request):
        """One table of words: Vokabelbuch, Schulstoff, exercises and the Vokabel-Abfrage share one state."""
        if not authorised(request):
            return denied()
        return _woerter_antwort()

    @app.post("/api/eltern/woerter/aufnehmen")
    async def woerter_aufnehmen(body: VokabelElternIn, request: Request):
        """Put a word in the child's Vokabelbuch: a new one (with meaning), a known one (its state stays), or a
        word that sits (practised again from the start)."""
        if not authorised(request):
            return denied()
        gd = app.state.wiederholung
        sperre = app.state.config.get().get("sperrliste") or []
        en, de = filter_text(body.en, sperre), filter_text(body.de or gd.bedeutung(body.en), sperre)
        if not de.strip() or "[privat]" in en or "[privat]" in de or not gd.buch_aufnehmen(en, de):
            return JSONResponse({"fehler": "Bitte das englische Wort und die deutsche Bedeutung eingeben."},
                                status_code=422)
        return _woerter_antwort()

    @app.post("/api/eltern/woerter/aus-dem-buch")
    async def woerter_aus_dem_buch(body: VokabelElternIn, request: Request):
        """Take a word out of the Vokabelbuch; its state stays in the memory."""
        if not authorised(request):
            return denied()
        app.state.wiederholung.buch_entfernen(body.en, eltern=True)
        return _woerter_antwort()

    @app.post("/api/eltern/woerter/vergessen")
    async def woerter_vergessen(body: VokabelElternIn, request: Request):
        """Remove a word from the memory completely (it starts afresh if it comes again)."""
        if not authorised(request):
            return denied()
        app.state.wiederholung.vergessen("vokabel", body.en)
        return _woerter_antwort()

    @app.get("/api/eltern/lehrplan/blatt")
    async def lehrplan_blatt(request: Request, klasse: int, baustein: int, neu: int = 0):
        """Worksheet (PDF) for one block: made once by Claude, then served from the data volume."""
        if not authorised(request):
            return denied()
        kat: Katalog = app.state.katalog
        liste = kat.klassen.get(klasse)
        if not liste or not 0 <= baustein < len(liste):
            return JSONResponse({"fehler": "Diesen Baustein gibt es nicht."}, status_code=404)
        b = liste[baustein]
        cache = BlattCache(s.data_dir)
        key = schluessel(klasse, b)
        inhalt = None if neu else cache.get(key)
        if inhalt is None:
            llm = app.state.llm
            if llm is None or not hasattr(llm, "baustein_blatt"):
                return JSONResponse({"fehler": "Für neue Übungsblätter wird der Claude-API-Schlüssel gebraucht."},
                                    status_code=503)
            pos = app.state.lehrplan.get()
            sf = kat.schulformen.get(pos["schulform"]) or next(iter(kat.schulformen.values()))
            try:
                inhalt = bereinige(await llm.baustein_blatt(auftrag(klasse, sf, b)))
            except LLMError:
                inhalt = None
            if inhalt is None:
                return JSONResponse({"fehler": "Das Übungsblatt konnte nicht erstellt werden. Bitte noch einmal versuchen."},
                                    status_code=502)
            cache.save(key, inhalt)
        pdf = baustein_blatt(b["titel"], f"Englisch Klasse {klasse} · Baustein {baustein + 1}",
                             inhalt["vokabeln"], inhalt["grammatik"], today(s.tz))
        name = re.sub(r"[^a-z0-9]+", "-", b["titel"].lower().translate(str.maketrans("äöüß", "aous"))).strip("-")
        return Response(pdf, media_type="application/pdf", headers={
            "Content-Disposition": f'attachment; filename="uebungsblatt-k{klasse}-{baustein + 1}-{name[:40]}.pdf"'})

    @app.get("/api/eltern/lehrplan/update")
    async def lehrplan_update_pruefen(request: Request):
        """Looks for a newer course file in the repository. Nothing is changed here."""
        if not authorised(request):
            return denied()
        neu = await asyncio.to_thread(app.state.hole_lehrplan, s.lehrplan_url)
        if isinstance(neu, str):
            return JSONResponse({"fehler": neu}, status_code=502)
        kat: Katalog = app.state.katalog
        return {"stand_lokal": kat.stand, "stand_online": neu["stand"], "neuer": neu["stand"] > kat.stand,
                "aenderungen": vergleiche_kataloge(kat, neu) if neu["stand"] > kat.stand else []}

    @app.post("/api/eltern/lehrplan/update")
    async def lehrplan_update_uebernehmen(body: UpdateIn, request: Request):
        """Takes over the newer course file (downloaded again and checked). Progress stays, keyed by title."""
        if not authorised(request):
            return denied()
        neu = await asyncio.to_thread(app.state.hole_lehrplan, s.lehrplan_url)
        if isinstance(neu, str):
            return JSONResponse({"fehler": neu}, status_code=502)
        kat: Katalog = app.state.katalog
        if neu["stand"] != body.stand or neu["stand"] <= kat.stand:
            return JSONResponse({"fehler": "Der Stand hat sich geändert. Bitte noch einmal suchen."}, status_code=409)
        speichere_update(s.data_dir, neu)
        app.state.katalog = Katalog(neu, "aktualisiert")
        app.state.lehrplan.katalog = app.state.katalog
        log.info("lehrplan aktualisiert stand=%s", neu["stand"])
        return {"ok": True, **_lehrplan_antwort()}

    @app.post("/api/eltern/arbeitsblatt")
    async def arbeitsblatt(request: Request):
        """Worksheet photo/screenshot -> suggested material. The image is not stored anywhere."""
        if not authorised(request):
            return denied()
        chunks, size = [], 0
        async for chunk in request.stream():
            size += len(chunk)
            if size > s.max_image_bytes:
                return JSONResponse({"fehler": "Das Bild ist zu groß (höchstens 4 MB)."}, status_code=413)
            chunks.append(chunk)
        image = b"".join(chunks)
        del chunks
        ctype = request.headers.get("content-type", "").split(";")[0].strip().lower()
        if not _looks_like(image, ctype):
            return JSONResponse({"fehler": "Das ist kein JPEG-, PNG- oder WebP-Bild."}, status_code=415)
        llm = app.state.llm
        if llm is None or not hasattr(llm, "analyse_image"):
            return JSONResponse({"fehler": "Die Analyse ist gerade nicht verfügbar."}, status_code=503)
        try:
            raw = await llm.analyse_image(image, ctype)
        except LLMError:
            return JSONResponse({"fehler": "Das Bild konnte nicht ausgewertet werden. Bitte noch einmal versuchen."},
                                status_code=502)
        finally:
            del image
        return _clean_analysis(raw, sperrliste())

    # ---------- character ----------

    @app.get("/api/eltern/charakter")
    async def charakter_get(request: Request):
        if not authorised(request):
            return denied()
        return {**app.state.charakter.get(), "vorlagen": VORLAGEN}

    @app.post("/api/eltern/charakter")
    async def charakter_set(body: CharakterIn, request: Request):
        if not authorised(request):
            return denied()
        werte = _charakter_werte(body, app.state.charakter.get()["name"])
        if isinstance(werte, str):
            return JSONResponse({"fehler": werte}, status_code=422)
        app.state.charakter.save(werte)
        # Running conversations still contain the old name: start them fresh.
        app.state.sessions.drop_all()
        return {"ok": True, "beschreibung": werte["beschreibung"]}

    @app.post("/api/eltern/charakter/standard")
    async def charakter_standard(body: VorlageIn, request: Request):
        """Switch to a built-in character: Emily (the default, stored as "no own character") or Aaron."""
        if not authorised(request):
            return denied()
        if body.vorlage == "emily":
            app.state.charakter.reset()
        else:
            app.state.charakter.save(VORLAGEN[body.vorlage])
        app.state.sessions.drop_all()
        return {"ok": True, **app.state.charakter.get()}

    @app.post("/api/eltern/figur/zuruecksetzen")
    async def figur_zuruecksetzen(body: FigurResetIn, request: Request):
        """Back to the start: built-in character, and on request without the shared history (Lernstand).
        Course progress, school material, settings and usage numbers stay."""
        if not authorised(request):
            return denied()
        if body.vorlage == "emily":
            app.state.charakter.reset()
        else:
            app.state.charakter.save(VORLAGEN[body.vorlage])
        if body.lernstand:
            app.state.lernstand.delete()
        app.state.sessions.drop_all()
        return {"ok": True, "lernstand_geloescht": body.lernstand, **app.state.charakter.get()}

    # ---------- Claude API key ----------

    def key_status() -> dict:
        ui_key = app.state.api_key.get()
        env_key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
        key = ui_key or env_key
        return {"quelle": "elternbereich" if ui_key else "env" if env_key else None,
                "ende": key[-4:] if key else "", "bereit": app.state.llm is not None}

    @app.get("/api/eltern/apikey")
    async def apikey_get(request: Request):
        if not authorised(request):
            return denied()
        return key_status()

    @app.post("/api/eltern/apikey")
    async def apikey_set(body: ApiKeyIn, request: Request):
        """Store a new key after checking it with a free request. Never echoed back, never logged."""
        if not authorised(request):
            return denied()
        ergebnis = await llm_mod.check_api_key(body.key, s.model)
        if ergebnis == "abgelehnt":
            return JSONResponse({"fehler": "Die Claude API lehnt diesen Schlüssel ab."}, status_code=422)
        if ergebnis != "ok":
            return JSONResponse({"fehler": "Der Schlüssel konnte nicht geprüft werden (keine Verbindung zur "
                                           "Claude API?). Er wurde nicht gespeichert."}, status_code=502)
        app.state.api_key.save(body.key)
        if app.state.llm_managed:
            app.state.llm = llm_mod.AnthropicLLM(s, api_key=body.key,
                                                 wahl=lambda: app.state.config.get().get("modell"))
        log.info("api_key gesetzt")
        return {"ok": True, **key_status()}

    @app.post("/api/eltern/apikey/loeschen")
    async def apikey_loeschen(request: Request):
        """Remove the key from the parents' area; ANTHROPIC_API_KEY from .env applies again, if set."""
        if not authorised(request):
            return denied()
        app.state.api_key.delete()
        if app.state.llm_managed:
            from .main import make_llm
            app.state.llm = make_llm(app)
        log.info("api_key entfernt")
        return {"ok": True, **key_status()}

    # ---------- backup: export and import of everything the parents entered ----------

    @app.get("/api/eltern/sicherung")
    async def sicherung_export(request: Request):
        """One JSON file with all inputs and the Lernstand. Never the PIN or the recovery code."""
        if not authorised(request):
            return denied()
        cfg = app.state.config.get()
        einst = {k: cfg[k] for k in EinstellungenIn.model_fields if k != "stt_modell"}
        einst["stt_modell"] = cfg.get("stt_modell") or s.stt_default
        einst["tageslimit_min"] = cfg.get("tageslimit_min") or s.default_daily_minutes
        tag = today(s.tz).isoformat()
        data = {
            "format": EXPORT_FORMAT,
            "version": EXPORT_VERSION,
            "erstellt": tag,
            "einstellungen": einst,
            "charakter": app.state.charakter.get(),
            "lernstoff": app.state.lernstoff.get(),
            "lehrplan": app.state.lehrplan.get(),
            "lernstand": app.state.lernstand.get(),
            "nutzung": app.state.usage.all(),
            "zaehler": app.state.counters.all(),
            "uebungen": app.state.uebungen.all(),
            "sprechen": app.state.sprechen.all(),
            "wiederholung": app.state.wiederholung.all(),  # all words and grammar, Vokabelbuch included
        }
        log.info("sicherung exportiert")
        return Response(
            json.dumps(data, ensure_ascii=False, indent=2),
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="emily-sicherung-{tag}.json"',
                     "Cache-Control": "no-store"},
        )

    @app.post("/api/eltern/sicherung")
    async def sicherung_import(request: Request):
        """Replace all inputs and the Lernstand with a backup file. Everything is checked before anything is written."""
        if not authorised(request):
            return denied()
        data = await _lies_json(request)
        if isinstance(data, JSONResponse):
            return data
        werte = _pruefe_sicherung(data, app.state.charakter.get()["name"])
        if isinstance(werte, str):
            return JSONResponse({"fehler": werte}, status_code=422)
        app.state.config.save({**werte["einstellungen"], "ausnahme_datum": None})
        app.state.charakter.save(werte["charakter"])
        app.state.lernstoff.save(werte["lernstoff"])
        if werte["lehrplan"] is not None:
            app.state.lehrplan.save(werte["lehrplan"])
        if werte["lernstand"] is None:
            app.state.lernstand.delete()
        else:
            app.state.lernstand.save(werte["lernstand"])
        app.state.usage.replace(werte["nutzung"])
        app.state.counters.replace(werte["zaehler"])
        app.state.uebungen.replace(werte["uebungen"])
        app.state.sprechen.replace(werte["sprechen"])  # older backups: empty
        # older backups bring the Vokabelbuch and the Vokabel-Abfrage separately: merged into the memory
        app.state.wiederholung.replace(werte["wiederholung"], werte["vokabelbuch"], werte["abfrage"])
        app.state.sessions.drop_all()  # running conversations use the old character and settings
        log.info("sicherung importiert")
        return {"ok": True, "name": werte["charakter"]["name"],
                "sitzungen": len((werte["lernstand"] or {}).get("sitzungen", []))}


def _pruefe_sicherung(data, alter_name: str) -> dict | str:
    """Validate a backup file with the same rules as the forms. Returns cleaned values or an error text."""
    if not isinstance(data, dict) or data.get("format") != EXPORT_FORMAT:
        return "Das ist keine EMILY-Sicherung."
    if data.get("version") != EXPORT_VERSION:
        return "Diese Sicherung stammt aus einer anderen EMILY-Version."
    bereiche = {"einstellungen": ("Einstellungen", EinstellungenIn),
                "charakter": ("Charakter", CharakterIn),
                "lernstoff": ("Schulstoff", LernstoffIn)}
    geprueft = {}
    for key, (titel, model) in bereiche.items():
        try:
            geprueft[key] = model.model_validate(data.get(key))
        except ValidationError:
            return f"Der Bereich „{titel}“ in der Sicherung ist ungültig."
    einst = _einstellungen_werte(geprueft["einstellungen"])
    charakter = _charakter_werte(geprueft["charakter"], alter_name)
    if isinstance(charakter, str):
        return charakter
    lehrplan = None
    if data.get("lehrplan") is not None:  # older backups have no course position
        try:
            lehrplan = LehrplanSicherungIn.model_validate(data["lehrplan"]).model_dump()
        except ValidationError:
            return "Der Bereich „Lehrplan“ in der Sicherung ist ungültig."
    lernstand = None
    if data.get("lernstand") is not None:
        try:
            lernstand = clean_file(data["lernstand"], einst["sperrliste"])
        except Exception:  # jsonschema.ValidationError and malformed values
            lernstand = None
        if lernstand is None:
            return "Der Lernstand in der Sicherung ist ungültig."
    tage = {}
    for key in ("nutzung", "zaehler", "uebungen", "sprechen", "wiederholung", "vokabelbuch", "abfrage"):
        wert = data.get(key, {})
        if not isinstance(wert, dict):
            return "Die Nutzungsdaten in der Sicherung sind ungültig."
        tage[key] = wert
    return {"einstellungen": einst, "charakter": charakter, "lernstoff": _lernstoff_werte(geprueft["lernstoff"]),
            "lehrplan": lehrplan, "lernstand": lernstand, **tage}


def _version_antwort(s: Settings) -> dict | None:
    """The running version for the overview, with a link to the commit (https repositories only)."""
    v = lade_version(s.version_file)
    if v is None:
        return None
    url = f"{s.repo_url}/commit/{v['commit']}" if s.repo_url.startswith("https://") and v.get("commit") else None
    return {k: v.get(k) for k in ("kurz", "zweig", "tag", "datum", "seit_tag", "abstand")} | {"url": url}


async def _lies_json(request: Request):
    """Read an uploaded JSON file (at most MAX_IMPORT_BYTES); a JSONResponse with the error if it is not one."""
    chunks, size = [], 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > MAX_IMPORT_BYTES:
            return JSONResponse({"fehler": "Die Datei ist zu groß (höchstens 2 MB)."}, status_code=413)
        chunks.append(chunk)
    try:
        return json.loads(b"".join(chunks).decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return JSONResponse({"fehler": "Das ist keine gültige JSON-Datei."}, status_code=422)


def build_report(lernstand: dict | None, uebungen_tage: dict, heute: date, tage: int = 30) -> dict:
    from collections import Counter
    from datetime import timedelta

    ls = lernstand or {}
    seit = (heute - timedelta(days=tage - 1)).isoformat()
    sitzungen = [x for x in ls.get("sitzungen", []) if x.get("datum", "") >= seit]

    # New words: latest result per word, how often it came up
    woerter: dict[str, dict] = {}
    for sz in sitzungen:
        for w in sz.get("neue_woerter", []):
            key = w["wort"].lower()
            e = woerter.setdefault(key, {"wort": w["wort"], "mal": 0, "erstmals": sz["datum"]})
            e["mal"] += 1
            e["verstanden"] = w["verstanden"]
            e["zuletzt"] = sz["datum"]
    neue_woerter = sorted(woerter.values(), key=lambda e: e["zuletzt"], reverse=True)

    hilfe = Counter()
    for sz in sitzungen:
        for h in sz.get("hilfe_noetig", []) + sz.get("fokusfehler", []):
            hilfe[h] += 1

    uebungen, bilanz = [], {a: Counter() for a in ("vokabel", "grammatik")}
    for sz in sitzungen:
        for u in sz.get("uebungen", []):
            uebungen.append({"datum": sz["datum"], **u})
            bilanz[u["art"]][u["ergebnis"]] += 1
    # Fallback for days without Lernstand details: the daily exercise counters
    gezaehlt = {a: Counter() for a in ("vokabel", "grammatik")}
    for tag in uebungen_tage.values():
        for a in gezaehlt:
            gezaehlt[a].update({k: int(v) for k, v in (tag.get(a) or {}).items()})

    def quote(c: Counter) -> dict:
        n = sum(c.values())
        return {"richtig": c["richtig"], "teilweise": c["teilweise"], "falsch": c["falsch"], "gesamt": n,
                "quote": round(100 * (c["richtig"] + 0.5 * c["teilweise"]) / n) if n else None}

    return {
        "zeitraum_tage": tage,
        "stufe": ls.get("aktuelle_stufe"),
        "stufenwechsel": ls.get("stufenwechsel", [])[-5:],
        "sitzungen": [{k: sz.get(k) for k in ("datum", "dauer_min", "themen", "verstaendnis", "antwortlaenge",
                                              "deutschanteil", "selbstkorrektur")} for sz in reversed(sitzungen)],
        "neue_woerter": neue_woerter,
        "wiederholen": ls.get("wortschatz_wiederholen", []),
        "hilfe": [{"bereich": k, "mal": v} for k, v in hilfe.most_common(12)],
        "wiederkehrende_fehler": ls.get("wiederkehrende_fehler", []),
        "uebungen": list(reversed(uebungen))[:50],
        "bilanz": {a: quote(bilanz[a] if sum(bilanz[a].values()) else gezaehlt[a]) for a in bilanz},
    }


def _looks_like(data: bytes, ctype: str) -> bool:
    """Check the magic bytes, not only the declared type."""
    if ctype == "image/jpeg":
        return data[:3] == b"\xff\xd8\xff"
    if ctype == "image/png":
        return data[:8] == b"\x89PNG\r\n\x1a\n"
    if ctype == "image/webp":
        return data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    return False


def _clean_analysis(raw: dict, sperrliste: list[str]) -> dict:
    """Validate the model's JSON, cap the sizes and run the privacy filter over every string."""
    def txt(v, n):
        return filter_text(" ".join(str(v or "").split())[:n], sperrliste)

    art = raw.get("art") if raw.get("art") in ("vokabeln", "grammatik", "aufgabe", "gemischt", "unklar") else "unklar"
    vok = []
    for v in (raw.get("vokabeln") or [])[:80]:
        if isinstance(v, dict) and str(v.get("en", "")).strip():
            vok.append({"en": txt(v.get("en"), 80), "de": txt(v.get("de"), 80)})
    gram = []
    for g in (raw.get("grammatik") or [])[:10]:
        if isinstance(g, dict) and str(g.get("thema", "")).strip():
            gram.append({"thema": txt(g.get("thema"), 80), "hinweis": txt(g.get("hinweis"), 160)})
    return {
        "art": art,
        "zusammenfassung": txt(raw.get("zusammenfassung"), 400),
        "vokabeln": vok,
        "themen": [txt(t, 80) for t in (raw.get("themen") or [])[:20] if str(t).strip()],
        "grammatik": gram,
    }


__all__ = ["register_eltern"]
