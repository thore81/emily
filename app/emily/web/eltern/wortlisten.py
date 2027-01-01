"""Level lists A1 to C2 of the family: look, search, change, upload and download word files.

The rules are in emily.wortlisten; here is only HTTP. A file is sent twice: first for the preview, then to take it
over. It is read and checked both times, so the browser cannot change anything in between.
"""
from __future__ import annotations

import base64
import binascii

from fastapi import APIRouter, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field

from ...kontext import Fehler
from ...wortlisten import (
    OHNE_STUFE,
    QUELLEN,
    STUFEN,
    WORTART_NAME,
    DateiFehler,
    Gelesen,
    als_csv,
    lies_csv,
    pruefe_eintrag,
)
from ..abhaengig import kontext
from .zugang import ELTERN

router = APIRouter(dependencies=ELTERN)

SEITE = 100  # entries sent at once
OHNE = "ohne"  # entries without a level, in addresses
STUFE_RE = "^(" + "|".join((*STUFEN, OHNE)) + ")$"
ZUSTAND = {"aktiv": "aktiv", "ohne_bedeutung": "Bedeutung fehlt", "aus": "abgeschaltet", "gesperrt": "gesperrt"}
ZUSTAND_RE = "^(" + "|".join(ZUSTAND) + ")$"
SORTIERT_RE = "^(wort|wortart|de|stufe|thema|zustand)$"
_UMLAUTE = str.maketrans({"ä": "a", "ö": "o", "ü": "u", "ß": "ss", "é": "e"})
ZEIGEN = 200  # rows of each kind in a preview; the numbers are always complete


class DateiIn(BaseModel):
    """A word file as base64 (the parents' area accepts JSON only)."""
    model_config = ConfigDict(extra="forbid")
    daten: str = Field(max_length=1_500_000)
    uebernehmen: bool = False
    stufe: str | None = Field(default=None, pattern=STUFE_RE)  # for new words without a level of their own


class EintragIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    wort: str = Field(min_length=1, max_length=200)
    wortart: str = Field(default="", max_length=40)
    stufe: str = Field(default="", max_length=20)
    de: str = Field(default="", max_length=200)
    thema: str = Field(default="", max_length=200)
    aus: bool = False
    frei: bool = False  # the parents release a locked word


class SchluesselIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    wort: str = Field(min_length=1, max_length=60)
    wortart: str = Field(min_length=1, max_length=40)


def datei_lesen(daten: str, sperrliste: list[str]) -> Gelesen:
    try:
        return lies_csv(base64.b64decode(daten, validate=True), sperrliste)
    except (binascii.Error, ValueError):
        raise Fehler(422, "Die Datei ist nicht lesbar.") from None
    except DateiFehler as e:
        raise Fehler(422, str(e)) from None


def gekuerzt(bericht: dict, listen: tuple[str, ...]) -> dict:
    """A report for the browser: the full numbers, and the first rows of each list."""
    return {**bericht, **{x: bericht[x][:ZEIGEN] for x in listen}, "anzahl": {x: len(bericht[x]) for x in listen}}


BERICHT = ("neu", "geaendert", "abgeschaltet", "fehler", "hinweise")


@router.get("/api/eltern/wortlisten")
async def uebersicht(request: Request):
    w = kontext(request).wortlisten
    zahlen: dict[str, dict] = {
        s: {"stufe": s or OHNE, "name": s or OHNE_STUFE, "gesamt": 0, "aktiv": 0, "ohne_bedeutung": 0, "aus": 0,
            "gesperrt": 0} for s in (*STUFEN, "")}
    for e in w.alle():
        z = zahlen[e["stufe"]]
        z["gesamt"] += 1
        z[e["zustand"]] += 1
    geladen = w.quellen_stand()
    return {"stufen": list(zahlen.values()),
            "quellen": [{"id": q, **{x: info[x] for x in ("name", "version", "stufen", "lizenz")},
                         "geladen": geladen.get(q)} for q, info in QUELLEN.items()]}


def _sortiere(liste: list[dict], spalte: str, absteigend: bool) -> list[dict]:
    """By what the page shows in this column; equal values by word, empty ones always last."""
    namen = {"wortart": WORTART_NAME, "zustand": ZUSTAND}.get(spalte, {})

    def wert(e: dict) -> str:
        return namen.get(e[spalte], e[spalte]).lower().translate(_UMLAUTE).lstrip("'’(„-")
    nach_wort = sorted(liste, key=lambda e: e["wort"].lower().lstrip("'’"), reverse=absteigend and spalte == "wort")
    if spalte == "wort":
        return nach_wort
    return (sorted((e for e in nach_wort if wert(e)), key=wert, reverse=absteigend)
            + [e for e in nach_wort if not wert(e)])


@router.get("/api/eltern/wortlisten/eintraege")
async def eintraege(request: Request, stufe: str | None = Query(default=None, pattern=STUFE_RE),
                    suche: str = Query(default="", max_length=60), ab: int = Query(default=0, ge=0, le=100_000),
                    zustand: str | None = Query(default=None, pattern=ZUSTAND_RE),
                    sortiert: str = Query(default="stufe", pattern=SORTIERT_RE), absteigend: bool = False):
    """One page of a level, or of everything that matches the search (English, German or topic) and the state. The
    whole list is sorted, not only the page."""
    s = " ".join(suche.lower().split())
    liste = [e for e in kontext(request).wortlisten.alle()
             if (stufe is None or e["stufe"] == ("" if stufe == OHNE else stufe))
             and (zustand is None or e["zustand"] == zustand)
             and (not s or any(s in e[x].lower() for x in ("wort", "de", "thema")))]
    if sortiert != "stufe" or absteigend:  # the lists are kept by level and word
        liste = _sortiere(liste, sortiert, absteigend)
    return {"gesamt": len(liste), "ab": ab, "eintraege": liste[ab:ab + SEITE]}


@router.post("/api/eltern/wortlisten/eintrag")
async def eintrag(body: EintragIn, request: Request):
    """Add or change one word, switch it off or release it. Empty fields keep what is known."""
    k = kontext(request)
    aktion = "aus" if body.aus else "frei" if body.frei else "neu"
    e = pruefe_eintrag({**body.model_dump(exclude={"aus", "frei"}), "aktion": aktion}, k.sperrliste())
    if isinstance(e, str):
        raise Fehler(422, e)
    bericht = _uebernehmen(k, Gelesen(eintraege=[{"zeile": 1, **e}]), None)
    if bericht["fehler"]:
        raise Fehler(422, bericht["fehler"][0]["text"])
    return {"ok": True, "hinweis": " ".join(x["text"] for x in bericht["hinweise"])}


@router.post("/api/eltern/wortlisten/zuruecksetzen")
async def zuruecksetzen(body: SchluesselIn, request: Request):
    """Drop the parents' entry: the loaded source counts again, a word of their own is gone."""
    if not kontext(request).wortlisten.zuruecksetzen(body.wort, body.wortart):
        raise Fehler(404, "Diesen eigenen Eintrag gibt es nicht.")
    return {"ok": True}


def _uebernehmen(k, gelesen: Gelesen, stufe: str | None) -> dict:
    try:
        return k.wortlisten.uebernehmen(gelesen, stufe)
    except DateiFehler as e:
        raise Fehler(422, str(e)) from None


@router.post("/api/eltern/wortlisten/datei")
async def datei(body: DateiIn, request: Request):
    """Preview of a word file, or take it over."""
    k = kontext(request)
    gelesen = datei_lesen(body.daten, k.sperrliste())
    stufe = None if body.stufe == OHNE else body.stufe
    bericht = _uebernehmen(k, gelesen, stufe) if body.uebernehmen else k.wortlisten.vorschau(gelesen, stufe)
    return {"uebernommen": body.uebernehmen, **gekuerzt(bericht, BERICHT)}


@router.get("/api/eltern/wortlisten/datei")
async def herunterladen(request: Request, stufe: str | None = Query(default=None, pattern=STUFE_RE)):
    """One level or everything as a word file (with a byte order mark, so Excel reads the umlauts)."""
    liste = [{**e, "aus": e["zustand"] == "aus"} for e in kontext(request).wortlisten.alle()
             if stufe is None or e["stufe"] == ("" if stufe == OHNE else stufe)]
    name = f"emily-wortliste-{stufe or 'alle'}.csv"
    return Response(("\ufeff" + als_csv(liste)).encode(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{name}"', "Cache-Control": "no-store"})
