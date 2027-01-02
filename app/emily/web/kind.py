"""The child page: choosing who practises, the conversation (text and voice), speech output, time."""
from __future__ import annotations

import asyncio
import logging
import time

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field

from ..blatt import uebungsblatt
from ..dienste import gespraech, mitschrift, saetze, wortabgleich, zeit
from ..dienste.sitzungen import Session
from ..dienste.sprache import stimme as stimme_der_figur
from ..kontext import Fehler, Kontext
from ..profile import ID_RE, Profil
from ..reise import karte
from ..speech import SpeechError, join_wavs
from ..store import DEFAULT_CHARAKTER
from .abhaengig import (
    COOKIE,
    NICHT_BEREIT_TTS,
    NICHTS_GEHOERT,
    SPEECH_ERRORS,
    ZUGANG_COOKIE,
    kind,
    kind_oder_none,
    kontext,
    lies_audio,
    loesche_sitzung,
    setze_kind,
    setze_sitzung,
    setze_zugang,
    sitzung,
)

log = logging.getLogger("emily")
router = APIRouter()

AUDIO_PATH = "/api/sprache"


class KindIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(pattern=ID_RE.pattern)
    pin: str | None = Field(default=None, max_length=12)


class StartIn(BaseModel):
    """Choice on the map: a station (course block of the grade) or free practice. Empty: as before."""
    model_config = ConfigDict(extra="forbid")
    station: int | None = Field(default=None, ge=-1)  # -1: station 0 (placement), then the course blocks
    etappe: int | None = Field(default=None, ge=1, le=13)  # an earlier stage of the journey (repetition)
    frei: bool = False


class ChatIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str


def _ende(k: Kontext, sess: Session | None = None) -> Fehler:
    if sess is not None:
        gespraech.abschluss_planen(k, sess)  # time is up: the session ends here
    return Fehler(403, zeit.ENDE_TEXT, ende=True)


@router.get("/api/status")
async def status(request: Request):
    k = kontext(request)
    p = kind_oder_none(request)
    sess = sitzung(request, p) if p is not None else None
    figur = p.charakter.get() if p is not None else DEFAULT_CHARAKTER  # before the choice: the default
    out = {
        "name": figur["name"],
        "geschlecht": figur["geschlecht"],
        "kinder": k.kinder.auswahl(),
        "kind": p.id if p is not None else None,
        "demo": bool(sess and sess.demo),
        "verlauf": sess.display if sess else [],
        "woerter": gespraech.woerter_fuer_browser(p, sess) if p is not None else [],
        "abschluss": bool(sess and sess.beendet),  # the closing page is open (reload)
        "mitschrift": mitschrift.vorhanden(sess),
        "saetze": saetze.vorhanden(k, sess),
    }
    if p is not None:
        cfg = p.einstellungen.get()
        sekunden, zeichen = gespraech.antwort_grenze(p)
        out |= {"max_zeichen": zeichen, "max_sekunden": sekunden,
                "untertitel": bool(cfg.get("untertitel_standard", True)),
                "ende": zeit.restminuten(k, p, sess) == 0, "wortliste": gespraech.wortliste_an(p)}
    return out


@router.post("/api/kind")
async def kind_waehlen(body: KindIn, request: Request):
    """The child taps its name and enters its PIN, if it has one. A conversation of another child in this browser
    ends (Lernstand is written)."""
    k = kontext(request)
    p = k.profil(body.id)
    if p is None:
        raise Fehler(404, "Diesen Namen gibt es nicht mehr.")
    await k.kinder_zugang.pruefe(p, body.pin)
    alt = k.sessions.get(request.cookies.get(COOKIE))
    resp = JSONResponse({"ok": True, "kind": p.id})
    if alt is not None and alt.profil != p.id:
        k.sessions.drop(alt.sid)
        loesche_sitzung(request, resp)
    setze_kind(request, resp, p)
    setze_zugang(request, resp, p)
    return resp


@router.post("/api/kind/abmelden")
async def kind_abmelden(request: Request):
    """The page shows the choice again: a child with a PIN has to enter it anew. Its conversation is kept."""
    kontext(request).kinder_zugang.schliesse(request.cookies.get(ZUGANG_COOKIE))
    resp = JSONResponse({"ok": True})
    resp.delete_cookie(ZUGANG_COOKIE, path=kontext(request).settings.base_path + "/")
    return resp


@router.get("/api/uebungsblatt")
async def uebungsblatt_pdf(request: Request, p: Profil = Depends(kind)):
    """Worksheet with the session's new words as a PDF download. Made fresh each time, not stored."""
    k = kontext(request)
    woerter = gespraech.woerter_fuer_browser(p, sitzung(request, p))
    if not woerter:
        raise Fehler(404, "Noch keine neuen Wörter.")
    tag = k.uhr.heute()
    pdf = uebungsblatt(woerter, p.charakter.get()["name"], tag)
    return Response(pdf, media_type="application/pdf", headers={
        "Content-Disposition": f'attachment; filename="woerter-{tag.isoformat()}.pdf"'})


@router.post("/api/sitzung/abschluss")
async def sitzung_abschluss(request: Request, p: Profil = Depends(kind)):
    """The child leaves the conversation: the Lernstand is written now, the text stays in memory for the closing
    page (save or throw away). Nothing to keep: false, and the page ends the session as usual."""
    k = kontext(request)
    sess = sitzung(request, p)
    if sess is None or sess.demo or not mitschrift.vorhanden(sess):
        return {"mitschrift": False}
    if not sess.beendet:
        sess.beendet = True
        gespraech.abschluss_planen(k, sess)
    return {"mitschrift": True, "saetze": saetze.vorhanden(k, sess)}


@router.post("/api/mitschrift")
async def mitschrift_pdf(request: Request, p: Profil = Depends(kind)):
    """The conversation with its corrections as a PDF, only for the child. Made fresh each time, not stored."""
    k = kontext(request)
    sess = sitzung(request, p)
    if sess is None or not mitschrift.vorhanden(sess):
        raise Fehler(404, "Das Gespräch ist nicht mehr da.")
    daten = await mitschrift.pdf(k, p, sess)
    log.info("mitschrift gespeichert")  # never the content
    return Response(daten, media_type="application/pdf", headers={
        "Content-Disposition": f'attachment; filename="gespraech-{k.uhr.heute().isoformat()}.pdf"'})


@router.post("/api/puls")
async def puls(request: Request, p: Profil = Depends(kind)):
    """Sign of life every 30 s while the page is visible: counts usage time, no content."""
    k = kontext(request)
    sess = sitzung(request, p)
    if sess is None or sess.beendet:
        raise Fehler(409, "Bitte die Seite neu laden.")
    zeit.tick(k, p, sess)
    wortabgleich.gleiche_ab(k, p, sess)  # the last message, once its quiet correction is known
    rest = zeit.restminuten(k, p, sess)
    if rest == 0:
        gespraech.abschluss_planen(k, sess)
    return {"ende": rest == 0, "bald": rest is not None and 0 < rest <= 2}


@router.post("/api/demo/ende")
async def demo_ende(request: Request):
    k = kontext(request)
    sess = k.sessions.get(request.cookies.get(COOKIE))
    if sess is not None and sess.demo:
        k.sessions.drop(sess.sid)
    resp = JSONResponse({"ok": True})
    loesche_sitzung(request, resp)
    return resp


@router.post("/api/sitzung/ende")
async def sitzung_ende(request: Request):
    """Back to the map: the conversation ends like after a pause (Lernstand, course moves on) and is thrown away."""
    k = kontext(request)
    sess = k.sessions.get(request.cookies.get(COOKIE))
    if sess is not None and not sess.demo:
        k.sessions.drop(sess.sid)
    resp = JSONResponse({"ok": True})
    loesche_sitzung(request, resp)
    return resp


def _waehle_station(k: Kontext, p: Profil, wahl: StartIn) -> bool:
    """The child's choice on the map moves the course (a repetition, or back to the journey). True if the child
    chose station 0 (placement): that leaves the course as it is."""
    pos = p.lehrplan.get()
    if wahl.station is None or wahl.frei or not pos["aktiv"]:
        return False
    kk = karte(pos, k.katalog)
    if wahl.etappe is not None and wahl.etappe != pos["klasse"]:
        # a station of an earlier stage: one repetition, the journey stays where it is
        frueher = next((e for e in kk["frueher"] if e["klasse"] == wahl.etappe), None)
        if frueher is None or not 0 <= wahl.station < len(frueher["stationen"]):
            raise Fehler(422, "Diese Station gibt es gerade nicht.")
        p.lehrplan.wiederholen(wahl.station, klasse=wahl.etappe)
        return False
    station = next((x for x in kk["stationen"] if x["nr"] == wahl.station and x["waehlbar"]), None)
    if station is None:
        raise Fehler(422, "Diese Station gibt es gerade nicht.")
    if station.get("einordnung"):
        return True
    if station["status"] == "erledigt":
        p.lehrplan.wiederholen(wahl.station)  # an old station: a repetition
    elif pos["wiederholung"]:
        p.lehrplan.wiederholen(None)  # back to the journey: the repetition ends
    return False


@router.post("/api/start")
async def start(request: Request, body: StartIn | None = None, p: Profil = Depends(kind)):
    k = kontext(request)
    wahl = body or StartIn()
    sess = sitzung(request, p)
    if sess is not None and sess.beendet:  # a new conversation: the old one is thrown away
        k.sessions.drop(sess.sid)
        sess = None
    sess = sess or k.sessions.create(p.id)
    if zeit.zeit_um(k, p, sess):
        resp = JSONResponse({"ende": True, "fehler": zeit.ENDE_TEXT}, status_code=403)
        setze_sitzung(request, resp, sess)
        return resp
    async with sess.lock:
        sess.last_tick = k.uhr.jetzt()  # time between page loads is not counted
        if not sess.display and sess.modus == "LERNEN":
            # The choice only counts before the greeting; a running conversation keeps its topic.
            sess.frei = wahl.frei
            sess.einordnung = _waehle_station(k, p, wahl)
            if p.lehrplan.get()["aktiv"]:
                p.lehrplan.angekommen_gesehen()
        if not sess.display:
            if gespraech.zu_schnell(k, sess):
                raise Fehler(429, "Einen Moment bitte.")
            lines = await gespraech.frage_emily(k, p, sess, gespraech.START_MESSAGE, vorfilter=False)
            reply = gespraech.antwort_merken(sess, lines)
            ohne_ton = {x: v for x, v in reply.items() if x != "ton"}
            if lines is gespraech.FALLBACK_LINES["error"]:
                # Not stored: the next reload tries the greeting again.
                resp = JSONResponse({"verlauf": [ohne_ton], "ton": reply["ton"],
                                     "woerter": gespraech.woerter_fuer_browser(p, sess)})
            else:
                sess.display.append(ohne_ton)
                resp = JSONResponse({"verlauf": sess.display, "ton": reply["ton"],
                                     "woerter": gespraech.woerter_fuer_browser(p, sess)})
            setze_sitzung(request, resp, sess)
            return resp
    resp = JSONResponse({"verlauf": sess.display, "woerter": gespraech.woerter_fuer_browser(p, sess)})
    setze_sitzung(request, resp, sess)
    return resp


@router.post("/api/chat")
async def chat(body: ChatIn, request: Request, p: Profil = Depends(kind)):
    k = kontext(request)
    sess = sitzung(request, p)
    if sess is None or sess.beendet:
        raise Fehler(409, "Bitte die Seite neu laden.")
    text = body.text.strip()
    if not text:
        raise Fehler(422, "Die Nachricht ist leer.")
    zeichen = gespraech.antwort_grenze(p)[1]
    if len(text) > zeichen:
        raise Fehler(422, f"Höchstens {zeichen} Zeichen.")
    async with sess.lock:
        if zeit.zeit_um(k, p, sess):
            raise _ende(k, sess)
        zeit.tick(k, p, sess)  # after the check: an answer begun in time still counts
        if gespraech.zu_schnell(k, sess):
            raise Fehler(429, "Einen Moment bitte.")
        safe_text, reply = await gespraech.zug(k, p, sess, text)
    return {"zeilen": reply["zeilen"], "ton": reply["ton"], "gesendet": safe_text, "korrektur": reply["korrektur"],
            "woerter": gespraech.woerter_fuer_browser(p, sess)}


@router.post(AUDIO_PATH)
async def sprache(request: Request, p: Profil = Depends(kind)):
    k = kontext(request)
    sess = sitzung(request, p)
    if sess is None or sess.beendet:
        raise Fehler(409, "Bitte die Seite neu laden.")
    audio, ctype = await lies_audio(request)
    async with sess.lock:
        if zeit.zeit_um(k, p, sess):
            raise _ende(k, sess)
        pause = k.uhr.jetzt() - sess.last_tick
        zeit.tick(k, p, sess)  # after the check: an answer begun in time still counts
        if gespraech.zu_schnell(k, sess):
            raise Fehler(429, "Einen Moment bitte.")
        try:
            tr = await k.speech.transcribe(audio, ctype, k.config.get().get("stt_modell"),
                                           kontext=gespraech.stt_kontext(p, sess))
        except SpeechError as e:
            raise Fehler(*SPEECH_ERRORS.get(e.kind, SPEECH_ERRORS["nicht_bereit"])) from None
        finally:
            del audio  # audio is gone after recognition
        text = tr.text.strip()  # the stt service cuts a recording at its limit, it does not refuse it
        if not text:
            sess.last_message = 0.0  # nothing was sent to Emily
            raise Fehler(422, NICHTS_GEHOERT)
        zeit.nachtrag(p, sess, pause, tr.sekunden)
        text, gekuerzt = gespraech.kuerze(k, text, gespraech.gesprochen_grenze(gespraech.antwort_grenze(p)[1]))
        t0 = time.perf_counter()
        safe_text, reply = await gespraech.zug(k, p, sess, text, gesprochen=True)
    log.info("voice stt_ms=%d audio_s=%.1f lang=%s turn_ms=%d", tr.ms, tr.sekunden, tr.sprache,
             (time.perf_counter() - t0) * 1000)
    return {"zeilen": reply["zeilen"], "ton": reply["ton"], "gesendet": safe_text, "korrektur": reply["korrektur"],
            "woerter": gespraech.woerter_fuer_browser(p, sess), "gekuerzt": gekuerzt}


@router.get("/api/korrektur/{n}")
async def korrektur(n: int, request: Request, p: Profil = Depends(kind)):
    """Quiet corrections of the child's n-th sentence. Waits for the check, which runs next to the answer."""
    sess = sitzung(request, p)
    task = sess.korrektur_tasks.get(n) if sess is not None else None
    if task is None:
        raise Fehler(404, "Nicht gefunden.")
    fertig, _ = await asyncio.wait({task}, timeout=20)
    fehler = task.result() if fertig and not task.cancelled() and task.exception() is None else []
    return {"fehler": [{x: f[x] for x in ("gesagt", "besser", "beispiel")} for f in fehler]}


@router.get("/api/ton/{reply_id}/{n}")
async def ton(reply_id: int, n: int, request: Request, p: Profil = Depends(kind)):
    """Speech for line n of the figure's latest reply. Only the figure's own lines can be spoken."""
    k = kontext(request)
    sess = sitzung(request, p)
    if sess is None or reply_id != sess.reply_id or not 0 <= n < len(sess.reply_lines):
        raise Fehler(404, "Nicht gefunden.")
    line = sess.reply_lines[n]
    segs = line.segments()
    t0 = time.perf_counter()
    st = stimme_der_figur(p.charakter.get())
    try:
        if len(segs) == 1:
            wav = await k.speech.speak(*segs[0], stimme=st)
        else:
            # DE line with «english» words: each piece with its own voice, joined into one WAV.
            parts = await asyncio.gather(*(k.speech.speak(lang, text, stimme=st) for lang, text in segs))
            try:
                wav = join_wavs(list(parts))
            except ValueError:
                wav = await k.speech.speak(line.lang, " ".join(t for _, t in segs), stimme=st)
    except SpeechError:
        raise Fehler(503, NICHT_BEREIT_TTS) from None
    log.info("tts n=%d lang=%s teile=%d ms=%d", n, line.lang, len(segs), (time.perf_counter() - t0) * 1000)
    return Response(wav, media_type="audio/wav")
