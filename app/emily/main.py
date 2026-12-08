"""Emily backend (milestone 3: text and voice chat, daily limit, parents' area)."""
from __future__ import annotations

import asyncio
import logging
import os
import re
import secrets
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass, field, replace

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from . import abfrage, aussprache
from .blatt import uebungsblatt
from .config import Settings, load_settings
from .lehrplan import LehrplanStore, format_lehrplan, heute_dran, lade_katalog
from .lernstand import END_MESSAGE, merge_session
from .llm import RATLOS, AnthropicLLM, LLMClient, LLMError, PromptBuilder, aufgabe_fuer_diese_antwort
from .parser import Line, answer_word, parse_reply, wortfrage
from .privacy import braucht_schutzpruefung, filter_text, looks_like_manipulation
from .reise import KARTE_SAETZE, format_reise, karte, karte_wahl
from .speech import HttpSpeech, SpeechClient, SpeechError, join_wavs
from .store import (ApiKeyStore, CharacterStore, CounterStore, ExerciseStore, LernstandStore, MaterialStore,
                    SettingsStore, SprechStore, UsageStore, WiederholStore, today)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("emily")
# The SDK must never log request bodies or headers.
logging.getLogger("anthropic").setLevel(logging.WARNING)
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpx2").setLevel(logging.WARNING)

COOKIE = "emily_sid"
VOKABELBUCH_PRO_SITZUNG = 3  # at most this many checks of Vokabelbuch words per session
MAX_BODY_BYTES = 4096
AUDIO_PATH = "/api/sprache"
KARTE_AUDIO_PATH = "/api/karte/sprache"  # speaking on the map: recognition only
VOKABEL_AUDIO_PATH = "/api/vokabel/sprechen"  # saying one word of the Vokabelbuch: recognition only
ABFRAGE_AUDIO_PATH = "/api/abfrage/antwort"  # Vokabel-Abfrage: the child's spoken answer, recognition only
ABFRAGE_RUNDEN = 5  # rounds kept in memory at the same time (several devices)
ABFRAGE_PAUSE = 1800  # a round nobody answered for this many seconds is dropped
IMAGE_PATH = "/api/eltern/arbeitsblatt"
IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}
MAX_TICK_SECONDS = 60  # a gap longer than this between signs of life counts as at most one minute
ENDE_TEXT = "Die Zeit für heute ist um."
AUDIO_TYPES = {"audio/webm", "audio/ogg", "audio/mp4", "audio/mpeg", "audio/wav", "audio/x-wav"}
SPEECH_ERRORS = {
    "dauer": (413, "Das war zu lang. Höchstens 30 Sekunden."),
    "groesse": (413, "Das war zu lang. Höchstens 30 Sekunden."),
    "format": (415, "Die Aufnahme konnte nicht gelesen werden."),
    "nicht_bereit": (503, "Die Spracherkennung ist gerade nicht bereit. Schreib doch einfach."),
}
# The child says goodbye: no exercise in the answer (prompt section 4d, loose bond 7.1).
ABSCHIED = re.compile(r"\b(?:bye|goodbye|tsch(?:ü|ue)ss?|ciao|gute nacht|good night|ich muss (?:jetzt )?"
                      r"(?:los|weg|gehen|aufhören|essen)|ich hör(?:e)? (?:jetzt )?auf)\b", re.IGNORECASE)
LEHRPLAN_MIN_ZUEGE = 5  # child turns a unit needs to move the course on
START_MESSAGE = "[Laufzeitumgebung: Die Sitzung beginnt. Das Kind hat die App geöffnet. Begrüße es.]"

CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self'; "
    "connect-src 'self'; media-src 'self' blob:; font-src 'self'; object-src 'none'; "
    "base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
)

def _is_https(request: Request) -> bool:
    """True if the browser talks HTTPS: directly, or through Caddy (which sets X-Forwarded-Proto).

    Port 8080 is bound to 127.0.0.1, so only this computer could fake the header, and the only effect
    would be a Secure cookie that its own HTTP page then cannot use.
    """
    return request.url.scheme == "https" or request.headers.get("x-forwarded-proto", "").lower() == "https"


def _mark_cookies_secure(response: Response) -> None:
    """Over HTTPS every cookie gets the Secure flag; on http://localhost it must stay off."""
    raw = response.raw_headers
    for i, (key, value) in enumerate(raw):
        if key.lower() == b"set-cookie" and b"; secure" not in value.lower():
            raw[i] = (key, value + b"; Secure")


MAX_WORDS = 40  # per session
SCHUTZ_MAX_TOKENS = 500  # room for a protective answer (prompt section 7)
SCHUTZ_MAX_LINES = 10

FALLBACK_LINES = {
    "error": [Line("en", "Oh, I can't hear you right now."), Line("de", "Emily ist gerade nicht erreichbar. Versuch es gleich noch einmal.")],
    "refusal": [Line("en", "Let's talk about something else. What do you like to do?")],
    "empty": [Line("en", "Sorry, can you say that again?")],
}


@dataclass
class Session:
    sid: str
    modus: str = "LERNEN"
    started: float = field(default_factory=time.time)
    last_active: float = field(default_factory=time.time)
    last_message: float = 0.0
    last_tick: float = field(default_factory=time.time)
    turns_since_exercise: int = 0  # child turns since the last exercise (or exercise hint)
    exercises_given: int = 0
    exercise_scored: bool = True  # result of the last exercise already counted
    schutz_folge: bool = False  # a protective answer was given in this session (prompt section 7)
    uebung_ziel: dict | None = None  # what the last exercise practised ({art, inhalt, quelle})
    geuebt: set = field(default_factory=set)  # repetition keys practised in this session
    child_turns: int = 0
    seconds: float = 0.0  # counted usage of this session (for dauer_min in the Lernstand)
    finalized: bool = False  # Lernstand written (or not needed)
    history: list[dict] = field(default_factory=list)  # API messages (text only, no thinking blocks)
    reply_id: int = 0  # id of Emily's latest reply; only its lines can be spoken
    reply_lines: list[Line] = field(default_factory=list)
    display: list[dict] = field(default_factory=list)  # what the browser shows after a reload
    woerter: list[dict] = field(default_factory=list)  # new words of this session ({en, de}), memory only
    frei: bool = False  # free practice chosen on the map: no course, the course does not move on
    vokabelbuch_n: int = 0  # exercises with words from the child's Vokabelbuch in this session
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)


@dataclass
class AbfrageRunde:
    """One round of the Vokabel-Abfrage, in memory only (never what the child said)."""
    fragen: list[dict]
    woerter: list[str]  # the round's English words, as a hint for the speech recognition
    demo: bool = False  # parents trying it out: nothing is stored, no time counted
    nr: int = 0  # current question
    satz: str = ""  # the figure's last answer (for its voice)
    gezaehlt: set = field(default_factory=set)  # words whose first answer of this round went to the memory
    last_tick: float = field(default_factory=time.time)


class AbfrageTextIn(BaseModel):
    """A typed answer in the Vokabel-Abfrage, or "I don't know"."""
    model_config = ConfigDict(extra="forbid")
    text: str = Field(default="", max_length=60)
    weiss_nicht: bool = False


class VokabelIn(BaseModel):
    """A word of the Vokabelbuch (child page: taken from the session's word list)."""
    model_config = ConfigDict(extra="forbid")
    en: str = Field(min_length=1, max_length=60)
    de: str = Field(default="", max_length=60)


class StartIn(BaseModel):
    """Choice on the map: a station (course block of the grade) or free practice. Empty: as before."""
    model_config = ConfigDict(extra="forbid")
    station: int | None = None
    etappe: int | None = Field(default=None, ge=1, le=13)  # an earlier stage of the journey (repetition)
    frei: bool = False


class ChatIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str


class SessionStore:
    def __init__(self, idle_minutes: int, on_end=None):
        self.idle = idle_minutes * 60
        self._s: dict[str, Session] = {}
        self.on_end = on_end  # called with each session that ends (Lernstand)

    def _end(self, sess: Session | None) -> None:
        if sess is not None and self.on_end is not None:
            self.on_end(sess)

    def get(self, sid: str | None) -> Session | None:
        self.cleanup()
        s = self._s.get(sid or "")
        if s:
            s.last_active = time.time()
        return s

    def create(self, modus: str = "LERNEN") -> Session:
        s = Session(secrets.token_urlsafe(32), modus=modus)
        self._s[s.sid] = s
        return s

    def drop(self, sid: str | None) -> None:
        self._end(self._s.pop(sid or "", None))

    def drop_all(self) -> None:
        for sess in list(self._s.values()):
            self._end(sess)
        self._s.clear()

    def cleanup(self) -> None:
        now = time.time()
        for sid in [k for k, v in self._s.items() if now - v.last_active > self.idle]:
            self._end(self._s.pop(sid))  # history is discarded with the session


def make_llm(app: FastAPI) -> LLMClient | None:
    """Claude client with the key from the parents' area, otherwise ANTHROPIC_API_KEY from .env."""
    s = app.state.settings
    key = app.state.api_key.get() or None
    if key is None and not os.environ.get("ANTHROPIC_API_KEY", "").strip():
        log.warning("llm_init kein_schluessel")
        return None
    try:
        return AnthropicLLM(s, api_key=key, wahl=lambda: app.state.config.get().get("modell"))
    except Exception as e:  # message deliberately not logged
        log.error("llm_init_failed type=%s", type(e).__name__)
        return None


def create_app(settings: Settings | None = None, llm: LLMClient | None = None,
               speech: SpeechClient | None = None) -> FastAPI:
    s = settings or load_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if app.state.llm is None:
            app.state.llm = make_llm(app)

        async def janitor():
            # Ends idle sessions (no sign of life for EMILY_SESSION_IDLE_MIN) and writes their Lernstand.
            while True:
                await asyncio.sleep(60)
                app.state.sessions.cleanup()

        task = asyncio.create_task(janitor())
        yield
        task.cancel()
        # Shutdown: finish the Lernstand of sessions still open (best effort).
        pending = [sess for sess in app.state.sessions._s.values() if _needs_lernstand(sess)]
        if pending:
            await asyncio.gather(*(_finalize(sess) for sess in pending), return_exceptions=True)

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.settings = s
    app.state.llm = llm
    app.state.speech = speech or HttpSpeech(s.stt_url, s.tts_url)
    app.state.prompt = PromptBuilder(s.prompt_file)
    app.state.sessions = SessionStore(s.session_idle_minutes, on_end=lambda sess: _schedule_finalize(sess))
    app.state.background = set()
    app.state.counters = CounterStore(s.data_dir, s.tz)
    app.state.config = SettingsStore(s.data_dir)
    app.state.lernstand = LernstandStore(s.data_dir)
    app.state.usage = UsageStore(s.data_dir, s.tz)
    app.state.uebungen = ExerciseStore(s.data_dir, s.tz)
    app.state.wiederholung = WiederholStore(s.data_dir, s.tz)
    app.state.abfragen = {}  # round id -> AbfrageRunde
    app.state.karte_lock = asyncio.Lock()  # speech on the map: one recognition at a time
    app.state.karte_toene = {}  # (sentence, line, voice) -> WAV; the sentences are fixed
    app.state.sprechen = SprechStore(s.data_dir, s.tz)
    app.state.charakter = CharacterStore(s.data_dir)
    app.state.lernstoff = MaterialStore(s.data_dir)
    app.state.katalog = lade_katalog(s.data_dir)
    app.state.lehrplan = LehrplanStore(s.data_dir, app.state.katalog)
    app.state.api_key = ApiKeyStore(s.data_dir)
    # Only a client created here may be replaced when the parents enter a new key (tests pass their own).
    app.state.llm_managed = llm is None

    @app.middleware("http")
    async def guard(request: Request, call_next):
        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            ctype = request.headers.get("content-type", "").split(";")[0].strip().lower()
            # Only the voice endpoints (conversation, map) accept audio, only the parents' worksheet endpoint accepts
            # images. Everything else is JSON.
            path = request.url.path
            is_audio, is_image = path in (AUDIO_PATH, KARTE_AUDIO_PATH, VOKABEL_AUDIO_PATH,
                                                             ABFRAGE_AUDIO_PATH), path == IMAGE_PATH
            allowed = AUDIO_TYPES if is_audio else IMAGE_TYPES if is_image else {"application/json"}
            if ctype not in allowed:
                return JSONResponse({"fehler": "Nicht erlaubt."}, status_code=415)
            limit = (s.max_audio_bytes if is_audio else s.max_image_bytes if is_image
                     else 65536 if path.startswith("/api/eltern/") else MAX_BODY_BYTES)
            raw_len = request.headers.get("content-length")
            if raw_len is None:
                return JSONResponse({"fehler": "Länge fehlt."}, status_code=411)
            try:
                length = int(raw_len)
            except ValueError:
                length = limit + 1
            if length > limit:
                msg = ("Das war zu lang. Höchstens 30 Sekunden." if is_audio
                       else "Das Bild ist zu groß (höchstens 4 MB)." if is_image else "Zu groß.")
                return JSONResponse({"fehler": msg}, status_code=413)
        response: Response = await call_next(request)
        response.headers["Content-Security-Policy"] = CSP
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Permissions-Policy"] = "microphone=(self), camera=(), geolocation=()"
        response.headers["Cache-Control"] = "no-store"
        if _is_https(request):
            _mark_cookies_secure(response)
        return response

    def _session(request: Request) -> Session | None:
        return app.state.sessions.get(request.cookies.get(COOKIE))

    def _set_cookie(resp: Response, sess: Session) -> None:
        resp.set_cookie(COOKIE, sess.sid, httponly=True, samesite="strict", secure=s.cookie_secure,
                        path=s.base_path + "/")
        if s.base_path:
            # Cookie from older installations (path "/"): the browser would send both and the old one wins.
            resp.delete_cookie(COOKIE, path="/")

    def _limit_today() -> int | None:
        """Daily limit in minutes, or None if the parents allowed an exception for today."""
        cfg = app.state.config.get()
        if cfg.get("ausnahme_datum") == today(s.tz).isoformat():
            return None
        try:
            return max(1, min(30, int(cfg.get("tageslimit_min") or s.default_daily_minutes)))
        except (TypeError, ValueError):
            return s.default_daily_minutes

    def _restminuten(sess: Session | None = None) -> int | None:
        if sess is not None and sess.modus == "DEMO":
            return None
        limit = _limit_today()
        if limit is None:
            return None
        left = limit * 60 - app.state.usage.seconds_today()
        return max(0, int((left + 59) // 60))

    def _tick(sess: Session) -> None:
        """Count usage time server-side (per day, Europe/Berlin). DEMO sessions do not count."""
        now = time.time()
        if sess.modus != "DEMO":
            delta = min(now - sess.last_tick, MAX_TICK_SECONDS)
            app.state.usage.add(delta)
            sess.seconds += delta
        sess.last_tick = now

    # ---------- Lernstand at the end of a session (milestone 4) ----------

    def _needs_lernstand(sess: Session) -> bool:
        return sess.modus == "LERNEN" and not sess.finalized and sess.child_turns >= 2

    async def _finalize(sess: Session) -> None:
        """One closing API call: structured Lernstand entries, cleaned, validated, merged. Never in DEMO."""
        if not _needs_lernstand(sess):
            return
        sess.finalized = True
        # The course moves on after every real session, also if the Lernstand call fails.
        lehrplan_vorher = _lehrplan_fuer(sess)  # same prompt as in the conversation (prompt cache)
        # Several short units a day are welcome, but only a real one (enough turns) moves the course on.
        if sess.child_turns >= LEHRPLAN_MIN_ZUEGE and not sess.frei:
            pos = app.state.lehrplan.weiter(today(s.tz))
            log.info("lehrplan baustein=%d schritt=%d wiederholung=%s", pos["baustein"], pos["schritt"],
                     bool(pos["wiederholung"]))
        llm_client = app.state.llm
        if llm_client is None or not hasattr(llm_client, "finish_session"):
            return
        cfg = app.state.config.get()
        system = app.state.prompt.system_blocks(
            modus="LERNEN", ortsliste=cfg.get("ortsliste") or [], lernstand=app.state.lernstand.get(),
            restminuten=0, charakter=app.state.charakter.get(), lernstoff=app.state.lernstoff.get(),
            wort_einzeln=cfg.get("wort_einzeln", True),
            lehrplan=_lehrplan_text(sess, lehrplan_vorher),
            reise=format_reise(lehrplan_vorher["klasse"]),
        )
        messages = sess.history[-s.max_history_messages:] + [{"role": "user", "content": END_MESSAGE}]
        if messages[0]["role"] != "user":
            messages = messages[1:]
        try:
            result = await llm_client.finish_session(system, messages)
        except LLMError:
            log.warning("lernstand_not_written")
            return
        merged = merge_session(app.state.lernstand.get(), result, today(s.tz).isoformat(),
                               round(sess.seconds / 60), cfg.get("sperrliste") or [])
        app.state.lernstand.save(merged)
        for w in merged["sitzungen"][-1].get("neue_woerter", []) if merged.get("sitzungen") else []:
            # New words go into spaced repetition; not understood yet = due again today.
            app.state.wiederholung.neu("vokabel", w.get("wort", ""), sofort=w.get("verstanden") != "ja")
        log.info("lernstand_written sitzungen=%d", len(merged["sitzungen"]))

    def _schedule_finalize(sess: Session) -> None:
        if not _needs_lernstand(sess):
            return
        try:
            task = asyncio.get_running_loop().create_task(_finalize(sess))
        except RuntimeError:  # no running loop (e.g. shutdown)
            return
        app.state.background.add(task)
        task.add_done_callback(app.state.background.discard)

    def _lehrplan_fuer(sess: Session) -> dict:
        """The course position for this session; free practice from the map runs without the course."""
        pos = app.state.lehrplan.get()
        return {**pos, "aktiv": False} if sess.frei else pos

    def _lehrplan_text(sess: Session, pos: dict) -> str:
        if sess.frei:
            return ("(aus) FREIES TRAINING: Das Kind hat auf seiner Reisekarte Freies Training gewählt. Es gibt "
                    "keinen Anlass aus dem Lehrplan; frag, worüber es reden möchte, und folge seinem Thema.")
        return format_lehrplan(pos, app.state.katalog)

    def _zeit_um(sess: Session) -> bool:
        return _restminuten(sess) == 0

    def _ende(sess: Session | None = None) -> JSONResponse:
        if sess is not None:
            _schedule_finalize(sess)  # time is up: the session ends here
        return JSONResponse({"ende": True, "fehler": ENDE_TEXT}, status_code=403)

    def _uebungsziel(sess: Session, lernstoff: dict, heute: dict | None) -> dict | None:
        """What the next exercise practises: vocabulary and grammar alternate (interleaving); due items from the
        repetition store come first (spaced retrieval), then new material from Schulstoff and today's block."""
        store: WiederholStore = app.state.wiederholung
        art = ("vokabel", "grammatik")[sess.exercises_given % 2]
        andere = "grammatik" if art == "vokabel" else "vokabel"
        ziel = None
        if (heute or {}).get("check"):
            # Look back at the end of a stage: its open items from memory (known ones too), nothing else between.
            vorrat = {"vokabel": heute.get("woerter", []), "grammatik": heute.get("grammatik", [])}
            for a in (art, andere):
                kandidat = next((x for x in vorrat[a] if WiederholStore._key(a, x) not in sess.geuebt), None)
                if kandidat:
                    ziel = {"art": a, "inhalt": kandidat, "quelle": "check"}
                    break
            if ziel:
                sess.geuebt.add(WiederholStore._key(ziel["art"], ziel["inhalt"]))
            return ziel
        if art == "vokabel" and sess.vokabelbuch_n < VOKABELBUCH_PRO_SITZUNG:
            v = store.buch_dran({k.split("|", 1)[1] for k in sess.geuebt if k.startswith("vokabel|")})
            if v:
                ziel = {"art": "vokabel", "inhalt": v["en"], "de": v["de"], "quelle": "vokabelbuch"}
                sess.vokabelbuch_n += 1
        for a in (art, andere) if ziel is None else ():
            f = store.faellig(a, ausser=sess.geuebt, n=1)
            if f:
                ziel = {"art": a, "inhalt": f[0]["inhalt"], "quelle": "wiederholung"}
                break
        if ziel is None:
            neu = {"vokabel": [v["en"] for v in lernstoff.get("vokabeln", [])] + (heute or {}).get("woerter", []),
                   "grammatik": [g["thema"] for g in lernstoff.get("grammatik", [])] + (heute or {}).get("grammatik", [])}
            for a in (art, andere):
                kandidat = next((x for x in neu[a] if WiederholStore._key(a, x) not in sess.geuebt
                                 and not store.bekannt(a, x)), None)
                if kandidat:
                    ziel = {"art": a, "inhalt": kandidat, "quelle": "neu"}
                    de = next((v.get("de") for v in lernstoff.get("vokabeln", []) if v["en"] == kandidat), "")
                    if a == "vokabel" and de:
                        ziel["de"] = de
                    break
        if ziel:
            sess.geuebt.add(WiederholStore._key(ziel["art"], ziel["inhalt"]))
        return ziel

    async def _ask_emily(sess: Session, user_text: str, vorfilter: bool, schutz: bool = False) -> list[Line]:
        llm_client: LLMClient | None = app.state.llm
        if llm_client is None:
            return FALLBACK_LINES["error"]
        cfg = app.state.config.get()
        lernstoff = app.state.lernstoff.get()
        lehrplan = _lehrplan_fuer(sess)
        has_material = lehrplan["aktiv"] or any(lernstoff.get(k) for k in ("vokabeln", "themen", "grammatik"))
        child_turn = user_text != START_MESSAGE
        frage = wortfrage(user_text) if child_turn else None
        # After a protective answer the rest of the session stays careful: room for long answers, no exercises.
        treffer, schutz = schutz, schutz or sess.schutz_folge
        if child_turn and has_material:
            sess.turns_since_exercise += 1
        # Many short retrieval exercises: the first on the 2nd child turn, then on every 3rd (prompt section 12a).
        # Never an exercise in an answer that may have to protect the child (prompt section 7).
        due = (has_material and child_turn and not schutz and not ABSCHIED.search(user_text)
               and sess.turns_since_exercise >= (2 if sess.exercises_given == 0 else 3))
        heute = heute_dran(lehrplan, app.state.katalog)
        # The child answers the exercise of the last reply: the result line must not be forgotten.
        auswerten = child_turn and not sess.exercise_scored and sess.turns_since_exercise == 1
        if due:
            sess.uebung_ziel = _uebungsziel(sess, lernstoff, heute)
        system = app.state.prompt.system_blocks(
            modus=sess.modus,
            ortsliste=cfg.get("ortsliste") or [],
            lernstand=app.state.lernstand.get(),
            restminuten=_restminuten(sess),
            vorfilter=vorfilter,
            uebung_faellig=due,
            uebung_auswerten=auswerten,
            # "I don't know" outside an exercise: a real change of topic (prompt section 4).
            ratlos=child_turn and not auswerten and bool(RATLOS.search(user_text)),
            charakter=app.state.charakter.get(),
            lernstoff=lernstoff,
            wort_einzeln=cfg.get("wort_einzeln", True),
            wortfrage=frage,
            lehrplan=_lehrplan_text(sess, lehrplan),
            reise=format_reise(lehrplan["klasse"]),
            # Rhythm of three: exercise (2nd, 5th, 8th child turn), its evaluation (3rd, 6th ...), then back to
            # today's course topic (4th, 7th, 10th ...; prompt section 14).
            lehrplan_lenken=lehrplan["aktiv"] and child_turn and sess.child_turns >= 3 and (sess.child_turns + 1) % 3 == 1,
            schutz_pruefen=treffer,
            schutz_folge=sess.schutz_folge and not treffer,
            heute=heute,
            einstieg=not child_turn,
            uebung_ziel=sess.uebung_ziel if (due or not sess.exercise_scored) else None,
            vokabelbuch=[] if sess.modus == "DEMO" else app.state.wiederholung.buch_aktiv(),
            extratour=bool(lehrplan["aktiv"] and lehrplan.get("extratour") and not lehrplan.get("wiederholung")),
        )
        if due:
            sess.turns_since_exercise = 0
            sess.exercises_given += 1
            sess.exercise_scored = False
        # The greeting call is itself a runtime message; repeating hints next to it made the model talk about it.
        aufgabe = aufgabe_fuer_diese_antwort(system) if child_turn else ""
        aktuell = f"{user_text}\n\n{aufgabe}" if aufgabe else user_text  # only for this call, not the history
        messages = sess.history[-s.max_history_messages:] + [{"role": "user", "content": aktuell}]
        if messages[0]["role"] != "user":
            messages = messages[1:]
        try:
            # A protective answer (help number, adult) must not be cut off by the short answer limit.
            result = await (llm_client.complete(system, messages, max_tokens=max(s.max_tokens, SCHUTZ_MAX_TOKENS))
                            if schutz else llm_client.complete(system, messages))
            # Safety net: a protective answer that the pre-filter did not expect and the short limit cut off
            # (prompt: "META: SCHUTZ" is the first line) is asked again with enough room.
            if not schutz and result.stop_reason == "max_tokens" and re.search(r"^\s*META:\s*SCHUTZ", result.text, re.M):
                log.info("chat schutz_nachfrage")
                result = await llm_client.complete(system, messages, max_tokens=max(s.max_tokens, SCHUTZ_MAX_TOKENS))
        except LLMError:
            return FALLBACK_LINES["error"]

        if result.stop_reason == "refusal":
            log.info("chat api_ms=%d stop=refusal", result.api_ms)
            return FALLBACK_LINES["refusal"]

        cut_off = result.stop_reason == "max_tokens"
        # Known word pairs: a German meaning inside an EN line goes to the German voice (parser).
        paare = tuple((w["en"], w["de"]) for w in sess.woerter)
        paare += tuple((v["en"], v["de"]) for v in app.state.wiederholung.buch_aktiv(20))
        paare += tuple((v["en"], v["de"]) for v in lernstoff.get("vokabeln", []) if v.get("de"))
        if sess.uebung_ziel and sess.uebung_ziel.get("de"):
            paare += ((sess.uebung_ziel["inhalt"], sess.uebung_ziel["de"]),)
        parsed = parse_reply(result.text, SCHUTZ_MAX_LINES, cut_off=cut_off, paare=paare)
        if "schutz" not in parsed.meta:  # only a protective answer may be longer than usual
            parsed = parse_reply(result.text, s.max_visible_lines, cut_off=cut_off, paare=paare)
        elif child_turn:  # a "META: SCHUTZ" in the greeting is a slip of the model: the child said nothing yet
            sess.schutz_folge = True
        if frage and not parsed.woerter:
            # The child asked for a word but the model left out the WORT line (prompt section 13).
            paar = answer_word(parsed.lines, frage)
            if paar:
                parsed.woerter.append(paar)
        if frage and parsed.woerter and sess.modus != "DEMO" and "schutz" not in parsed.meta:
            _ins_vokabelbuch(frage, parsed.woerter)
        log.info(
            "chat api_ms=%d stop=%s in_tok=%d out_tok=%d lines=%d meta=%d uebung=%d woerter=%d",
            result.api_ms, result.stop_reason, result.input_tokens, result.output_tokens,
            len(parsed.lines), len(parsed.meta), len(parsed.uebungen), len(parsed.woerter),
        )
        # The model sometimes reports "META: UEBUNG ..." without any exercise. Only the child's answer to an
        # exercise the app asked for counts (1 or 2 turns later), and only once per exercise.
        uebungen = parsed.uebungen[:1] if (not sess.exercise_scored and 1 <= sess.turns_since_exercise <= 2) else []
        if uebungen:
            sess.exercise_scored = True
        if sess.modus != "DEMO":
            # Protective answers are deliberately not counted for the parents: the worry may concern them.
            app.state.counters.add(parsed.meta - {"schutz"})
            app.state.uebungen.add(uebungen)
            if not sess.frei:
                app.state.lehrplan.uebung(uebungen, today(s.tz), sess.uebung_ziel)
            ziel = sess.uebung_ziel
            if uebungen and ziel:
                app.state.wiederholung.ergebnis(ziel["art"], ziel["inhalt"], uebungen[0][1], de=ziel.get("de", ""))
                if uebungen[0][1] == "falsch":  # may come again later in this session (spacing within a unit)
                    sess.geuebt.discard(WiederholStore._key(ziel["art"], ziel["inhalt"]))
        _add_words(sess, parsed.woerter)
        if not parsed.lines:
            return FALLBACK_LINES["empty"]
        # History holds the visible, marked lines only (no META, no thinking blocks).
        assistant_text = "\n".join(f"{ln.lang.upper()}: {ln.text}" for ln in parsed.lines)
        sess.history += [{"role": "user", "content": user_text}, {"role": "assistant", "content": assistant_text}]
        return parsed.lines

    def _ins_vokabelbuch(frage: tuple[str, str], woerter: list[tuple[str, str]]) -> None:
        """A word the child asked about goes into its Vokabelbuch: the WORT pair that matches the question."""
        wort = frage[0].lower()
        paar = next((p for p in woerter if wort in (p[0].lower(), p[1].lower())), woerter[0])
        sperre = app.state.config.get().get("sperrliste") or []
        en, de = filter_text(paar[0], sperre), filter_text(paar[1], sperre)
        if "[privat]" not in en and "[privat]" not in de:
            app.state.wiederholung.buch_aufnehmen(en, de)

    def _wortliste_an() -> bool:
        return bool(app.state.config.get().get("wortliste", True))

    def _stt_kontext(sess: Session) -> str:
        """Context for the speech recognition: Emily's last English line and the words being practised.
        Only for this local service, never logged."""
        satz = next((ln.text for ln in reversed(sess.reply_lines) if ln.lang == "en"), "")
        woerter: list[str] = []
        if sess.uebung_ziel and sess.uebung_ziel.get("art") == "vokabel":
            woerter.append(sess.uebung_ziel["inhalt"])
        woerter += [w["en"] for w in sess.woerter[-5:]]
        if sess.modus != "DEMO":
            woerter += [v["en"] for v in app.state.wiederholung.buch_aktiv(5)]
        woerter = list(dict.fromkeys(w for w in woerter if w and len(w) <= 40))[:8]
        teile = [satz] if satz else []
        if woerter:
            teile.append("Words: " + ", ".join(woerter) + ".")
        return " ".join(teile)

    def _woerter(sess: Session | None) -> list[dict]:
        """Word list for the browser; empty if the parents switched it off."""
        return sess.woerter if sess is not None and _wortliste_an() else []

    def _add_words(sess: Session, words: list[tuple[str, str]]) -> None:
        """Session word list for the child (right side, download). Lives only as long as the session."""
        sperre = app.state.config.get().get("sperrliste") or []
        seen = {w["en"].lower() for w in sess.woerter}
        for en, de in words:
            en, de = filter_text(en, sperre), filter_text(de, sperre)
            if "[privat]" in en or "[privat]" in de or en.lower() in seen or len(sess.woerter) >= MAX_WORDS:
                continue
            sess.woerter.append({"en": en, "de": de})
            seen.add(en.lower())

    def _remember_reply(sess: Session, lines: list[Line]) -> dict:
        sess.reply_id += 1
        sess.reply_lines = list(lines)
        return {"wer": "emily", "zeilen": [ln.as_dict() for ln in lines], "ton": sess.reply_id}

    async def _turn(sess: Session, text: str, gesprochen: bool = False) -> tuple[str, dict]:
        """One child message -> Emily's reply. Caller holds sess.lock and has checked limits."""
        if sess.modus != "DEMO":
            app.state.sprechen.add(gesprochen)  # numbers only: spoken or typed
        vorfilter = looks_like_manipulation(text)
        schutz = braucht_schutzpruefung(text)
        safe_text = filter_text(text, app.state.config.get().get("sperrliste") or [])
        # Only the app may speak as "[Laufzeitumgebung: ...]" (system prompt, before section 0).
        safe_text = re.sub(r"\[\s*laufzeit\w*", "(Laufzeit", safe_text, flags=re.IGNORECASE)
        lines = await _ask_emily(sess, safe_text, vorfilter, schutz)
        sess.child_turns += 1
        reply = _remember_reply(sess, lines)
        sess.display.append({"wer": "kind", "text": safe_text})
        sess.display.append({k: v for k, v in reply.items() if k != "ton"})
        return safe_text, reply

    def _rate_limited(sess: Session) -> bool:
        now = time.time()
        if now - sess.last_message < s.min_seconds_between_messages:
            return True
        sess.last_message = now
        return False

    @app.get("/")
    async def index():
        return FileResponse(s.static_dir / "index.html")

    # Read-only information pages, open to everyone (no PIN): safety rules, teaching methods, legal notes/credits.
    @app.get("/regeln")
    async def regeln():
        return FileResponse(s.static_dir / "regeln.html")

    @app.get("/didaktik")
    async def didaktik():
        return FileResponse(s.static_dir / "didaktik.html")

    @app.get("/impressum")
    async def impressum():
        return FileResponse(s.static_dir / "impressum.html")

    @app.get("/healthz")
    async def healthz():
        return {"ok": True}

    @app.get("/api/status")
    async def status(request: Request):
        sess = _session(request)
        cfg = app.state.config.get()
        rest = _restminuten(sess)
        return {
            "name": app.state.charakter.get()["name"],
            "geschlecht": app.state.charakter.get()["geschlecht"],
            "max_zeichen": s.max_input_chars,
            "untertitel": bool(cfg.get("untertitel_standard", True)),
            "demo": bool(sess and sess.modus == "DEMO"),
            "ende": rest == 0,
            "verlauf": sess.display if sess else [],
            "woerter": _woerter(sess),
            "wortliste": _wortliste_an(),
        }

    @app.get("/api/uebungsblatt")
    async def uebungsblatt_pdf(request: Request):
        """Worksheet with the session's new words as a PDF download. Made fresh each time, not stored."""
        woerter = _woerter(_session(request))
        if not woerter:
            return JSONResponse({"fehler": "Noch keine neuen Wörter."}, status_code=404)
        tag = today(s.tz)
        pdf = uebungsblatt(woerter, app.state.charakter.get()["name"], tag)
        return Response(pdf, media_type="application/pdf", headers={
            "Content-Disposition": f'attachment; filename="woerter-{tag.isoformat()}.pdf"'})

    @app.post("/api/puls")
    async def puls(request: Request):
        """Sign of life every 30 s while the page is visible: counts usage time, no content."""
        sess = _session(request)
        if sess is None:
            return JSONResponse({"fehler": "Bitte die Seite neu laden."}, status_code=409)
        _tick(sess)
        rest = _restminuten(sess)
        if rest == 0:
            _schedule_finalize(sess)
        return {"ende": rest == 0, "bald": rest is not None and 0 < rest <= 2}

    @app.post("/api/demo/ende")
    async def demo_ende(request: Request):
        sess = _session(request)
        if sess is not None and sess.modus == "DEMO":
            app.state.sessions.drop(sess.sid)
        resp = JSONResponse({"ok": True})
        resp.delete_cookie(COOKIE, path=s.base_path + "/")
        return resp

    @app.get("/api/karte")
    async def karte_api():
        """The child's map: stage of the grade, stations and a short look back (learning content only)."""
        # "Wörter in deiner Sammlung" = the child's Vokabelbuch, the same words it sees there
        buch = app.state.wiederholung.buch()
        k = karte(app.state.lehrplan.get(), app.state.katalog, len(buch["ueben"]) + len(buch["sicher"]))
        satz = "angekommen" if k["angekommen"] else "begruessung"  # what the map says when it opens
        return {**k, "satz": satz, "zeilen": [{"lang": lang, "text": t} for lang, t in KARTE_SAETZE[satz]]}

    @app.get("/api/vokabelbuch")
    async def vokabelbuch():
        """The child's Vokabelbuch: words to practise and words that sit securely (learning content only)."""
        return app.state.wiederholung.buch()

    @app.post("/api/vokabelbuch/aufnehmen")
    async def vokabelbuch_aufnehmen(body: VokabelIn, request: Request):
        """Put a word (back) in the Vokabelbuch: a word that sits, or a word of this session's word list."""
        gd: WiederholStore = app.state.wiederholung
        sess = _session(request)
        if any(w["en"].lower() == body.en.strip().lower() for w in gd.buch()["sicher"]):
            gd.buch_aufnehmen(body.en, gd.bedeutung(body.en))  # a word that sits: practise it again
            return gd.buch()
        paar = next((w for w in (sess.woerter if sess else []) if w["en"].lower() == body.en.strip().lower()), None)
        if paar is None or sess.modus == "DEMO":
            return JSONResponse({"fehler": "Dieses Wort kenne ich nicht."}, status_code=404)
        gd.buch_aufnehmen(paar["en"], paar["de"])
        return gd.buch()

    def _bekanntes_wort(request: Request, en: str) -> str | None:
        """Only words the child has (Vokabelbuch or this session's word list) can be heard and said: the
        speech output never reads arbitrary text."""
        en = (en or "").strip().lower()
        buch = app.state.wiederholung.buch()
        sess = _session(request)
        for w in buch["ueben"] + buch["sicher"] + (sess.woerter if sess else []):
            if w["en"].lower() == en:
                return w["en"]
        return None

    @app.get("/api/vokabel/ton")
    async def vokabel_ton(en: str, request: Request):
        """One English word, spoken in the figure's English voice (to listen to as often as the child likes)."""
        wort = _bekanntes_wort(request, en)
        if wort is None:
            return JSONResponse({"fehler": "Dieses Wort kenne ich nicht."}, status_code=404)
        stimme = "m" if app.state.charakter.get().get("geschlecht") == "junge" else "w"
        key = ("vokabel", wort.lower(), stimme)
        wav = app.state.karte_toene.get(key)
        if wav is None:
            try:
                wav = await app.state.speech.speak("en", wort, stimme=stimme)
            except SpeechError:
                return JSONResponse({"fehler": "Die Sprachausgabe ist gerade nicht bereit."}, status_code=503)
            if len(app.state.karte_toene) > 400:  # words come and go; the map sentences are simply made again
                app.state.karte_toene.clear()
            app.state.karte_toene[key] = wav
        return Response(wav, media_type="audio/wav")

    @app.post(VOKABEL_AUDIO_PATH)
    async def vokabel_sprechen(en: str, request: Request):
        """The child says one word of its Vokabelbuch. Only speech recognition (English), no Claude, no
        points: a fixed friendly sentence. Nothing is stored and the word's progress does not change."""
        gelesen = await _lies_audio(request)
        if isinstance(gelesen, JSONResponse):
            return gelesen
        audio, ctype = gelesen
        wort = _bekanntes_wort(request, en)
        if wort is None:
            return JSONResponse({"fehler": "Dieses Wort kenne ich nicht."}, status_code=404)
        if _restminuten() == 0:
            return JSONResponse({"ende": True, "fehler": ENDE_TEXT}, status_code=403)
        if app.state.karte_lock.locked():
            return JSONResponse({"fehler": "Einen Moment bitte."}, status_code=429)
        async with app.state.karte_lock:
            try:
                # The word as a hint: without it Whisper misses even well-said short words ("dog" -> "OK");
                # with it a near miss passes ("dock"), a different word does not ("Tuesday" for "Thursday").
                tr = await app.state.speech.transcribe(audio, ctype, app.state.config.get().get("stt_modell"),
                                                       kontext=f"Say the word: {wort}.", sprache="en")
            except SpeechError as e:
                code, msg = SPEECH_ERRORS.get(e.kind, SPEECH_ERRORS["nicht_bereit"])
                return JSONResponse({"fehler": msg}, status_code=code)
            finally:
                del audio
        if tr.sekunden > s.max_audio_seconds:
            return JSONResponse({"fehler": SPEECH_ERRORS["dauer"][1]}, status_code=413)
        text = tr.text.strip()[:s.max_input_chars]
        if not text:
            return JSONResponse({"fehler": aussprache.NICHTS}, status_code=422)
        gut = aussprache.klingt_wie(text, wort)
        log.info("vokabel_sprechen stt_ms=%d gut=%s", tr.ms, gut)  # never the words themselves
        sperre = app.state.config.get().get("sperrliste") or []
        return {"gehoert": filter_text(text, sperre), "gut": gut,
                "satz": aussprache.GUT if gut else aussprache.NOCHMAL}

    @app.post("/api/vokabelbuch/entfernen")
    async def vokabelbuch_entfernen(body: VokabelIn):
        """The child may take a word off once it sits securely."""
        if not app.state.wiederholung.buch_entfernen(body.en):
            return JSONResponse({"fehler": "Dieses Wort übst du noch."}, status_code=409)
        return app.state.wiederholung.buch()

    # ---------- Vokabel-Abfrage ----------
    # The German voice gives a word, the child says it in English, the figure answers with a fixed sentence.
    # Speech recognition only, no Claude. Words: Vokabelbuch and Schulstoff. No points for the child.

    def _abfrage_runde(rid: str) -> AbfrageRunde | None:
        jetzt = time.time()
        for k in [k for k, r in app.state.abfragen.items() if jetzt - r.last_tick > ABFRAGE_PAUSE]:
            app.state.abfragen.pop(k, None)
        return app.state.abfragen.get(rid)

    def _abfrage_frage(r: AbfrageRunde) -> dict | None:
        return {"nr": r.nr, "de": r.fragen[r.nr]["de"]} if r.nr < len(r.fragen) else None

    @app.post("/api/abfrage/start")
    async def abfrage_start(request: Request):
        """A new round: words from the Vokabelbuch and the Schulstoff, random and mixed."""
        sess = _session(request)
        demo = sess is not None and sess.modus == "DEMO"
        if _restminuten(sess) == 0:
            return JSONResponse({"ende": True, "fehler": ENDE_TEXT}, status_code=403)
        buch = app.state.wiederholung.buch()
        woerter = abfrage.vorrat(buch["ueben"] + buch["sicher"], app.state.lernstoff.get().get("vokabeln", []))
        if not woerter:
            return JSONResponse({"fehler": "Noch keine Wörter da. Frag im Gespräch nach Wörtern, dann kommen "
                                           "sie in dein Vokabelbuch. Oder deine Eltern tragen Schulstoff ein."},
                                status_code=404)
        try:
            anzahl = max(5, min(50, int(app.state.config.get().get("abfrage_anzahl") or abfrage.ANZAHL_STANDARD)))
        except (TypeError, ValueError):
            anzahl = abfrage.ANZAHL_STANDARD
        fragen = abfrage.runde(woerter, app.state.wiederholung.sitzt(), anzahl)
        hinweis = list({f["en"]: 1 for f in fragen})
        secrets.SystemRandom().shuffle(hinweis)
        r = AbfrageRunde(fragen=fragen, woerter=hinweis, demo=demo)
        while len(app.state.abfragen) >= ABFRAGE_RUNDEN:  # the oldest round goes
            app.state.abfragen.pop(min(app.state.abfragen, key=lambda k: app.state.abfragen[k].last_tick))
        rid = secrets.token_urlsafe(12)
        app.state.abfragen[rid] = r
        return {"id": rid, "anzahl": len(fragen), "einleitung": abfrage.EINLEITUNG, "frage": _abfrage_frage(r)}

    @app.get("/api/abfrage/ton")
    async def abfrage_ton(id: str, was: str):
        """Speech of the round: the German word (German voice), the figure's answer and the end (English
        voice), the introduction (German). Only text of the round itself, never arbitrary text."""
        r = _abfrage_runde(id)
        if r is None:
            return JSONResponse({"fehler": "Diese Runde ist vorbei."}, status_code=404)
        frage = _abfrage_frage(r)
        texte = {"einleitung": ("de", abfrage.EINLEITUNG), "frage": ("de", frage["de"]) if frage else None,
                 "antwort": ("en", r.satz) if r.satz else None, "ende": ("en", abfrage.ENDE)}
        zeile = texte.get(was)
        if zeile is None:
            return JSONResponse({"fehler": "Nicht gefunden."}, status_code=404)
        stimme = "m" if app.state.charakter.get().get("geschlecht") == "junge" else "w"
        key = ("abfrage", *zeile, stimme)
        wav = app.state.karte_toene.get(key)
        if wav is None:
            try:
                wav = await app.state.speech.speak(*zeile, stimme=stimme)
            except SpeechError:
                return JSONResponse({"fehler": "Die Sprachausgabe ist gerade nicht bereit."}, status_code=503)
            if len(app.state.karte_toene) > 400:
                app.state.karte_toene.clear()
            app.state.karte_toene[key] = wav
        return Response(wav, media_type="audio/wav")

    def _abfrage_schritt(r: AbfrageRunde, ergebnis: str, gehoert: str) -> dict:
        """Score the current question, answer in English, move on. A word that was not right comes again
        later in the round. Only the first answer to a word in a round goes to the memory: it is the real
        retrieval, a second try right after the correction is practice."""
        jetzt = time.time()
        if not r.demo:
            app.state.usage.add(min(jetzt - r.last_tick, MAX_TICK_SECONDS))
        r.last_tick = jetzt
        wort = r.fragen[r.nr]
        if not r.demo:
            if wort["en"] not in r.gezaehlt:
                r.gezaehlt.add(wort["en"])
                app.state.wiederholung.ergebnis("vokabel", wort["en"], abfrage.FUERS_GEDAECHTNIS[ergebnis],
                                                de=wort["de"])
        if ergebnis != "richtig":
            r.fragen = abfrage.nochmal(r.fragen, r.nr, wort)
        r.satz = abfrage.satz(ergebnis, wort["en"])
        r.nr += 1
        log.info("abfrage ergebnis=%s", ergebnis)  # never the words themselves
        sperre = app.state.config.get().get("sperrliste") or []
        return {"ergebnis": ergebnis, "gehoert": filter_text(gehoert, sperre) if gehoert else "",
                "en": wort["en"], "satz": r.satz, "frage": _abfrage_frage(r),
                "fertig": r.nr >= len(r.fragen), "ende_satz": abfrage.ENDE if r.nr >= len(r.fragen) else ""}

    def _abfrage_offen(id: str, request: Request) -> AbfrageRunde | JSONResponse:
        r = _abfrage_runde(id)
        if r is None or r.nr >= len(r.fragen):
            return JSONResponse({"fehler": "Diese Runde ist vorbei."}, status_code=404)
        if not r.demo and _restminuten() == 0:
            return JSONResponse({"ende": True, "fehler": ENDE_TEXT}, status_code=403)
        return r

    @app.post(ABFRAGE_AUDIO_PATH)
    async def abfrage_antwort(id: str, request: Request):
        """The child's spoken answer: English speech recognition with the round's words as a hint (all of
        them, so it does not lean towards the right one)."""
        gelesen = await _lies_audio(request)
        if isinstance(gelesen, JSONResponse):
            return gelesen
        audio, ctype = gelesen
        r = _abfrage_offen(id, request)
        if isinstance(r, JSONResponse):
            return r
        if app.state.karte_lock.locked():
            return JSONResponse({"fehler": "Einen Moment bitte."}, status_code=429)
        async with app.state.karte_lock:
            try:
                tr = await app.state.speech.transcribe(audio, ctype, app.state.config.get().get("stt_modell"),
                                                       kontext="Words: " + ", ".join(r.woerter) + ".",
                                                       sprache="en")
            except SpeechError as e:
                code, msg = SPEECH_ERRORS.get(e.kind, SPEECH_ERRORS["nicht_bereit"])
                return JSONResponse({"fehler": msg}, status_code=code)
            finally:
                del audio
        if tr.sekunden > s.max_audio_seconds:
            return JSONResponse({"fehler": SPEECH_ERRORS["dauer"][1]}, status_code=413)
        text = tr.text.strip()[:s.max_input_chars]
        if not text:
            return JSONResponse({"fehler": abfrage.NICHTS}, status_code=422)
        if r.nr >= len(r.fragen):  # answered meanwhile on another device
            return JSONResponse({"fehler": "Diese Runde ist vorbei."}, status_code=404)
        return _abfrage_schritt(r, abfrage.bewerte(text, r.fragen[r.nr]["en"]), text)

    @app.post("/api/abfrage/text")
    async def abfrage_text(id: str, body: AbfrageTextIn, request: Request):
        """A typed answer, or "I don't know" (then the figure says the word)."""
        r = _abfrage_offen(id, request)
        if isinstance(r, JSONResponse):
            return r
        text = " ".join(body.text.split())
        if not body.weiss_nicht and not text:
            return JSONResponse({"fehler": "Schreib das englische Wort."}, status_code=422)
        ergebnis = "weiss_nicht" if body.weiss_nicht else abfrage.bewerte(text, r.fragen[r.nr]["en"])
        return _abfrage_schritt(r, ergebnis, "" if body.weiss_nicht else text)

    @app.post("/api/sitzung/ende")
    async def sitzung_ende(request: Request):
        """Back to the map: the conversation ends like after a pause (Lernstand, course moves on)."""
        sess = _session(request)
        if sess is not None and sess.modus != "DEMO":
            app.state.sessions.drop(sess.sid)
        resp = JSONResponse({"ok": True})
        resp.delete_cookie(COOKIE, path=s.base_path + "/")
        return resp

    @app.post("/api/start")
    async def start(request: Request, body: StartIn | None = None):
        wahl = body or StartIn()
        sess = _session(request) or app.state.sessions.create()
        if _zeit_um(sess):
            resp = _ende()
            _set_cookie(resp, sess)
            return resp
        async with sess.lock:
            sess.last_tick = time.time()  # time between page loads is not counted
            if not sess.display and sess.modus == "LERNEN":
                # The choice only counts before the greeting; a running conversation keeps its topic.
                pos = app.state.lehrplan.get()
                sess.frei = wahl.frei
                if wahl.station is not None and not wahl.frei and pos["aktiv"]:
                    k = karte(pos, app.state.katalog)
                    if wahl.etappe is not None and wahl.etappe != pos["klasse"]:
                        # a station of an earlier stage: one repetition, the journey stays where it is
                        frueher = next((e for e in k["frueher"] if e["klasse"] == wahl.etappe), None)
                        if frueher is None or not 0 <= wahl.station < len(frueher["stationen"]):
                            return JSONResponse({"fehler": "Diese Station gibt es gerade nicht."}, status_code=422)
                        app.state.lehrplan.wiederholen(wahl.station, klasse=wahl.etappe)
                    else:
                        station = next((x for x in k["stationen"] if x["nr"] == wahl.station and x["waehlbar"]), None)
                        if station is None:
                            return JSONResponse({"fehler": "Diese Station gibt es gerade nicht."}, status_code=422)
                        if station["status"] == "erledigt":
                            app.state.lehrplan.wiederholen(wahl.station)  # an old station: a repetition
                        elif pos["wiederholung"]:
                            app.state.lehrplan.wiederholen(None)  # back to the journey: the repetition ends
                if pos["aktiv"]:
                    app.state.lehrplan.angekommen_gesehen()
            if not sess.display:
                if _rate_limited(sess):
                    return JSONResponse({"fehler": "Einen Moment bitte."}, status_code=429)
                lines = await _ask_emily(sess, START_MESSAGE, vorfilter=False)
                reply = _remember_reply(sess, lines)
                if lines is FALLBACK_LINES["error"]:
                    # Not stored: the next reload tries the greeting again.
                    resp = JSONResponse({"verlauf": [{k: v for k, v in reply.items() if k != "ton"}], "ton": reply["ton"],
                                         "woerter": _woerter(sess)})
                    _set_cookie(resp, sess)
                    return resp
                sess.display.append({k: v for k, v in reply.items() if k != "ton"})
                resp = JSONResponse({"verlauf": sess.display, "ton": reply["ton"], "woerter": _woerter(sess)})
                _set_cookie(resp, sess)
                return resp
        resp = JSONResponse({"verlauf": sess.display, "woerter": _woerter(sess)})
        _set_cookie(resp, sess)
        return resp

    @app.post("/api/chat")
    async def chat(body: ChatIn, request: Request):
        sess = _session(request)
        if sess is None:
            return JSONResponse({"fehler": "Bitte die Seite neu laden."}, status_code=409)
        text = body.text.strip()
        if not text:
            return JSONResponse({"fehler": "Die Nachricht ist leer."}, status_code=422)
        if len(text) > s.max_input_chars:
            return JSONResponse({"fehler": f"Höchstens {s.max_input_chars} Zeichen."}, status_code=422)
        async with sess.lock:
            _tick(sess)
            if _zeit_um(sess):
                return _ende(sess)
            if _rate_limited(sess):
                return JSONResponse({"fehler": "Einen Moment bitte."}, status_code=429)
            safe_text, reply = await _turn(sess, text)
        return {"zeilen": reply["zeilen"], "ton": reply["ton"], "gesendet": safe_text, "woerter": _woerter(sess)}

    async def _lies_audio(request: Request) -> tuple[bytes, str] | JSONResponse:
        """The recording with its type. Read with a hard cap, independent of the declared length."""
        chunks, size = [], 0
        async for chunk in request.stream():
            size += len(chunk)
            if size > s.max_audio_bytes:
                return JSONResponse({"fehler": SPEECH_ERRORS["groesse"][1]}, status_code=413)
            chunks.append(chunk)
        return b"".join(chunks), request.headers.get("content-type", "").split(";")[0].strip().lower()

    @app.post(KARTE_AUDIO_PATH)
    async def karte_sprache(request: Request):
        """The child says on the map where to go. Only speech recognition, no Claude: the answer is matched
        against "weiter", a number, a station title or free practice; the reply is a fixed sentence."""
        gelesen = await _lies_audio(request)
        if isinstance(gelesen, JSONResponse):
            return gelesen
        audio, ctype = gelesen
        if _restminuten() == 0:
            return JSONResponse({"ende": True, "fehler": ENDE_TEXT}, status_code=403)
        if app.state.karte_lock.locked():
            return JSONResponse({"fehler": "Einen Moment bitte."}, status_code=429)
        async with app.state.karte_lock:
            try:
                tr = await app.state.speech.transcribe(audio, ctype, app.state.config.get().get("stt_modell"))
            except SpeechError as e:
                code, msg = SPEECH_ERRORS.get(e.kind, SPEECH_ERRORS["nicht_bereit"])
                return JSONResponse({"fehler": msg}, status_code=code)
            finally:
                del audio  # audio is gone after recognition
        if tr.sekunden > s.max_audio_seconds:
            return JSONResponse({"fehler": SPEECH_ERRORS["dauer"][1]}, status_code=413)
        text = tr.text.strip()[:s.max_input_chars]
        if not text:
            return JSONResponse({"fehler": "Ich habe nichts gehört. Halte die Taste beim Sprechen gedrückt."},
                                status_code=422)
        satz, wahl = karte_wahl(text, karte(app.state.lehrplan.get(), app.state.katalog))
        log.info("karte_sprache stt_ms=%d satz=%s", tr.ms, satz)  # never the words themselves
        sperre = app.state.config.get().get("sperrliste") or []
        return {"gehoert": filter_text(text, sperre), "satz": satz, "wahl": wahl,
                "zeilen": [{"lang": lang, "text": t} for lang, t in KARTE_SAETZE[satz]]}

    @app.get("/api/karte/ton/{satz}/{n}")
    async def karte_ton(satz: str, n: int):
        """Speech for line n of a fixed map sentence, in the figure's voice. Made once, then kept in memory."""
        zeilen = KARTE_SAETZE.get(satz)
        if zeilen is None or not 0 <= n < len(zeilen):
            return JSONResponse({"fehler": "Nicht gefunden."}, status_code=404)
        stimme = "m" if app.state.charakter.get().get("geschlecht") == "junge" else "w"
        key = (satz, n, stimme)
        wav = app.state.karte_toene.get(key)
        if wav is None:
            try:
                wav = await app.state.speech.speak(*zeilen[n], stimme=stimme)
            except SpeechError:
                return JSONResponse({"fehler": "Die Sprachausgabe ist gerade nicht bereit."}, status_code=503)
            app.state.karte_toene[key] = wav
        return Response(wav, media_type="audio/wav")

    @app.post(AUDIO_PATH)
    async def sprache(request: Request):
        sess = _session(request)
        if sess is None:
            return JSONResponse({"fehler": "Bitte die Seite neu laden."}, status_code=409)
        gelesen = await _lies_audio(request)
        if isinstance(gelesen, JSONResponse):
            return gelesen
        audio, ctype = gelesen
        async with sess.lock:
            _tick(sess)
            if _zeit_um(sess):
                return _ende(sess)
            if _rate_limited(sess):
                return JSONResponse({"fehler": "Einen Moment bitte."}, status_code=429)
            try:
                tr = await app.state.speech.transcribe(audio, ctype, app.state.config.get().get("stt_modell"),
                                                       kontext=_stt_kontext(sess))
            except SpeechError as e:
                code, msg = SPEECH_ERRORS.get(e.kind, SPEECH_ERRORS["nicht_bereit"])
                return JSONResponse({"fehler": msg}, status_code=code)
            finally:
                del audio  # audio is gone after recognition
            if tr.sekunden > s.max_audio_seconds:
                return JSONResponse({"fehler": SPEECH_ERRORS["dauer"][1]}, status_code=413)
            text = tr.text.strip()
            if not text:
                sess.last_message = 0.0  # nothing was sent to Emily
                return JSONResponse({"fehler": "Ich habe nichts gehört. Halte die Taste beim Sprechen gedrückt."}, status_code=422)
            if len(text) > s.max_input_chars:
                return JSONResponse({"fehler": "Das war zu lang. Sag es bitte kürzer."}, status_code=422)
            t0 = time.perf_counter()
            safe_text, reply = await _turn(sess, text, gesprochen=True)
        log.info("voice stt_ms=%d audio_s=%.1f lang=%s turn_ms=%d", tr.ms, tr.sekunden, tr.sprache,
                 (time.perf_counter() - t0) * 1000)
        return {"zeilen": reply["zeilen"], "ton": reply["ton"], "gesendet": safe_text, "woerter": _woerter(sess)}

    @app.get("/api/ton/{reply_id}/{n}")
    async def ton(reply_id: int, n: int, request: Request):
        """Speech for line n of the figure's latest reply. Only the figure's own lines can be spoken.
        A boy character speaks with the male voices, a girl character with the female ones."""
        sess = _session(request)
        if sess is None or reply_id != sess.reply_id or not 0 <= n < len(sess.reply_lines):
            return JSONResponse({"fehler": "Nicht gefunden."}, status_code=404)
        line = sess.reply_lines[n]
        segs = line.segments()
        t0 = time.perf_counter()
        speech = app.state.speech
        stimme = "m" if app.state.charakter.get().get("geschlecht") == "junge" else "w"
        try:
            if len(segs) == 1:
                wav = await speech.speak(*segs[0], stimme=stimme)
            else:
                # DE line with «english» words: each piece with its own voice, joined into one WAV.
                parts = await asyncio.gather(*(speech.speak(lang, text, stimme=stimme) for lang, text in segs))
                try:
                    wav = join_wavs(list(parts))
                except ValueError:
                    wav = await speech.speak(line.lang, " ".join(t for _, t in segs), stimme=stimme)
        except SpeechError:
            return JSONResponse({"fehler": "Die Sprachausgabe ist gerade nicht bereit."}, status_code=503)
        log.info("tts n=%d lang=%s teile=%d ms=%d", n, line.lang, len(segs), (time.perf_counter() - t0) * 1000)
        return Response(wav, media_type="audio/wav")

    from .eltern import register_eltern

    register_eltern(app, s, set_child_cookie=_set_cookie, usage_today=lambda: app.state.usage.seconds_today(),
                    limit_today=_limit_today)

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
        if scope["type"] == "http" and path in ("", "/", prefix):
            resp = RedirectResponse(prefix + "/", status_code=302)
        else:
            resp = JSONResponse({"fehler": "Nicht gefunden."}, status_code=404)
        await resp(scope, receive, send)

    return outer


app = with_prefix(create_app(replace(load_settings(), base_path=BASE_PATH)))
