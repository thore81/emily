"""The parents' report from a child's Lernstand (last 30 days): help needed, exercises, sessions."""
from __future__ import annotations

from collections import Counter
from datetime import date, timedelta


def _quote(c: Counter) -> dict:
    n = sum(c.values())
    return {"richtig": c["richtig"], "teilweise": c["teilweise"], "falsch": c["falsch"], "gesamt": n,
            "quote": round(100 * (c["richtig"] + 0.5 * c["teilweise"]) / n) if n else None}


def neue_woerter(lernstand: dict | None, seit: str = "") -> dict[str, dict]:
    """New words the figure noticed in the sessions (latest result per word, lower case key)."""
    woerter: dict[str, dict] = {}
    for sz in (lernstand or {}).get("sitzungen", []):
        if sz.get("datum", "") < seit:
            continue
        for w in sz.get("neue_woerter", []):
            e = woerter.setdefault(w["wort"].lower(), {"wort": w["wort"], "mal": 0, "erstmals": sz["datum"]})
            e["mal"] += 1
            e["verstanden"] = w["verstanden"]
            e["zuletzt"] = sz["datum"]
    return woerter


def build_report(lernstand: dict | None, uebungen_tage: dict, heute: date, tage: int = 30) -> dict:
    ls = lernstand or {}
    seit = (heute - timedelta(days=tage - 1)).isoformat()
    sitzungen = [x for x in ls.get("sitzungen", []) if x.get("datum", "") >= seit]

    hilfe: Counter[str] = Counter()
    for sz in sitzungen:
        for h in sz.get("hilfe_noetig", []) + sz.get("fokusfehler", []):
            hilfe[h] += 1

    uebungen: list[dict] = []
    bilanz: dict[str, Counter[str]] = {a: Counter() for a in ("vokabel", "grammatik")}
    for sz in sitzungen:
        for u in sz.get("uebungen", []):
            uebungen.append({"datum": sz["datum"], **u})
            bilanz[u["art"]][u["ergebnis"]] += 1
    # Fallback for days without Lernstand details: the daily exercise counters
    gezaehlt: dict[str, Counter[str]] = {a: Counter() for a in ("vokabel", "grammatik")}
    for tag in uebungen_tage.values():
        for a, c in gezaehlt.items():
            c.update({x: int(v) for x, v in (tag.get(a) or {}).items()})

    return {
        "zeitraum_tage": tage,
        "stufe": ls.get("aktuelle_stufe"),
        "stufenwechsel": ls.get("stufenwechsel", [])[-5:],
        "sitzungen": [{x: sz.get(x) for x in ("datum", "dauer_min", "themen", "verstaendnis", "antwortlaenge",
                                              "deutschanteil", "selbstkorrektur")} for sz in reversed(sitzungen)],
        "neue_woerter": sorted(neue_woerter(ls, seit).values(), key=lambda e: e["zuletzt"], reverse=True),
        "wiederholen": ls.get("wortschatz_wiederholen", []),
        "hilfe": [{"bereich": x, "mal": v} for x, v in hilfe.most_common(12)],
        "wiederkehrende_fehler": ls.get("wiederkehrende_fehler", []),
        "uebungen": list(reversed(uebungen))[:50],
        "bilanz": {a: _quote(bilanz[a] if sum(bilanz[a].values()) else gezaehlt[a]) for a in bilanz},
    }
