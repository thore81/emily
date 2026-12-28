"""Shared helpers of the routes: the Kontext, the child of a request, its session, cookies, uploads."""
from __future__ import annotations

from fastapi import Request, Response

from ..dienste.sitzungen import Session
from ..kontext import Fehler, Kontext
from ..profile import Profil
from ..speech import SpeechError, Transcript

COOKIE = "emily_sid"  # the child's conversation session
KIND_COOKIE = "emily_kind"  # which child uses this browser now (no expiry: chosen again after closing it)
ZUGANG_COOKIE = "emily_zugang"  # random key of a child with a PIN (emily.dienste.kinderzugang)
SPEECH_ERRORS = {
    "dauer": (413, "Das war zu lang. Höchstens 30 Sekunden."),
    "groesse": (413, "Das war zu lang. Höchstens 30 Sekunden."),
    "format": (415, "Die Aufnahme konnte nicht gelesen werden."),
    "nicht_bereit": (503, "Die Spracherkennung ist gerade nicht bereit. Schreib doch einfach."),
}
NICHT_BEREIT_TTS = "Die Sprachausgabe ist gerade nicht bereit."
NICHTS_GEHOERT = "Ich habe nichts gehört. Halte die Taste beim Sprechen gedrückt."


def kontext(request: Request) -> Kontext:
    return request.app.state.kontext


# ---------- the child page ----------

def _offen(request: Request, p: Profil) -> bool:
    """A child with a PIN is open only after it was entered here. The parents' demo needs no PIN of the child."""
    if not p.pin.hash():
        return True
    sess = sitzung(request, p)
    if sess is not None and sess.demo:
        return True
    return kontext(request).kinder_zugang.offen(request.cookies.get(ZUGANG_COOKIE), p.id)


def kind_oder_none(request: Request) -> Profil | None:
    """The child using this browser: the one chosen (cookie), or the only one there is. None as long as its PIN
    is missing: every route of the child page goes through here."""
    k = kontext(request)
    p = k.profil(request.cookies.get(KIND_COOKIE))
    if p is None:
        liste = k.kinder.liste()
        if len(liste) == 1:
            p = k.profil(liste[0]["id"])
    return p if p is not None and _offen(request, p) else None


def kind(request: Request) -> Profil:
    """Dependency of the child routes: without a chosen child the page asks who is practising."""
    p = kind_oder_none(request)
    if p is None:
        raise Fehler(409, "Wer übt? Bitte wähle deinen Namen.", profilwahl=True)
    return p


def sitzung(request: Request, p: Profil) -> Session | None:
    """The conversation session of this browser, if it belongs to this child."""
    sess = kontext(request).sessions.get(request.cookies.get(COOKIE))
    return sess if sess is not None and sess.profil == p.id else None


def setze_sitzung(request: Request, resp: Response, sess: Session) -> None:
    s = kontext(request).settings
    resp.set_cookie(COOKIE, sess.sid, httponly=True, samesite="strict", secure=s.cookie_secure,
                    path=s.base_path + "/")
    if s.base_path:
        # Cookie from older installations (path "/"): the browser would send both and the old one wins.
        resp.delete_cookie(COOKIE, path="/")


def loesche_sitzung(request: Request, resp: Response) -> None:
    resp.delete_cookie(COOKIE, path=kontext(request).settings.base_path + "/")


def setze_kind(request: Request, resp: Response, p: Profil) -> None:
    s = kontext(request).settings
    resp.set_cookie(KIND_COOKIE, p.id, httponly=True, samesite="strict", secure=s.cookie_secure,
                    path=s.base_path + "/")


def setze_zugang(request: Request, resp: Response, p: Profil) -> None:
    """Opens the child's area in this browser (the PIN was right, or was just set). Without a PIN no key."""
    k = kontext(request)
    s = k.settings
    k.kinder_zugang.schliesse(request.cookies.get(ZUGANG_COOKIE))
    if p.pin.hash():
        resp.set_cookie(ZUGANG_COOKIE, k.kinder_zugang.oeffne(p.id), httponly=True, samesite="strict",
                        secure=s.cookie_secure, path=s.base_path + "/")
    else:
        resp.delete_cookie(ZUGANG_COOKIE, path=s.base_path + "/")


# ---------- uploads ----------

async def lies_audio(request: Request) -> tuple[bytes, str]:
    """The recording with its type. Read with a hard cap, independent of the declared length."""
    limit = kontext(request).settings.max_audio_bytes
    chunks, size = [], 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > limit:
            raise Fehler(*SPEECH_ERRORS["groesse"])
        chunks.append(chunk)
    return b"".join(chunks), request.headers.get("content-type", "").split(";")[0].strip().lower()


async def erkenne_kurz(k: Kontext, audio: bytes, ctype: str, kontext_text: str = "", sprache: str = "",
                       leer: str = NICHTS_GEHOERT) -> tuple[str, int]:
    """Short answers without Claude (map, Vokabelbuch, Vokabel-Abfrage): one recognition at a time.
    Returns the text (shortened) and the recognition time in ms."""
    tr = await erkenne_wort(k, audio, ctype, kontext_text, sprache, leer)
    return tr.text, tr.ms


async def erkenne_wort(k: Kontext, audio: bytes, ctype: str, kontext_text: str, sprache: str, leer: str,
                       laute: tuple[str, str] | None = None) -> Transcript:
    """Like erkenne_kurz, with everything the speech recognition found out (laute: see emily.aussprache)."""
    if k.erkennung.locked():
        raise Fehler(429, "Einen Moment bitte.")
    async with k.erkennung:
        try:
            tr = await k.speech.transcribe(audio, ctype, k.config.get().get("stt_modell"),
                                           kontext=kontext_text, sprache=sprache, laute=laute)
        except SpeechError as e:
            raise Fehler(*SPEECH_ERRORS.get(e.kind, SPEECH_ERRORS["nicht_bereit"])) from None
        finally:
            del audio  # audio is gone after recognition
    if tr.sekunden > k.settings.max_audio_seconds:
        raise Fehler(*SPEECH_ERRORS["dauer"])
    text = tr.text.strip()[:k.settings.max_input_chars]
    if not text:
        raise Fehler(422, leer)
    tr.text = text
    return tr
