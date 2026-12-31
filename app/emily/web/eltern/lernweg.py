"""Lernweg of one child: the built-in course (school type, grade, block), progress, repetition, worksheets
per block, and updates of the course file (shared by the family)."""
from __future__ import annotations

import asyncio
import json
import logging
import re
import urllib.request
from datetime import date
from urllib.parse import quote

from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response

from ...bausteinblatt import BlattCache, auftrag, bereinige, schluessel
from ...blatt import baustein_blatt
from ...kontext import Fehler, Kontext
from ...lehrplan import Katalog, pruefe_katalog, sitzungen_fuer, speichere_update
from ...llm import LLMError, stoerung_text
from ...profile import Profil
from ..abhaengig import kontext
from .modelle import LehrplanIn, UpdateIn, WiederholungIn
from .zugang import ELTERN, kind_fuer_eltern

log = logging.getLogger("emily.eltern")
router = APIRouter(dependencies=ELTERN)

MAX_LEHRPLAN_BYTES = 1024 * 1024


def hole_lehrplan(url: str) -> dict | str:
    """Downloads a course file (https only, at most 1 MB) and checks it. Returns the cleaned data or an error."""
    if not url.startswith("https://"):
        return "Keine gültige Update-Adresse eingestellt."
    req = urllib.request.Request(url, headers={"User-Agent": "EMILY-Lehrplan-Update"})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:  # noqa: S310 (https checked above)
            roh = resp.read(MAX_LEHRPLAN_BYTES + 1)
    except Exception as e:  # network errors, HTTP errors
        log.warning("lehrplan_update type=%s", type(e).__name__)
        return "Die Lehrpläne konnten gerade nicht abgerufen werden."
    if len(roh) > MAX_LEHRPLAN_BYTES:
        return "Die Lehrplandatei ist zu groß."
    try:
        return pruefe_katalog(json.loads(roh.decode("utf-8")))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return "Die Lehrplandatei ist kein gültiges JSON."


def vergleiche_kataloge(alt: Katalog, neu: dict) -> list[str]:
    """Short summary of what changes, per grade."""
    out = []
    for kl in sorted(set(alt.klassen) | set(neu["klassen"])):
        a = {b["titel"]: b for b in alt.klassen.get(kl, [])}
        n = {b["titel"]: b for b in neu["klassen"].get(kl, [])}
        dazu = [t for t in n if t not in a]
        weg = [t for t in a if t not in n]
        geaendert = [t for t in n if t in a and n[t] != a[t]]
        teile = []
        if dazu:
            teile.append("neu: " + ", ".join(dazu))
        if weg:
            teile.append("entfällt: " + ", ".join(weg))
        if geaendert:
            teile.append(f"{len(geaendert)} überarbeitet")
        if teile:
            out.append(f"Klasse {kl}: " + "; ".join(teile))
    alt_sf, neu_sf = set(alt.schulformen), set(neu["schulformen"])
    if neu_sf - alt_sf:
        out.append("Neue Schulformen: " + ", ".join(neu["schulformen"][x]["name"] for x in sorted(neu_sf - alt_sf)))
    return out


def _feedback(k: Kontext) -> dict:
    s, kat = k.settings, k.katalog
    alter = (k.uhr.heute() - date.fromisoformat(kat.stand)).days
    titel = "Lehrpläne aktualisieren"
    text = (f"Die Lehrpläne in EMILY haben den Stand {kat.stand} (älter als 12 Monate). Bitte prüfen, ob es neue "
            "Lehrpläne gibt, und die Datei app/emily/lehrplaene.json aktualisieren.")
    url = f"{s.feedback_url}?title={quote(titel)}&body={quote(text)}" if s.feedback_url.startswith("https://") else ""
    mail = f"mailto:{s.feedback_mail}?subject={quote(titel)}&body={quote(text)}" if s.feedback_mail else ""
    return {"aktiv": alter > 365, "alter_tage": alter, "url": url, "mail": mail}


def lehrplan_antwort(k: Kontext, p: Profil) -> dict:
    kat = k.katalog
    cache = BlattCache(k.settings.data_dir).vorhanden()
    return {
        **p.lehrplan.get(),
        "stand": kat.stand, "quelle": kat.quelle, "hinweis": kat.hinweis,
        "update_moeglich": k.settings.lehrplan_url.startswith("https://"),
        "feedback": _feedback(k),
        "schulformen": {x: {"name": v["name"], "klassen": v["klassen"]} for x, v in kat.schulformen.items()},
        "klassen": {kl: [{"titel": b["titel"], "anlaesse": b["anlaesse"], "wortschatz": b["wortschatz"],
                          "bedeutungen": b.get("bedeutungen", {}), "grammatik": b["grammatik"],
                          "sitzungen": sitzungen_fuer(b), "blatt": schluessel(kl, b) in cache} for b in liste]
                    for kl, liste in kat.klassen.items()},
    }


@router.get("/api/eltern/lehrplan")
async def lehrplan_get(request: Request, p: Profil = Depends(kind_fuer_eltern)):
    return lehrplan_antwort(kontext(request), p)


@router.post("/api/eltern/lehrplan")
async def lehrplan_set(body: LehrplanIn, request: Request, p: Profil = Depends(kind_fuer_eltern)):
    k = kontext(request)
    kat = k.katalog
    sf = kat.schulformen.get(body.schulform)
    if sf is None or body.klasse not in sf["klassen"] or body.baustein >= len(kat.bausteine(body.klasse)):
        raise Fehler(422, "Diese Auswahl gibt es nicht.")
    p.lehrplan.setze(body.aktiv, body.schulform, body.klasse, body.baustein, body.schulklasse, body.vorsprung)
    return {"ok": True, **lehrplan_antwort(k, p)}


@router.post("/api/eltern/lehrplan/wiederholung")
async def lehrplan_wiederholung(body: WiederholungIn, request: Request, p: Profil = Depends(kind_fuer_eltern)):
    """Play an old block again; afterwards the course returns to the current block. None ends it."""
    try:
        p.lehrplan.wiederholen(body.baustein)
    except ValueError as e:
        raise Fehler(422, str(e)) from None
    return {"ok": True, **lehrplan_antwort(kontext(request), p)}


@router.get("/api/eltern/lehrplan/blatt")
async def lehrplan_blatt(request: Request, klasse: int, baustein: int, neu: int = 0,
                         p: Profil = Depends(kind_fuer_eltern)):
    """Worksheet (PDF) for one block: made once by Claude, then served from the data volume."""
    k = kontext(request)
    kat = k.katalog
    liste = kat.klassen.get(klasse)
    if not liste or not 0 <= baustein < len(liste):
        raise Fehler(404, "Diesen Baustein gibt es nicht.")
    b = liste[baustein]
    cache = BlattCache(k.settings.data_dir)
    key = schluessel(klasse, b)
    inhalt = None if neu else cache.get(key)
    if inhalt is None:
        llm = k.llm
        if llm is None or not hasattr(llm, "baustein_blatt"):
            raise Fehler(503, "Für neue Übungsblätter wird ein Sprachmodell gebraucht: "
                              "Einstellungen › Sprachmodell (API-Schlüssel).")
        sf = kat.schulformen.get(p.lehrplan.get()["schulform"]) or next(iter(kat.schulformen.values()))
        try:
            inhalt = bereinige(await llm.baustein_blatt(auftrag(klasse, sf, b)))
        except LLMError:
            inhalt = None
        if inhalt is None:
            raise Fehler(502, "Das Übungsblatt konnte nicht erstellt werden. "
                              + (stoerung_text(llm) or "Bitte noch einmal versuchen."))
        cache.save(key, inhalt)
    pdf = baustein_blatt(b["titel"], f"Englisch Klasse {klasse} · Baustein {baustein + 1}",
                         inhalt["vokabeln"], inhalt["grammatik"], k.uhr.heute())
    name = re.sub(r"[^a-z0-9]+", "-", b["titel"].lower().translate(str.maketrans("äöüß", "aous"))).strip("-")
    return Response(pdf, media_type="application/pdf", headers={
        "Content-Disposition": f'attachment; filename="uebungsblatt-k{klasse}-{baustein + 1}-{name[:40]}.pdf"'})


async def _hole(k: Kontext) -> dict:
    neu = await asyncio.to_thread(k.hole_lehrplan, k.settings.lehrplan_url)  # type: ignore[arg-type]
    if isinstance(neu, str):
        raise Fehler(502, neu)
    return neu


@router.get("/api/eltern/lehrplan/update")
async def lehrplan_update_pruefen(request: Request):
    """Looks for a newer course file in the repository. Nothing is changed here."""
    k = kontext(request)
    neu = await _hole(k)
    kat = k.katalog
    return {"stand_lokal": kat.stand, "stand_online": neu["stand"], "neuer": neu["stand"] > kat.stand,
            "aenderungen": vergleiche_kataloge(kat, neu) if neu["stand"] > kat.stand else []}


@router.post("/api/eltern/lehrplan/update")
async def lehrplan_update_uebernehmen(body: UpdateIn, request: Request, p: Profil = Depends(kind_fuer_eltern)):
    """Takes over the newer course file (downloaded again and checked). Progress stays, keyed by title."""
    k = kontext(request)
    neu = await _hole(k)
    if neu["stand"] != body.stand or neu["stand"] <= k.katalog.stand:
        raise Fehler(409, "Der Stand hat sich geändert. Bitte noch einmal suchen.")
    speichere_update(k.settings.data_dir, neu)
    k.setze_katalog(Katalog(neu, "aktualisiert"))
    log.info("lehrplan aktualisiert stand=%s", neu["stand"])
    return {"ok": True, **lehrplan_antwort(k, p)}
