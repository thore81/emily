"""Overview of one child: today, the last 30 days, the report, the child's settings, trying the conversation."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from ... import llm as llm_mod
from ...dienste import listen, zeit
from ...dienste.bericht import build_report, build_verlauf, einschaetzung, sprachstand
from ...kontext import Fehler
from ...profile import Profil
from ...store import SITZT_AB
from ..abhaengig import COOKIE, kontext, setze_kind, setze_sitzung
from .einstellungen import adressen, llm_neu, version_antwort
from .modelle import AusnahmeIn, EinstellungenIn, einstellungen_werte
from .zugang import ELTERN, kind_fuer_eltern

router = APIRouter(dependencies=ELTERN)


def einstellungen_antwort(request: Request, p: Profil) -> dict:
    """The settings as the page shows them: the child's and the family's together."""
    k = kontext(request)
    s, cfg, kcfg = k.settings, k.config.get(), p.einstellungen.get()
    return {**{x: kcfg[x] for x in ("untertitel_standard", "wort_einzeln", "wortliste", "abfrage_anzahl",
                                "uebe_stufen", "wortzahl")},
            **{x: cfg[x] for x in ("ortsliste", "sperrliste")},
            "tageslimit_min": kcfg.get("tageslimit_min") or s.default_daily_minutes,
            "stt_modell": cfg.get("stt_modell") or s.stt_default,
            "modell": cfg.get("modell"), "modell_standard": s.model,
            "anbieter": cfg.get("anbieter"), "anbieter_frei": list(llm_mod.ANBIETER_FREI),
            "anbieter_standard": s.anbieter if s.anbieter in llm_mod.ANBIETER_FREI else "claude",
            "openai_modell": cfg.get("openai_modell"), "openai_modell_standard": s.openai_model,
            "ollama_modell": cfg.get("ollama_modell"), "ollama_modell_standard": s.ollama_model,
            "ollama_url": cfg.get("ollama_url"), "ollama_url_standard": s.ollama_url}


@router.get("/api/eltern/uebersicht")
async def uebersicht(request: Request, p: Profil = Depends(kind_fuer_eltern)):
    k = kontext(request)
    s = k.settings
    heute = k.uhr.heute().isoformat()
    lernstand = p.lernstand.get()
    return {
        "kind": p.kurz(),
        "kinder": k.kinder.fuer_eltern(),
        "heute": heute,
        "minuten_heute": int(p.usage.seconds_today() // 60),
        "limit_heute": zeit.limit_heute(k, p),
        "ausnahme_heute": p.einstellungen.get().get("ausnahme_datum") == heute,
        "nutzung": p.usage.last_days(30),
        "zaehler": p.counters.last_days(30),
        "uebungen": p.uebungen.last_days(30),
        "sprechen": p.sprechen.last_days(30),
        "nachbereitung": p.nachbereitung.last_days(30),
        "wiederholung": p.wiederholung.uebersicht(),
        "stufe": (lernstand or {}).get("aktuelle_stufe"),
        "adressen": adressen(s.base_path),
        "version": version_antwort(s),
        "lernstand": lernstand,
        "einstellungen": einstellungen_antwort(request, p),
    }


@router.get("/api/eltern/bericht")
async def bericht(request: Request, p: Profil = Depends(kind_fuer_eltern)):
    """Report from the Lernstand (last 30 days): help needed, exercises, sessions."""
    ls = p.lernstand.get()
    return {**build_report(ls, p.uebungen.last_days(30), kontext(request).uhr.heute()),
            "sprachstand": sprachstand(ls, p.lehrplan.get())}


@router.get("/api/eltern/verlauf")
async def verlauf(request: Request, p: Profil = Depends(kind_fuer_eltern)):
    """The overview in pictures: an assessment in plain words, key figures, weekly trends, revision boxes."""
    k = kontext(request)
    heute = k.uhr.heute()
    wochen = build_verlauf(p.usage.last_days(42), p.uebungen.last_days(42), p.sprechen.last_days(42), heute)
    lernstand = p.lernstand.get()
    bericht = build_report(lernstand, p.uebungen.last_days(30), heute)
    wdh = p.wiederholung.uebersicht()
    zu_hause = [x["inhalt"] for x in wdh["schwach"] if x["art"] == "vokabel"][:3] or bericht["wiederholen"][:3]
    lp = p.lehrplan.get()
    return {
        "einschaetzung": einschaetzung(wochen, bericht["hilfe"], p.name, zu_hause),
        "zu_hause": zu_hause,
        "sprachstand": sprachstand(lernstand, lp),
        "stufe_seit": ((lernstand or {}).get("stufenwechsel") or [{}])[-1].get("datum"),
        "lernweg": {"aktiv": lp["aktiv"], "klasse": lp["klasse"], "station": lp["baustein"] + 1,
                    "stationen": len(p.lehrplan.katalog.bausteine(lp["klasse"]))},
        "nutzung": p.usage.last_days(30),
        "limit": zeit.limit_heute(k, p),
        "wochen": wochen,
        "wiederholung": wdh,
        "wortschatz": listen.stand(k, p),
        "sitzt_ab": SITZT_AB,
    }


@router.post("/api/eltern/einstellungen")
async def einstellungen(body: EinstellungenIn, request: Request, p: Profil = Depends(kind_fuer_eltern)):
    """Saves the fields that were sent: child fields for this child, the others for the family."""
    if body.anbieter is not None and body.anbieter not in llm_mod.ANBIETER_FREI:
        raise Fehler(422, "Dieser Anbieter ist nicht freigeschaltet.")
    familie, kind = einstellungen_werte(body)
    if familie:
        kontext(request).config.save(familie)
        if familie.keys() & {"anbieter", "ollama_url"}:
            llm_neu(kontext(request))
    if kind:
        p.einstellungen.save(kind)
    return {"ok": True, "einstellungen": einstellungen_antwort(request, p)}


@router.post("/api/eltern/ausnahme")
async def ausnahme(body: AusnahmeIn, request: Request, p: Profil = Depends(kind_fuer_eltern)):
    """No time limit today for this child."""
    p.einstellungen.save({"ausnahme_datum": kontext(request).uhr.heute().isoformat() if body.heute else None})
    return {"ok": True}


@router.post("/api/eltern/demo")
async def demo(request: Request, p: Profil = Depends(kind_fuer_eltern)):
    """Opens the chat for this child in MODUS DEMO: no time limit, never writes Lernstand or counters."""
    k = kontext(request)
    k.sessions.drop(request.cookies.get(COOKIE))
    sess = k.sessions.create(p.id, modus="DEMO")
    resp = JSONResponse({"ok": True})
    setze_sitzung(request, resp, sess)
    setze_kind(request, resp, p)
    return resp
