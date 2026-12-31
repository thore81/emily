"""The transcript of a conversation for the child itself: a PDF with the quiet corrections, made on request.

Nothing is stored on the server; the conversation stays in memory until the child leaves the closing page or the
session times out. A protective conversation (prompt section 7) never gets into the file, because the worry may
concern the family: the transcript ends before it, without a word about it.
"""
from __future__ import annotations

import asyncio

from ..blatt import mitschrift_blatt
from ..kontext import Kontext
from ..profile import Profil
from .sitzungen import Session

WARTEN_SEKUNDEN = 10  # for corrections of the last sentences that are still running


def eintraege(sess: Session) -> list[dict]:
    """What may stand in the transcript: everything before the first protective moment."""
    return sess.display if sess.schutz_ab is None else sess.display[:sess.schutz_ab]


def vorhanden(sess: Session | None) -> bool:
    """Is there something to keep? A greeting alone is no conversation."""
    return sess is not None and any(e["wer"] == "kind" for e in eintraege(sess))


async def pdf(k: Kontext, p: Profil, sess: Session) -> bytes:
    if sess.korrektur_tasks:
        await asyncio.wait(sess.korrektur_tasks.values(), timeout=WARTEN_SEKUNDEN)
    daten = mitschrift_blatt(eintraege(sess), p.charakter.get()["name"], k.uhr.heute())
    if not sess.demo and not sess.mitschrift_gezaehlt:  # once per conversation, however often it is saved
        sess.mitschrift_gezaehlt = True
        p.nachbereitung.add("mitschrift")
    return daten
