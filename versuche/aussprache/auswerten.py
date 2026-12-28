"""Does the check let good pronunciation pass and find words that were read the German way?

"Good" is what a listener accepted: right, or with an accent but easy to understand. Four ways are compared on the
same recordings, next to what EMILY does today (Whisper with the word as a hint):

1 laut       only the margin of the phoneme model
2 +null      each word gets its own zero point
3 +variante  slightly changed copies of the recording must point the same way; the weakest one counts
4 +whisper   no tip if Whisper (without a hint) understood the word

Limits and zero points are set without the person that is being judged; with a single person, without the takes that
are being judged (first against second take). Recordings that were wrong in another way never set a limit.
"""
from __future__ import annotations

import json
import math
import sys
from collections import Counter
from pathlib import Path
from statistics import median

DATEN = Path(__file__).resolve().parents[2] / "data" / "aussprache" / "runde2"
STUFEN = {1: "nur Laute", 2: "Laute, Nullpunkt je Wort", 3: "Laute + veränderte Aufnahmen", 4: "Laute + Whisper"}
GUT = ("richtig", "akzent")
MAX_FEHLALARM = 0.05  # good pronunciation, but the child would get a tip
MAX_FALSCHES_LOB = 0.10


def nullpunkte(messungen: list[dict]) -> dict[str, float]:
    """Per word: the middle between good recordings and German readings (medians)."""
    out = {}
    for wort in {m["wort"] for m in messungen}:
        gut = [m["abstand"] for m in messungen if m["wort"] == wort and m["urteil"] in GUT]
        lesart = [m["abstand"] for m in messungen if m["wort"] == wort and m["urteil"] == "lesart"]
        if gut and lesart:
            out[wort] = (median(gut) + median(lesart)) / 2
    return out


def evidenz(m: dict, stufe: int, null: dict[str, float]) -> float:
    """> 0 sounds right, < 0 German reading, 0 = undecided."""
    if stufe == 2:
        return m["abstand"] - null.get(m["wort"], 0.0)
    if stufe == 3:
        alle = [m["abstand"], *m["varianten"]]
        return 0.0 if min(alle) < 0 < max(alle) else min(alle, key=abs)
    if stufe == 4 and m["abstand"] < 0 and m["whisper"]["ohne"] == "richtig":
        return 0.0
    return m["abstand"]


def grenze(werte: list[float], erlaubt: float) -> float:
    """The smallest limit g >= 0 with at most the allowed share of values above g."""
    if not werte:
        return math.inf
    return max(0.0, sorted(werte, reverse=True)[int(erlaubt * len(werte))])


def pruefe(messungen: list[dict], stufe: int) -> list[dict]:
    """Judges every recording (lob, tipp or unklar) with limits from the others (see above)."""
    if len({m["person"] for m in messungen}) > 1:
        teile = [m["person"] for m in messungen]
    else:
        zahl: Counter = Counter()
        teile = []
        for m in messungen:
            teile.append(str(zahl[m["wort"], m["urteil"]] % 2))
            zahl[m["wort"], m["urteil"]] += 1
    out = []
    for teil in sorted(set(teile)):
        andere = [m for m, t in zip(messungen, teile, strict=True) if t != teil]
        null = nullpunkte(andere)
        tipp = grenze([-evidenz(m, stufe, null) for m in andere if m["urteil"] in GUT], MAX_FEHLALARM)
        lob = grenze([evidenz(m, stufe, null) for m in andere if m["urteil"] == "lesart"], MAX_FALSCHES_LOB)
        for m, t in zip(messungen, teile, strict=True):
            if t == teil:
                e = evidenz(m, stufe, null)
                out.append({**m, "ergebnis": "tipp" if e < -tipp else "lob" if e > lob else "unklar"})
    return out


def obergrenze(k: int, n: int) -> float:
    """Upper end of the 95 % Wilson interval: how high the true rate may still be."""
    if not n:
        return 1.0
    z, p = 1.96, k / n
    return (p + z * z / (2 * n) + z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / (1 + z * z / n)


def quote(liste: list[dict], urteile: tuple[str, ...], ergebnis: str) -> tuple[int, int]:
    teil = [m for m in liste if m["urteil"] in urteile]
    return sum(m["ergebnis"] == ergebnis for m in teil), len(teil)


def bericht(messungen: list[dict]) -> str:
    z = []
    for filt in sorted({m["filter"] for m in messungen}):
        teil = [m for m in messungen if m["filter"] == filt]
        personen = sorted({m["person"] for m in teil})
        z += [f"## Rauschfilter {filt}: {len(teil)} Aufnahmen, Personen: {', '.join(personen)}", ""]
        if len(personen) == 1:
            z += ["**Nur eine Person:** Ob die Grenzwerte für andere Stimmen passen, zeigt das nicht.", ""]
        heute = [{**m, "ergebnis": "tipp" if m["whisper"]["heute"] == "falsch" else "lob"} for m in teil]
        zeit = {k: sum(m["ms"][k] for m in teil) / len(teil) / 1000 for k in ("laut", "whisper", "varianten")}
        wege = [("heute in EMILY", heute, zeit["whisper"])]
        for s, titel in STUFEN.items():
            sek = zeit["laut"] + (zeit["varianten"] if s == 3 else zeit["whisper"] if s == 4 else 0)
            wege.append((f"{s} {titel}", pruefe(teil, s), sek))
        z += ["| Weg | Gutes bemängelt | höchstens* | davon Akzent | deutsche Lesart erkannt | Lesart gelobt "
              "| anders Falsches: Tipp | unklar | Sekunden |", "|---|---|---|---|---|---|---|---|---|"]
        for titel, p, sek in wege:
            fehl = quote(p, GUT, "tipp")
            spalten = [fehl, quote(p, ("akzent",), "tipp"), quote(p, ("lesart",), "tipp"), quote(p, ("lesart",), "lob"),
                       quote(p, ("anders",), "tipp"), (sum(m["ergebnis"] == "unklar" for m in p), len(p))]
            texte = [f"{k} von {n}" for k, n in spalten]
            texte.insert(1, f"{obergrenze(*fehl):.0%}")
            z.append(f"| {titel} | " + " | ".join(texte) + f" | {sek:.1f} |")
        z += ["", "Je Wort (Gutes bemängelt · deutsche Lesart erkannt):", "",
              "| Wort | " + " | ".join(titel for titel, _, _ in wege) + " |", "|---|" + "---|" * len(wege)]
        for wort in sorted({m["wort"] for m in teil}):
            zellen = []
            for _, p, _ in wege:
                w = [m for m in p if m["wort"] == wort]
                (a, b), (c, d) = quote(w, GUT, "tipp"), quote(w, ("lesart",), "tipp")
                zellen.append(f"{a}/{b} · {c}/{d}")
            z.append(f"| {wort} | " + " | ".join(zellen) + " |")
        z.append("")
    z.append("\\* So hoch kann die wahre Quote bei dieser Zahl von Aufnahmen noch sein (95 %).")
    return "\n".join(z)


if __name__ == "__main__":
    datei = DATEN / "messungen.json"
    messungen = json.loads(datei.read_text("utf-8")) if datei.exists() else []
    if not messungen:
        sys.exit("Noch keine Messungen. Zuerst: python messen.py")
    text = bericht(messungen)
    (DATEN / "bericht.md").write_text(text + "\n", "utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    print(text)
