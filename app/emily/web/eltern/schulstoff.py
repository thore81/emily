"""School material of one child (Schulstoff): words, topics, grammar, and reading a worksheet photo."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict, Field

from ...kontext import Fehler
from ...llm import LLMError, stoerung_text
from ...privacy import filter_text
from ...profile import Profil
from ...wortlisten import MAX_SCHULWOERTER, schulliste
from ..abhaengig import kontext
from .modelle import LernstoffIn, lernstoff_werte
from .wortlisten import datei_lesen, gekuerzt
from .zugang import ELTERN, kind_fuer_eltern

router = APIRouter(dependencies=ELTERN)


@router.get("/api/eltern/lernstoff")
async def lernstoff_get(p: Profil = Depends(kind_fuer_eltern)):
    return p.lernstoff.get()


@router.post("/api/eltern/lernstoff")
async def lernstoff_set(body: LernstoffIn, p: Profil = Depends(kind_fuer_eltern)):
    p.lernstoff.save(lernstoff_werte(body))
    return {"ok": True}


class SchullisteIn(BaseModel):
    """A word file as base64, first for the preview, then to take it over."""
    model_config = ConfigDict(extra="forbid")
    daten: str = Field(max_length=1_500_000)
    uebernehmen: bool = False


@router.post("/api/eltern/lernstoff/datei")
async def schulliste_datei(body: SchullisteIn, request: Request, p: Profil = Depends(kind_fuer_eltern)):
    """Words of the school from a word file: preview, or take them over."""
    stoff = p.lernstoff.get()
    bericht, vokabeln = schulliste(stoff["vokabeln"], datei_lesen(body.daten, kontext(request).sperrliste()))
    if len(vokabeln) > MAX_SCHULWOERTER:
        raise Fehler(422, f"Zusammen wären das {len(vokabeln)} Wörter, möglich sind {MAX_SCHULWOERTER}.")
    if body.uebernehmen:
        p.lernstoff.save({**stoff, "vokabeln": vokabeln})
    return {"uebernommen": body.uebernehmen,
            **gekuerzt(bericht, ("neu", "geaendert", "entfernt", "fehler", "hinweise"))}


def _looks_like(data: bytes, ctype: str) -> bool:
    """Check the magic bytes, not only the declared type."""
    if ctype == "image/jpeg":
        return data[:3] == b"\xff\xd8\xff"
    if ctype == "image/png":
        return data[:8] == b"\x89PNG\r\n\x1a\n"
    if ctype == "image/webp":
        return data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    return False


def _clean_analysis(raw: dict, sperrliste: list[str]) -> dict:
    """Validate the model's JSON, cap the sizes and run the privacy filter over every string."""
    def txt(v, n):
        return filter_text(" ".join(str(v or "").split())[:n], sperrliste)

    art = raw.get("art") if raw.get("art") in ("vokabeln", "grammatik", "aufgabe", "gemischt", "unklar") else "unklar"
    vok = [{"en": txt(v.get("en"), 80), "de": txt(v.get("de"), 80)} for v in (raw.get("vokabeln") or [])[:80]
           if isinstance(v, dict) and str(v.get("en", "")).strip()]
    gram = [{"thema": txt(g.get("thema"), 80), "hinweis": txt(g.get("hinweis"), 160)}
            for g in (raw.get("grammatik") or [])[:10] if isinstance(g, dict) and str(g.get("thema", "")).strip()]
    return {
        "art": art,
        "zusammenfassung": txt(raw.get("zusammenfassung"), 400),
        "vokabeln": vok,
        "themen": [txt(t, 80) for t in (raw.get("themen") or [])[:20] if str(t).strip()],
        "grammatik": gram,
    }


@router.post("/api/eltern/arbeitsblatt")
async def arbeitsblatt(request: Request, p: Profil = Depends(kind_fuer_eltern)):
    """Worksheet photo/screenshot -> suggested material. The image is not stored anywhere."""
    k = kontext(request)
    chunks, size = [], 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > k.settings.max_image_bytes:
            raise Fehler(413, "Das Bild ist zu groß (höchstens 4 MB).")
        chunks.append(chunk)
    image = b"".join(chunks)
    del chunks
    ctype = request.headers.get("content-type", "").split(";")[0].strip().lower()
    if not _looks_like(image, ctype):
        raise Fehler(415, "Das ist kein JPEG-, PNG- oder WebP-Bild.")
    llm = k.llm
    if llm is None or not hasattr(llm, "analyse_image"):
        raise Fehler(503, "Die Analyse ist gerade nicht verfügbar.")
    try:
        raw = await llm.analyse_image(image, ctype, p.lehrplan.get()["klasse"])  # grade of the course stage
    except LLMError:
        raise Fehler(502, "Das Bild konnte nicht ausgewertet werden. "
                          + (stoerung_text(llm) or "Bitte noch einmal versuchen.")) from None
    finally:
        del image
    return _clean_analysis(raw, k.sperrliste())
