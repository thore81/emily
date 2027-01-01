"""Small JSON file stores in the data volume.

Stored content is limited to dates, numbers and parent settings. Never chat content.
"""
from __future__ import annotations

import json
import os
import tempfile
import threading
from collections.abc import Callable
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from .parser import COUNTED_META

# "ersetzt": answers of the figure the app replaced by a fixed one (ausgabe.py); the model cannot report it itself.
META_KINDS = (*COUNTED_META, "ersetzt")

_lock = threading.Lock()


def _read(path: Path, default):
    try:
        with path.open("r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default
    except (json.JSONDecodeError, OSError):
        return default


def _write(path: Path, data, kompakt: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            # json.dumps uses the fast C encoder, json.dump does not
            f.write(json.dumps(data, ensure_ascii=False, separators=(",", ":")) if kompakt
                    else json.dumps(data, ensure_ascii=False, indent=2))
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def today(tz: ZoneInfo) -> date:
    return datetime.now(tz).date()


Heute = Callable[[], date]  # the app's clock for calendar days (Kontext.uhr.heute; simulated in the Lernsimulation)


def tagesuhr(zeit: ZoneInfo | Heute) -> Heute:
    """Stores count per day. They take the app's clock, or a time zone for the real clock."""
    if isinstance(zeit, ZoneInfo):
        return lambda: today(zeit)
    return zeit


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

    def __init__(self, data_dir: Path, tz: ZoneInfo | Heute):
        self.path = data_dir / "zaehler.json"
        self.heute = tagesuhr(tz)

    def add(self, kinds: set[str]) -> None:
        kinds = {k for k in kinds if k in META_KINDS}
        if not kinds:
            return
        with _lock:
            data = _read(self.path, {})
            if not isinstance(data, dict):
                data = {}
            day = self.heute().isoformat()
            entry = data.get(day)
            entry = entry if isinstance(entry, dict) else {}
            clean = {k: int(entry.get(k, 0)) for k in META_KINDS}
            for k in kinds:
                clean[k] += 1
            data[day] = clean
            cutoff = (self.heute() - timedelta(days=self.KEEP_DAYS)).isoformat()
            data = {d: v for d, v in data.items() if d >= cutoff}
            _write(self.path, data)

    def last_days(self, days: int = 30) -> dict[str, dict[str, int]]:
        data = _read(self.path, {})
        start = self.heute() - timedelta(days=days - 1)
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


# Settings for the whole family (data folder) ...
FAMILIE_EINSTELLUNGEN: dict[str, Any] = {
    "ortsliste": [],
    "sperrliste": [],
    "stt_modell": None,  # None = default of the stt service (STT_MODEL)
    "modell": None,  # conversation model (llm.MODELLE); None = EMILY_MODEL from .env
    "anbieter": None,  # llm.ANBIETER; None = EMILY_ANBIETER from .env (default claude)
    "openai_modell": None,  # None = EMILY_OPENAI_MODEL from .env
    "ollama_modell": None,  # None = EMILY_OLLAMA_MODEL from .env
    "ollama_url": None,  # None = EMILY_OLLAMA_URL from .env
}
# ... and for each child (its profile folder).
KIND_EINSTELLUNGEN: dict[str, Any] = {
    "tageslimit_min": None,  # None = EMILY_DAILY_MINUTES from .env
    "ausnahme_datum": None,
    "untertitel_standard": True,
    "wort_einzeln": True,  # S1/S2: repeat a new English word on its own before explaining it
    "wortliste": True,  # show the session word list (and worksheet download) on the child page
    "abfrage_anzahl": 20,  # Vokabel-Abfrage: questions per round
    "uebe_stufen": [],  # level lists (A1 to C2) the child may practise in the Vokabel-Abfrage
    "wortzahl": False,  # show the child how many words of each level it can
    "avatar": None,  # chosen by the child itself (profile.AVATARE); None = first letter of the name
    "kleidung": None,  # what the avatar wears, place -> piece (emily.kleidung); chosen by the child itself
}


class SettingsStore:
    """Parent settings: one file with fixed keys and defaults (family or one child)."""

    def __init__(self, data_dir: Path, defaults: dict | None = None):
        self.path = data_dir / "einstellungen.json"
        self.defaults = FAMILIE_EINSTELLUNGEN if defaults is None else defaults

    def get(self) -> dict:
        data = _read(self.path, {})
        out = dict(self.defaults)
        if isinstance(data, dict):
            for k in self.defaults:
                if k in data:
                    out[k] = data[k]
        return out

    def save(self, values: dict) -> None:
        with _lock:
            current = self.get()
            for k in self.defaults:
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


class KinderPinStore:
    """The optional PIN of one child, only as a scrypt hash (pin.json in the child's folder). Never in a backup."""

    def __init__(self, ordner: Path):
        self.path = ordner / "pin.json"

    def hash(self) -> str:
        data = _read(self.path, {})
        return str(data.get("pin") or "") if isinstance(data, dict) else ""

    def save(self, pin_hash: str) -> None:
        with _lock:
            _write(self.path, {"pin": pin_hash})

    def loeschen(self) -> None:
        with _lock:
            self.path.unlink(missing_ok=True)


class ApiKeyStore:
    """API key entered in the parents' area (data/api_key for Claude, data/openai_key for OpenAI), readable only
    by the app user.

    Never part of the backup file and never sent back to the browser (only its last 4 characters).
    """

    def __init__(self, data_dir: Path, name: str = "api_key"):
        self.path = data_dir / name

    def get(self) -> str:
        try:
            return self.path.read_text(encoding="utf-8").strip()
        except (FileNotFoundError, OSError):
            return ""

    def save(self, key: str) -> None:
        with _lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_name(f".{self.path.name}.tmp")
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

    def __init__(self, data_dir: Path, tz: ZoneInfo | Heute):
        self.path = data_dir / "nutzung.json"
        self.heute = tagesuhr(tz)

    def add(self, seconds: float) -> None:
        if seconds <= 0:
            return
        with _lock:
            data = _read(self.path, {})
            if not isinstance(data, dict):
                data = {}
            day = self.heute().isoformat()
            data[day] = round(float(data.get(day, 0)) + seconds, 1)
            cutoff = (self.heute() - timedelta(days=self.KEEP_DAYS)).isoformat()
            _write(self.path, {d: v for d, v in data.items() if d >= cutoff})

    def seconds_today(self) -> float:
        data = _read(self.path, {})
        return float(data.get(self.heute().isoformat(), 0)) if isinstance(data, dict) else 0.0

    def last_days(self, days: int = 30) -> dict[str, int]:
        data = _read(self.path, {})
        data = data if isinstance(data, dict) else {}
        start = self.heute() - timedelta(days=days - 1)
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

    def __init__(self, data_dir: Path, tz: ZoneInfo | Heute):
        self.path = data_dir / "uebungen.json"
        self.heute = tagesuhr(tz)

    def add(self, results: list[tuple[str, str]]) -> None:
        results = [(t, e) for t, e in results if t in UEBUNG_TYPEN and e in UEBUNG_ERGEBNISSE]
        if not results:
            return
        with _lock:
            data = _read(self.path, {})
            if not isinstance(data, dict):
                data = {}
            day = self.heute().isoformat()
            entry = data.get(day)
            entry = entry if isinstance(entry, dict) else {}
            clean = {t: {e: int((entry.get(t) or {}).get(e, 0)) for e in UEBUNG_ERGEBNISSE} for t in UEBUNG_TYPEN}
            for t, e in results:
                clean[t][e] += 1
            data[day] = clean
            cutoff = (self.heute() - timedelta(days=self.KEEP_DAYS)).isoformat()
            _write(self.path, {d: v for d, v in data.items() if d >= cutoff})

    def last_days(self, days: int = 30) -> dict[str, dict]:
        data = _read(self.path, {})
        data = data if isinstance(data, dict) else {}
        start = self.heute() - timedelta(days=days - 1)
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

**Alltag:** Dienstags hat Emily Karate, donnerstags Klavier. Ihre Katze heißt Biscuit und schläft am liebsten auf dem Klavier. Sonntags macht ihr Vater Pancakes. Im Kino teilt sie sich mit ihrer Mutter das Popcorn.

**Mag nicht:** Erbsen und langes Warten.

**Wesen:** neugierig, fröhlich, geduldig und nie besserwisserisch. Schnell begeistert, liebt Rätsel und stellt gern verrückte Fragen.
"""

DEFAULT_CHARAKTER = {"name": "Emily", "geschlecht": "maedchen", "beschreibung": DEFAULT_CHARAKTER_MD}

AARON_MD = """**Alter:** 10 Jahre, 5. Klasse

Aaron wohnt abwechselnd eine Woche bei seiner Mutter in Kaiserslautern und eine Woche bei seinem Vater in Wattenheim. Die Eltern leben getrennt und verstehen sich gut. Die Mutter ist Britin, kommt aus Bristol und arbeitet als Ärztin in einem Krankenhaus. Der Vater ist Pfälzer, in Kaiserslautern aufgewachsen, und arbeitet als Koch. Aaron ist zweisprachig aufgewachsen: Mit der Mutter spricht er Englisch, mit dem Vater Deutsch. Er spricht natürliches, kindgerechtes British English. In den Ferien besucht er seine Großeltern in Bristol.

**Interessen:** Avengers, Pokémon, Freundschaften, Schwimmen, Basketball, Trompete.

**Alltag:** Montags hat Aaron Basketball, mittwochs Trompete; die hohen Töne quietschen noch. Sein Lieblings-Avenger ist Spider-Man. Mit seinem Vater kocht er gern, am liebsten Pizza. Mit seiner Mutter geht er samstags schwimmen. Beim Wechsel zwischen den Wohnungen vergisst er oft etwas, meistens die Trompete.

**Mag nicht:** Pilze und frühes Aufstehen.

**Wesen:** neugierig, fröhlich, geduldig und nie besserwisserisch. Eher ruhig, hört gut zu und lacht gern über seine eigenen Pannen.
"""

# The first version of Aaron. Saved unchanged, it stands for the built-in figure and gets the new text (CharacterStore).
_AARON_ALT = """**Alter:** 10 Jahre, 5. Klasse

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
        if out["beschreibung"].strip() == _AARON_ALT.strip():
            out["beschreibung"] = AARON_MD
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


DEFAULT_LERNSTOFF: dict[str, list] = {"vokabeln": [], "themen": [], "grammatik": []}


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
# The last four gaps are for keeping words over school years (Cepeda et al. 2008) and leave time for new ones.
WIEDERHOL_ABSTAND = {1: 1, 2: 2, 3: 4, 4: 8, 5: 16, 6: 35, 7: 70, 8: 150, 9: 300}  # box -> days until due again
LETZTES_FACH = max(WIEDERHOL_ABSTAND)
WIEDERHOL_MAX = 12000  # the whole way to C1 with room to spare; words of the Vokabelbuch are the last to go
# More waiting words than this: the figure recommends a round of the Vokabel-Abfrage (its time does not count).
VOKABELN_EMPFEHLEN_AB = 30
# New words of a conversation that go into the memory on their own: (waiting words from, at most per session).
# More than the child can repeat would only pile up. Words the child asks for never pass here: they always go
# into the Vokabelbuch (buch_aufnehmen). A word left out comes again when the figure uses it again.
NACHSCHUB = ((24, 0), (12, 2), (0, 5))
SITZT_AB = 4  # a word sits from this box on: right on three different days (one box up per day)


class WiederholStore:
    """The learning memory (wiederholung.json): every word and grammar topic with its Leitner box and due date.

    One memory for all ways of practising: exercises in the conversation, the Vokabelbuch and the
    Vokabel-Abfrage all report here, so a word has one state everywhere. Rules:
    * right: one box up, at most once a day (spacing: a word sits only after different days);
    * partly right: stays, due tomorrow;
    * wrong: one box down (a mistake costs a step, not everything) and due again today.
    A word sits from box SITZT_AB. Words carry their German meaning when known ("de"). "buch" marks the
    child's Vokabelbuch (words it asked about, or put there by the parents): they come up more often.
    Items come from exercises, the Vokabelbuch and new words of the Lernstand, never from free chat text.
    {"vokabel|aunt": {"art", "inhalt", "box", "faellig", "richtig", "falsch", "zuletzt", "hoch_am", "de",
    "buch", "seit"}}.
    """

    def __init__(self, data_dir: Path, tz: ZoneInfo | Heute, datei: str = "wiederholung.json"):
        self.path = data_dir / datei
        self.heute = tagesuhr(tz)
        self.data_dir = data_dir
        self._gelesen: tuple[tuple[int, int] | None, dict] = (None, {})  # state of the file, its content
        if datei == "wiederholung.json":
            _uebernimm_alte_wortlisten(self)

    @staticmethod
    def _key(art: str, inhalt: str) -> str:
        return f"{art}|{' '.join(str(inhalt).lower().split())}"

    def _heute(self) -> date:
        return self.heute()

    def _stand(self) -> tuple[int, int] | None:
        try:
            s = self.path.stat()
        except OSError:
            return None
        return s.st_mtime_ns, s.st_size

    def _data(self) -> dict:
        """The whole memory, for reading only. The file is parsed again only after a change from outside: one
        exercise asks dozens of times, and thousands of words take a while to parse."""
        stand = self._stand()
        if stand is None:
            return {}
        if stand != self._gelesen[0]:
            data = _read(self.path, {})
            self._gelesen = (stand, data if isinstance(data, dict) else {})
        return self._gelesen[1]

    def _aendern(self) -> dict:
        """The memory for changing: a new dict; an entry is copied before it changes (_eintrag, _kopie)."""
        return dict(self._data())

    @staticmethod
    def _kopie(data: dict, key: str) -> dict | None:
        if key in data:
            data[key] = dict(data[key])
        return data.get(key)

    def _save(self, data: dict) -> None:
        if len(data) > WIEDERHOL_MAX:  # forget the best-known items outside the Vokabelbuch first
            alt = sorted(data, key=lambda k: (bool(data[k].get("buch")), -data[k]["box"], data[k].get("zuletzt") or ""))
            for k in alt[: len(data) - WIEDERHOL_MAX]:
                data.pop(k)
        _write(self.path, data, kompakt=True)
        self._gelesen = (self._stand(), data)

    @staticmethod
    def _sauber(text) -> str:
        return " ".join(str(text or "").split())[:60]

    def _eintrag(self, data: dict, art: str, inhalt: str, faellig: str | None) -> dict:
        key = self._key(art, inhalt)
        e = self._kopie(data, key) or data.setdefault(key, {
            "art": art, "inhalt": inhalt, "box": 1, "richtig": 0, "falsch": 0, "zuletzt": None, "faellig": faellig})
        if art == "vokabel":
            e.setdefault("de", "")
            e.setdefault("buch", False)
            e.setdefault("seit", None)
        e.setdefault("hoch_am", None)
        e.setdefault("uebergangen", 0)
        return e

    def neu(self, art: str, inhalt: str, sofort: bool = False, de: str = "") -> None:
        """A new item (box 1), due tomorrow, or today if the child did not understand it yet."""
        inhalt = self._sauber(inhalt)
        if art not in UEBUNG_TYPEN or not inhalt:
            return
        heute = self._heute()
        with _lock:
            data = self._aendern()
            e = self._eintrag(data, art, inhalt, (heute if sofort else heute + timedelta(days=1)).isoformat())
            if art == "vokabel" and de and not e.get("de"):
                e["de"] = self._sauber(de)
            self._save(data)

    def ergebnis(self, art: str, inhalt: str, ergebnis: str, de: str = "") -> None:
        """Result of practising an item (conversation exercise, Vokabel-Abfrage)."""
        inhalt = self._sauber(inhalt)
        if art not in UEBUNG_TYPEN or ergebnis not in UEBUNG_ERGEBNISSE or not inhalt:
            return
        heute = self._heute()
        with _lock:
            data = self._aendern()
            e = self._eintrag(data, art, inhalt, None)
            if art == "vokabel" and de and not e.get("de"):
                e["de"] = self._sauber(de)
            if ergebnis == "richtig":
                e["richtig"] += 1
                if e.get("hoch_am") != heute.isoformat():  # one box a day: a word sits only after different days
                    e["box"] = min(LETZTES_FACH, e["box"] + 1)
                    e["hoch_am"] = heute.isoformat()
                e["faellig"] = (heute + timedelta(days=WIEDERHOL_ABSTAND[e["box"]])).isoformat()
            elif ergebnis == "teilweise":
                e["faellig"] = (heute + timedelta(days=1)).isoformat()
            else:
                e["box"] = max(1, e["box"] - 1)
                e["falsch"] += 1
                e["faellig"] = heute.isoformat()  # another short unit later today may try again
            e["zuletzt"] = heute.isoformat()
            e["uebergangen"] = 0
            self._save(data)

    def neue_woerter(self, woerter: list[dict]) -> int:
        """New words of a finished session, dosed (NACHSCHUB); words not understood yet go first."""
        wartend = self.wartende_woerter()
        platz = next(n for ab, n in NACHSCHUB if wartend >= ab)
        rein = 0
        for w in sorted(woerter, key=lambda w: w.get("verstanden") == "ja"):
            wort, offen = w.get("wort", ""), w.get("verstanden") != "ja"
            if not self.bekannt("vokabel", wort):
                if rein >= platz:
                    continue
                rein += 1
            self.neu("vokabel", wort, sofort=offen, de=w.get("de", ""))
        return rein

    def _faellige_vokabeln(self) -> list[dict]:
        """Due words the Vokabel-Abfrage can ask (with a German meaning)."""
        heute = self._heute().isoformat()
        return [v for v in self._data().values()
                if v["art"] == "vokabel" and v.get("de") and (v.get("faellig") or "") <= heute]

    def wartende_woerter(self) -> int:
        """Due words that do not sit yet. A word that sits only comes back to stay: it must not hold up new ones."""
        return sum(1 for v in self._faellige_vokabeln() if v["box"] < SITZT_AB)

    def vokabeln_empfehlen(self) -> bool:
        """Many words are due, those that sit included: they need the Vokabel-Abfrage to stay."""
        return len(self._faellige_vokabeln()) > VOKABELN_EMPFEHLEN_AB

    def bekannt(self, art: str, inhalt: str) -> bool:
        return self._key(art, inhalt) in self._data()

    def faellig(self, art: str | None = None, ausser: set[str] | None = None, n: int = 3) -> list[dict]:
        """Due items, weakest first; ausser = keys already practised in this session."""
        heute = self._heute().isoformat()
        ausser = ausser or set()
        items = [(k, v) for k, v in self._data().items()
                 if (v.get("faellig") or "") <= heute and k not in ausser and (art is None or v["art"] == art)]
        items.sort(key=lambda kv: (kv[1]["box"], kv[1].get("faellig") or ""))
        return [{"art": v["art"], "inhalt": v["inhalt"], "box": v["box"]} for _, v in items[:n]]

    def naechstes(self, art: str, ausser: set[str] | None = None, buch: bool = False) -> dict | None:
        """The next due item for an exercise. Items already begun (box 2 and up, longest overdue first) and the
        weakest take turns, so begun ones get finished although new ones keep coming. ausser = keys already
        practised in this session; buch = only Vokabelbuch words that do not sit yet."""
        heute = self._heute().isoformat()
        ausser = ausser or set()
        faellig = [v for k, v in self._data().items() if v["art"] == art and k not in ausser
                   and (v.get("faellig") or "") <= heute
                   and (not buch or (v.get("buch") and v["box"] < SITZT_AB))]
        begonnen = [v for v in faellig if v["box"] > 1]
        if begonnen and sum(1 for k in ausser if k.startswith(f"{art}|")) % 2 == 0:
            return min(begonnen, key=lambda v: (v.get("faellig") or "", -v["box"]))
        return min(faellig, key=lambda v: (v["box"], v.get("faellig") or "", v.get("seit") or ""), default=None)

    def kandidaten(self, art: str, ausser: set[str], n: int, buch: bool = False) -> list[dict]:
        """Up to n due items, most urgent first (see naechstes)."""
        out: list[dict] = []
        ausser = set(ausser)
        while len(out) < n and (v := self.naechstes(art, ausser, buch)) is not None:
            out.append(v)
            ausser.add(self._key(art, v["inhalt"]))
        return out

    def uebergehen(self, art: str, inhalt: str) -> None:
        """The figure was offered this item and took another one that fits the conversation better."""
        with _lock:
            data = self._aendern()
            e = self._kopie(data, self._key(art, inhalt))
            if e is not None:
                e["uebergangen"] = e.get("uebergangen", 0) + 1
                self._save(data)

    def zuerst_fragen(self) -> list[str]:
        """Due words (lower case) for the Vokabel-Abfrage, begun ones first."""
        heute = self._heute().isoformat()
        faellig = [v for v in self._data().values() if v["art"] == "vokabel" and (v.get("faellig") or "") <= heute]
        faellig.sort(key=lambda v: (v["box"] == 1, v.get("faellig") or ""))
        return [v["inhalt"].lower() for v in faellig]

    def bekannte_woerter(self) -> set[str]:
        """Words (lower case) the memory knows, in whatever box."""
        return {v["inhalt"].lower() for v in self._data().values() if v["art"] == "vokabel"}

    def sitzt(self) -> set[str]:
        """Words (lower case) that sit."""
        return {v["inhalt"].lower() for v in self._data().values() if v["art"] == "vokabel" and v["box"] >= SITZT_AB}

    # ---- the Vokabelbuch: a view on the memory ----

    def buch_aufnehmen(self, en: str, de: str) -> bool:
        """Put a word in the Vokabelbuch (asked for, or by the parents). Asking again for a word that sits puts
        it back to practise: the child evidently is not sure any more."""
        en, de = self._sauber(en), self._sauber(de)
        if not en or not de:
            return False
        heute = self._heute().isoformat()
        with _lock:
            data = self._aendern()
            e = self._eintrag(data, "vokabel", en, heute)
            e["de"] = e.get("de") or de
            if not e.get("buch"):
                e.update(buch=True, seit=heute)
            if e["box"] >= SITZT_AB:
                e.update(box=1, faellig=heute)
            self._save(data)
        return True

    def bedeutung(self, en: str) -> str:
        """The German meaning of a word in the memory, if known."""
        e = self._data().get(self._key("vokabel", en))
        return (e or {}).get("de") or ""

    def mit_bedeutung(self) -> list[dict]:
        """Every word of the memory with a German meaning (for the Vokabel-Abfrage)."""
        return [{"en": v["inhalt"], "de": v["de"]} for v in self._data().values()
                if v["art"] == "vokabel" and v.get("de")]

    def buch_entfernen(self, en: str, eltern: bool = False) -> bool:
        """Take a word out of the Vokabelbuch (it stays in the memory). The child may only do so once it sits."""
        with _lock:
            data = self._aendern()
            e = self._kopie(data, self._key("vokabel", en))
            if e is None or not e.get("buch") or not (eltern or e["box"] >= SITZT_AB):
                return False
            e["buch"] = False
            self._save(data)
        return True

    def buch_dran(self, ausser: set[str] | None = None) -> dict | None:
        """The next Vokabelbuch word for an exercise: not sitting and due (see naechstes). ausser = words (lower
        case) already practised in this session."""
        v = self.naechstes("vokabel", {self._key("vokabel", w) for w in ausser or set()}, buch=True)
        return {"en": v["inhalt"], "de": v["de"]} if v else None

    def buch_aktiv(self, n: int = 6) -> list[dict]:
        """Vokabelbuch words still to practise, newest first (for weaving them into the conversation)."""
        offen = [v for v in self._data().values() if v.get("buch") and v["box"] < SITZT_AB]
        offen.sort(key=lambda v: v.get("seit") or "", reverse=True)
        return [{"en": v["inhalt"], "de": v["de"]} for v in offen[:n]]

    def im_buch(self, en: str) -> bool:
        e = self._data().get(self._key("vokabel", en))
        return bool(e and e.get("buch"))

    def buch(self) -> dict:
        """The Vokabelbuch for the child and the parents: words to practise and words that sit."""
        data = sorted((v for v in self._data().values() if v.get("buch")),
                      key=lambda v: (v.get("seit") or "", v["inhalt"].lower()), reverse=True)

        def eintrag(v: dict) -> dict:
            return {"en": v["inhalt"], "de": v.get("de", ""), "seit": v.get("seit"), "box": v["box"],
                    "richtig": v["richtig"], "falsch": v["falsch"]}
        return {"ueben": [eintrag(v) for v in data if v["box"] < SITZT_AB],
                "sicher": [eintrag(v) for v in data if v["box"] >= SITZT_AB], "sitzt_ab": SITZT_AB}

    # ---- for the parents ----

    def woerter(self) -> list[dict]:
        """Every word in the memory with its state, words to practise first."""
        heute = self._heute().isoformat()
        data = [v for v in self._data().values() if v["art"] == "vokabel"]
        data.sort(key=lambda v: (v["box"] >= SITZT_AB, v["box"], v["inhalt"].lower()))
        return [{"en": v["inhalt"], "de": v.get("de", ""), "box": v["box"], "sitzt": v["box"] >= SITZT_AB,
                 "buch": bool(v.get("buch")), "richtig": v["richtig"], "falsch": v["falsch"],
                 "faellig": (v.get("faellig") or "") <= heute, "zuletzt": v.get("zuletzt")} for v in data]

    def vergessen(self, art: str, inhalt: str) -> bool:
        """The parents take an item out of the memory completely."""
        with _lock:
            data = self._aendern()
            if data.pop(self._key(art, inhalt), None) is None:
                return False
            self._save(data)
        return True

    def uebersicht(self) -> dict:
        """For the parents: how many items, how many due today, how many well known, the weakest ones."""
        data = self._data()
        heute = self._heute().isoformat()
        schwach = sorted((v for v in data.values() if v["box"] <= 2 and v["falsch"]),
                         key=lambda v: (-v["falsch"], v["box"]))
        return {
            "gesamt": len(data),
            "faellig": sum(1 for v in data.values() if (v.get("faellig") or "") <= heute),
            "gefestigt": sum(1 for v in data.values() if v["box"] >= SITZT_AB),
            "boxen": {str(b): sum(1 for v in data.values() if v["box"] == b) for b in WIEDERHOL_ABSTAND},
            "schwach": [{"art": v["art"], "inhalt": v["inhalt"]} for v in schwach[:8]],
        }

    def all(self) -> dict:
        """Every item, for reading only."""
        return self._data()

    def replace(self, data: dict, vokabelbuch: dict | None = None, abfrage: dict | None = None) -> None:
        """Import from a backup: only well-formed items. Older backups bring the Vokabelbuch and the
        Vokabel-Abfrage separately; they are merged in."""
        clean = {}
        for v in (data or {}).values() if isinstance(data, dict) else []:
            if not isinstance(v, dict) or v.get("art") not in UEBUNG_TYPEN or not isinstance(v.get("inhalt"), str):
                continue
            inhalt = self._sauber(v["inhalt"])
            if not inhalt:
                continue
            box = v.get("box") if v.get("box") in WIEDERHOL_ABSTAND else 1
            e = {"art": v["art"], "inhalt": inhalt, "box": box,
                 "faellig": v.get("faellig") if _is_day(v.get("faellig")) else None,
                 "richtig": _count(v.get("richtig", 0)), "falsch": _count(v.get("falsch", 0)),
                 "zuletzt": v.get("zuletzt") if _is_day(v.get("zuletzt")) else None,
                 "hoch_am": v.get("hoch_am") if _is_day(v.get("hoch_am")) else None,
                 "uebergangen": _count(v.get("uebergangen", 0))}
            if v["art"] == "vokabel":
                e.update(de=self._sauber(v.get("de")), buch=bool(v.get("buch")) and bool(self._sauber(v.get("de"))),
                         seit=v.get("seit") if _is_day(v.get("seit")) else None)
            clean[self._key(v["art"], inhalt)] = e
        _mische_alte_wortlisten(clean, vokabelbuch, abfrage, self._heute())
        with _lock:
            self._save(clean)


def _mische_alte_wortlisten(data: dict, vokabelbuch: dict | None, abfrage: dict | None, heute: date) -> None:
    """Merge the former separate lists into the memory (before 0.6: vokabelbuch.json counted days, abfrage.json
    counted rounds). The higher state wins; counts are added. Nothing of the child's progress is lost."""
    def eintrag(en: str) -> dict:
        en = " ".join(str(en).split())[:60]
        return data.setdefault(WiederholStore._key("vokabel", en), {
            "art": "vokabel", "inhalt": en, "box": 1, "richtig": 0, "falsch": 0, "zuletzt": None,
            "faellig": heute.isoformat(), "hoch_am": None, "de": "", "buch": False, "seit": None})

    for v in (vokabelbuch or {}).values() if isinstance(vokabelbuch, dict) else []:
        if not isinstance(v, dict) or not str(v.get("en") or "").strip() or not str(v.get("de") or "").strip():
            continue
        e = eintrag(v["en"])
        tage = min(_count(_alt(dict(v)).get("tage", 0)), 3)
        box = SITZT_AB if v.get("sicher") else 1 + tage
        e.update(de=e.get("de") or " ".join(str(v["de"]).split())[:60], buch=True,
                 seit=e.get("seit") or (v.get("seit") if _is_day(v.get("seit")) else None))
        e["box"] = max(e["box"], min(5, box))
        e["richtig"] += _count(v.get("richtig", 0))
        e["falsch"] += _count(v.get("falsch", 0))
        if _is_day(v.get("zuletzt")) and (v["zuletzt"] > (e.get("zuletzt") or "")):
            e["zuletzt"] = v["zuletzt"]
    for v in (abfrage or {}).values() if isinstance(abfrage, dict) else []:
        if not isinstance(v, dict) or not str(v.get("en") or "").strip():
            continue
        e = eintrag(v["en"])
        e["de"] = e.get("de") or " ".join(str(v.get("de") or "").split())[:60]
        box = SITZT_AB if v.get("gelernt") else 1 + min(_count(v.get("richtig", 0)), 2)
        e["box"] = max(e["box"], box)
        e["richtig"] += _count(v.get("richtig", 0))
        e["falsch"] += _count(v.get("falsch", 0))
        if _is_day(v.get("zuletzt")) and (v["zuletzt"] > (e.get("zuletzt") or "")):
            e["zuletzt"] = v["zuletzt"]
    for e in data.values():  # a state from the old lists needs a due date that fits its box
        if e["art"] == "vokabel" and not _is_day(e.get("faellig")):
            e["faellig"] = heute.isoformat()


def _uebernimm_alte_wortlisten(store: WiederholStore) -> None:
    """Once, at start: move vokabelbuch.json and abfrage.json into the memory and keep the old files as
    *.alt.json (local only, like all data)."""
    alt = {name: store.data_dir / f"{name}.json" for name in ("vokabelbuch", "abfrage")}
    if not any(p.exists() for p in alt.values()):
        return
    werte = {name: _read(p, {}) if p.exists() else {} for name, p in alt.items()}
    with _lock:
        data = {k: dict(v) for k, v in store._data().items()}
        for e in data.values():
            if e.get("art") == "vokabel":
                e.setdefault("de", "")
                e.setdefault("buch", False)
                e.setdefault("seit", None)
        _mische_alte_wortlisten(data, werte["vokabelbuch"], werte["abfrage"], store._heute())
        store._save(data)
        for p in alt.values():
            if p.exists():
                p.replace(p.with_name(p.stem + ".alt.json"))


class SprechStore:
    """How the child answered, per day, numbers only: {"2026-12-05": {"gesprochen": 4, "geschrieben": 9}}.

    The overarching goal is that the child dares to speak; the parents see the trend.
    """

    KEEP_DAYS = 400

    def __init__(self, data_dir: Path, tz: ZoneInfo | Heute):
        self.path = data_dir / "sprechen.json"
        self.heute = tagesuhr(tz)

    def add(self, gesprochen: bool) -> None:
        with _lock:
            data = _read(self.path, {})
            data = data if isinstance(data, dict) else {}
            day = self.heute().isoformat()
            e = data.get(day)
            e = e if isinstance(e, dict) else {}
            clean = {k: _count(e.get(k, 0)) for k in ("gesprochen", "geschrieben")}
            clean["gesprochen" if gesprochen else "geschrieben"] += 1
            data[day] = clean
            cutoff = (self.heute() - timedelta(days=self.KEEP_DAYS)).isoformat()
            _write(self.path, {d: v for d, v in data.items() if d >= cutoff})

    def last_days(self, days: int = 30) -> dict[str, dict]:
        data = _read(self.path, {})
        data = data if isinstance(data, dict) else {}
        start = self.heute() - timedelta(days=days - 1)
        return {d: data[d] for i in range(days) if (d := (start + timedelta(days=i)).isoformat()) in data}

    def all(self) -> dict:
        return _raw_days(self.path)

    def replace(self, data: dict) -> None:
        clean = {d: {k: _count((v or {}).get(k, 0)) for k in ("gesprochen", "geschrieben")}
                 for d, v in (data or {}).items() if _is_day(d) and isinstance(v, dict)}
        with _lock:
            _write(self.path, dict(sorted(clean.items())[-self.KEEP_DAYS:]))


class NachbereitungStore:
    """What the child did with a conversation afterwards, per day, numbers only:
    {"2026-12-05": {"mitschrift": 1, "saetze": 4}} (transcripts saved, own sentences practised).

    Only what the child did is counted. "Not saved" has many reasons (thrown away, nothing chosen, a protective
    conversation), and the parents must not be able to tell them apart.
    """

    KEEP_DAYS = 400
    ARTEN = ("mitschrift", "saetze")

    def __init__(self, data_dir: Path, tz: ZoneInfo | Heute):
        self.path = data_dir / "nachbereitung.json"
        self.heute = tagesuhr(tz)

    def _sauber(self, e) -> dict[str, int]:
        return {a: _count(e.get(a, 0)) for a in self.ARTEN}

    def add(self, art: str) -> None:
        if art not in self.ARTEN:
            return
        with _lock:
            data = _raw_days(self.path)
            day = self.heute().isoformat()
            e = data.get(day)
            clean = self._sauber(e if isinstance(e, dict) else {})
            clean[art] += 1
            data[day] = clean
            cutoff = (self.heute() - timedelta(days=self.KEEP_DAYS)).isoformat()
            _write(self.path, {d: v for d, v in data.items() if d >= cutoff})

    def last_days(self, days: int = 30) -> dict[str, dict[str, int]]:
        data = _raw_days(self.path)
        start = self.heute() - timedelta(days=days - 1)
        return {d: self._sauber(data[d]) for i in range(days)
                if isinstance(data.get(d := (start + timedelta(days=i)).isoformat()), dict)}

    def all(self) -> dict:
        return _raw_days(self.path)

    def replace(self, data: dict) -> None:
        clean = {d: self._sauber(v) for d, v in (data or {}).items() if _is_day(d) and isinstance(v, dict)}
        with _lock:
            _write(self.path, dict(sorted(clean.items())[-self.KEEP_DAYS:]))


VOKABELBUCH_TAGE = 3  # before 0.6: a Vokabelbuch word sat after this many different days (see _alt)


def _alt(e: dict) -> dict:
    """Entries from before the days rule counted right answers in a row ("folge"); checks were at most once a
    day, so they become days."""
    if "tage" not in e:
        e["tage"] = min(_count(e.pop("folge", 0)), VOKABELBUCH_TAGE)
        e["richtig_am"] = e.get("zuletzt") if e.get("letztes") == "richtig" else None
    e["tage"] = _count(e.get("tage", 0))
    return e
