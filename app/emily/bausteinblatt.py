"""Worksheets per building block (parents' area): made once by Claude, kept in the data volume.

The cache key is a hash of grade and block content, so a course update with changed content makes a new sheet.
Claude's answer is checked and shortened before it is stored or printed.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .store import _lock, _read, _write


def schluessel(klasse: int, baustein: dict) -> str:
    roh = json.dumps({"klasse": klasse, **baustein}, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(roh.encode("utf-8")).hexdigest()[:20]


def auftrag(klasse: int, schulform: dict, baustein: dict) -> str:
    return (f"Klassenstufe: {klasse}\nSchulform: {schulform['name']}. {schulform.get('niveau', '')}\n"
            f"Baustein: {baustein['titel']}\nWortschatz: {', '.join(baustein['wortschatz'])}\n"
            f"Grammatik: {'; '.join(baustein['grammatik'])}")


def _s(v, n: int) -> str:
    return v.strip()[:n] if isinstance(v, str) else ""


def bereinige(data) -> dict | None:
    """Only the expected fields, with sane lengths; a grammar sentence needs exactly one gap."""
    if not isinstance(data, dict):
        return None
    vok = []
    for v in data.get("vokabeln") or []:
        if isinstance(v, dict) and _s(v.get("en"), 60) and _s(v.get("de"), 80):
            vok.append({"en": _s(v["en"], 60), "de": _s(v["de"], 80)})
    gram = []
    for g in (data.get("grammatik") or [])[:3]:
        if not isinstance(g, dict) or not _s(g.get("thema"), 60):
            continue
        saetze = []
        for z in (g.get("saetze") or [])[:8]:
            if isinstance(z, dict) and _s(z.get("satz"), 200).count("___") == 1 and _s(z.get("loesung"), 60):
                saetze.append({"satz": _s(z["satz"], 200), "loesung": _s(z["loesung"], 60)})
        if saetze:
            gram.append({"thema": _s(g["thema"], 60), "anleitung": _s(g.get("anleitung"), 200), "saetze": saetze})
    if not vok and not gram:
        return None
    return {"vokabeln": vok[:30], "grammatik": gram}


class BlattCache:
    def __init__(self, data_dir: Path):
        self.dir = data_dir / "blaetter"

    def get(self, key: str) -> dict | None:
        return bereinige(_read(self.dir / f"{key}.json", None))

    def save(self, key: str, inhalt: dict) -> None:
        with _lock:
            _write(self.dir / f"{key}.json", inhalt)

    def vorhanden(self) -> set[str]:
        if not self.dir.exists():
            return set()
        return {p.stem for p in self.dir.glob("*.json")}
