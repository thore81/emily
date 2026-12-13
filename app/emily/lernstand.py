"""Learning record (Lernstand): schema, cleaning and merging of one finished session.

Based on prompt part C (version 3), extended with "hilfe_noetig" and "uebungen" (version 4, agreed with the
parents for the reports). Only linguistic observations: words, structures, error types, categories, numbers.
Unknown fields are dropped, every string is shortened and passed through the privacy filter.
"""
from __future__ import annotations

import copy
import re
from typing import Any

import jsonschema

from .privacy import filter_text
from .sprachstand import neue_stufe
from .stufen import STUFEN

VERSION = 4
MAX_SESSIONS = 60
MAX_STR = 60

_str = {"type": "string", "maxLength": MAX_STR}
_strs = {"type": "array", "items": _str}
_stufe = {"type": "string", "enum": STUFEN}

# A new word of a session. "de": its German meaning, as in a vocabulary book (older files have none).
_NEUES_WORT = {
    "type": "object",
    "properties": {"wort": _str, "de": _str, "verstanden": {"type": "string", "enum": ["ja", "teilweise", "nein"]}},
    "required": ["wort", "verstanden"],
    "additionalProperties": False,
}

SESSION_FIELDS = {
    "themen": _strs,
    "verstaendnis": {"type": "string", "enum": ["meist ohne Hilfe", "teils mit Hilfe", "oft mit Hilfe"]},
    "antwortlaenge": {"type": "string", "enum": ["Wörter", "kurze Sätze", "ganze Sätze", "mehrere Sätze"]},
    "deutschanteil": {"type": "string", "enum": ["selten", "manchmal", "oft"]},
    "neue_woerter": {"type": "array", "items": _NEUES_WORT},
    "neue_strukturen": _strs,
    "pruefungen_nach_oben": {
        "type": "array",
        "items": {
            "type": "object",
            "properties": {"von": _stufe, "nach": _stufe,
                           "ergebnis": {"type": "string", "enum": ["verstanden", "nicht verstanden"]}},
            "required": ["von", "nach", "ergebnis"],
            "additionalProperties": False,
        },
    },
    "fokusfehler": _strs,
    "selbstkorrektur": {"type": "string", "enum": ["ja", "teilweise", "nein"]},
    "hilfe_noetig": _strs,
    "uebungen": {
        "type": "array",
        "items": {
            "type": "object",
            "properties": {
                "art": {"type": "string", "enum": ["vokabel", "grammatik"]},
                "inhalt": _str,
                "ergebnis": {"type": "string", "enum": ["richtig", "teilweise", "falsch"]},
            },
            "required": ["art", "inhalt", "ergebnis"],
            "additionalProperties": False,
        },
    },
}

SESSION_SCHEMA = {
    "type": "object",
    "properties": {"datum": {"type": "string", "format": "date"}, "dauer_min": {"type": "integer", "minimum": 0},
                   **SESSION_FIELDS,
                   # what this session showed, conversation and grammar apart (sprachstand.py)
                   "einschaetzung": {"type": "object", "properties": {"gespraech": _stufe, "grammatik": _stufe},
                                     "required": ["gespraech", "grammatik"], "additionalProperties": False}},
    "required": ["datum", "dauer_min"],
    "additionalProperties": False,
}

FILE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "version": {"type": "integer"},
        "aktuelle_stufe": _stufe,  # the conversation: how the figure speaks and what it asks of the child
        "stufe_grammatik": _stufe,  # how correct the child speaks; missing until the first assessment
        "begruendung_gespraech": {"type": "string", "maxLength": 200},
        "begruendung_grammatik": {"type": "string", "maxLength": 200},
        "sitzungen": {"type": "array", "items": SESSION_SCHEMA},
        "wortschatz_wiederholen": _strs,
        "wiederkehrende_fehler": _strs,
        "stufenwechsel": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"datum": {"type": "string", "format": "date"}, "von": _stufe, "nach": _stufe,
                               "begruendung": {"type": "string", "maxLength": 200}},
                "required": ["datum", "von", "nach", "begruendung"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["version", "aktuelle_stufe", "sitzungen", "wortschatz_wiederholen", "wiederkehrende_fehler",
                 "stufenwechsel"],
    "additionalProperties": False,
}

# What the model returns at the end of a session (structured output; date and duration come from the server).
END_SCHEMA = {
    "type": "object",
    "properties": {
        "aktuelle_stufe": _stufe,
        **SESSION_FIELDS,
        # at the end of a session the model always gives the meaning
        "neue_woerter": {"type": "array", "items": {**_NEUES_WORT, "required": ["wort", "de", "verstanden"]}},
        "wortschatz_wiederholen": _strs,
        "wiederkehrende_fehler": _strs,
        "stufenwechsel_begruendung": {"type": "string"},
    },
    "required": ["aktuelle_stufe", *SESSION_FIELDS.keys(), "wortschatz_wiederholen", "wiederkehrende_fehler",
                 "stufenwechsel_begruendung"],
    "additionalProperties": False,
}


def _strip_limits(schema):
    """Structured outputs accept a subset of JSON Schema; length limits are enforced by clean() instead."""
    if isinstance(schema, dict):
        return {k: _strip_limits(v) for k, v in schema.items() if k not in ("maxLength", "minimum", "format")}
    if isinstance(schema, list):
        return [_strip_limits(v) for v in schema]
    return schema


END_SCHEMA_API = _strip_limits(END_SCHEMA)

END_MESSAGE = (
    "[Laufzeitumgebung: Die Sitzung ist beendet. Erstelle jetzt die Einträge für die Lernstandsdatei nach "
    "Abschnitt 10, nur aus diesem Gespräch und der bisherigen Lernstandsdatei. Nur sprachliche Beobachtungen: "
    "Wörter, Strukturen, Fehlertypen, Kategorien. Niemals Namen, Orte, Zitate persönlicher Inhalte, Gefühle "
    "oder Gesundheitsangaben. themen: kurze englische Stichworte (z. B. animals). hilfe_noetig: kurze "
    "sprachliche Bereiche, in denen das Kind Hilfe brauchte (z. B. simple past, Wortschatz Essen). neue_woerter: "
    "jedes neue englische Wort mit seiner deutschen Bedeutung in de, kurz wie im Vokabelheft (z. B. wort chase, "
    "de jagen). uebungen: jede "
    "Übung nach Abschnitt 12 mit Wort oder Grammatikthema und Ergebnis. stufenwechsel_begruendung: ein Satz, "
    "wenn sich die Stufe ändert, sonst leer.]"
)


def clean(value, schema, sperrliste: list[str]):
    """Return value reduced to the schema: unknown fields dropped, invalid items removed, strings shortened."""
    t = schema.get("type")
    if t == "object":
        if not isinstance(value, dict):
            return None
        out = {}
        for key, sub in schema.get("properties", {}).items():
            if key in value:
                v = clean(value[key], sub, sperrliste)
                if v is not None:
                    out[key] = v
        if any(k not in out for k in schema.get("required", [])):
            return None
        return out
    if t == "array":
        if not isinstance(value, list):
            return None
        items = [clean(v, schema["items"], sperrliste) for v in value[:40]]
        return [v for v in items if v not in (None, "")]
    if t == "string":
        if not isinstance(value, str):
            return None
        if schema.get("format") == "date":  # set by the server; must not go through the number filter
            return value if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value) else None
        s = filter_text(" ".join(value.split())[: schema.get("maxLength", 200)], sperrliste)
        if "enum" in schema and s not in schema["enum"]:
            return None
        return s
    if t == "integer":
        return value if isinstance(value, int) and not isinstance(value, bool) else None
    return None


def empty_file(stufe: str = "S2") -> dict:
    return {"version": VERSION, "aktuelle_stufe": stufe, "sitzungen": [], "wortschatz_wiederholen": [],
            "wiederkehrende_fehler": [], "stufenwechsel": []}


def clean_file(data, sperrliste: list[str] | None = None) -> dict | None:
    """Clean a whole Lernstand file and validate it against FILE_SCHEMA. None if unusable."""
    if not isinstance(data, dict):
        return None
    stufe = data.get("aktuelle_stufe")
    base = empty_file(stufe if isinstance(stufe, str) and stufe in STUFEN else "S2")
    base.update({k: v for k, v in data.items() if k in FILE_SCHEMA["properties"]})
    base["version"] = VERSION
    out = clean(base, FILE_SCHEMA, sperrliste or [])
    if out is None:
        return None
    out["sitzungen"] = out["sitzungen"][-MAX_SESSIONS:]
    jsonschema.validate(out, FILE_SCHEMA)
    return out


def merge_session(existing: dict | None, result: dict, datum: str, dauer_min: int,
                  sperrliste: list[str], einschaetzung: dict | None = None, sofort: bool = False) -> dict:
    """Add one finished session (model result, already structured) to the Lernstand file. ``einschaetzung``: the
    separate assessment (sprachstand.py); with it the levels follow its rules, not the model's own level."""
    current = copy.deepcopy(existing) if existing else empty_file()
    res = clean(result, _strip_required(END_SCHEMA), sperrliste) or {}
    session = {"datum": datum, "dauer_min": max(0, int(dauer_min))}
    session.update({k: res[k] for k in SESSION_FIELDS if k in res})
    letzte: dict = next((s["einschaetzung"] for s in reversed(current.get("sitzungen", []))
                         if s.get("einschaetzung")), {})
    if einschaetzung:
        session["einschaetzung"] = {x: einschaetzung[x] for x in ("gespraech", "grammatik")}
    current.setdefault("sitzungen", []).append(session)

    old = existing.get("aktuelle_stufe") if existing else None  # first session: placement, not a change
    new = res.get("aktuelle_stufe") or old or "S2"
    grund = res.get("stufenwechsel_begruendung") or ""
    if einschaetzung:
        erste = not current.get("stufe_grammatik")
        new = neue_stufe(old, einschaetzung["gespraech"], letzte.get("gespraech"), sofort or erste)
        current["stufe_grammatik"] = neue_stufe(current.get("stufe_grammatik"), einschaetzung["grammatik"],
                                                letzte.get("grammatik"), sofort)
        grund = einschaetzung["begruendung_gespraech"]
        for x in ("begruendung_gespraech", "begruendung_grammatik"):
            current[x] = einschaetzung[x]
    if old and new != old:
        current.setdefault("stufenwechsel", []).append({
            "datum": datum, "von": old, "nach": new,
            "begruendung": grund[:200],
        })
    current["aktuelle_stufe"] = new
    if "wortschatz_wiederholen" in res:
        current["wortschatz_wiederholen"] = res["wortschatz_wiederholen"][:20]
    if "wiederkehrende_fehler" in res:
        current["wiederkehrende_fehler"] = res["wiederkehrende_fehler"][:10]
    return clean_file(current, sperrliste) or empty_file(new)


def _strip_required(schema: dict) -> dict:
    """For merging, missing fields in the model result are allowed (they are simply not written)."""
    s = dict(schema)
    s["required"] = []
    return s
