"""Backup: everything the parents entered and every child's progress, as one JSON file.

Two kinds of files (format "emily-sicherung", version 2):
* "familie": family settings, the parents' own word list entries and all children with their figures;
* "kind": one child (to restore it, or to move it to another installation).
Backups of version 1 (before profiles) hold one child and the family parts; both imports accept them.
Never in a backup: the PINs (parents and children), the recovery code, the API key.
"""
from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, ValidationError

from ...kleidung import pruefe as pruefe_kleidung
from ...kontext import Fehler, Kontext
from ...lernstand import clean_file
from ...profile import AVATARE, MAX_PROFILE, Profil, pruefe_name
from ...store import VORLAGEN
from ...wortlisten import Wortlisten
from ..abhaengig import kontext
from .einstellungen import json_datei, lies_json, llm_neu
from .modelle import (
    CharakterIn,
    FamilieEinstellungenIn,
    KindEinstellungenIn,
    LehrplanSicherungIn,
    LernstoffIn,
    charakter_werte,
    familie_werte,
    kind_werte,
    lernstoff_werte,
)
from .zugang import ELTERN, kind_fuer_eltern

log = logging.getLogger("emily.eltern")
router = APIRouter(dependencies=ELTERN)

EXPORT_FORMAT = "emily-sicherung"
EXPORT_VERSION = 3  # 3: the figure is part of each child (2: one figure for the family)
TAGESDATEN = ("nutzung", "zaehler", "uebungen", "sprechen", "nachbereitung", "wiederholung", "listen")
ALTE_WORTLISTEN = ("vokabelbuch", "abfrage")  # before the one learning memory


# ---------- export ----------

def kind_daten(k: Kontext, p: Profil) -> dict:
    kcfg = p.einstellungen.get()
    einst = {x: kcfg[x] for x in KindEinstellungenIn.model_fields}
    einst["tageslimit_min"] = kcfg.get("tageslimit_min") or k.settings.default_daily_minutes
    return {
        "name": p.name,
        "avatar": p.avatar(),
        "kleidung": p.kleidung(),
        "charakter": p.charakter.get(),
        "einstellungen": einst,
        "lernstoff": p.lernstoff.get(),
        "lehrplan": p.lehrplan.get(),
        "lernstand": p.lernstand.get(),
        "nutzung": p.usage.all(),
        "zaehler": p.counters.all(),
        "uebungen": p.uebungen.all(),
        "sprechen": p.sprechen.all(),
        "nachbereitung": p.nachbereitung.all(),
        "wiederholung": p.wiederholung.all(),  # all words and grammar, Vokabelbuch included
        "listen": p.listen.all(),  # words practised from the level lists
    }


def _kopf(k: Kontext, art: str) -> dict:
    return {"format": EXPORT_FORMAT, "version": EXPORT_VERSION, "art": art, "erstellt": k.uhr.heute().isoformat()}


@router.get("/api/eltern/sicherung")
async def sicherung_export(request: Request):
    """The whole family: settings and every child (with its figure)."""
    k = kontext(request)
    cfg = k.config.get()
    data = {**_kopf(k, "familie"),
            # the Ollama address belongs to this installation (Docker and Windows reach Ollama differently)
            "einstellungen": {**{x: cfg[x] for x in FamilieEinstellungenIn.model_fields
                                 if x not in ("stt_modell", "ollama_url")},
                              "stt_modell": cfg.get("stt_modell") or k.settings.stt_default},
            "wortlisten": k.wortlisten.sicherung(),  # own entries only, as a word file (emily.wortlisten)
            "kinder": [kind_daten(k, p) for p in k.kinder.alle()]}
    log.info("sicherung exportiert art=familie")
    return json_datei(data, f"emily-sicherung-{data['erstellt']}.json")


@router.get("/api/eltern/sicherung/kind")
async def sicherung_kind_export(request: Request, p: Profil = Depends(kind_fuer_eltern)):
    """One child."""
    k = kontext(request)
    data = {**_kopf(k, "kind"), "kind": kind_daten(k, p)}
    log.info("sicherung exportiert art=kind")
    return json_datei(data, f"emily-sicherung-kind-{data['erstellt']}.json")


# ---------- checking ----------

def _modell(model: type[BaseModel], wert, titel: str):
    try:
        return model.model_validate(wert)
    except ValidationError:
        raise Fehler(422, f"Der Bereich „{titel}“ in der Sicherung ist ungültig.") from None


def _pruefe_figur(roh) -> dict | None:
    """A figure from a backup, checked like the form; None if the backup has none."""
    if roh is None:
        return None
    body = _modell(CharakterIn, roh, "Charakter")
    werte = charakter_werte(body, body.name)
    if isinstance(werte, str):
        raise Fehler(422, werte)
    return werte


def _pruefe_kind(roh, sperrliste: list[str], alt: bool = False, figur=None) -> dict:
    """One child's part of a backup, checked with the same rules as the forms. alt: a version 1 file, where the
    child's parts lie at the top level and old word lists may come along. figur: the family figure of a version 1
    or 2 file, used when the child has none of its own."""
    if not isinstance(roh, dict):
        raise Fehler(422, "Ein Kind in der Sicherung ist ungültig.")
    name = None if alt else pruefe_name(roh.get("name", ""))
    if not alt and name is None:
        raise Fehler(422, "Der Name eines Kindes in der Sicherung ist ungültig.")
    lehrplan = None
    if roh.get("lehrplan") is not None:  # older backups have no course position
        lehrplan = _modell(LehrplanSicherungIn, roh["lehrplan"], "Lehrplan").model_dump()
    lernstand = None
    if roh.get("lernstand") is not None:
        try:
            lernstand = clean_file(roh["lernstand"], sperrliste)
        except Exception:  # jsonschema.ValidationError and malformed values
            lernstand = None
        if lernstand is None:
            raise Fehler(422, "Der Lernstand in der Sicherung ist ungültig.")
    tage = {}
    for key in TAGESDATEN + (ALTE_WORTLISTEN if alt else ()):
        wert = roh.get(key, {})
        if not isinstance(wert, dict):
            raise Fehler(422, "Die Nutzungsdaten in der Sicherung sind ungültig.")
        tage[key] = wert
    avatar = roh.get("avatar")  # older backups have none, newer ones may know more pictures
    return {"name": name, "avatar": avatar if isinstance(avatar, str) and avatar in AVATARE else None,
            "kleidung": pruefe_kleidung(roh["kleidung"]) if "kleidung" in roh else None,  # None: an older backup
            "charakter": _pruefe_figur(roh.get("charakter", figur)),
            "einstellungen": kind_werte(_modell(KindEinstellungenIn, roh.get("einstellungen"), "Einstellungen")),
            "lernstoff": lernstoff_werte(_modell(LernstoffIn, roh.get("lernstoff"), "Schulstoff")),
            "lehrplan": lehrplan, "lernstand": lernstand, **tage}


def _pruefe_kopf(data, arten: tuple[str, ...]) -> int:
    if not isinstance(data, dict) or data.get("format") != EXPORT_FORMAT:
        raise Fehler(422, "Das ist keine EMILY-Sicherung.")
    version = data.get("version")
    if version not in (1, 2, EXPORT_VERSION):
        raise Fehler(422, "Diese Sicherung stammt aus einer anderen EMILY-Version.")
    if version >= 2 and data.get("art") not in arten:
        raise Fehler(422, "Das ist eine Sicherung eines einzelnen Kindes. Bitte unter „Ein Kind einspielen“ "
                          "laden." if data.get("art") == "kind" else "Das ist eine Sicherung der ganzen Familie.")
    return version


def pruefe_familie(data) -> dict:
    """A family backup (or an old one): cleaned values, or Fehler with the reason."""
    version = _pruefe_kopf(data, ("familie",))
    einst = familie_werte(_modell(FamilieEinstellungenIn, data.get("einstellungen"), "Einstellungen"))
    figur = data.get("charakter") if version < EXPORT_VERSION else None  # older: one figure for the family
    if version == 1:
        kinder = [_pruefe_kind(data, einst["sperrliste"], alt=True, figur=figur)]
    else:
        roh = data.get("kinder")
        if not isinstance(roh, list) or not 1 <= len(roh) <= MAX_PROFILE:
            raise Fehler(422, "Die Kinder in der Sicherung sind ungültig.")
        kinder = [_pruefe_kind(x, einst["sperrliste"], figur=figur) for x in roh]
        if len({x["name"].lower() for x in kinder}) != len(kinder):
            raise Fehler(422, "Zwei Kinder in der Sicherung haben denselben Namen.")
    wortlisten = None  # an older backup knows no word lists: the ones of this installation stay
    if "wortlisten" in data:
        wortlisten = Wortlisten.pruefe_sicherung(data["wortlisten"], einst["sperrliste"])
        if wortlisten is None:
            raise Fehler(422, "Die Wortlisten in der Sicherung sind ungültig.")
    return {"einstellungen": einst, "kinder": kinder, "wortlisten": wortlisten}


# ---------- restoring ----------

def schreibe_kind(p: Profil, werte: dict) -> None:
    figur = werte["charakter"]
    if figur is not None:
        # a built-in figure is stored as such (Emily as "no own character"), like choosing it in the form
        vorlage = next((x for x, v in VORLAGEN.items() if figur == {**v, "beschreibung": v["beschreibung"].strip()}),
                       None)
        if vorlage == "emily":
            p.charakter.reset()
        else:
            p.charakter.save(VORLAGEN[vorlage] if vorlage else figur)
    p.einstellungen.save({**werte["einstellungen"], "ausnahme_datum": None, "avatar": werte["avatar"],
                          "kleidung": werte["kleidung"]})
    p.lernstoff.save(werte["lernstoff"])
    if werte["lehrplan"] is not None:
        p.lehrplan.save(werte["lehrplan"])
    if werte["lernstand"] is None:
        p.lernstand.delete()
    else:
        p.lernstand.save(werte["lernstand"])
    p.usage.replace(werte["nutzung"])
    p.counters.replace(werte["zaehler"])
    p.uebungen.replace(werte["uebungen"])
    p.sprechen.replace(werte["sprechen"])  # older backups: empty
    p.nachbereitung.replace(werte["nachbereitung"])  # older backups: empty
    # older backups bring the Vokabelbuch and the Vokabel-Abfrage separately: merged into the memory
    p.wiederholung.replace(werte["wiederholung"], werte.get("vokabelbuch"), werte.get("abfrage"))
    p.listen.replace(werte["listen"])  # older backups: empty


@router.post("/api/eltern/sicherung")
async def sicherung_import(request: Request):
    """Replace the whole family with a backup file. Everything is checked before anything is written."""
    k = kontext(request)
    werte = pruefe_familie(await lies_json(request))
    alte_namen = [x["name"] for x in k.kinder.liste()]
    namen = [x["name"] or (alte_namen[0] if alte_namen else "Kind 1") for x in werte["kinder"]]
    for p in k.kinder.alle():
        k.sessions.verwerfe_profil(p.id)
    k.sessions.drop_all()  # running conversations use the old figures and settings
    # The Ollama address stays the one of this installation (Docker and Windows reach Ollama differently).
    k.config.save({**werte["einstellungen"], "ollama_url": k.config.get().get("ollama_url")})
    llm_neu(k)  # the backup may choose another provider
    if werte["wortlisten"] is not None:
        k.wortlisten.ersetze_eigene(werte["wortlisten"])
    for p, kind in zip(k.kinder.ersetze_alle(namen), werte["kinder"], strict=True):
        schreibe_kind(p, kind)
    log.info("sicherung importiert art=familie kinder=%d", len(namen))
    return {"ok": True, "kinder": k.kinder.fuer_eltern(),
            "sitzungen": sum(len((x["lernstand"] or {}).get("sitzungen", [])) for x in werte["kinder"])}


@router.post("/api/eltern/sicherung/kind")
async def sicherung_kind_import(request: Request, ziel: str = Query(pattern="^(ersetzen|neu)$"),
                                kind: str | None = Query(default=None)):
    """One child from a backup: replace the data of the chosen child (its name stays), or add it as a new child.
    A family backup with exactly one child, and an old backup, are accepted too."""
    k = kontext(request)
    data = await lies_json(request)
    version = _pruefe_kopf(data, ("kind", "familie"))
    if version == 1:
        werte = _pruefe_kind(data, k.sperrliste(), alt=True, figur=data.get("charakter"))
    elif data.get("art") == "familie":
        if not isinstance(data.get("kinder"), list) or len(data["kinder"]) != 1:
            raise Fehler(422, "Diese Familiensicherung hat mehrere Kinder. Bitte die ganze Familie einspielen.")
        figur = data.get("charakter") if version < EXPORT_VERSION else None
        werte = _pruefe_kind(data["kinder"][0], k.sperrliste(), figur=figur)
    else:
        werte = _pruefe_kind(data.get("kind"), k.sperrliste())
    if ziel == "neu":
        if werte["name"] is None:
            raise Fehler(422, "In dieser älteren Sicherung steht kein Name. Bitte ein Kind auswählen und ersetzen.")
        if any(x["name"].lower() == werte["name"].lower() for x in k.kinder.liste()):
            raise Fehler(422, f"Ein Kind mit dem Namen „{werte['name']}“ gibt es schon. Benenne es vorher um "
                              "oder ersetze seine Daten.")
        neu = k.kinder.anlegen(werte["name"])
        if isinstance(neu, str):
            raise Fehler(422, neu)
        p: Profil | None = neu
    else:
        alt = kind_fuer_eltern(request, kind)
        if werte["charakter"] is None:  # an older child backup without a figure: the child keeps its own
            werte["charakter"] = alt.charakter.get()
        werte["avatar"] = werte["avatar"] or alt.avatar()  # a backup without avatar: the child keeps its own
        if werte["kleidung"] is None:
            werte["kleidung"] = alt.kleidung()
        k.sessions.verwerfe_profil(alt.id)
        p = k.kinder.leeren(alt.id)
    assert p is not None
    schreibe_kind(p, werte)
    log.info("sicherung importiert art=kind ziel=%s", ziel)
    return {"ok": True, "kind": p.kurz(), "kinder": k.kinder.fuer_eltern(),
            "sitzungen": len((werte["lernstand"] or {}).get("sitzungen", []))}
