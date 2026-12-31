"""Web layer: routes, request guard and helpers. The logic lives in emily.dienste and the domain modules."""
from __future__ import annotations

from fastapi import APIRouter

from . import abfrage, eltern, karte, kind, mein, saetze, seiten, sicher, vokabelbuch

router = APIRouter()
for _modul in (seiten, kind, mein, karte, vokabelbuch, abfrage, saetze, sicher, eltern):
    router.include_router(_modul.router)
