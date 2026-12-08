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
    "tageslimit_min": None,  # None = EMILY_DAILY_MINUTES from .env
    "ausnahme_datum": None,
    "ortsliste": [],
    "sperrliste": [],
    "untertitel_standard": True,
    "stt_modell": None,  # None = default of the stt service (STT_MODEL)
    "wort_einzeln": True,  # S1/S2: repeat a new English word on its own before explaining it
    "wortliste": True,  # show the session word list (and worksheet download) on the child page
    "modell": None,  # conversation model (llm.MODELLE); None = EMILY_MODEL from .env
    "abfrage_anzahl": 20,  # Vokabel-Abfrage: questions per round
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


# Spaced repetition (Leitner): box 1 is due the next day, each correct answer moves the item up and doubles the
# gap. Retrieval at growing intervals is one of the best-proven learning methods (testing and spacing effect).
WIEDERHOL_ABSTAND = {1: 1, 2: 2, 3: 4, 4: 8, 5: 16}  # box -> days until due again
WIEDERHOL_MAX = 400


class WiederholStore:
    """Words and grammar topics to practise again, with Leitner box and due date (wiederholung.json).

    Items come from exercises the app asked for (Lehrplan, Schulstoff, earlier items) and from new words in the
    Lernstand, never from free chat text. {"vokabel|aunt": {"art", "inhalt", "box", "faellig", "richtig", "falsch",
    "zuletzt"}}.
    """

    def __init__(self, data_dir: Path, tz: ZoneInfo):
        self.path = data_dir / "wiederholung.json"
        self.tz = tz

    @staticmethod
    def _key(art: str, inhalt: str) -> str:
        return f"{art}|{' '.join(inhalt.lower().split())}"

    def _data(self) -> dict:
        data = _read(self.path, {})
        return data if isinstance(data, dict) else {}

    def _save(self, data: dict) -> None:
        if len(data) > WIEDERHOL_MAX:  # forget the oldest well-known items first
            alt = sorted(data, key=lambda k: (-data[k]["box"], data[k].get("zuletzt") or ""))
            for k in alt[: len(data) - WIEDERHOL_MAX]:
                data.pop(k)
        _write(self.path, data)

    def neu(self, art: str, inhalt: str, sofort: bool = False) -> None:
        """A new item (box 1), due tomorrow, or today if the child did not understand it yet."""
        inhalt = inhalt.strip()[:60]
        if art not in UEBUNG_TYPEN or not inhalt:
            return
        heute = today(self.tz)
        with _lock:
            data = self._data()
            data.setdefault(self._key(art, inhalt), {
                "art": art, "inhalt": inhalt, "box": 1, "richtig": 0, "falsch": 0, "zuletzt": None,
                "faellig": (heute if sofort else heute + timedelta(days=1)).isoformat()})
            self._save(data)

    def ergebnis(self, art: str, inhalt: str, ergebnis: str) -> None:
        """Exercise result: right moves up a box, partly stays, wrong goes back to box 1 (due again today)."""
        inhalt = inhalt.strip()[:60]
        if art not in UEBUNG_TYPEN or ergebnis not in UEBUNG_ERGEBNISSE or not inhalt:
            return
        heute = today(self.tz)
        with _lock:
            data = self._data()
            e = data.setdefault(self._key(art, inhalt), {"art": art, "inhalt": inhalt, "box": 1, "richtig": 0,
                                                          "falsch": 0, "zuletzt": None, "faellig": None})
            if ergebnis == "richtig":
                e["box"] = min(5, e["box"] + 1)
                e["richtig"] += 1
                e["faellig"] = (heute + timedelta(days=WIEDERHOL_ABSTAND[e["box"]])).isoformat()
            elif ergebnis == "teilweise":
                e["faellig"] = (heute + timedelta(days=1)).isoformat()
            else:
                e["box"] = 1
                e["falsch"] += 1
                e["faellig"] = heute.isoformat()  # another short unit later today may try again
            e["zuletzt"] = heute.isoformat()
            self._save(data)

    def bekannt(self, art: str, inhalt: str) -> bool:
        return self._key(art, inhalt) in self._data()

    def faellig(self, art: str | None = None, ausser: set[str] | None = None, n: int = 3) -> list[dict]:
        """Due items, weakest first; ausser = keys already practised in this session."""
        heute = today(self.tz).isoformat()
        ausser = ausser or set()
        items = [(k, v) for k, v in self._data().items()
                 if (v.get("faellig") or "") <= heute and k not in ausser and (art is None or v["art"] == art)]
        items.sort(key=lambda kv: (kv[1]["box"], kv[1].get("faellig") or ""))
        return [{"art": v["art"], "inhalt": v["inhalt"], "box": v["box"]} for _, v in items[:n]]

    def uebersicht(self) -> dict:
        """For the parents: how many items, how many due today, how many well known, the weakest ones."""
        data = self._data()
        heute = today(self.tz).isoformat()
        schwach = sorted((v for v in data.values() if v["box"] <= 2 and v["falsch"]),
                         key=lambda v: (-v["falsch"], v["box"]))
        return {
            "gesamt": len(data),
            "faellig": sum(1 for v in data.values() if (v.get("faellig") or "") <= heute),
            "gefestigt": sum(1 for v in data.values() if v["box"] >= 4),
            "boxen": {str(b): sum(1 for v in data.values() if v["box"] == b) for b in range(1, 6)},
            "schwach": [{"art": v["art"], "inhalt": v["inhalt"]} for v in schwach[:8]],
        }

    def all(self) -> dict:
        return self._data()

    def replace(self, data: dict) -> None:
        """Import from a backup: only well-formed items."""
        clean = {}
        for v in (data or {}).values() if isinstance(data, dict) else []:
            if not isinstance(v, dict) or v.get("art") not in UEBUNG_TYPEN or not isinstance(v.get("inhalt"), str):
                continue
            box = v.get("box") if v.get("box") in WIEDERHOL_ABSTAND else 1
            f = v.get("faellig") if _is_day(v.get("faellig")) else None
            clean[self._key(v["art"], v["inhalt"])] = {
                "art": v["art"], "inhalt": v["inhalt"].strip()[:60], "box": box, "faellig": f,
                "richtig": _count(v.get("richtig", 0)), "falsch": _count(v.get("falsch", 0)),
                "zuletzt": v.get("zuletzt") if _is_day(v.get("zuletzt")) else None}
        with _lock:
            self._save(clean)


class SprechStore:
    """How the child answered, per day, numbers only: {"2026-12-05": {"gesprochen": 4, "geschrieben": 9}}.

    The overarching goal is that the child dares to speak; the parents see the trend.
    """

    KEEP_DAYS = 400

    def __init__(self, data_dir: Path, tz: ZoneInfo):
        self.path = data_dir / "sprechen.json"
        self.tz = tz

    def add(self, gesprochen: bool) -> None:
        with _lock:
            data = _read(self.path, {})
            data = data if isinstance(data, dict) else {}
            day = today(self.tz).isoformat()
            e = data.get(day) if isinstance(data.get(day), dict) else {}
            clean = {k: _count(e.get(k, 0)) for k in ("gesprochen", "geschrieben")}
            clean["gesprochen" if gesprochen else "geschrieben"] += 1
            data[day] = clean
            cutoff = (today(self.tz) - timedelta(days=self.KEEP_DAYS)).isoformat()
            _write(self.path, {d: v for d, v in data.items() if d >= cutoff})

    def last_days(self, days: int = 30) -> dict[str, dict]:
        data = _read(self.path, {})
        data = data if isinstance(data, dict) else {}
        start = today(self.tz) - timedelta(days=days - 1)
        return {d: data[d] for i in range(days) if (d := (start + timedelta(days=i)).isoformat()) in data}

    def all(self) -> dict:
        return _raw_days(self.path)

    def replace(self, data: dict) -> None:
        clean = {d: {k: _count((v or {}).get(k, 0)) for k in ("gesprochen", "geschrieben")}
                 for d, v in (data or {}).items() if _is_day(d) and isinstance(v, dict)}
        with _lock:
            _write(self.path, dict(sorted(clean.items())[-self.KEEP_DAYS:]))


VOKABELBUCH_TAGE = 3  # a word sits securely when it was right on this many different days (and the last time)
VOKABELBUCH_MAX = 150


def _alt(e: dict) -> dict:
    """Entries from before the days rule counted right answers in a row ("folge"); checks were at most once a
    day, so they become days."""
    if "tage" not in e:
        e["tage"] = min(_count(e.pop("folge", 0)), VOKABELBUCH_TAGE)
        e["richtig_am"] = e.get("zuletzt") if e.get("letztes") == "richtig" else None
    e["tage"] = _count(e.get("tage", 0))
    return e


class VokabelbuchStore:
    """"Mein Vokabelbuch": words the child asked about (vokabelbuch.json).

    They are checked more often than other words, at most once a day each (spacing), until they sit securely:
    right on VOKABELBUCH_TAGE different days and right the last time. A wrong answer resets nothing (no pressure):
    the word only comes again. A secure word may be taken off the list; any word may be put back at any time.
    Only learning content, never conversation content. {"aunt": {"en", "de", "seit", "tage", "richtig_am",
    "richtig", "falsch", "sicher", "zuletzt", "letztes"}}.
    """

    def __init__(self, data_dir: Path, tz: ZoneInfo):
        self.path = data_dir / "vokabelbuch.json"
        self.tz = tz

    @staticmethod
    def _key(en: str) -> str:
        return " ".join(str(en).lower().split())

    def _data(self) -> dict:
        data = _read(self.path, {})
        return data if isinstance(data, dict) else {}

    def _save(self, data: dict) -> None:
        if len(data) > VOKABELBUCH_MAX:  # secure words go first, then the oldest
            alt = sorted(data, key=lambda k: (not data[k].get("sicher"), data[k].get("seit") or ""))
            for k in alt[: len(data) - VOKABELBUCH_MAX]:
                data.pop(k)
        _write(self.path, data)

    @staticmethod
    def _sauber(text) -> str:
        return " ".join(str(text or "").split())[:60]

    def aufnehmen(self, en: str, de: str) -> bool:
        """Put a word on the list (asked for, or put back). Asking again for a secure word puts it back too:
        the child evidently is not sure any more."""
        en, de = self._sauber(en), self._sauber(de)
        if not en or not de:
            return False
        heute = today(self.tz).isoformat()
        with _lock:
            data = self._data()
            e = data.get(self._key(en))
            if e is None:
                data[self._key(en)] = {"en": en, "de": de, "seit": heute, "tage": 0, "richtig_am": None,
                                       "richtig": 0, "falsch": 0, "sicher": False, "zuletzt": None, "letztes": None}
            else:
                e.update({"de": e.get("de") or de, "sicher": False, "tage": 0} if e.get("sicher") else
                         {"de": e.get("de") or de})
            self._save(data)
        return True

    def wieder(self, en: str) -> bool:
        """Put a secure word back on the list of words to practise."""
        with _lock:
            data = self._data()
            e = data.get(self._key(en))
            if e is None:
                return False
            e.update(sicher=False, tage=0)
            self._save(data)
        return True

    def entfernen(self, en: str, eltern: bool = False) -> bool:
        """Take a word off. The child may only do so once it sits securely; the parents always may."""
        with _lock:
            data = self._data()
            e = data.get(self._key(en))
            if e is None or not (eltern or e.get("sicher")):
                return False
            data.pop(self._key(en))
            self._save(data)
        return True

    def ergebnis(self, en: str, ergebnis: str) -> None:
        """Result of a check of a word on the list (other words are ignored)."""
        with _lock:
            data = self._data()
            e = data.get(self._key(en))
            if e is None or ergebnis not in UEBUNG_ERGEBNISSE:
                return
            heute = today(self.tz).isoformat()
            _alt(e)
            if ergebnis == "richtig":
                e["richtig"] += 1
                if e.get("richtig_am") != heute:  # one day counts once
                    e["tage"] += 1
                    e["richtig_am"] = heute
                if e["tage"] >= VOKABELBUCH_TAGE:
                    e["sicher"] = True
            elif ergebnis == "falsch":
                e["falsch"] += 1  # nothing is reset: the word simply comes again
            e["zuletzt"] = heute
            e["letztes"] = ergebnis
            self._save(data)

    def dran(self, ausser: set[str] | None = None) -> dict | None:
        """The next word to check: not secure, not yet checked today (unless the last try was wrong: it may come
        again later today), fewest right answers first. ausser = words already practised in this session."""
        heute = today(self.tz).isoformat()
        ausser = ausser or set()
        offen = [v for k, v in self._data().items() if not v.get("sicher") and k not in ausser
                 and (v.get("zuletzt") != heute or v.get("letztes") == "falsch")]
        offen.sort(key=lambda v: (_alt(v)["tage"], v.get("zuletzt") or "", v.get("seit") or ""))
        return {"en": offen[0]["en"], "de": offen[0]["de"]} if offen else None

    def aktiv(self, n: int = 6) -> list[dict]:
        """Words still to practise, newest first (for weaving them into the conversation)."""
        offen = [v for v in self._data().values() if not v.get("sicher")]
        offen.sort(key=lambda v: v.get("seit") or "", reverse=True)
        return [{"en": v["en"], "de": v["de"]} for v in offen[:n]]

    def liste(self) -> dict:
        """For the child and the parents: words to practise and words that sit securely."""
        data = sorted(self._data().values(), key=lambda v: (v.get("seit") or "", v["en"].lower()), reverse=True)
        eintrag = lambda v: {"en": v["en"], "de": v["de"], "seit": v.get("seit"), "tage": _alt(v)["tage"],
                             "richtig": v.get("richtig", 0), "falsch": v.get("falsch", 0)}
        return {"ueben": [eintrag(v) for v in data if not v.get("sicher")],
                "sicher": [eintrag(v) for v in data if v.get("sicher")],
                "noetig": VOKABELBUCH_TAGE}

    def all(self) -> dict:
        return self._data()

    def replace(self, data: dict) -> None:
        """Import from a backup: only well-formed entries."""
        clean = {}
        for v in (data or {}).values() if isinstance(data, dict) else []:
            if not isinstance(v, dict):
                continue
            en, de = self._sauber(v.get("en")), self._sauber(v.get("de"))
            if not en or not de:
                continue
            tage = min(_alt(dict(v))["tage"], VOKABELBUCH_TAGE)
            clean[self._key(en)] = {
                "en": en, "de": de, "seit": v.get("seit") if _is_day(v.get("seit")) else None,
                "tage": tage, "richtig_am": v.get("richtig_am") if _is_day(v.get("richtig_am")) else None,
                "richtig": _count(v.get("richtig", 0)), "falsch": _count(v.get("falsch", 0)),
                "sicher": bool(v.get("sicher")) or tage >= VOKABELBUCH_TAGE,
                "zuletzt": v.get("zuletzt") if _is_day(v.get("zuletzt")) else None,
                "letztes": v.get("letztes") if v.get("letztes") in UEBUNG_ERGEBNISSE else None}
        with _lock:
            self._save(clean)


ABFRAGE_MAX = 400


class AbfrageStore:
    """Vokabel-Abfrage: right and wrong answers per word (abfrage.json). A word is learned after
    abfrage.GELERNT right answers. Only learning content, never what the child said.
    {"dog": {"en", "de", "richtig", "falsch", "gelernt", "zuletzt"}}.
    """

    def __init__(self, data_dir: Path, tz: ZoneInfo):
        self.path = data_dir / "abfrage.json"
        self.tz = tz

    @staticmethod
    def _key(en: str) -> str:
        return " ".join(str(en).lower().split())

    def _data(self) -> dict:
        data = _read(self.path, {})
        return data if isinstance(data, dict) else {}

    def gelernt(self) -> set[str]:
        return {k for k, v in self._data().items() if isinstance(v, dict) and v.get("gelernt")}

    def ergebnis(self, en: str, de: str, richtig: bool, gelernt_ab: int) -> None:
        en, de = " ".join(str(en).split())[:60], " ".join(str(de).split())[:60]
        if not en:
            return
        with _lock:
            data = self._data()
            e = data.setdefault(self._key(en), {"en": en, "de": de, "richtig": 0, "falsch": 0,
                                                "gelernt": False, "zuletzt": None})
            e["de"] = de or e.get("de", "")
            if richtig:
                e["richtig"] = _count(e.get("richtig", 0)) + 1
                e["gelernt"] = e["richtig"] >= gelernt_ab
            else:
                e["falsch"] = _count(e.get("falsch", 0)) + 1
            e["zuletzt"] = today(self.tz).isoformat()
            if len(data) > ABFRAGE_MAX:  # learned words go first, then the oldest
                alt = sorted(data, key=lambda k: (not data[k].get("gelernt"), data[k].get("zuletzt") or ""))
                for k in alt[: len(data) - ABFRAGE_MAX]:
                    data.pop(k)
            _write(self.path, data)

    def liste(self) -> list[dict]:
        """For the parents: every word asked so far, words still open first."""
        data = [v for v in self._data().values() if isinstance(v, dict) and v.get("en")]
        data.sort(key=lambda v: (bool(v.get("gelernt")), v["en"].lower()))
        return [{"en": v["en"], "de": v.get("de", ""), "richtig": _count(v.get("richtig", 0)),
                 "falsch": _count(v.get("falsch", 0)), "gelernt": bool(v.get("gelernt")),
                 "zuletzt": v.get("zuletzt")} for v in data]

    def zuruecksetzen(self, en: str) -> bool:
        """The parents put a learned word back into the quiz."""
        with _lock:
            data = self._data()
            if data.pop(self._key(en), None) is None:
                return False
            _write(self.path, data)
        return True

    def all(self) -> dict:
        return self._data()

    def replace(self, data: dict) -> None:
        """Import from a backup: only well-formed entries."""
        clean = {}
        for v in (data or {}).values() if isinstance(data, dict) else []:
            if not isinstance(v, dict):
                continue
            en, de = " ".join(str(v.get("en") or "").split())[:60], " ".join(str(v.get("de") or "").split())[:60]
            if not en:
                continue
            clean[self._key(en)] = {"en": en, "de": de, "richtig": _count(v.get("richtig", 0)),
                                    "falsch": _count(v.get("falsch", 0)), "gelernt": bool(v.get("gelernt")),
                                    "zuletzt": v.get("zuletzt") if _is_day(v.get("zuletzt")) else None}
        with _lock:
            _write(self.path, dict(list(clean.items())[:ABFRAGE_MAX]))
