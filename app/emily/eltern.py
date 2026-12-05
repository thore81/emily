"""Parents' area: PIN login, overview, settings, school material, worksheet analysis, character.

Everything here sits behind the parents' PIN (hash in .env). Nothing in here is reachable for the child
without the PIN, and nothing returns the system prompt.
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
import secrets
import time
from datetime import date

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field

from .config import Settings
from .llm import LLMError
from .pin import verify_pin
from .privacy import filter_text
from .store import DEFAULT_CHARAKTER, today

log = logging.getLogger("emily.eltern")

COOKIE = "emily_eltern"
MAX_FAILS = 5
LOCK_SECONDS = 300
NAME_RE = re.compile(r"^[A-Za-zÄÖÜäöüßÀ-ÿ][A-Za-zÄÖÜäöüßÀ-ÿ \-]{0,19}$")

Short = Field(min_length=1, max_length=80)


class LoginIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    pin: str = Field(max_length=12)


class EinstellungenIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tageslimit_min: int = Field(ge=1, le=30)
    untertitel_standard: bool
    ortsliste: list[str] = Field(max_length=30)
    sperrliste: list[str] = Field(max_length=50)
    stt_modell: str = Field(default="small", pattern="^(base|small)$")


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


def register_eltern(app: FastAPI, s: Settings, *, set_child_cookie, usage_today, limit_today) -> None:
    sessions: dict[str, float] = {}  # token -> expiry (absolute, 15 minutes after login)
    fails = {"count": 0, "until": 0.0}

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

    @app.get("/api/eltern/status")
    async def eltern_status(request: Request):
        return {"eingerichtet": bool(s.pin_hash), "angemeldet": authorised(request)}

    @app.post("/api/eltern/login")
    async def login(body: LoginIn):
        if not s.pin_hash:
            return JSONResponse({"fehler": "Es ist noch keine Eltern-PIN eingerichtet (siehe README)."}, status_code=503)
        now = time.time()
        if fails["until"] > now:
            return JSONResponse({"fehler": "Zu viele Versuche. Bitte in ein paar Minuten noch einmal."}, status_code=429)
        # scrypt is slow on purpose; run it off the event loop.
        ok = await asyncio.to_thread(verify_pin, body.pin, s.pin_hash)
        if not ok:
            fails["count"] += 1
            if fails["count"] >= MAX_FAILS:
                fails.update(count=0, until=now + LOCK_SECONDS)
            log.info("eltern_login ok=0")
            return JSONResponse({"fehler": "Die PIN stimmt nicht."}, status_code=401)
        fails.update(count=0, until=0.0)
        token = secrets.token_urlsafe(32)
        sessions[token] = now + s.eltern_session_minutes * 60
        log.info("eltern_login ok=1")
        resp = JSONResponse({"ok": True})
        resp.set_cookie(COOKIE, token, httponly=True, samesite="strict", secure=s.cookie_secure,
                        path="/api/eltern", max_age=s.eltern_session_minutes * 60)
        return resp

    @app.post("/api/eltern/logout")
    async def logout(request: Request):
        sessions.pop(request.cookies.get(COOKIE, ""), None)
        resp = JSONResponse({"ok": True})
        resp.delete_cookie(COOKIE, path="/api/eltern")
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
            "stufe": (lernstand or {}).get("aktuelle_stufe"),
            "lernstand": lernstand,
            "einstellungen": {**{k: cfg[k] for k in ("tageslimit_min", "untertitel_standard", "ortsliste", "sperrliste")},
                              "stt_modell": cfg.get("stt_modell") or s.stt_default},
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
        app.state.config.save({
            "tageslimit_min": body.tageslimit_min,
            "untertitel_standard": body.untertitel_standard,
            "ortsliste": _clean_list(body.ortsliste, 160),
            "sperrliste": _clean_list(body.sperrliste, 40),
            "stt_modell": body.stt_modell,
        })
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
        vok, seen = [], set()
        for v in body.vokabeln:
            en, de = " ".join(v.en.split()), " ".join(v.de.split())
            if en.lower() not in seen:
                seen.add(en.lower())
                vok.append({"en": en, "de": de})
        app.state.lernstoff.save({
            "vokabeln": vok,
            "themen": _clean_list(body.themen, 80),
            "grammatik": [{"thema": " ".join(g.thema.split()), "hinweis": " ".join(g.hinweis.split())}
                          for g in body.grammatik],
        })
        return {"ok": True}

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
        return {**app.state.charakter.get(), "standard": DEFAULT_CHARAKTER}

    @app.post("/api/eltern/charakter")
    async def charakter_set(body: CharakterIn, request: Request):
        if not authorised(request):
            return denied()
        name = " ".join(body.name.split())
        if not NAME_RE.match(name):
            return JSONResponse({"fehler": "Der Name darf nur Buchstaben, Leerzeichen und Bindestriche enthalten."},
                                status_code=422)
        text = body.beschreibung.replace("\r\n", "\n").strip()
        # The description must not be able to close the persona block or look like a section heading.
        if re.search(r"</?\s*persona", text, re.IGNORECASE) or re.search(r"^\s*#\s*\d", text, re.MULTILINE):
            return JSONResponse({"fehler": "Bitte keine Abschnittsüberschriften wie „# 7“ und keine <persona>-Marken verwenden."},
                                status_code=422)
        # A renamed figure must not keep the old name in its description (two names confuse the model).
        alt = app.state.charakter.get()["name"]
        for old in {alt, DEFAULT_CHARAKTER["name"]} - {name}:
            text = re.sub(rf"\b{re.escape(old)}(?=s?\b)", name, text)
        app.state.charakter.save({"name": name, "geschlecht": body.geschlecht, "beschreibung": text})
        # Running conversations still contain the old name: start them fresh.
        app.state.sessions.drop_all()
        return {"ok": True, "beschreibung": text}

    @app.post("/api/eltern/charakter/standard")
    async def charakter_standard(request: Request):
        if not authorised(request):
            return denied()
        app.state.charakter.reset()
        app.state.sessions.drop_all()
        return {"ok": True}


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
