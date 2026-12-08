"""Technical things for the whole family: Claude API key, addresses for other devices, version, and the
Lernstand file of one child (export, import, delete)."""
from __future__ import annotations

import json
import logging
import os

from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response

from ... import llm as llm_mod
from ...config import Settings
from ...kontext import Fehler, Kontext
from ...lernstand import clean_file
from ...profile import Profil
from ...version import lade as lade_version
from ..abhaengig import kontext
from .modelle import ApiKeyIn
from .zugang import ELTERN, kind_fuer_eltern

log = logging.getLogger("emily.eltern")
router = APIRouter(dependencies=ELTERN)

MAX_IMPORT_BYTES = 2 * 1024 * 1024


def adressen(base_path: str) -> list[str]:
    """Addresses for other devices, from .env (EMILY_HOST_IP, EMILY_HOST_NAMES, HTTPS_PORT). Read-only."""
    port = os.environ.get("HTTPS_PORT", "443").strip() or "443"
    suffix = "" if port == "443" else f":{port}"
    hosts = [os.environ.get("EMILY_HOST_IP", "").strip(), *os.environ.get("EMILY_HOST_NAMES", "").split()]
    return [f"https://{h}{suffix}{base_path}/" for h in hosts if h and h not in ("127.0.0.1", "localhost")]


def version_antwort(s: Settings) -> dict | None:
    """The running version for the overview, with a link to the commit (https repositories only)."""
    v = lade_version(s.version_file)
    if v is None:
        return None
    url = f"{s.repo_url}/commit/{v['commit']}" if s.repo_url.startswith("https://") and v.get("commit") else None
    return {x: v.get(x) for x in ("kurz", "zweig", "tag", "datum", "seit_tag", "abstand")} | {"url": url}


async def lies_json(request: Request):
    """Read an uploaded JSON file (at most MAX_IMPORT_BYTES)."""
    chunks, size = [], 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > MAX_IMPORT_BYTES:
            raise Fehler(413, "Die Datei ist zu groß (höchstens 2 MB).")
        chunks.append(chunk)
    try:
        return json.loads(b"".join(chunks).decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise Fehler(422, "Das ist keine gültige JSON-Datei.") from None


def json_datei(data, name: str) -> Response:
    return Response(json.dumps(data, ensure_ascii=False, indent=2), media_type="application/json",
                    headers={"Content-Disposition": f'attachment; filename="{name}"', "Cache-Control": "no-store"})


# ---------- Claude API key ----------

def make_llm(k: Kontext) -> llm_mod.LLMClient | None:
    """Claude client with the key from the parents' area, otherwise ANTHROPIC_API_KEY from .env."""
    key = k.api_key.get() or None
    if key is None and not os.environ.get("ANTHROPIC_API_KEY", "").strip():
        log.warning("llm_init kein_schluessel")
        return None
    try:
        return llm_mod.AnthropicLLM(k.settings, api_key=key, wahl=lambda: k.config.get().get("modell"))
    except Exception as e:  # message deliberately not logged
        log.error("llm_init_failed type=%s", type(e).__name__)
        return None


def _key_status(k: Kontext) -> dict:
    ui_key = k.api_key.get()
    env_key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    key = ui_key or env_key
    return {"quelle": "elternbereich" if ui_key else "env" if env_key else None,
            "ende": key[-4:] if key else "", "bereit": k.llm is not None}


@router.get("/api/eltern/apikey")
async def apikey_get(request: Request):
    return _key_status(kontext(request))


@router.post("/api/eltern/apikey")
async def apikey_set(body: ApiKeyIn, request: Request):
    """Store a new key after checking it with a free request. Never echoed back, never logged."""
    k = kontext(request)
    ergebnis = await llm_mod.check_api_key(body.key, k.settings.model)
    if ergebnis == "abgelehnt":
        raise Fehler(422, "Die Claude API lehnt diesen Schlüssel ab.")
    if ergebnis != "ok":
        raise Fehler(502, "Der Schlüssel konnte nicht geprüft werden (keine Verbindung zur Claude API?). "
                          "Er wurde nicht gespeichert.")
    k.api_key.save(body.key)
    if k.llm_managed:
        k.llm = llm_mod.AnthropicLLM(k.settings, api_key=body.key, wahl=lambda: k.config.get().get("modell"))
    log.info("api_key gesetzt")
    return {"ok": True, **_key_status(k)}


@router.post("/api/eltern/apikey/loeschen")
async def apikey_loeschen(request: Request):
    """Remove the key from the parents' area; ANTHROPIC_API_KEY from .env applies again, if set."""
    k = kontext(request)
    k.api_key.delete()
    if k.llm_managed:
        k.llm = make_llm(k)
    log.info("api_key entfernt")
    return {"ok": True, **_key_status(k)}


# ---------- Lernstand of one child ----------

@router.get("/api/eltern/lernstand/export")
async def lernstand_export(request: Request, p: Profil = Depends(kind_fuer_eltern)):
    return json_datei(p.lernstand.get() or {}, f"lernstand-{kontext(request).uhr.heute().isoformat()}.json")


@router.post("/api/eltern/lernstand/loeschen")
async def lernstand_loeschen(p: Profil = Depends(kind_fuer_eltern)):
    p.lernstand.delete()
    return {"ok": True}


@router.post("/api/eltern/lernstand/import")
async def lernstand_import(request: Request, p: Profil = Depends(kind_fuer_eltern)):
    """Replace the Lernstand with an exported file, checked like the Lernstand in a backup."""
    k = kontext(request)
    data = await lies_json(request)
    try:
        lernstand = clean_file(data, k.sperrliste())
    except Exception:  # jsonschema.ValidationError and malformed values
        lernstand = None
    if lernstand is None:
        raise Fehler(422, "Das ist keine gültige Lernstand-Datei.")
    p.lernstand.save(lernstand)
    k.sessions.drop_profil(p.id)
    return {"ok": True, "sitzungen": len(lernstand.get("sitzungen", [])), "stufe": lernstand["aktuelle_stufe"]}
