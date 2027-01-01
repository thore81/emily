"""Child profiles: siblings use EMILY separately.

Each child has its own folder below <data>/kinder/<id>/ with everything that belongs to the child: Lernstand,
course position (Lernweg), learning memory (words), school material, usage, counters and its own settings
(daily limit, child page). The figure, the models, the place and block lists, the API key and the PIN are
shared by the family and stay in the data folder itself.

The list of profiles is <data>/profile.json: {"profile": [{"id", "name", "angelegt"}], "umzug": id | None}.
Data of installations before profiles (files directly in the data folder) is moved into the first profile
once; "umzug" marks a move that was interrupted, so it is finished at the next start.
"""
from __future__ import annotations

import re
import secrets
import shutil
import threading
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from zoneinfo import ZoneInfo

from . import kleidung
from .lehrplan import Katalog, LehrplanStore
from .store import (
    FAMILIE_EINSTELLUNGEN,
    KIND_EINSTELLUNGEN,
    CharacterStore,
    CounterStore,
    ExerciseStore,
    Heute,
    KinderPinStore,
    LernstandStore,
    MaterialStore,
    NachbereitungStore,
    SettingsStore,
    SprechStore,
    UsageStore,
    WiederholStore,
    _read,
    _write,
    tagesuhr,
)

MAX_PROFILE = 6
ORDNER = "kinder"
LISTE = "profile.json"
CHARAKTER = "charakter.json"  # the figure of one child
ERSTER_NAME = "Kind 1"  # the first profile of an existing installation; the parents rename it
ID_RE = re.compile(r"^[0-9a-f]{8}$")
NAME_RE = re.compile(r"^[A-Za-zÄÖÜäöüßÀ-ÿ][A-Za-zÄÖÜäöüßÀ-ÿ0-9 \-]{0,19}$")
# Files of one child (before profiles they lay directly in the data folder).
KIND_DATEIEN = ("lernstand.json", "lehrplan.json", "wiederholung.json", "lernstoff.json", "nutzung.json",
                "zaehler.json", "uebungen.json", "sprechen.json", "nachbereitung.json", "vokabelbuch.json",
                "abfrage.json", "vokabelbuch.alt.json", "abfrage.alt.json")

# Avatars a child can choose: id -> (kind of picture, name). Drawn only, no uploads.
AVATARE = {"ninja": ("manga", "Ninja"), "gamerin": ("manga", "Gamerin"), "magier": ("manga", "Magier"),
           "skaterin": ("manga", "Skaterin"), "pilotin": ("manga", "Pilotin"), "cyborg": ("manga", "Cyborg"),
           "kitsune": ("monster", "Kitsune"), "vampirin": ("monster", "Vampirin"), "werwolf": ("monster", "Werwolf"),
           "oni": ("monster", "Oni"), "schatten": ("monster", "Schatten")}


def avatar_bild(avatar: str | None) -> str | None:
    """File name in app/static/bilder; None for the first letter of the name."""
    return f"avatar_{AVATARE[avatar][0]}_{avatar}.svg" if avatar in AVATARE else None

_lock = threading.Lock()


@dataclass
class Profil:
    """One child with its stores. Built by ProfilVerwaltung; never kept across a deletion."""
    id: str
    name: str
    ordner: Path
    einstellungen: SettingsStore
    lernstand: LernstandStore
    lehrplan: LehrplanStore
    wiederholung: WiederholStore
    listen: WiederholStore  # state of the words practised from the level lists (emily.dienste.listen)
    lernstoff: MaterialStore
    usage: UsageStore
    counters: CounterStore
    uebungen: ExerciseStore
    sprechen: SprechStore
    nachbereitung: NachbereitungStore
    charakter: CharacterStore
    pin: KinderPinStore

    def kurz(self) -> dict:
        return {"id": self.id, "name": self.name}

    def avatar(self) -> str | None:
        a = self.einstellungen.get()["avatar"]
        return a if isinstance(a, str) and a in AVATARE else None

    def kleidung(self) -> dict[str, str]:
        """Everything the child has put on; kept when it changes its avatar."""
        return kleidung.pruefe(self.einstellungen.get()["kleidung"])

    def avatar_daten(self) -> dict:
        """The avatar with the pieces to draw on top of it, in drawing order."""
        a = self.avatar()
        return {"avatar": a, "bild": avatar_bild(a), "kleidung": kleidung.ebenen(a, self.kleidung())}


def pruefe_name(name: str) -> str | None:
    """The cleaned name, or None if it is not a short first name or nickname."""
    name = " ".join(str(name or "").split())
    return name if NAME_RE.match(name) else None


class ProfilVerwaltung:
    """The family's child profiles: list, create, rename, delete, and the stores of each child."""

    def __init__(self, data_dir: Path, tz: ZoneInfo | Heute, katalog: Callable[[], Katalog]):
        self.data_dir = data_dir
        self.heute = tagesuhr(tz)
        self._katalog = katalog
        self._cache: dict[str, Profil] = {}
        with _lock:
            self._einrichten()

    # ---- list file ----

    def _liste_lesen(self) -> dict:
        data = _read(self.data_dir / LISTE, None)
        if not isinstance(data, dict) or not isinstance(data.get("profile"), list):
            return {"profile": [], "umzug": None}
        profile = [p for p in data["profile"] if isinstance(p, dict) and ID_RE.match(str(p.get("id", "")))
                   and isinstance(p.get("name"), str)]
        umzug = data.get("umzug") if ID_RE.match(str(data.get("umzug") or "")) else None
        return {"profile": profile[:MAX_PROFILE], "umzug": umzug}

    def _liste_schreiben(self, data: dict) -> None:
        _write(self.data_dir / LISTE, data)

    def _einrichten(self) -> None:
        """First start: one profile. Data from before profiles moves into it (once; resumed if interrupted)."""
        data = self._liste_lesen()
        if not data["profile"]:
            pid = secrets.token_hex(4)
            data = {"profile": [{"id": pid, "name": ERSTER_NAME, "angelegt": self.heute().isoformat()}],
                    "umzug": pid}
            self._liste_schreiben(data)  # first the list with the open move, then the files
        if data["umzug"]:
            self._umziehen(data["umzug"])
            data["umzug"] = None
            self._liste_schreiben(data)
        self._figur_verteilen(data)

    def _figur_verteilen(self, data: dict) -> None:
        """Before the figure was per child it lay in the data folder: every child gets a copy (children that
        already have one keep theirs), then the family file is removed. Safe to resume after an interruption."""
        alt = self.data_dir / CHARAKTER
        if not alt.exists():
            return
        for eintrag in data["profile"]:
            ziel = self.data_dir / ORDNER / eintrag["id"]
            ziel.mkdir(parents=True, exist_ok=True)
            if not (ziel / CHARAKTER).exists():
                shutil.copyfile(alt, ziel / CHARAKTER)
        alt.unlink()

    def _umziehen(self, pid: str) -> None:
        """Move the child's files from the data folder into its profile folder, and its settings."""
        ziel = self.data_dir / ORDNER / pid
        ziel.mkdir(parents=True, exist_ok=True)
        for name in KIND_DATEIEN:
            alt = self.data_dir / name
            if alt.exists() and not (ziel / name).exists():
                alt.replace(ziel / name)
        alt_einst = _read(self.data_dir / "einstellungen.json", {})
        if isinstance(alt_einst, dict) and not (ziel / "einstellungen.json").exists():
            werte = {k: alt_einst[k] for k in KIND_EINSTELLUNGEN if k in alt_einst}
            if werte:
                _write(ziel / "einstellungen.json", werte)
                # the family file keeps only family settings
                _write(self.data_dir / "einstellungen.json",
                       {k: alt_einst[k] for k in FAMILIE_EINSTELLUNGEN if k in alt_einst})

    # ---- reading ----

    def liste(self) -> list[dict]:
        return [{"id": p["id"], "name": p["name"]} for p in self._liste_lesen()["profile"]]

    def auswahl(self) -> list[dict]:
        """The children as the child page shows them: „Wer übt heute?“."""
        return [{**p.kurz(), **p.avatar_daten(), "pin": bool(p.pin.hash())} for p in self.alle()]

    def fuer_eltern(self) -> list[dict]:
        """The children as the parents' area lists them. The parents see that there is a PIN, never which."""
        return [{**p.kurz(), "pin": bool(p.pin.hash())} for p in self.alle()]

    def hole(self, pid: str | None) -> Profil | None:
        if not pid or not ID_RE.match(pid):
            return None
        eintrag = next((p for p in self._liste_lesen()["profile"] if p["id"] == pid), None)
        if eintrag is None:
            self._cache.pop(pid, None)
            return None
        p = self._cache.get(pid)
        if p is None:
            p = self._cache[pid] = self._baue(pid, eintrag["name"])
        p.name = eintrag["name"]
        return p

    def standard(self) -> Profil:
        """The first child: used where no child is named (one child, older clients)."""
        p = self.hole(self.liste()[0]["id"])
        assert p is not None
        return p

    def alle(self) -> list[Profil]:
        return [p for p in (self.hole(e["id"]) for e in self.liste()) if p is not None]

    def _baue(self, pid: str, name: str) -> Profil:
        d = self.data_dir / ORDNER / pid
        d.mkdir(parents=True, exist_ok=True)
        tz = self.heute
        return Profil(
            id=pid, name=name, ordner=d,
            einstellungen=SettingsStore(d, KIND_EINSTELLUNGEN),
            lernstand=LernstandStore(d),
            lehrplan=LehrplanStore(d, self._katalog()),
            wiederholung=WiederholStore(d, tz),
            listen=WiederholStore(d, tz, "listen.json"),
            lernstoff=MaterialStore(d),
            usage=UsageStore(d, tz),
            counters=CounterStore(d, tz),
            uebungen=ExerciseStore(d, tz),
            sprechen=SprechStore(d, tz),
            nachbereitung=NachbereitungStore(d, tz),
            charakter=CharacterStore(d),
            pin=KinderPinStore(d),
        )

    def setze_katalog(self, katalog: Katalog) -> None:
        """A new course file: every child's course position uses it from now on."""
        for p in self._cache.values():
            p.lehrplan.katalog = katalog

    # ---- changing ----

    def anlegen(self, name: str) -> Profil | str:
        sauber = pruefe_name(name)
        if sauber is None:
            return "Der Name darf nur Buchstaben, Ziffern, Leerzeichen und Bindestriche haben (höchstens 20)."
        with _lock:
            data = self._liste_lesen()
            if len(data["profile"]) >= MAX_PROFILE:
                return f"Es gibt schon {MAX_PROFILE} Kinder. Mehr gehen nicht."
            if any(p["name"].lower() == sauber.lower() for p in data["profile"]):
                return "Diesen Namen gibt es schon."
            pid = secrets.token_hex(4)
            data["profile"].append({"id": pid, "name": sauber, "angelegt": self.heute().isoformat()})
            self._liste_schreiben(data)
        p = self.hole(pid)
        assert p is not None
        return p

    def umbenennen(self, pid: str, name: str) -> str | None:
        sauber = pruefe_name(name)
        if sauber is None:
            return "Der Name darf nur Buchstaben, Ziffern, Leerzeichen und Bindestriche haben (höchstens 20)."
        with _lock:
            data = self._liste_lesen()
            eintrag = next((p for p in data["profile"] if p["id"] == pid), None)
            if eintrag is None:
                return "Dieses Kind gibt es nicht."
            if any(p["name"].lower() == sauber.lower() and p["id"] != pid for p in data["profile"]):
                return "Diesen Namen gibt es schon."
            eintrag["name"] = sauber
            self._liste_schreiben(data)
        return None

    def sortieren(self, ids: list[str]) -> str | None:
        """The order on the child page and in the parents' area. ids must name every child exactly once."""
        with _lock:
            data = self._liste_lesen()
            nach_id = {p["id"]: p for p in data["profile"]}
            if len(ids) != len(nach_id) or set(ids) != set(nach_id):
                return "Die Liste der Kinder hat sich geändert. Bitte noch einmal sortieren."
            data["profile"] = [nach_id[i] for i in ids]
            self._liste_schreiben(data)
        return None

    def loeschen(self, pid: str) -> str | None:
        """Remove a child with all its data (the folder is deleted). The last child cannot be deleted."""
        with _lock:
            data = self._liste_lesen()
            if not any(p["id"] == pid for p in data["profile"]):
                return "Dieses Kind gibt es nicht."
            if len(data["profile"]) <= 1:
                return "Das letzte Kind kann nicht gelöscht werden."
            data["profile"] = [p for p in data["profile"] if p["id"] != pid]
            self._liste_schreiben(data)
            self._cache.pop(pid, None)
            shutil.rmtree(self.data_dir / ORDNER / pid, ignore_errors=True)
        return None

    def ersetze_alle(self, namen: list[str]) -> list[Profil]:
        """Restoring a family backup: all children are replaced by new, empty profiles with these names."""
        with _lock:
            alt = self._liste_lesen()["profile"]
            neu = [{"id": secrets.token_hex(4), "name": n, "angelegt": self.heute().isoformat()}
                   for n in namen[:MAX_PROFILE]]
            self._liste_schreiben({"profile": neu, "umzug": None})
            for p in alt:
                self._cache.pop(p["id"], None)
                shutil.rmtree(self.data_dir / ORDNER / p["id"], ignore_errors=True)
        return [p for p in (self.hole(e["id"]) for e in neu) if p is not None]

    def leeren(self, pid: str) -> Profil | None:
        """Restoring one child into an existing profile: its folder is emptied, the name and the PIN stay."""
        with _lock:
            if not any(p["id"] == pid for p in self._liste_lesen()["profile"]):
                return None
            self._cache.pop(pid, None)
            pin = KinderPinStore(self.data_dir / ORDNER / pid).hash()
            shutil.rmtree(self.data_dir / ORDNER / pid, ignore_errors=True)
        p = self.hole(pid)
        if p is not None and pin:
            p.pin.save(pin)
        return p
