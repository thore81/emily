"""HTML pages: the child page, the parents' page and the information pages open to everyone (no PIN)."""
from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse

from .abhaengig import kontext

router = APIRouter()

SEITEN = {"/": "index.html", "/eltern": "eltern.html",
          # read-only information: safety rules, teaching methods, legal notes and credits
          "/regeln": "regeln.html", "/didaktik": "didaktik.html", "/impressum": "impressum.html",
          # for the child, in simple language
          "/sicher": "sicher.html"}


def _seite(datei: str):
    async def seite(request: Request):
        return FileResponse(kontext(request).settings.static_dir / datei)
    return seite


for _pfad, _datei in SEITEN.items():
    router.add_api_route(_pfad, _seite(_datei), methods=["GET"], include_in_schema=False)


@router.get("/healthz")
async def healthz():
    return {"ok": True}
