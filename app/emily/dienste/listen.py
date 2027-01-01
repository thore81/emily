"""Practising the level lists A1 to C2 in the Vokabel-Abfrage: the child picks a level its parents switched on.

The state of these words lies in a store of its own (Profil.listen, same rules as the learning memory). Everything in
the learning memory comes up in the conversation and counts for its doses; thousands of list words must not push the
school's words aside or reach the figure. A word the learning memory knows with the same meaning keeps its one state
there. Here the key is word plus part of speech: "book" (Buch) and "book" (buchen) are learned separately.
"""
from __future__ import annotations

import random
import re
from collections.abc import Iterable

from .. import abfrage
from ..aussprache import varianten
from ..kontext import Kontext
from ..profile import Profil
from ..store import SITZT_AB, WiederholStore
from ..wortlisten import STUFEN, WORTART_NAME

ALLE = "alle"  # all levels switched on for the child, mixed
THEMA_AB = 5  # a topic with fewer words is no choice of its own


def teile(de: str) -> set[str]:
    """The single meanings: "wütend, böse (auf jemanden)" -> wütend, böse."""
    ohne_klammer = re.sub(r"\([^)]*\)", " ", de.lower())
    return {t for x in re.split(r"[,;/]", ohne_klammer) if (t := " ".join(x.split()))}


def kennung(e: dict) -> str:
    """Key of a list word in Profil.listen. "^" marks a capital: "March" is not "march"."""
    gross = "^" if e["wort"] != e["wort"].lower() else ""
    return f"{e['wortart']}:{gross}{e['wort']}"[:60].lower()


def _uebbar(e: dict) -> bool:
    """Short forms ("'re") and endings ("-herzig") stay in the list but cannot be asked on their own."""
    return (e["zustand"] == "aktiv" and e["wort"][0] not in "'’" and not e["de"].startswith("-")
            and bool(teile(e["de"])) and bool(varianten(e["wort"])))


def freie_stufen(p: Profil) -> list[str]:
    frei = p.einstellungen.get().get("uebe_stufen")
    return [s for s in STUFEN if isinstance(frei, list) and s in frei]


def auswahl(k: Kontext, p: Profil) -> list[dict]:
    """What the child may choose: its levels with their parts of speech and topics. No numbers (no counters)."""
    frei = freie_stufen(p)
    if not frei:
        return []
    woerter = [e for e in k.wortlisten.alle() if e["stufe"] in frei and _uebbar(e)]
    out = []
    belegt = [s for s in frei if any(e["stufe"] == s for e in woerter)]
    for s in belegt + [ALLE] * (len(belegt) > 1):
        liste = [e for e in woerter if s in (ALLE, e["stufe"])]
        themen = [e["thema"] for e in liste if e["thema"]]
        arten = {e["wortart"] for e in liste}
        out.append({"stufe": s,
                    "wortarten": [{"id": a, "name": n} for a, n in WORTART_NAME.items() if n and a in arten],
                    "themen": sorted({t for t in themen if themen.count(t) >= THEMA_AB}, key=str.lower)})
    return out


def _gedaechtnis(alle: dict, f: dict) -> dict | None:
    """The word in the learning memory (all of it, read once: thousands of words are looked up), if it stands there
    with this meaning."""
    x = alle.get(WiederholStore._key("vokabel", f["en"]))
    return x if x and teile(x.get("de") or "") & teile(f["de"]) else None


def merke_ergebnis(p: Profil, f: dict, ergebnis: str) -> None:
    if _gedaechtnis(p.wiederholung.all(), f) is not None:
        p.wiederholung.ergebnis("vokabel", f["en"], ergebnis, de=f["de"])
    else:
        p.listen.ergebnis("vokabel", f["id"], ergebnis, de=f["de"])


def fragen(k: Kontext, p: Profil, anzahl: int, stufe: str, wortart: str = "", thema: str = "",
           rng: random.Random | None = None) -> list[dict]:
    """The questions of a round from one level (or ALLE): due words first, then new ones at random."""
    stufen = freie_stufen(p) if stufe == ALLE else [stufe]
    alle = [e for e in k.wortlisten.alle() if _uebbar(e)]
    vorrat = {kennung(e): {"id": kennung(e), "en": e["wort"], "de": e["de"], "art": e["wortart"]} for e in alle
              if e["stufe"] in stufen and wortart in ("", e["wortart"]) and thema in ("", e["thema"])}
    heute = p.listen.heute().isoformat()
    sitzt: set[str] = set()
    faellig: list[tuple[bool, str, str]] = []
    eigene, gemeinsam = p.listen.all(), p.wiederholung.all()
    for kenn, f in vorrat.items():
        x = _gedaechtnis(gemeinsam, f) or eigene.get(WiederholStore._key("vokabel", kenn))
        if x is None:
            continue
        if x["box"] >= SITZT_AB:
            sitzt.add(kenn)
        if (x.get("faellig") or "") <= heute:
            faellig.append((x["box"] == 1, x.get("faellig") or "", kenn))
    runde = abfrage.runde([{"en": kenn} for kenn in vorrat], sitzt, anzahl, rng,
                          zuerst=[kenn for *_, kenn in sorted(faellig)])
    genau: dict[tuple[str, str], int] = {}
    for e in alle:
        genau[(e["wortart"], e["de"].lower())] = genau.get((e["wortart"], e["de"].lower()), 0) + 1
    out = []
    for x in runde:
        f = vorrat[x["en"]]
        out.append({**f, "wortart": WORTART_NAME.get(f["art"], ""),
                    # several words with exactly this meaning: only the first letter tells which one is meant
                    "hinweis": anfang(f["en"]) if genau[(f["art"], f["de"].lower())] > 1 else ""})
    return out


def anfang(en: str) -> str:
    return f"beginnt mit „{abfrage.form(en)[0]}“"


def mit_gleichen(k: Kontext, fragen: Iterable[dict]) -> list[dict]:
    """Each question with the other words of the lists that mean the same ("auch"): they are no mistake. The part of
    speech has to fit, so "angrily" is no answer to "angry"."""
    nach_teil: dict[str, list[dict]] = {}
    arten: dict[str, set[str]] = {}
    for e in k.wortlisten.alle():
        if e["zustand"] != "aktiv":
            continue
        arten.setdefault(e["wort"].lower(), set()).add(e["wortart"])
        for t in teile(e["de"]):
            nach_teil.setdefault(t, []).append(e)
    out = []
    for f in fragen:
        passend = {f["art"]} if f.get("art") else arten.get(f["en"].lower())
        out.append({**f, "auch": sorted({e["wort"] for t in teile(f["de"]) for e in nach_teil.get(t, [])
                                         if e["wort"].lower() != f["en"].lower()
                                         and (not passend or e["wortart"] in passend)})})
    return out


def stand(k: Kontext, p: Profil) -> list[dict]:
    """Per level: all words that can be asked, words being practised and words that sit. Both stores count, a word the
    learning memory knows with this meaning by its state there (as in a round)."""
    eigene, gemeinsam = p.listen.all(), p.wiederholung.all()
    zahlen: dict[str, dict] = {s: {"stufe": s, "gesamt": 0, "uebt": 0, "sitzt": 0} for s in STUFEN}
    for e in k.wortlisten.alle():
        if e["stufe"] not in zahlen or not _uebbar(e):
            continue
        z = zahlen[e["stufe"]]
        z["gesamt"] += 1
        x = (_gedaechtnis(gemeinsam, {"en": e["wort"], "de": e["de"]})
             or eigene.get(WiederholStore._key("vokabel", kennung(e))))
        if x:
            z["sitzt" if x["box"] >= SITZT_AB else "uebt"] += 1
    return [z for z in zahlen.values() if z["gesamt"]]


def zaehler(k: Kontext, p: Profil) -> list[dict]:
    """For the child, only if the parents switched it on: what it can and what it practises. Never the whole size of a
    level ("3 of 2800" only discourages) and no level at zero."""
    if p.einstellungen.get().get("wortzahl") is not True:
        return []
    return [{x: z[x] for x in ("stufe", "uebt", "sitzt")} for z in stand(k, p) if z["uebt"] or z["sitzt"]]
