"""Words of one child: one table from the learning memory (Vokabelbuch, Schulstoff, exercises, Vokabel-Abfrage and
the new words the figure noticed share one state)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from ...dienste import listen
from ...dienste.bericht import neue_woerter
from ...kontext import Fehler
from ...privacy import filter_text
from ...profile import Profil
from ...store import SITZT_AB
from ..abhaengig import kontext
from .modelle import VokabelElternIn
from .zugang import ELTERN, kind_fuer_eltern

router = APIRouter(dependencies=ELTERN)


def woerter_antwort(p: Profil) -> dict:
    """All words of the memory; Schulstoff words not practised yet are listed too. "verstanden": what the figure
    last noticed about a new word in a conversation (ja, teilweise, nein), if it did."""
    woerter = p.wiederholung.woerter()
    bekannt = {w["en"].lower() for w in woerter}
    vokabeln = p.lernstoff.get().get("vokabeln", [])
    schulstoff = {v["en"].lower() for v in vokabeln}
    gemerkt = neue_woerter(p.lernstand.get())
    for w in woerter:
        w["schulstoff"] = w["en"].lower() in schulstoff
        w["verstanden"] = (gemerkt.get(w["en"].lower()) or {}).get("verstanden")
    noch_nicht = [{"en": v["en"], "de": v.get("de", ""), "box": 0, "sitzt": False, "buch": False,
                   "richtig": 0, "falsch": 0, "faellig": False, "zuletzt": None, "schulstoff": True,
                   "verstanden": None}
                  for v in vokabeln if v["en"].lower() not in bekannt]
    return {"woerter": woerter + noch_nicht, "sitzt_ab": SITZT_AB}


@router.get("/api/eltern/woerter")
async def woerter(request: Request, p: Profil = Depends(kind_fuer_eltern)):
    return {**woerter_antwort(p), "listen": listen.stand(kontext(request), p)}


@router.post("/api/eltern/woerter/aufnehmen")
async def woerter_aufnehmen(body: VokabelElternIn, request: Request, p: Profil = Depends(kind_fuer_eltern)):
    """Put a word in the child's Vokabelbuch: a new one (with meaning), a known one (its state stays), or a word
    that sits (practised again from the start)."""
    gd = p.wiederholung
    sperre = kontext(request).sperrliste()
    en, de = filter_text(body.en, sperre), filter_text(body.de or gd.bedeutung(body.en), sperre)
    if not de.strip() or "[privat]" in en or "[privat]" in de or not gd.buch_aufnehmen(en, de):
        raise Fehler(422, "Bitte das englische Wort und die deutsche Bedeutung eingeben.")
    return woerter_antwort(p)


@router.post("/api/eltern/woerter/aus-dem-buch")
async def woerter_aus_dem_buch(body: VokabelElternIn, p: Profil = Depends(kind_fuer_eltern)):
    """Take a word out of the Vokabelbuch; its state stays in the memory."""
    p.wiederholung.buch_entfernen(body.en, eltern=True)
    return woerter_antwort(p)


@router.post("/api/eltern/woerter/vergessen")
async def woerter_vergessen(body: VokabelElternIn, p: Profil = Depends(kind_fuer_eltern)):
    """Remove a word from the memory completely (it starts afresh if it comes again)."""
    p.wiederholung.vergessen("vokabel", body.en)
    return woerter_antwort(p)
