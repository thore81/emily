"""Conversation sessions of the child page, in memory only (never on disk)."""
from __future__ import annotations

import asyncio
import secrets
from collections.abc import Callable
from dataclasses import dataclass, field

from ..parser import Line


@dataclass
class Session:
    sid: str
    profil: str  # id of the child (emily.profile)
    modus: str = "LERNEN"
    started: float = 0.0
    last_active: float = 0.0
    last_message: float = 0.0
    last_tick: float = 0.0
    turns_since_exercise: int = 0  # child turns since the last exercise (or exercise hint)
    exercises_given: int = 0
    exercise_scored: bool = True  # result of the last exercise already counted
    schutz_folge: bool = False  # a protective answer was given in this session (prompt section 7)
    # What the last exercise practised ({art, inhalt, quelle, de}); None: it cannot be told (uebung.gewaehlt).
    uebung_ziel: dict | None = None
    geuebt: set = field(default_factory=set)  # repetition keys practised in this session
    # Wrong items by key: from which exercise number on they come again ("ab"), and as what ("ziel"; None: done).
    nochmal: dict[str, dict] = field(default_factory=dict)
    child_turns: int = 0
    seconds: float = 0.0  # counted usage of this session (for dauer_min in the Lernstand)
    finalized: bool = False  # Lernstand written (or not needed)
    history: list[dict] = field(default_factory=list)  # API messages (text only, no thinking blocks)
    reply_id: int = 0  # id of Emily's latest reply; only its lines can be spoken
    reply_lines: list[Line] = field(default_factory=list)
    display: list[dict] = field(default_factory=list)  # what the browser shows after a reload
    woerter: list[dict] = field(default_factory=list)  # new words of this session ({en, de}), memory only
    frei: bool = False  # free practice chosen on the map: no course, the course does not move on
    einordnung: bool = False  # station 0 chosen on the map: placement of the level, the course does not move on
    schulwoerter: tuple[list, list] | None = None  # the whole school list and its part in the prompt (lernstoff_prompt)
    vokabelbuch_n: int = 0  # exercises with words from the child's Vokabelbuch in this session
    korrekturen: list[dict] = field(default_factory=list)  # errors found so far (sprachstand.py), memory only
    korrektur_tasks: dict[int, asyncio.Task] = field(default_factory=dict)  # by number of the child's turn
    ohne_abgleich: set[int] = field(default_factory=set)  # entries of display that prove no own word (wortabgleich.py)
    abgeglichen: set[int] = field(default_factory=set)  # entries of display already compared with the lists
    korrektur_gemerkt: int = 0  # patterns that went into spaced repetition in this session
    schutz_ab: int | None = None  # from this entry of display on nothing may leave the session (mitschrift.py)
    beendet: bool = False  # the child left the conversation; only the closing page still uses the session
    mitschrift_gezaehlt: bool = False  # the transcript was saved and counted for the parents
    saetze: list[dict] | None = None  # own sentences to improve after the conversation (saetze.py), memory only
    saetze_versuche: int = 0  # calls for them
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)

    @property
    def demo(self) -> bool:
        return self.modus == "DEMO"


class SessionStore:
    """Open sessions by id. A session without a sign of life for idle_minutes ends; on_end gets every session that
    ends (it writes the Lernstand)."""

    def __init__(self, idle_minutes: int, jetzt: Callable[[], float],
                 on_end: Callable[[Session], None] | None = None):
        self.idle = idle_minutes * 60
        self.jetzt = jetzt
        self._s: dict[str, Session] = {}
        self.on_end = on_end

    def _end(self, sess: Session | None) -> None:
        if sess is not None and self.on_end is not None:
            self.on_end(sess)

    def get(self, sid: str | None) -> Session | None:
        self.cleanup()
        s = self._s.get(sid or "")
        if s:
            s.last_active = self.jetzt()
        return s

    def create(self, profil: str, modus: str = "LERNEN") -> Session:
        t = self.jetzt()
        s = Session(secrets.token_urlsafe(32), profil=profil, modus=modus, started=t, last_active=t, last_tick=t)
        self._s[s.sid] = s
        return s

    def offen(self) -> list[Session]:
        return list(self._s.values())

    def drop(self, sid: str | None) -> None:
        self._end(self._s.pop(sid or "", None))

    def drop_profil(self, profil: str) -> None:
        """End every session of one child (its data was replaced or deleted)."""
        for sid in [k for k, v in self._s.items() if v.profil == profil]:
            self._end(self._s.pop(sid))

    def verwerfe_profil(self, profil: str) -> None:
        """End every session of one child without a Lernstand (its data is deleted or replaced right now)."""
        for sid in [k for k, v in self._s.items() if v.profil == profil]:
            self._s.pop(sid).finalized = True

    def drop_all(self) -> None:
        for sess in list(self._s.values()):
            self._end(sess)
        self._s.clear()

    def cleanup(self) -> None:
        now = self.jetzt()
        for sid in [k for k, v in self._s.items() if now - v.last_active > self.idle]:
            self._end(self._s.pop(sid))  # history is discarded with the session
