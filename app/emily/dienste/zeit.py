"""Daily time limit per child: counted on the server, per day (Europe/Berlin). DEMO and the Vokabelbuch (with the
Vokabel-Abfrage) never count."""
from __future__ import annotations

from ..kontext import Kontext
from ..profile import Profil
from .sitzungen import Session

MAX_TICK_SECONDS = 60  # a gap longer than this between signs of life counts as at most one minute
ENDE_TEXT = "Die Zeit für heute ist um."


def limit_heute(k: Kontext, p: Profil) -> int | None:
    """Daily limit in minutes, or None if the parents allowed an exception for today."""
    cfg = p.einstellungen.get()
    if cfg.get("ausnahme_datum") == k.uhr.heute().isoformat():
        return None
    try:
        return max(1, min(30, int(cfg.get("tageslimit_min") or k.settings.default_daily_minutes)))
    except (TypeError, ValueError):
        return k.settings.default_daily_minutes


def restminuten(k: Kontext, p: Profil, sess: Session | None = None) -> int | None:
    """Minutes left today (rounded up), None without a limit (exception, DEMO)."""
    if sess is not None and sess.demo:
        return None
    limit = limit_heute(k, p)
    if limit is None:
        return None
    left = limit * 60 - p.usage.seconds_today()
    return max(0, int((left + 59) // 60))


def zeit_um(k: Kontext, p: Profil, sess: Session | None = None) -> bool:
    return restminuten(k, p, sess) == 0


def nachtrag(p: Profil, sess: Session, pause: float, gesprochen: float) -> None:
    """The page sends no sign of life while the child speaks: a long recording counts in full, not only up to
    MAX_TICK_SECONDS. ``pause``: seconds since the last sign of life, before tick()."""
    if not sess.demo:
        mehr = min(max(0.0, pause - MAX_TICK_SECONDS), gesprochen)
        p.usage.add(mehr)
        sess.seconds += mehr


def tick(k: Kontext, p: Profil, sess: Session) -> None:
    """Count usage time of a conversation session (also for its Lernstand)."""
    jetzt = k.uhr.jetzt()
    if not sess.demo:
        delta = min(jetzt - sess.last_tick, MAX_TICK_SECONDS)
        p.usage.add(delta)
        sess.seconds += delta
    sess.last_tick = jetzt
