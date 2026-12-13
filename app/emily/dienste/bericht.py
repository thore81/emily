"""The parents' report from a child's Lernstand (last 30 days): help needed, exercises, sessions."""
from __future__ import annotations

from collections import Counter
from datetime import date, timedelta

from ..lehrplan import arbeitsstufe
from ..stufen import GER

# Grammar terms from the Lernstand, explained for parents (matched as part of the term, lower case).
FACHBEGRIFFE = {
    "3rd person s": "s bei he, she, it: he plays, she likes",
    "third person": "s bei he, she, it: he plays, she likes",
    "have got": "haben, besitzen: I have got a dog, she has got a cat",
    "has got": "haben, besitzen: I have got a dog, she has got a cat",
    "simple present": "einfache Gegenwart: I play, she plays",
    "present progressive": "was gerade passiert: I am playing",
    "present continuous": "was gerade passiert: I am playing",
    "simple past": "einfache Vergangenheit: I played, I went",
    "past progressive": "was in der Vergangenheit gerade lief: I was playing",
    "present perfect": "Vergangenes mit Bezug zu jetzt: I have finished",
    "going to": "Zukunft, geplant: I am going to visit",
    "will": "Zukunft, Vorhersage oder spontan: it will rain",
    "plural": "Mehrzahl: one cat, two cats",
    "possessive": "Besitz: my, your, his, her; Tom's bike",
    "his / her": "sein / ihr: his bike, her bike",
    "question": "Fragen bilden: Do you ...? Where is ...?",
    "do / does": "Fragen und Verneinung: Do you ...? She doesn't ...",
    "some / any": "etwas, einige: some apples, any milk?",
    "comparative": "Vergleiche: bigger, more interesting",
    "comparison": "Vergleiche: bigger, more interesting",
    "adverb": "Wie etwas passiert: quickly, well",
    "passive": "Passiv: The house was built in 1900",
    "if": "Bedingungssätze: If it rains, I will stay at home",
    "conditional": "Bedingungssätze: If I had time, I would come",
    "relative": "Relativsätze: the boy who lives next door",
    "reported speech": "indirekte Rede: She said that she was tired",
    "word order": "Satzstellung: I often play football",
    "article": "a, an, the",
    "pronoun": "Fürwörter: I, you, he, me, him",
    "there is": "es gibt: there is a dog, there are two cats",
    "can": "können: I can swim",
}


def erklaerung(begriff: str) -> str:
    """A short German explanation of a grammar term, or "" if none is known."""
    b = begriff.lower()
    for k in sorted(FACHBEGRIFFE, key=len, reverse=True):  # the most specific term first
        if (len(k) > 3 and k in b) or b == k or b.startswith((k + " ", k + "-")):
            return FACHBEGRIFFE[k]
    return ""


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


def sprachstand(lernstand: dict | None, pos: dict) -> dict:
    """The level for the parents: conversation and grammar apart. Before the first separate assessment only the
    level the figure works on is known (``vorlaeufig``)."""
    ls = lernstand or {}
    grammatik = ls.get("stufe_grammatik")
    stufe = ls.get("aktuelle_stufe")
    if not grammatik:
        stufe = arbeitsstufe(pos, stufe)
    return {"gespraech": stufe, "gespraech_ger": GER.get(stufe or ""), "grammatik": grammatik,
            "grammatik_ger": GER.get(grammatik or ""), "vorlaeufig": not grammatik,
            "text_gespraech": ls.get("begruendung_gespraech", ""),
            "text_grammatik": ls.get("begruendung_grammatik", "")}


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
        "hilfe": [{"bereich": x, "mal": v, "erklaerung": erklaerung(x)} for x, v in hilfe.most_common(12)],
        "wiederkehrende_fehler": ls.get("wiederkehrende_fehler", []),
        "fehler_erklaert": {x: erklaerung(x) for x in ls.get("wiederkehrende_fehler", []) if erklaerung(x)},
        "uebungen": list(reversed(uebungen))[:50],
        "bilanz": {a: _quote(bilanz[a] if sum(bilanz[a].values()) else gezaehlt[a]) for a in bilanz},
    }


def _woche(tage: list[str], nutzung: dict, uebungen: dict, sprechen: dict) -> dict:
    """Sums of one week: minutes, days practised, exercise quotes, share of spoken answers."""
    q: dict[str, Counter[str]] = {a: Counter() for a in ("vokabel", "grammatik")}
    gesprochen = geschrieben = 0
    for t in tage:
        for a, c in q.items():
            c.update({x: int(v) for x, v in ((uebungen.get(t) or {}).get(a) or {}).items()})
        gesprochen += int((sprechen.get(t) or {}).get("gesprochen", 0))
        geschrieben += int((sprechen.get(t) or {}).get("geschrieben", 0))
    n = gesprochen + geschrieben
    return {"von": tage[0], "bis": tage[-1], "minuten": sum(nutzung.get(t, 0) for t in tage),
            "tage": sum(1 for t in tage if nutzung.get(t, 0) > 0),
            "vokabel": _quote(q["vokabel"])["quote"], "grammatik": _quote(q["grammatik"])["quote"],
            "gesprochen": round(100 * gesprochen / n) if n else None}


def build_verlauf(nutzung: dict, uebungen: dict, sprechen: dict, heute: date, wochen: int = 6) -> list[dict]:
    """The last weeks (7 days each, the newest ends today), oldest first."""
    out = []
    for w in range(wochen - 1, -1, -1):
        ende = heute - timedelta(days=7 * w)
        tage = [(ende - timedelta(days=i)).isoformat() for i in range(6, -1, -1)]
        out.append(_woche(tage, nutzung, uebungen, sprechen))
    return out


def _trend(neu: int | None, alt: int | None, schwelle: int = 5) -> int:
    if neu is None or alt is None:
        return 0
    return 1 if neu - alt >= schwelle else -1 if alt - neu >= schwelle else 0


TITEL = {"gut": "Läuft gut", "achtung": "Bitte hinschauen", "ruhig": "Ruhige Woche"}


def einschaetzung(verlauf: list[dict], hilfe: list[dict], name: str, zu_hause: list[str] | None = None) -> dict:
    """A short assessment in plain words, from the numbers only (no language model).

    ton gut, achtung or ruhig; titel says it in one word; empfehlung is one thing the parents can do."""
    kind = name or "Das Kind"
    jetzt, vorher = verlauf[-1], verlauf[-2] if len(verlauf) > 1 else {}
    saetze: list[str] = []
    if not jetzt["tage"]:
        ton = "ruhig" if not vorher.get("tage") else "achtung"
        saetze.append(f"{kind} hat in den letzten 7 Tagen nicht geübt.")
        empfehlung = ("Frag nach, ob es Lust auf eine kurze Runde hat. Mehrere kurze Einheiten bringen mehr als "
                      "eine lange." if vorher.get("tage") else "Sobald dein Kind übt, steht hier, wie es läuft.")
        return {"ton": ton, "titel": TITEL[ton], "saetze": saetze, "empfehlung": empfehlung}
    ton = "gut" if jetzt["tage"] >= 3 else "achtung"
    saetze.append(f"An {jetzt['tage']} von 7 Tagen geübt, zusammen {jetzt['minuten']} Minuten.")
    t = _trend(jetzt["gesprochen"], vorher.get("gesprochen"))
    if t > 0:
        saetze.append(f"{kind} spricht mehr Englisch als in der Vorwoche.")
    elif t < 0:
        saetze.append(f"{kind} hat weniger gesprochen und mehr getippt als in der Vorwoche.")
    for art, wort in (("vokabel", "Vokabel"), ("grammatik", "Grammatik")):
        t = _trend(jetzt[art], vorher.get(art), 10)
        if t:
            vergleich = "besser" if t > 0 else "schwächer"
            saetze.append(f"{wort}-Übungen: {jetzt[art]} % richtig ({vergleich} als in der Vorwoche).")
    if hilfe:
        teile = [h["bereich"] + (f" ({e})" if (e := erklaerung(h["bereich"])) else "") for h in hilfe[:2]]
        saetze.append("Braucht Hilfe bei: " + "; ".join(teile) + ".")
        if ton == "gut" and hilfe[0]["mal"] >= 3:
            ton = "achtung"
    if jetzt["tage"] < 3:
        empfehlung = "Öfter kurz üben hilft beim Behalten: lieber 10 Minuten an drei Tagen als 30 Minuten an einem."
    elif zu_hause:
        empfehlung = "Frag beim Abendessen ein paar Wörter ab: " + ", ".join(zu_hause[:3]) + "."
    elif hilfe:
        empfehlung = f"Lob dein Kind fürs Dranbleiben. Bei „{hilfe[0]['bereich']}“ hilft die Figur weiter."
    else:
        empfehlung = "Weiter so. Lob dein Kind fürs Dranbleiben, nicht für Punkte."
    return {"ton": ton, "titel": TITEL[ton], "saetze": saetze, "empfehlung": empfehlung}
