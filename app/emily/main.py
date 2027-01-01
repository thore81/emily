"""EMILY backend: builds the app from its parts.

* emily.kontext   shared state of the app (stores, clients, sessions) and the Fehler answer
* emily.profile   child profiles and the stores of each child
* emily.dienste   app logic without HTTP (conversation, time, speech, Vokabel-Abfrage, report)
* emily.web       routes of the child page and the parents' area, request guard
* domain modules  lehrplan, reise, abfrage, aussprache, lernstand, parser, privacy, llm, speech, store
"""
from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from dataclasses import replace

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles

from .config import Settings, load_settings
from .dienste import gespraech
from .dienste.abfrage import AbfrageRunden
from .dienste.kinderzugang import KinderZugang
from .dienste.sitzungen import SessionStore
from .dienste.sprache import TonSpeicher
from .kontext import Fehler, Kontext, Uhr
from .lehrplan import lade_katalog
from .llm import LLMClient, PromptBuilder
from .profile import ProfilVerwaltung
from .speech import HttpSpeech, SpeechClient
from .store import ApiKeyStore, PinStore, SettingsStore
from .web import router
from .web.eltern.einstellungen import make_llm
from .web.eltern.lernweg import hole_lehrplan
from .web.sicherheit import schuetze
from .wortlisten import Wortlisten

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("emily")
# The SDK must never log request bodies or headers.
logging.getLogger("anthropic").setLevel(logging.WARNING)
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpx2").setLevel(logging.WARNING)


def baue_kontext(s: Settings, llm: LLMClient | None, speech: SpeechClient | None, uhr: Uhr | None) -> Kontext:
    uhr = uhr or Uhr(s)
    katalog = lade_katalog(s.data_dir)
    sessions = SessionStore(s.session_idle_minutes, uhr.jetzt)
    k = Kontext(
        settings=s, uhr=uhr,
        speech=speech or HttpSpeech(s.stt_url, s.tts_url),
        prompt=PromptBuilder(s.prompt_file),
        llm=llm, llm_managed=llm is None,
        config=SettingsStore(s.data_dir),
        api_key=ApiKeyStore(s.data_dir),
        openai_key=ApiKeyStore(s.data_dir, "openai_key"),
        pins=PinStore(s.data_dir, s.pin_hash),
        katalog=katalog,
        wortlisten=Wortlisten(s.data_dir),
        kinder=ProfilVerwaltung(s.data_dir, lambda: uhr.heute(), lambda: k.katalog),  # stores follow the Uhr
        kinder_zugang=KinderZugang(uhr.jetzt),
        sessions=sessions,
        abfragen=AbfrageRunden(),
        toene=TonSpeicher(),
        hole_lehrplan=hole_lehrplan,
    )
    sessions.on_end = lambda sess: gespraech.abschluss_planen(k, sess)
    return k


def create_app(settings: Settings | None = None, llm: LLMClient | None = None,
               speech: SpeechClient | None = None, uhr: Uhr | None = None) -> FastAPI:
    s = settings or load_settings()
    k = baue_kontext(s, llm, speech, uhr)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if k.llm is None:
            k.llm = make_llm(k)

        async def janitor():
            # Ends idle sessions (no sign of life for EMILY_SESSION_IDLE_MIN) and writes their Lernstand.
            while True:
                await asyncio.sleep(60)
                k.sessions.cleanup()

        task = asyncio.create_task(janitor())
        yield
        task.cancel()
        # Shutdown: finish the Lernstand of sessions still open (best effort).
        offen = [sess for sess in k.sessions.offen() if gespraech.braucht_lernstand(sess)]
        if offen:
            await asyncio.gather(*(gespraech.abschliessen(k, sess) for sess in offen), return_exceptions=True)

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.kontext = k

    @app.exception_handler(Fehler)
    async def fehler_antwort(request: Request, e: Fehler):
        return JSONResponse({"fehler": e.text, **e.extra}, status_code=e.status)

    schuetze(app, s.max_audio_bytes, s.max_image_bytes)
    app.include_router(router)
    app.mount("/static", StaticFiles(directory=s.static_dir), name="static")
    return app


BASE_PATH = "/emily"


def with_prefix(inner, prefix: str = BASE_PATH):
    """Serve the app under <host>/emily/ on every host (NAS, VM, localhost), whatever proxy is in front.

    The prefix is removed before the request reaches the app, so all routes stay as they are; the pages use
    relative URLs. "/" and "/emily" redirect to "/emily/", /healthz stays for the container health check,
    everything else is 404.
    """
    async def outer(scope, receive, send):
        if scope["type"] not in ("http", "websocket"):
            return await inner(scope, receive, send)  # lifespan
        path = scope.get("path", "")
        if path == "/healthz":
            return await inner(scope, receive, send)
        if path.startswith(prefix + "/"):
            scope = dict(scope, path=path[len(prefix):])
            raw = scope.get("raw_path")
            if raw and raw.startswith(prefix.encode() + b"/"):
                scope["raw_path"] = raw[len(prefix):]
            return await inner(scope, receive, send)
        resp: Response
        if scope["type"] == "http" and path in ("", "/", prefix):
            resp = RedirectResponse(prefix + "/", status_code=302)
        else:
            resp = JSONResponse({"fehler": "Nicht gefunden."}, status_code=404)
        await resp(scope, receive, send)

    return outer


app = with_prefix(create_app(replace(load_settings(), base_path=BASE_PATH)))
