"""Everything the app shares between requests, in one typed object (app.state.kontext).

The web layer (emily.web) reads it through emily.web.abhaengig; the services (emily.dienste) get it passed in.
Tests replace single parts (llm, speech, hole_lehrplan) directly on this object.
"""
from __future__ import annotations

import asyncio
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import TYPE_CHECKING, Any

from .config import Settings
from .lehrplan import Katalog
from .llm import LLMClient, PromptBuilder
from .profile import Profil, ProfilVerwaltung
from .speech import SpeechClient
from .store import ApiKeyStore, PinStore, SettingsStore
from .wortlisten import Wortlisten

if TYPE_CHECKING:
    from .dienste.abfrage import AbfrageRunden
    from .dienste.kinderzugang import KinderZugang
    from .dienste.sitzungen import SessionStore
    from .dienste.sprache import TonSpeicher


class Fehler(Exception):
    """An answer for the browser that is not a success: {"fehler": text, ...extra} with an HTTP status.

    Raised anywhere below a route; emily.main turns it into the JSON response.
    """

    def __init__(self, status: int, text: str, **extra: Any):
        super().__init__(text)
        self.status = status
        self.text = text
        self.extra = extra


class Uhr:
    """Time source of the app (the Lernsimulation replaces it with a simulated clock)."""

    def __init__(self, settings: Settings):
        self.tz = settings.tz

    def jetzt(self) -> float:
        return time.time()

    def heute(self) -> date:
        return datetime.now(self.tz).date()


@dataclass
class ElternZugang:
    """Parents' logins (token -> expiry) and the lock after too many wrong tries (shared by login, PIN change and
    recovery code). In memory only: a restart logs everybody out."""
    sitzungen: dict[str, float] = field(default_factory=dict)
    fehlversuche: int = 0
    gesperrt_bis: float = 0.0
    modellabfragen: list[float] = field(default_factory=list)  # times of model list requests (rate limit)
    pin_lock: asyncio.Lock = field(default_factory=asyncio.Lock)


@dataclass
class Kontext:
    settings: Settings
    uhr: Uhr
    speech: SpeechClient
    prompt: PromptBuilder
    llm: LLMClient | None
    llm_managed: bool  # only a client created by the app may be replaced when the parents enter a new key
    config: SettingsStore  # family settings
    api_key: ApiKeyStore  # Claude
    openai_key: ApiKeyStore
    pins: PinStore
    katalog: Katalog
    wortlisten: Wortlisten  # level lists A1 to C2 of the family
    kinder: ProfilVerwaltung
    kinder_zugang: KinderZugang
    sessions: SessionStore
    abfragen: AbfrageRunden
    toene: TonSpeicher
    eltern: ElternZugang = field(default_factory=ElternZugang)
    # One speech recognition at a time for the short answers (map, Vokabelbuch, Vokabel-Abfrage).
    erkennung: asyncio.Lock = field(default_factory=asyncio.Lock)
    background: set = field(default_factory=set)
    hole_lehrplan: Callable[[str], dict | str] | None = None

    def sperrliste(self) -> list[str]:
        return self.config.get().get("sperrliste") or []

    def setze_katalog(self, katalog: Katalog) -> None:
        self.katalog = katalog
        self.kinder.setze_katalog(katalog)

    def profil(self, pid: str | None) -> Profil | None:
        return self.kinder.hole(pid)
