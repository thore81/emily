"""Compares the readings made by hand with the automatic ones (app/emily/lesarten.py) on the recordings of round 2 and
checks each recording against the 19 other words. Uses the code of EMILY itself.

Needs data/aussprache/automatik/phoneme.json: {word: {"en-gb-x-rp": sounds, "en-us": sounds}} from espeak-ng.
"""
from __future__ import annotations

import json
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from messen import DATEN, MODELLE, THREADS, laute, server

from emily import lesarten
from emily.aussprache import LOB_AB, PASST_AB, TIPP_AB, WOERTER

AUTO = DATEN.parent / "automatik"
PHONEME = json.loads((AUTO / "phoneme.json").read_text("utf-8"))
VOK = json.loads((MODELLE / "laute" / "vocab.json").read_text("utf-8"))


def formen(wort: str) -> tuple[list[str], list[str]] | None:
    return lesarten.formen(wort, [PHONEME[wort][v] for v in ("en-gb-x-rp", "en-us")])


def werte(datei: str, wort: str) -> dict:
    """Margin and fit of one recording: by hand, automatically, and automatically against all other words."""
    x = np.load(datei).astype(np.float64).tolist()
    w = WOERTER[wort]
    return {"hand": laute.bewerte(x, [w["ipa"]], [w["lesart"]["ipa"]], VOK, VOK["<pad>"]),
            "auto": laute.bewerte(x, *formen(wort), VOK, VOK["<pad>"]),
            "fremd": {f: laute.bewerte(x, *formen(f), VOK, VOK["<pad>"]) for f in WOERTER if f != wort}}


def tipp(w: tuple[float, float]) -> bool:
    return w[1] > PASST_AB and w[0] < TIPP_AB


def lob(w: tuple[float, float]) -> bool:
    return w[1] > PASST_AB and w[0] > LOB_AB


def main() -> None:
    ablage = AUTO / "logp"
    ablage.mkdir(exist_ok=True)
    netz, auftraege = None, []
    for f in sorted((DATEN / "aufnahmen").glob("*/*.json")):
        kopie = ablage / f"{f.stem}.npy"
        if not kopie.exists():
            netz = netz or laute.Lautmodell(MODELLE / "laute", THREADS)
            np.save(kopie, np.array(netz.hoere(server.decode(f.with_suffix(".audio").read_bytes())), np.float32))
        auftraege.append((json.loads(f.read_text("utf-8")), str(kopie)))
    with ProcessPoolExecutor(3) as p:
        ergebnis = list(p.map(werte, [k for _, k in auftraege], [e["wort"] for e, _ in auftraege]))
    ms = [e | w for (e, _), w in zip(auftraege, ergebnis, strict=True)]
    (AUTO / "messungen.json").write_text(json.dumps(ms, ensure_ascii=False), "utf-8")
    gut, falsch = ([m for m in ms if (m["urteil"] == "lesart") == u] for u in (False, True))
    for weg in ("hand", "auto"):
        print(f"{weg}: gut gesprochen {len(gut)}: Tipp {sum(tipp(m[weg]) for m in gut)},"
              f" Lob {sum(lob(m[weg]) for m in gut)}"
              f" | deutsch gelesen {len(falsch)}: Tipp {sum(tipp(m[weg]) for m in falsch)},"
              f" Lob {sum(lob(m[weg]) for m in falsch)}")
    fremd = [(m["wort"], f, w) for m in ms for f, w in m["fremd"].items()]
    print(f"andere Woerter: {len(fremd)} Vergleiche, Tipp {sum(tipp(w) for *_, w in fremd)},"
          f" Lob {sum(lob(w) for *_, w in fremd)}",
          sorted({(a, b) for a, b, w in fremd if lob(w)}))


if __name__ == "__main__":
    main()
