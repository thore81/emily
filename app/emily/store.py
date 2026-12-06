"""Small JSON file stores in the data volume.

Stored content is limited to dates, numbers and parent settings. Never chat content.
"""
from __future__ import annotations

import json
import os
import tempfile
import threading
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from .parser import COUNTED_META as META_KINDS

_lock = threading.Lock()


def _read(path: Path, default):
    try:
        with path.open("r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default
    except (json.JSONDecodeError, OSError):
        return default


def _write(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def today(tz: ZoneInfo) -> date:
    return datetime.now(tz).date()


def _is_day(key) -> bool:
    try:
        return isinstance(key, str) and len(key) == 10 and date.fromisoformat(key).isoformat() == key
    except ValueError:
        return False


def _count(v) -> int:
    """Non-negative whole number from an imported value (bad values count as 0)."""
    try:
        return max(0, min(int(v), 10**6))
    except (TypeError, ValueError):
        return 0


def _raw_days(path: Path) -> dict:
    data = _read(path, {})
    return data if isinstance(data, dict) else {}


class CounterStore:
    """Refusal counters per day: {"2026-12-05": {"hausaufgabe": 1, "manipulation": 0}}."""

    KEEP_DAYS = 400

    def __init__(self, data_dir: Path, tz: ZoneInfo):
        self.path = data_dir / "zaehler.json"
        self.tz = tz

    def add(self, kinds: set[str]) -> None:
        kinds = {k for k in kinds if k in META_KINDS}
        if not kinds:
            return
        with _lock:
            data = _read(self.path, {})
            if not isinstance(data, dict):
                data = {}
            day = today(self.tz).isoformat()
            entry = data.get(day) if isinstance(data.get(day), dict) else {}
            clean = {k: int(entry.get(k, 0)) for k in META_KINDS}
            for k in kinds:
                clean[k] += 1
            data[day] = clean
            cutoff = (today(self.tz) - timedelta(days=self.KEEP_DAYS)).isoformat()
            data = {d: v for d, v in data.items() if d >= cutoff}
            _write(self.path, data)

    def last_days(self, days: int = 30) -> dict[str, dict[str, int]]:
        data = _read(self.path, {})
        start = today(self.tz) - timedelta(days=days - 1)
        out = {}
        for i in range(days):
            d = (start + timedelta(days=i)).isoformat()
            entry = data.get(d, {}) if isinstance(data, dict) else {}
            out[d] = {k: int(entry.get(k, 0)) for k in META_KINDS}
        return out

    def all(self) -> dict:
        return _raw_days(self.path)

    def replace(self, data: dict) -> None:
        """Import: only valid days and the known counters, as whole numbers."""
        clean = {d: {k: _count((v or {}).get(k, 0)) for k in META_KINDS}
                 for d, v in data.items() if _is_day(d) and isinstance(v, dict)}
        with _lock:
            _write(self.path, dict(sorted(clean.items())[-self.KEEP_DAYS:]))


DEFAULT_SETTINGS = {
    "tageslimit_min": 15,
    "ausnahme_datum": None,
    "ortsliste": [],
    "sperrliste": [],
    "untertitel_standard": True,
    "stt_modell": None,  # None = default of the stt service (STT_MODEL)
    "wort_einzeln": True,  # S1/S2: repeat a new English word on its own before explaining it
    "wortliste": True,  # show the session word list (and worksheet download) on the child page
    "modell": None,  # conversation model (llm.MODELLE); None = EMILY_MODEL from .env
}


class SettingsStore:
    """Parent settings (edited in the parents' area, milestone 3)."""

    def __init__(self, data_dir: Path):
        self.path = data_dir / "einstellungen.json"

    def get(self) -> dict:
        data = _read(self.path, {})
        out = dict(DEFAULT_SETTINGS)
        if isinstance(data, dict):
            for k in DEFAULT_SETTINGS:
                if k in data:
                    out[k] = data[k]
        return out

    def save(self, values: dict) -> None:
        with _lock:
            current = self.get()
            for k in DEFAULT_SETTINGS:
                if k in values:
                    current[k] = values[k]
            _write(self.path, current)


class PinStore:
    """Parents' PIN and recovery code, both only as scrypt hashes (eltern_pin.json in the data volume).

    A PIN set in the browser wins over EMILY_ELTERN_PIN_HASH from .env (older installations).
    """

    def __init__(self, data_dir: Path, env_hash: str = ""):
        self.path = data_dir / "eltern_pin.json"
        self.env_hash = env_hash

    def _data(self) -> dict:
        data = _read(self.path, {})
        return data if isinstance(data, dict) else {}

    def pin_hash(self) -> str:
        return str(self._data().get("pin") or self.env_hash or "")

    def code_hash(self) -> str:
        return str(self._data().get("code") or "")

    def save(self, pin_hash: str, code_hash: str | None = None) -> None:
        """Store a new PIN hash; code_hash None keeps the existing recovery code."""
        with _lock:
            data = self._data()
            data["pin"] = pin_hash
            if code_hash is not None:
                data["code"] = code_hash
            _write(self.path, {"pin": data["pin"], "code": data.get("code", "")})


class ApiKeyStore:
    """Claude API key entered in the parents' area (data/api_key, readable only by the app user).

    Never part of the backup file and never sent back to the browser (only its last 4 characters).
    """

    def __init__(self, data_dir: Path):
        self.path = data_dir / "api_key"

    def get(self) -> str:
        try:
            return self.path.read_text(encoding="utf-8").strip()
        except (FileNotFoundError, OSError):
            return ""

    def save(self, key: str) -> None:
        with _lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_name(".api_key.tmp")
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(key)
            os.replace(tmp, self.path)

    def delete(self) -> None:
        with _lock:
            try:
                self.path.unlink()
            except FileNotFoundError:
                pass


class LernstandStore:
    """Read and delete here; writing and schema validation follow in milestone 4."""

    def __init__(self, data_dir: Path):
        self.path = data_dir / "lernstand.json"

    def get(self) -> dict | None:
        data = _read(self.path, None)
        return data if isinstance(data, dict) else None

    def save(self, data: dict) -> None:
        """Only already cleaned and schema-validated data (see lernstand.clean_file)."""
        with _lock:
            _write(self.path, data)

    def delete(self) -> None:
        with _lock:
            try:
                self.path.unlink()
            except FileNotFoundError:
                pass


class UsageStore:
    """Usage seconds per day (Europe/Berlin): {"2026-12-05": 431}. Numbers only."""

    KEEP_DAYS = 400

    def __init__(self, data_dir: Path, tz: ZoneInfo):
        self.path = data_dir / "nutzung.json"
        self.tz = tz

    def add(self, seconds: float) -> None:
        if seconds <= 0:
            return
        with _lock:
            data = _read(self.path, {})
            if not isinstance(data, dict):
                data = {}
            day = today(self.tz).isoformat()
            data[day] = round(float(data.get(day, 0)) + seconds, 1)
            cutoff = (today(self.tz) - timedelta(days=self.KEEP_DAYS)).isoformat()
            _write(self.path, {d: v for d, v in data.items() if d >= cutoff})

    def seconds_today(self) -> float:
        data = _read(self.path, {})
        return float(data.get(today(self.tz).isoformat(), 0)) if isinstance(data, dict) else 0.0

    def last_days(self, days: int = 30) -> dict[str, int]:
        data = _read(self.path, {})
        data = data if isinstance(data, dict) else {}
        start = today(self.tz) - timedelta(days=days - 1)
        return {(start + timedelta(days=i)).isoformat(): int(float(data.get((start + timedelta(days=i)).isoformat(), 0)) // 60)
                for i in range(days)}

    def all(self) -> dict:
        return _raw_days(self.path)

    def replace(self, data: dict) -> None:
        """Import: only valid days, seconds capped at one day."""
        clean = {}
        for d, v in data.items():
            if _is_day(d) and isinstance(v, (int, float)) and not isinstance(v, bool):
                clean[d] = round(max(0.0, min(float(v), 86400.0)), 1)
        with _lock:
            _write(self.path, dict(sorted(clean.items())[-self.KEEP_DAYS:]))


UEBUNG_TYPEN = ("vokabel", "grammatik")
UEBUNG_ERGEBNISSE = ("richtig", "teilweise", "falsch")


class ExerciseStore:
    """Exercise results per day, numbers only: {"2026-12-05": {"vokabel": {"richtig": 2, ...}, ...}}."""

    KEEP_DAYS = 400

    def __init__(self, data_dir: Path, tz: ZoneInfo):
        self.path = data_dir / "uebungen.json"
        self.tz = tz

    def add(self, results: list[tuple[str, str]]) -> None:
        results = [(t, e) for t, e in results if t in UEBUNG_TYPEN and e in UEBUNG_ERGEBNISSE]
        if not results:
            return
        with _lock:
            data = _read(self.path, {})
            if not isinstance(data, dict):
                data = {}
            day = today(self.tz).isoformat()
            entry = data.get(day) if isinstance(data.get(day), dict) else {}
            clean = {t: {e: int((entry.get(t) or {}).get(e, 0)) for e in UEBUNG_ERGEBNISSE} for t in UEBUNG_TYPEN}
            for t, e in results:
                clean[t][e] += 1
            data[day] = clean
            cutoff = (today(self.tz) - timedelta(days=self.KEEP_DAYS)).isoformat()
            _write(self.path, {d: v for d, v in data.items() if d >= cutoff})

    def last_days(self, days: int = 30) -> dict[str, dict]:
        data = _read(self.path, {})
        data = data if isinstance(data, dict) else {}
        start = today(self.tz) - timedelta(days=days - 1)
        out = {}
        for i in range(days):
            d = (start + timedelta(days=i)).isoformat()
            if d in data:
                out[d] = data[d]
        return out

    def all(self) -> dict:
        return _raw_days(self.path)

    def replace(self, data: dict) -> None:
        """Import: only valid days, known exercise types and results, as whole numbers."""
        clean = {}
        for d, v in data.items():
            if _is_day(d) and isinstance(v, dict):
                clean[d] = {t: {e: _count(((v.get(t) or {}) if isinstance(v.get(t), dict) else {}).get(e, 0))
                                for e in UEBUNG_ERGEBNISSE} for t in UEBUNG_TYPEN}
        with _lock:
            _write(self.path, dict(sorted(clean.items())[-self.KEEP_DAYS:]))


DEFAULT_CHARAKTER_MD = """**Alter:** 10 Jahre, 5. Klasse

Emily wohnt in der Vorderpfalz in der Nähe von Grünstadt. Mutter Pfälzerin, Vater Brite und früher Soldat in der British Army. Emily ist zweisprachig aufgewachsen und spricht natürliches, kindgerechtes British English.

**Interessen:** Katzen, Pokémon, Kino, Freundschaften, Karate, Turnen, Schwimmen, Klavier.

**Wesen:** neugierig, fröhlich, geduldig und nie besserwisserisch.
"""

DEFAULT_CHARAKTER = {"name": "Emily", "geschlecht": "maedchen", "beschreibung": DEFAULT_CHARAKTER_MD}

AARON_MD = """**Alter:** 10 Jahre, 5. Klasse

Aaron wohnt im Wechselmodell in Kaiserslautern und Wattenheim. Die Mutter ist US-Amerikanerin, geboren und aufgewachsen in Bristol, und arbeitet im Militärkrankenhaus Landstuhl als Ärztin. Der Vater ist in Kaiserslautern aufgewachsen und Deutscher, lebt seit der Trennung in Wattenheim. Aaron ist zweisprachig aufgewachsen und spricht natürliches, kindgerechtes British English.

**Interessen:** Avengers, Pokémon, Freundschaften, Schwimmen, Basketball, Trompete.

**Wesen:** neugierig, fröhlich, geduldig und nie besserwisserisch.
"""

# Built-in characters the parents can pick in the parents' area. Emily is the default.
VORLAGEN = {
    "emily": DEFAULT_CHARAKTER,
    "aaron": {"name": "Aaron", "geschlecht": "junge", "beschreibung": AARON_MD},
}


class CharacterStore:
    """Name and character description set by the parents (Markdown)."""

    def __init__(self, data_dir: Path):
        self.path = data_dir / "charakter.json"

    def get(self) -> dict:
        data = _read(self.path, {})
        out = dict(DEFAULT_CHARAKTER)
        if isinstance(data, dict):
            for k in DEFAULT_CHARAKTER:
                if isinstance(data.get(k), str) and data[k].strip():
                    out[k] = data[k]
        return out

    def save(self, values: dict) -> None:
        with _lock:
            _write(self.path, {k: values[k] for k in DEFAULT_CHARAKTER})

    def reset(self) -> None:
        with _lock:
            try:
                self.path.unlink()
            except FileNotFoundError:
                pass


DEFAULT_LERNSTOFF = {"vokabeln": [], "themen": [], "grammatik": []}


class MaterialStore:
    """School material entered by the parents: vocabulary, topics, grammar."""

    def __init__(self, data_dir: Path):
        self.path = data_dir / "lernstoff.json"

    def get(self) -> dict:
        data = _read(self.path, {})
        out = {k: list(v) for k, v in DEFAULT_LERNSTOFF.items()}
        if isinstance(data, dict):
            for k in DEFAULT_LERNSTOFF:
                if isinstance(data.get(k), list):
                    out[k] = data[k]
        return out

    def save(self, values: dict) -> None:
        with _lock:
            _write(self.path, {k: values.get(k, []) for k in DEFAULT_LERNSTOFF})
