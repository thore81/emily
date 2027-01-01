"""Ausgangswerte für den Wortschatz, ohne Claude-API: dieselbe Messung vor und nach einer Änderung.

  im Ordner app:  ../.venv/Scripts/python evals/ausgangswerte.py > werte.json

* woerter:    Wörter des Lehrplans je Klasse.
* lernkartei: sechs Schuljahre mit dem echten Lerngedächtnis und der echten Rundenauswahl der Vokabel-Abfrage.
  Das Kind ist ein Modell, keine Messung an einem Kind. Zwei Arten, damit das Ergebnis nicht am Modell hängt:
    - vergessen: Jedes Wort hat eine Halbwertszeit h. Nach d Tagen weiß das Kind es mit 2^(-d/h). Gewusst wächst h
      um den Faktor 1 + k * (1 - Wahrscheinlichkeit), nicht gewusst halbiert es sich. k = 3 (mittel), 6 (schnell).
      Lange Abstände können hier schaden.
    - quote: feste Trefferquoten wie in der alten Planung der Roadmap.
  "sitzt" ist das Urteil der App, "abrufbar" das wirkliche Wissen am letzten Tag (nur beim Vergessensmodell).
* gespraech:  Anteil der Übungen an den Beiträgen des Kindes und Länge des Prompts, mit einem Ersatz für Claude.
"""
from __future__ import annotations

import asyncio
import json
import random
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import httpx  # noqa: E402

from emily import abfrage  # noqa: E402
from emily.config import load_settings  # noqa: E402
from emily.lehrplan import lade_katalog  # noqa: E402
from emily.llm import LLMResult  # noqa: E402
from emily.main import create_app  # noqa: E402
from emily.speech import SpeechError  # noqa: E402
from emily.store import NACHSCHUB, WiederholStore  # noqa: E402
from emily.web.abhaengig import COOKIE  # noqa: E402

JAHRE = 6
VORRAT = 4500  # words waiting to be learned
NEU_PRO_TAG = 3
ERSTE_HALBWERTSZEIT = 1.5  # days, after the first meeting
KINDER = {"vergessen, mittel": ("h", 3.0), "vergessen, schnell": ("h", 6.0),
          "quote 75/85": ("q", (0.75, 0.85)), "quote 85/92": ("q", (0.85, 0.92))}


def schultage() -> list[date]:
    """200 school days a year: ten weeks of school, three weeks of holidays, four times a year."""
    start = date(2026, 8, 31)
    return [start + timedelta(weeks=w, days=t) for w in range(52 * JAHRE) if w % 13 < 10 for t in range(5)]


class ImSpeicher(WiederholStore):
    """The real rules without a file: thousands of days would only measure the disk."""

    def __init__(self, heute):
        self._d: dict = {}
        super().__init__(Path(tempfile.mkdtemp(prefix="emily-werte-")), heute)

    def _data(self) -> dict:
        return self._d

    def _save(self, data: dict) -> None:
        vorher = len(data)
        from emily import store
        if vorher > store.WIEDERHOL_MAX:
            alt = sorted(data, key=lambda k: (bool(data[k].get("buch")), -data[k]["box"], data[k].get("zuletzt") or ""))
            for k in alt[: vorher - store.WIEDERHOL_MAX]:
                data.pop(k)
        self._d = data


def simuliere(auftrag: tuple[str, int, int]) -> dict:
    name, anzahl, seed = auftrag
    art, wert = KINDER[name]
    rng = random.Random(seed)
    heute = {"d": date(2026, 8, 31)}
    st = ImSpeicher(lambda: heute["d"])
    halb: dict[str, float] = {}
    gesehen: dict[str, date] = {}
    naechstes, jahre = 0, []
    tage = schultage()
    for i, tag in enumerate(tage):
        heute["d"] = tag
        wartend = st.wartende_woerter()
        platz = min(NEU_PRO_TAG, next(n for ab, n in NACHSCHUB if wartend >= ab))
        for _ in range(min(platz, VORRAT - naechstes)):
            st.neu("vokabel", f"wort{naechstes}", sofort=True, de=f"bedeutung{naechstes}")
            naechstes += 1
        sitzt = st.sitzt()
        for w in {f["en"] for f in abfrage.runde(st.mit_bedeutung(), sitzt, anzahl, rng, st.zuerst_fragen())}:
            if art == "q":
                p = wert[1] if w in sitzt else wert[0]
            else:
                h = halb.setdefault(w, ERSTE_HALBWERTSZEIT)
                # the first question comes right after the word was introduced
                p = 2 ** (-max(1, (tag - gesehen[w]).days) / h) if w in gesehen else 0.7
            gewusst = rng.random() < p
            if art == "h":
                halb[w] = halb[w] * (1 + wert * (1 - p)) if gewusst else max(1.0, halb[w] / 2)
                gesehen[w] = tag
            st.ergebnis("vokabel", w, "richtig" if gewusst else "falsch")
        if (i + 1) % 200 == 0:
            jahre.append(len(st.sitzt()))
    ende = tage[-1]
    return {"kind": name, "abfragen": anzahl, "seed": seed, "eingefuehrt": naechstes, "sitzt": len(st.sitzt()),
            "sitzt_je_jahr": jahre, "verloren": naechstes - len(st._data()),
            "abrufbar": round(sum(2 ** (-max(1, (ende - gesehen[w]).days) / h) for w, h in halb.items()))
            if art == "h" else None}


# ---------- conversation ----------

class Ersatz:
    """Answers in place of Claude and keeps the length of what it was sent."""

    def __init__(self):
        self.zeichen: list[int] = []

    async def complete(self, system, messages, max_tokens=None):
        self.zeichen.append(len(json.dumps([system, messages], ensure_ascii=False)))
        return LLMResult(text="EN: Cool! Tell me more about it.", stop_reason="end_turn", api_ms=1)

    async def strukturiert(self, *a, **k):
        return {}

    async def finish_session(self, *a, **k):
        return {}


class KeineSprache:
    async def transcribe(self, *a, **k):
        raise SpeechError("aus")

    async def speak(self, *a, **k):
        raise SpeechError("aus")


async def gespraech(klasse: int, schulwoerter: int, zuege: int = 15) -> dict:
    """One unit with a child that always tells something, no questions and no goodbye."""
    saetze = ["I play football with my friends", "We have a big garden", "My sister likes music", "I like pizza",
              "My friend has a dog", "We play computer games", "I read a book", "My bike is red"]
    llm = Ersatz()
    s = replace(load_settings(), data_dir=Path(tempfile.mkdtemp(prefix="emily-werte-")),
                min_seconds_between_messages=0.0, pin_hash="", base_path="", cookie_secure=False)
    app = create_app(s, llm=llm, speech=KeineSprache())
    k = app.state.kontext
    p = k.kinder.standard()
    p.lehrplan.setze(True, "gymnasium", klasse, 1)
    p.lernstoff.save({"vokabeln": [{"en": f"schoolword{i}", "de": f"Schulwort{i}"} for i in range(schulwoerter)],
                      "themen": [], "grammatik": []})
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://emily.test") as kc:
        r = await kc.post("/api/start", json={"frei": False, "station": 2})
        if r.status_code != 200:
            r = await kc.post("/api/start", json={})
        r.raise_for_status()
        sess = k.sessions.get(kc.cookies.get(COOKIE))
        for i in range(zuege):
            (await kc.post("/api/chat", json={"text": saetze[i % len(saetze)]})).raise_for_status()
    return {"klasse": klasse, "schulwoerter": schulwoerter, "beitraege": zuege, "uebungen": sess.exercises_given,
            "anteil": round(sess.exercises_given / zuege, 2), "zeichen_je_antwort": round(sum(llm.zeichen) / len(llm.zeichen))}


def woerter() -> dict:
    alle: set[str] = set()
    out = {}
    for klasse, bausteine in lade_katalog(Path(tempfile.mkdtemp(prefix="emily-werte-"))).klassen.items():
        alle |= {w.lower() for b in bausteine for w in b["wortschatz"]}
        out[str(klasse)] = len(alle)
    return out


def main() -> None:
    auftraege = [(name, n, seed) for name in KINDER for n in (20, 40) for seed in (7, 21)]
    with ProcessPoolExecutor(3) as pool:  # one core stays free
        karten = list(pool.map(simuliere, auftraege))
    gespraeche = [asyncio.run(gespraech(kl, n)) for kl in (5, 9) for n in (0, 80)]
    json.dump({"woerter_bis_klasse": woerter(), "lernkartei": karten, "gespraech": gespraeche}, sys.stdout,
              ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
