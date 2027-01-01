"""Technical things for the whole family: language model provider and API keys, addresses for other devices,
version, and the Lernstand file of one child (export, import, delete)."""
from __future__ import annotations

import asyncio
import json
import logging
import os

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response

from ... import llm as llm_mod
from ...config import Settings
from ...kontext import Fehler, Kontext
from ...lernstand import clean_file
from ...profile import Profil
from ...version import lade as lade_version
from ..abhaengig import kontext
from ..sicherheit import MAX_IMPORT_BYTES
from .modelle import ApiKeyIn, OpenAIKeyIn
from .zugang import ELTERN, kind_fuer_eltern

log = logging.getLogger("emily.eltern")
router = APIRouter(dependencies=ELTERN)

MAX_MODELLABFRAGEN = 20  # model list requests per minute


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
            raise Fehler(413, "Die Datei ist zu groß (höchstens 20 MB).")
        chunks.append(chunk)
    try:
        return json.loads(b"".join(chunks).decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise Fehler(422, "Das ist keine gültige JSON-Datei.") from None


def json_datei(data, name: str) -> Response:
    return Response(json.dumps(data, ensure_ascii=False, separators=(",", ":")), media_type="application/json",
                    headers={"Content-Disposition": f'attachment; filename="{name}"', "Cache-Control": "no-store"})


# ---------- language model: provider and API keys ----------

def aktiver_anbieter(k: Kontext) -> str:
    """The parents' choice, otherwise EMILY_ANBIETER from .env; Claude when neither is a provider that is
    switched on (llm.ANBIETER_FREI)."""
    for wahl in (k.config.get().get("anbieter"), k.settings.anbieter):
        if wahl in llm_mod.ANBIETER_FREI:
            return wahl
    return "claude"


def ollama_adresse(k: Kontext) -> str:
    """The Ollama address from the parents' area, otherwise EMILY_OLLAMA_URL from .env."""
    return llm_mod.ollama_basis(k.config.get().get("ollama_url") or k.settings.ollama_url)


def _openai_schluessel(k: Kontext) -> str:
    return k.openai_key.get() or os.environ.get("OPENAI_API_KEY", "").strip()


def make_llm(k: Kontext) -> llm_mod.LLMClient | None:
    """Client of the chosen provider. Claude: key from the parents' area, otherwise ANTHROPIC_API_KEY from .env.
    OpenAI: likewise with OPENAI_API_KEY. Ollama: no key (local). None when the key is missing."""
    anbieter = aktiver_anbieter(k)
    try:
        if anbieter == "ollama":
            return llm_mod.OpenAIKompatibelLLM(k.settings, "ollama", ollama_adresse(k), k.settings.ollama_model,
                                               wahl=lambda: k.config.get().get("ollama_modell"))
        if anbieter == "openai":
            key = _openai_schluessel(k)
            if not key:
                log.warning("llm_init kein_schluessel anbieter=openai")
                return None
            return llm_mod.OpenAIKompatibelLLM(k.settings, "openai", k.settings.openai_url, k.settings.openai_model,
                                               api_key=key, wahl=lambda: k.config.get().get("openai_modell"))
        claude_key = k.api_key.get() or None
        if claude_key is None and not os.environ.get("ANTHROPIC_API_KEY", "").strip():
            log.warning("llm_init kein_schluessel anbieter=claude")
            return None
        return llm_mod.AnthropicLLM(k.settings, api_key=claude_key, wahl=lambda: k.config.get().get("modell"))
    except Exception as e:  # message deliberately not logged
        log.error("llm_init_failed type=%s", type(e).__name__)
        return None


# Longest time a running request may still use the old client (OpenAIKompatibelLLM waits up to 120 s).
SCHLIESSEN_NACH_S = 150


async def _spaeter_schliessen(alt) -> None:
    await asyncio.sleep(SCHLIESSEN_NACH_S)
    try:
        await alt.aclose()
    except Exception as e:  # nothing to do about it; type only
        log.warning("llm_close type=%s", type(e).__name__)


def llm_neu(k: Kontext) -> None:
    """After a new key or another provider: the next answer uses the new client (not for injected test clients).
    The old client is closed once running requests are done."""
    if not k.llm_managed:
        return
    alt, k.llm = k.llm, make_llm(k)
    if alt is not None and hasattr(alt, "aclose"):
        try:
            task = asyncio.get_running_loop().create_task(_spaeter_schliessen(alt))
        except RuntimeError:  # no running loop
            return
        k.background.add(task)
        task.add_done_callback(k.background.discard)


def _key_status(k: Kontext) -> dict:
    """Both keys (only their last 4 characters) and whether the chosen provider is ready."""
    def quelle(ui_key: str, env_name: str) -> dict:
        env_key = os.environ.get(env_name, "").strip()
        key = ui_key or env_key
        return {"quelle": "elternbereich" if ui_key else "env" if env_key else None, "ende": key[-4:] if key else ""}

    return {**quelle(k.api_key.get(), "ANTHROPIC_API_KEY"),
            "openai": quelle(k.openai_key.get(), "OPENAI_API_KEY"),
            "anbieter": aktiver_anbieter(k), "bereit": k.llm is not None,
            # Ollama has no key: whether it is reachable shows only a request (the model list)
            "geprueft": aktiver_anbieter(k) != "ollama",
            "stoerung": getattr(k.llm, "stoerung", None)}  # no credit left or spend limit reached (llm.abrechnung)


@router.get("/api/eltern/spracherkennung")
async def spracherkennung(request: Request):
    """What the speech recognition offers on this computer (the graphics unit only where there is one)."""
    k = kontext(request)
    auswahl = await k.speech.stt_auswahl()
    return {"auswahl": auswahl, "standard": k.settings.stt_default}


@router.get("/api/eltern/sprachmodelle")
async def sprachmodelle(request: Request, anbieter: str = Query(pattern="^(openai|ollama)$"),
                        url: str | None = Query(default=None, max_length=200, pattern=llm_mod.OLLAMA_URL_RE)):
    """Models the provider offers, for the parents' choice. Ollama: at the given (not yet saved) address,
    otherwise the stored one. OpenAI needs a key. Limited per minute: the address is free to choose."""
    k = kontext(request)
    if anbieter not in llm_mod.ANBIETER_FREI:
        raise Fehler(404, "Dieser Anbieter ist nicht freigeschaltet.")
    jetzt = k.uhr.jetzt()
    k.eltern.modellabfragen = [t for t in k.eltern.modellabfragen if jetzt - t < 60]
    if len(k.eltern.modellabfragen) >= MAX_MODELLABFRAGEN:
        raise Fehler(429, "Zu viele Abfragen in kurzer Zeit. Bitte eine Minute warten.")
    k.eltern.modellabfragen.append(jetzt)
    if anbieter == "openai":
        key = _openai_schluessel(k)
        if not key:
            raise Fehler(409, "Für die Liste der OpenAI-Modelle wird zuerst ein Schlüssel gebraucht.")
        modelle = await llm_mod.liste_modelle("openai", k.settings.openai_url, key)
        if modelle is None:
            raise Fehler(502, "OpenAI ist nicht erreichbar oder lehnt den Schlüssel ab.")
        return {"modelle": modelle, "hinweis": None}
    adresse = llm_mod.ollama_basis(url) if url else ollama_adresse(k)
    modelle = await llm_mod.liste_modelle("ollama", adresse)
    if modelle is None:
        raise Fehler(502, f"Ollama ist unter {adresse} nicht erreichbar.")
    return {"modelle": modelle, "hinweis": None if modelle else
            "Ollama ist erreichbar, hat aber noch kein Modell. Lade eines mit „ollama pull“."}


@router.get("/api/eltern/apikey")
async def apikey_get(request: Request):
    return _key_status(kontext(request))


@router.post("/api/eltern/apikey")
async def apikey_set(body: ApiKeyIn, request: Request):
    """Store a new Claude key after checking it with a free request. Never echoed back, never logged."""
    k = kontext(request)
    ergebnis = await llm_mod.check_api_key(body.key, k.settings.model)
    if ergebnis == "abgelehnt":
        raise Fehler(422, "Die Claude API lehnt diesen Schlüssel ab.")
    if ergebnis != "ok":
        raise Fehler(502, "Der Schlüssel konnte nicht geprüft werden (keine Verbindung zur Claude API?). "
                          "Er wurde nicht gespeichert.")
    k.api_key.save(body.key)
    llm_neu(k)
    log.info("api_key gesetzt")
    return {"ok": True, **_key_status(k)}


@router.post("/api/eltern/apikey/loeschen")
async def apikey_loeschen(request: Request):
    """Remove the Claude key from the parents' area; ANTHROPIC_API_KEY from .env applies again, if set."""
    k = kontext(request)
    k.api_key.delete()
    llm_neu(k)
    log.info("api_key entfernt")
    return {"ok": True, **_key_status(k)}


@router.post("/api/eltern/openaikey")
async def openaikey_set(body: OpenAIKeyIn, request: Request):
    """Store a new OpenAI key after checking it with a free request (model list). Never echoed, never logged."""
    k = kontext(request)
    if "openai" not in llm_mod.ANBIETER_FREI:
        raise Fehler(404, "OpenAI ist nicht freigeschaltet.")
    ergebnis = await llm_mod.check_openai_key(body.key, k.settings.openai_url)
    if ergebnis == "abgelehnt":
        raise Fehler(422, "OpenAI lehnt diesen Schlüssel ab.")
    if ergebnis != "ok":
        raise Fehler(502, "Der Schlüssel konnte nicht geprüft werden (keine Verbindung zu OpenAI?). "
                          "Er wurde nicht gespeichert.")
    k.openai_key.save(body.key)
    llm_neu(k)
    log.info("openai_key gesetzt")
    return {"ok": True, **_key_status(k)}


@router.post("/api/eltern/openaikey/loeschen")
async def openaikey_loeschen(request: Request):
    """Remove the OpenAI key from the parents' area; OPENAI_API_KEY from .env applies again, if set."""
    k = kontext(request)
    k.openai_key.delete()
    llm_neu(k)
    log.info("openai_key entfernt")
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
