"""Vokabel-Abfrage on the child page (rules in emily.abfrage, rounds in emily.dienste.abfrage)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field

from .. import abfrage
from ..dienste import abfrage as runden
from ..dienste import listen
from ..dienste.sprache import stimme
from ..kontext import Fehler
from ..profile import Profil
from ..speech import SpeechError
from ..store import DEFAULT_CHARAKTER
from ..wortlisten import STUFEN, WORTARTEN
from .abhaengig import NICHT_BEREIT_TTS, erkenne_kurz, kind, kontext, lies_audio, sitzung

router = APIRouter(dependencies=[Depends(kind)])  # also the routes that only name the round

ABFRAGE_AUDIO_PATH = "/api/abfrage/antwort"  # the child's spoken answer, recognition only


class StartIn(BaseModel):
    """Without a level: the child's own words. With one: this level list, maybe one part of speech or topic."""
    model_config = ConfigDict(extra="forbid")
    stufe: str | None = Field(default=None, pattern="^(" + "|".join((*STUFEN, listen.ALLE)) + ")$")
    wortart: str = Field(default="", pattern="^(" + "|".join(WORTARTEN) + ")?$")
    thema: str = Field(default="", max_length=60)


class MerkenIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    en: str = Field(min_length=1, max_length=60)


class AbfrageTextIn(BaseModel):
    """A typed answer in the Vokabel-Abfrage, or "I don't know"."""
    model_config = ConfigDict(extra="forbid")
    text: str = Field(default="", max_length=60)
    weiss_nicht: bool = False


@router.get("/api/abfrage/auswahl")
async def abfrage_auswahl(request: Request, p: Profil = Depends(kind)):
    """The level lists this child may practise, and its words per level if the parents show them."""
    k = kontext(request)
    return {"stufen": listen.auswahl(k, p), "zaehler": listen.zaehler(k, p)}


@router.post("/api/abfrage/start")
async def abfrage_start(request: Request, body: StartIn | None = None, p: Profil = Depends(kind)):
    """A new round, random and mixed: words of the child, or of a level list."""
    k = kontext(request)
    sess = sitzung(request, p)
    demo = sess is not None and sess.demo
    rid, r = (runden.starte_liste(k, p, demo, body.stufe, body.wortart, body.thema) if body and body.stufe
              else runden.starte(k, p, demo))
    return {"id": rid, "anzahl": len(r.fragen), "einleitung": abfrage.EINLEITUNG, "frage": r.frage()}


@router.get("/api/abfrage/ton")
async def abfrage_ton(id: str, was: str, request: Request):
    """Speech of the round: the German word (German voice), the figure's answer and the end (English voice), the
    introduction (German). Only text of the round itself, never arbitrary text."""
    k = kontext(request)
    r = k.abfragen.hole(id, k.uhr.jetzt())
    if r is None:
        raise Fehler(404, "Diese Runde ist vorbei.")
    frage = r.frage()
    texte = {"einleitung": ("de", abfrage.EINLEITUNG), "frage": ("de", frage["de"]) if frage else None,
             "antwort": ("en", r.satz) if r.satz else None, "ende": ("en", abfrage.ENDE)}
    zeile = texte.get(was)
    if zeile is None:
        raise Fehler(404, "Nicht gefunden.")
    lang, text = zeile
    p = k.profil(r.profil)
    figur = p.charakter.get() if p is not None else DEFAULT_CHARAKTER
    try:
        wav = await k.toene.ton(k.speech, lang, text, stimme(figur))
    except SpeechError:
        raise Fehler(503, NICHT_BEREIT_TTS) from None
    return Response(wav, media_type="audio/wav")


@router.post(ABFRAGE_AUDIO_PATH)
async def abfrage_antwort(id: str, request: Request):
    """The child's spoken answer: English speech recognition with the round's words as a hint (all of them, so it
    does not lean towards the right one)."""
    k = kontext(request)
    audio, ctype = await lies_audio(request)
    r, p = runden.offen(k, id)
    text, _ms = await erkenne_kurz(k, audio, ctype, kontext_text="Words: " + ", ".join(r.woerter) + ".",
                                   sprache="en", leer=abfrage.NICHTS)
    if r.fertig:  # answered meanwhile on another device
        raise Fehler(404, "Diese Runde ist vorbei.")
    return runden.schritt(k, p, r, runden.bewerte(r, text), text)


@router.post("/api/abfrage/text")
async def abfrage_text(id: str, body: AbfrageTextIn, request: Request):
    """A typed answer, or "I don't know" (then the figure says the word)."""
    k = kontext(request)
    r, p = runden.offen(k, id)
    text = " ".join(body.text.split())
    if not body.weiss_nicht and not text:
        raise Fehler(422, "Schreib das englische Wort.")
    ergebnis = "weiss_nicht" if body.weiss_nicht else runden.bewerte(r, text)
    return runden.schritt(k, p, r, ergebnis, "" if body.weiss_nicht else text)


@router.post("/api/abfrage/merken")
async def abfrage_merken(id: str, body: MerkenIn, request: Request):
    """A tapped word goes into the child's Vokabelbuch (also after the round has ended)."""
    k = kontext(request)
    r = k.abfragen.hole(id, k.uhr.jetzt())
    p = k.profil(r.profil) if r is not None else None
    if r is None or p is None:
        raise Fehler(404, "Diese Runde ist vorbei.")
    return runden.merken(p, r, body.en)
