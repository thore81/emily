"""The optional PIN of a child: keeps brothers and sisters out of each other's area.

The child cookie only holds the child's id, which the page shows to everybody. A child with a PIN is therefore
open only to a browser that holds a random key, given out after the right PIN. The keys and the lock after
wrong tries live in memory: a restart asks for the PIN again. The PIN itself is stored as a scrypt hash
(emily.store.KinderPinStore).
"""
from __future__ import annotations

import asyncio
import secrets
from collections.abc import Callable

from ..kontext import Fehler
from ..pin import hash_pin, verify_pin
from ..profile import Profil

MAX_FEHLER = 5
SPERRE_SEKUNDEN = 120
GUELTIG_SEKUNDEN = 30 * 60  # without any request; the page itself closes after 10 minutes without input (app.js)
FALSCH = "Das war nicht die richtige PIN. Versuch es noch einmal."
GESPERRT = "Das waren zu viele Versuche. Warte bitte 2 Minuten, dann geht es weiter."


class KinderZugang:
    def __init__(self, jetzt: Callable[[], float]):
        self.jetzt = jetzt
        self._schluessel: dict[str, tuple[str, float]] = {}  # key -> (child, expiry)
        self._fehler: dict[str, int] = {}
        self._gesperrt_bis: dict[str, float] = {}
        self._lock = asyncio.Lock()  # one check at a time: parallel tries cannot get past the counter

    # ---- keys ----

    def oeffne(self, pid: str) -> str:
        now = self.jetzt()
        self._schluessel = {s: x for s, x in self._schluessel.items() if x[1] > now}
        neu = secrets.token_urlsafe(32)
        self._schluessel[neu] = (pid, now + GUELTIG_SEKUNDEN)
        return neu

    def offen(self, schluessel: str | None, pid: str) -> bool:
        x = self._schluessel.get(schluessel or "")
        now = self.jetzt()
        if x is None or x[0] != pid or x[1] <= now:
            return False
        self._schluessel[schluessel or ""] = (pid, now + GUELTIG_SEKUNDEN)
        return True

    def schliesse(self, schluessel: str | None) -> None:
        self._schluessel.pop(schluessel or "", None)

    def schliesse_alle(self, pid: str) -> None:
        self._schluessel = {s: x for s, x in self._schluessel.items() if x[0] != pid}

    # ---- PIN ----

    async def _pruefe(self, p: Profil, pin: str | None) -> None:
        stored = p.pin.hash()
        if not stored:
            return
        if self._gesperrt_bis.get(p.id, 0.0) > self.jetzt():
            raise Fehler(429, GESPERRT, pin=True)
        if pin is None:
            raise Fehler(403, "Bitte gib deine PIN ein.", pin=True)
        if await asyncio.to_thread(verify_pin, pin, stored):  # scrypt is slow on purpose
            self._fehler.pop(p.id, None)
            return
        self._fehler[p.id] = self._fehler.get(p.id, 0) + 1
        if self._fehler[p.id] >= MAX_FEHLER:
            del self._fehler[p.id]
            self._gesperrt_bis[p.id] = self.jetzt() + SPERRE_SEKUNDEN
            raise Fehler(429, GESPERRT, pin=True)
        raise Fehler(403, FALSCH, pin=True)

    async def pruefe(self, p: Profil, pin: str | None) -> None:
        """Raises Fehler unless the child has no PIN or this is the right one."""
        async with self._lock:
            await self._pruefe(p, pin)

    async def setze(self, p: Profil, alt: str | None, neu: str | None) -> None:
        """A new PIN, or none. With a PIN only together with the old one. All open browsers are closed."""
        async with self._lock:
            await self._pruefe(p, alt)
            if neu is None:
                p.pin.loeschen()
            else:
                p.pin.save(await asyncio.to_thread(hash_pin, neu))
            self.schliesse_alle(p.id)

    def zuruecksetzen(self, p: Profil) -> None:
        """The parents open the area again (PIN forgotten)."""
        p.pin.loeschen()
        self.schliesse_alle(p.id)
        self._fehler.pop(p.id, None)
        self._gesperrt_bis.pop(p.id, None)
