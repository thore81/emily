"""Runs every recording through the phoneme model and Whisper and writes data/aussprache/runde2/messungen.json.

    python messen.py laden     downloads both models once (about 0.8 GB, the only step with internet access)
    python messen.py           measures all new recordings (about 10 s each); can be stopped at any time
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

HIER = Path(__file__).resolve().parent
DATEN = HIER.parents[1] / "data" / "aussprache" / "runde2"
MODELLE = DATEN.parent / "modelle"
# The real speech recognition of EMILY (stt/server.py), with its standard model
os.environ.setdefault("STT_MODEL_DIR", str(MODELLE / "whisper"))
os.environ["STT_MODEL"] = os.environ["STT_MODELS"] = "small"
sys.path[:0] = [str(HIER.parents[1] / "stt"), str(HIER.parents[1] / "app")]

import laute  # noqa: E402
import numpy as np  # noqa: E402
import server  # noqa: E402

from emily.aussprache import WOERTER, vergleiche  # noqa: E402

THREADS = int(os.environ.get("STT_THREADS", "4"))


def laden() -> None:
    laute.laden(MODELLE / "laute")
    server.download()


def veraendert(audio: np.ndarray) -> list[np.ndarray]:
    """The same recording slightly slower and lower, faster and higher, and with noise (25 dB below the voice).
    Volume is left out: the model evens it out anyway."""
    def tempo(f: float) -> np.ndarray:
        return np.interp(np.arange(0, len(audio) - 1, f), np.arange(len(audio)), audio).astype(np.float32)
    rauschen = np.random.default_rng(1).normal(0, float(np.sqrt((audio ** 2).mean())) * 10 ** (-25 / 20), len(audio))
    return [tempo(0.94), tempo(1.06), (audio + rauschen).astype(np.float32)]


def stand(alt: list[dict], aufnahmen: set[str], fassung: dict[str, str]) -> list[dict]:
    """Earlier results that still count: the recording exists, same model and same sounds in the word list."""
    return [m for m in alt if m["id"] in aufnahmen and m["fassung"] == fassung.get(m["wort"])]


def main() -> None:
    fassung = {w: f"{laute.DATEI} {e['ipa']} {e['lesart']['ipa']}" for w, e in WOERTER.items()}
    ziel = DATEN / "messungen.json"
    eintraege = {json.loads(f.read_text("utf-8"))["id"]: f for f in sorted((DATEN / "aufnahmen").glob("*/*.json"))}
    ergebnis = stand(json.loads(ziel.read_text("utf-8")) if ziel.exists() else [], set(eintraege), fassung)
    fertig = {m["id"] for m in ergebnis}
    dateien = [f for i, f in eintraege.items() if i not in fertig]
    ausgelassen, warm = 0, False

    def abstand(audio: np.ndarray, wort: dict) -> float:
        return lautmodell.bewerte(audio, [wort["ipa"]], [wort["lesart"]["ipa"]])[0]

    def sichern() -> None:
        ergebnis.sort(key=lambda m: m["id"])  # the takes of a person stay in order
        neu = ziel.with_suffix(".neu")
        neu.write_text(json.dumps(ergebnis, ensure_ascii=False, indent=1), "utf-8")
        neu.replace(ziel)

    if dateien:
        lautmodell = laute.Lautmodell(MODELLE / "laute", THREADS)
        server.model("small")
    for nr, datei in enumerate(dateien, 1):
        e = json.loads(datei.read_text("utf-8"))
        wort = WOERTER[e["wort"]]
        try:
            audio = server.decode(datei.with_suffix(".audio").read_bytes())
        except Exception as fehler:
            print(f"ausgelassen: {e['id']} ({type(fehler).__name__})", file=sys.stderr)
            ausgelassen += 1
            continue
        if len(audio) < 0.3 * server.SR:  # as in stt/server.py
            ausgelassen += 1
            continue
        if not warm:
            warm = True
            abstand(audio, wort)  # the first run of a model is slower and would distort the times
            server.run(audio, "en", "small")
        t = [time.perf_counter()]
        wert = abstand(audio, wort)
        t.append(time.perf_counter())
        ohne = server.run(audio, "en", "small")
        t.append(time.perf_counter())
        varianten = [abstand(v, wort) for v in veraendert(audio)]
        t.append(time.perf_counter())
        heute = server.run(audio, "en", "small", f"Say the word: {e['wort']}.")  # as in web/vokabelbuch.py
        ms = [round((b - a) * 1000) for a, b in zip(t, t[1:], strict=False)]
        ergebnis.append({"id": e["id"], "person": e["person"], "filter": e["filter"], "wort": e["wort"],
                         "urteil": e["urteil"], "fassung": fassung[e["wort"]], "abstand": wert, "varianten": varianten,
                         "whisper": {"ohne": vergleiche(ohne, e["wort"]), "heute": vergleiche(heute, e["wort"])},
                         "ms": {"laut": ms[0], "whisper": ms[1], "varianten": ms[2]}})
        sichern()
        print(f"\r{nr} von {len(dateien)}", end="", file=sys.stderr)
    sichern()
    print(f"\n{len(dateien) - ausgelassen} neu gemessen, {len(ergebnis)} insgesamt, {ausgelassen} ausgelassen. "
          "Weiter mit: python auswerten.py")


if __name__ == "__main__":
    laden() if sys.argv[1:] == ["laden"] else main()
