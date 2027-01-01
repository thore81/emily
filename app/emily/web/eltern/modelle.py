"""Inputs of the parents' area and how they are cleaned (forms and backup files use the same rules)."""
from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from ... import llm as llm_mod
from ...profile import MAX_PROFILE
from ...speech import STT_WAHL_RE
from ...store import FAMILIE_EINSTELLUNGEN, KIND_EINSTELLUNGEN, VORLAGEN
from ...wortlisten import MAX_SCHULWOERTER

NAME_RE = re.compile(r"^[A-Za-zÄÖÜäöüßÀ-ÿ][A-Za-zÄÖÜäöüßÀ-ÿ \-]{0,19}$")
NewPin = Field(pattern=r"^[0-9]{4,12}$")
Short = Field(min_length=1, max_length=80)
ANBIETER_RE = "^(" + "|".join(llm_mod.ANBIETER) + ")$"


class LoginIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    pin: str = Field(max_length=12)


class PinNeuIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    pin: str = NewPin


class ResetIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: str = Field(max_length=40)
    pin: str = NewPin


class PinAendernIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    alt: str = Field(max_length=12)
    neu: str = NewPin
    neuer_code: bool = False


class ApiKeyIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    key: str = Field(pattern=r"^sk-ant-[A-Za-z0-9_\-]{20,250}$")


class OpenAIKeyIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    key: str = Field(pattern=r"^sk-[A-Za-z0-9_\-]{20,250}$")


class EinstellungenIn(BaseModel):
    """Settings form: every field optional, so each card of the page sends only its own fields. Family fields
    go to the family, child fields to the chosen child."""
    model_config = ConfigDict(extra="forbid")
    # child
    tageslimit_min: int | None = Field(default=None, ge=1, le=30)
    untertitel_standard: bool | None = None
    wort_einzeln: bool | None = None
    wortliste: bool | None = None
    abfrage_anzahl: int | None = Field(default=None, ge=5, le=50)
    uebe_stufen: list[Literal["A1", "A2", "B1", "B2", "C1", "C2"]] | None = Field(default=None, max_length=6)
    wortzahl: bool | None = None
    # family
    ortsliste: list[str] | None = Field(default=None, max_length=30)
    sperrliste: list[str] | None = Field(default=None, max_length=50)
    stt_modell: str | None = Field(default=None, pattern=STT_WAHL_RE)
    modell: str | None = Field(default=None, pattern=r"^claude-(haiku|sonnet|opus)-5-5$")
    anbieter: str | None = Field(default=None, pattern=ANBIETER_RE)
    openai_modell: str | None = Field(default=None, pattern=llm_mod.FREMDMODELL_RE)
    ollama_modell: str | None = Field(default=None, pattern=llm_mod.FREMDMODELL_RE)
    ollama_url: str | None = Field(default=None, max_length=200, pattern=llm_mod.OLLAMA_URL_RE)


class FamilieEinstellungenIn(BaseModel):
    """Family settings in a backup (all fields)."""
    model_config = ConfigDict(extra="ignore")  # older backups also hold child settings here
    ortsliste: list[str] = Field(max_length=30)
    sperrliste: list[str] = Field(max_length=50)
    stt_modell: str = Field(default="small", pattern=STT_WAHL_RE)
    modell: str | None = Field(default=None, pattern=r"^claude-(haiku|sonnet|opus)-5-5$")
    anbieter: str | None = Field(default=None, pattern=ANBIETER_RE)
    openai_modell: str | None = Field(default=None, pattern=llm_mod.FREMDMODELL_RE)
    ollama_modell: str | None = Field(default=None, pattern=llm_mod.FREMDMODELL_RE)
    ollama_url: str | None = Field(default=None, max_length=200, pattern=llm_mod.OLLAMA_URL_RE)


class KindEinstellungenIn(BaseModel):
    """Child settings in a backup (all fields)."""
    model_config = ConfigDict(extra="ignore")  # older backups also hold family settings here
    tageslimit_min: int = Field(ge=1, le=30)
    untertitel_standard: bool
    wort_einzeln: bool = True
    wortliste: bool = True
    abfrage_anzahl: int = Field(default=20, ge=5, le=50)
    uebe_stufen: list[Literal["A1", "A2", "B1", "B2", "C1", "C2"]] = Field(default=[], max_length=6)
    wortzahl: bool = False


class AusnahmeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    heute: bool


class Vokabel(BaseModel):
    model_config = ConfigDict(extra="forbid")
    en: str = Short
    de: str = Field(default="", max_length=80)


class Grammatik(BaseModel):
    model_config = ConfigDict(extra="forbid")
    thema: str = Short
    hinweis: str = Field(default="", max_length=160)


class LernstoffIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    vokabeln: list[Vokabel] = Field(max_length=MAX_SCHULWOERTER)
    themen: list[str] = Field(max_length=20)
    grammatik: list[Grammatik] = Field(max_length=10)


class LehrplanIn(BaseModel):
    """Position as chosen by the parents (the combination is checked against the course file)."""
    model_config = ConfigDict(extra="forbid")
    aktiv: bool
    schulform: str = Field(default="gymnasium", pattern=r"^[a-z_]{2,20}$")
    klasse: int = Field(default=5, ge=1, le=13)  # stage of the journey
    baustein: int = Field(ge=0, le=50)
    schulklasse: int | None = Field(default=None, ge=1, le=13)  # grade at school (None: same as klasse)
    vorsprung: bool | None = None  # journey may be one school year ahead


class LehrplanSicherungIn(LehrplanIn):
    """Course state in a backup: position, repetition and progress (cleaned by the store)."""
    schritt: int = Field(default=0, ge=0, le=20)
    wiederholung: dict | None = None
    fortschritt: dict = Field(default_factory=dict)
    check: dict | None = None  # journey: stage check, Extratour, arrival, stages passed (cleaned by the store)
    extratour: bool = False
    angekommen: int | None = Field(default=None, ge=1, le=13)
    geschafft: dict = Field(default_factory=dict)
    eingeordnet: dict = Field(default_factory=dict)  # station 0 played per stage (older backups: none)


class WiederholungIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    baustein: int | None = Field(default=None, ge=0, le=50)


class VokabelElternIn(BaseModel):
    """A word of the child's Vokabelbuch; de is needed only to add a new word."""
    model_config = ConfigDict(extra="forbid")
    en: str = Field(min_length=1, max_length=60)
    de: str = Field(default="", max_length=60)


class UpdateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    stand: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")


class VorlageIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    vorlage: str = Field(default="emily", pattern="^(emily|aaron)$")


class FigurResetIn(VorlageIn):
    lernstand: bool = False  # also delete the Lernstand of every child (the shared history with the figure)


class CharakterIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=2, max_length=20)
    geschlecht: str = Field(pattern="^(maedchen|junge)$")
    beschreibung: str = Field(min_length=20, max_length=2500)


class KindNameIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=20)


class KinderReihenfolgeIn(BaseModel):
    """The ids of all children in their new order."""
    model_config = ConfigDict(extra="forbid")
    kinder: list[str] = Field(min_length=1, max_length=MAX_PROFILE)


# ---------- cleaning ----------

def clean_list(items: list[str], max_len: int) -> list[str]:
    out: list[str] = []
    for item in items:
        item = " ".join(str(item).split())[:max_len]
        if item and item not in out:
            out.append(item)
    return out


def einstellungen_werte(body: EinstellungenIn) -> tuple[dict, dict]:
    """(family values, child values) of the fields that were sent."""
    gesendet = body.model_dump(exclude_unset=True)
    familie: dict = {}
    kind: dict = {}
    for key, wert in gesendet.items():
        if key == "ortsliste":
            wert = clean_list(wert or [], 160)
        elif key == "sperrliste":
            wert = clean_list(wert or [], 40)
        elif key == "modell":
            wert = wert if wert in llm_mod.MODELLE else None
        elif key == "ollama_url":
            wert = llm_mod.ollama_basis(wert) if wert else None
        elif key in ("anbieter", "openai_modell", "ollama_modell"):
            pass  # checked by the patterns; None = the value from .env
        elif wert is None:
            continue  # a child field sent empty: keep the value
        (familie if key in FAMILIE_EINSTELLUNGEN else kind)[key] = wert
    assert set(kind) <= set(KIND_EINSTELLUNGEN)
    return familie, kind


def familie_werte(body: FamilieEinstellungenIn) -> dict:
    return {"ortsliste": clean_list(body.ortsliste, 160), "sperrliste": clean_list(body.sperrliste, 40),
            "stt_modell": body.stt_modell, "modell": body.modell if body.modell in llm_mod.MODELLE else None,
            "anbieter": body.anbieter, "openai_modell": body.openai_modell, "ollama_modell": body.ollama_modell,
            "ollama_url": llm_mod.ollama_basis(body.ollama_url) if body.ollama_url else None}


def kind_werte(body: KindEinstellungenIn) -> dict:
    return body.model_dump()


def lernstoff_werte(body: LernstoffIn) -> dict:
    vok, seen = [], set()
    for v in body.vokabeln:
        en, de = " ".join(v.en.split()), " ".join(v.de.split())
        if en.lower() not in seen:
            seen.add(en.lower())
            vok.append({"en": en, "de": de})
    return {
        "vokabeln": vok,
        "themen": clean_list(body.themen, 80),
        "grammatik": [{"thema": " ".join(g.thema.split()), "hinweis": " ".join(g.hinweis.split())}
                      for g in body.grammatik],
    }


def charakter_werte(body: CharakterIn, alt: str) -> dict | str:
    """Cleaned character, or an error text for the parents."""
    name = " ".join(body.name.split())
    if not NAME_RE.match(name):
        return "Der Name darf nur Buchstaben, Leerzeichen und Bindestriche enthalten."
    text = body.beschreibung.replace("\r\n", "\n").strip()
    # The description must not be able to close the persona block or look like a section heading.
    if re.search(r"</?\s*persona", text, re.IGNORECASE) or re.search(r"^\s*#\s*\d", text, re.MULTILINE):
        return "Bitte keine Abschnittsüberschriften wie „# 7“ und keine <persona>-Marken verwenden."
    # A renamed figure must not keep the old name in its description (two names confuse the model).
    for old in ({alt} | {v["name"] for v in VORLAGEN.values()}) - {name}:
        text = re.sub(rf"\b{re.escape(old)}(?=s?\b)", name, text)
    return {"name": name, "geschlecht": body.geschlecht, "beschreibung": text}
