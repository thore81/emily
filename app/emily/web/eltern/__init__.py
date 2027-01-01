"""Parents' area: everything behind the parents' PIN, one module per part of the page."""
from __future__ import annotations

from fastapi import APIRouter

from . import einstellungen, figur, kinder, lernweg, schulstoff, sicherung, uebersicht, woerter, wortlisten, zugang

router = APIRouter()
for _modul in (zugang, uebersicht, kinder, wortlisten, lernweg, woerter, schulstoff, figur, einstellungen, sicherung):
    router.include_router(_modul.router)
