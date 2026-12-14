"""The journey ("Deine Reisekarte"): one stage (Etappe) per grade and knowledge about home, the Leiningerland.

The content lives in reise.json. Every journey starts at home; what the model may tell about the home region
depends on the grade (younger children: fable creature, wine harvest, castles; older ones: gliding, climbing,
the cities around and the Hambach Festival). Facts outside this file and the parents' place list are not
claimed (prompt section 9).
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

FORMAT = "emily-reise"
DATEI = Path(__file__).resolve().parent / "reise.json"
_DATUM = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_BILD = re.compile(r"^[a-z0-9_-]{1,60}\.svg$")
_SCHRIFT = {"o", "u", "l", "r"}  # where the place name stands next to its dot: above, below, left, right


def _ort(o, bild: dict) -> dict | None:
    """A place on the stage's picture: name, position in picture units, side of the label, optional sentence."""
    if not isinstance(o, dict):
        return None
    name, x, y = _text(o.get("name"), 40), o.get("x"), o.get("y")
    text = _text(o.get("text"), 300) if "text" in o else ""
    if any(not isinstance(v, (int, float)) or isinstance(v, bool) for v in (x, y)):
        return None
    assert isinstance(x, (int, float)) and isinstance(y, (int, float))
    if not (name and text is not None and o.get("schrift", "r") in _SCHRIFT
            and 0 <= x <= bild["breite"] and 0 <= y <= bild["hoehe"]):
        return None
    return {"name": name, "x": x, "y": y, "schrift": o.get("schrift", "r"), "text": text}


def _bild_und_orte(e: dict) -> dict | str:
    """Optional picture of a stage with one place per station and one for the look back."""
    if "bild" not in e:
        return {}
    b = e["bild"]
    if not (isinstance(b, dict) and isinstance(b.get("datei"), str) and _BILD.match(b["datei"])
            and all(isinstance(b.get(k), int) and 50 <= b[k] <= 2000 for k in ("breite", "hoehe"))):
        return "Bild ungültig."
    bild = {"datei": b["datei"], "breite": b["breite"], "hoehe": b["hoehe"]}
    roh = e.get("orte")
    if not isinstance(roh, list) or not 1 <= len(roh) <= 30:
        return "Orte ungültig."
    orte = [_ort(o, bild) for o in roh]
    rb = _ort(e.get("rueckblick_ort"), bild)
    if any(o is None for o in orte) or rb is None:
        return "Orte ungültig."
    return {"bild": bild, "orte": orte, "rueckblick_ort": rb}


def _text(v, max_laenge: int) -> str | None:
    return v.strip() if isinstance(v, str) and v.strip() and len(v) <= max_laenge else None


def pruefe_reise(data) -> dict | str:
    """Strict check of reise.json. Returns the cleaned data or an error text."""
    if not isinstance(data, dict) or data.get("format") != FORMAT or data.get("version") != 1:
        return "Das ist keine EMILY-Reisedatei."
    if not isinstance(data.get("stand"), str) or not _DATUM.match(data["stand"]):
        return "Das Stand-Datum fehlt."
    roh = data.get("etappen")
    if not isinstance(roh, dict) or not roh:
        return "Die Etappen fehlen."
    etappen: dict[int, dict] = {}
    for k, e in roh.items():
        if not (isinstance(k, str) and k.isdigit() and 1 <= int(k) <= 13 and isinstance(e, dict)):
            return "Ungültige Etappe."
        ziel, titel = _text(e.get("ziel"), 40), _text(e.get("titel"), 60)
        wissen = e.get("wissen")
        if not (ziel and titel and isinstance(e.get("reise"), bool) and isinstance(wissen, list) and len(wissen) <= 10):
            return f"Etappe {k}: Ziel, Titel, Reise oder Wissen ungültig."
        saetze = [_text(w, 400) for w in wissen]
        if any(s is None for s in saetze):
            return f"Etappe {k}: ungültiges Wissen."
        karte_bild = _bild_und_orte(e)
        if isinstance(karte_bild, str):
            return f"Etappe {k}: {karte_bild}"
        etappen[int(k)] = {"ziel": ziel, "titel": titel, "reise": e["reise"], "wissen": saetze, **karte_bild}
    heimat = []
    for h in data.get("heimat") or []:
        if not isinstance(h, dict):
            return "Ungültiges Heimatwissen."
        thema, text, ab = _text(h.get("thema"), 60), _text(h.get("text"), 600), h.get("ab_klasse")
        if not (thema and text and isinstance(ab, int) and 1 <= ab <= 13):
            return "Ungültiges Heimatwissen."
        heimat.append({"thema": thema, "text": text, "ab_klasse": ab})
    if not heimat:
        return "Das Heimatwissen fehlt."
    return {"stand": data["stand"], "etappen": etappen, "heimat": heimat}


@lru_cache(maxsize=1)
def lade_reise(pfad: Path = DATEI) -> dict:
    daten = pruefe_reise(json.loads(pfad.read_text(encoding="utf-8")))
    if isinstance(daten, str):
        raise RuntimeError(f"reise.json: {daten}")
    return daten


def etappe(klasse: int, reise: dict | None = None) -> dict:
    """The stage of a grade; grades without their own stage get the nearest lower one (or the first)."""
    etappen = (reise or lade_reise())["etappen"]
    passend = [k for k in etappen if k <= klasse]
    return {"klasse": klasse, **etappen[max(passend) if passend else min(etappen)]}


def heimatwissen(klasse: int, reise: dict | None = None) -> list[dict]:
    """Knowledge about the home region suitable for the grade (everything from lower grades included)."""
    return [h for h in (reise or lade_reise())["heimat"] if h["ab_klasse"] <= klasse]


def format_reise(klasse: int, reise: dict | None = None) -> str:
    """Prompt text for section 9: the current stage and what may be told about home."""
    e = etappe(klasse, reise)
    teile = [f"Etappe {klasse}: {e['titel']}"]
    if e["reise"]:
        teile.append(f"Die Reise führt vom Leiningerland nach {e['ziel']}.")
    teile += [f"- {w}" for w in e["wissen"]]
    teile.append("Heimat (Leiningerland und Umgebung):")
    teile += [f"- {h['thema']}: {h['text']}" for h in heimatwissen(klasse, reise)]
    return "\n".join(teile)


CHECK_TITEL = "Reiserückblick"
EINORDNUNG_TITEL = "Startpunkt"
EINORDNUNG_NR = -1  # station 0 on the map ("Station null"); the course blocks are 0, 1, ... (shown as 1, 2, ...)


def karte(pos: dict, katalog, woerter: int = 0, reise: dict | None = None) -> dict:
    """What the child's map shows: the stage of the journey, its stations (course blocks and, after the last
    one, the look back on the whole stage), earlier stages and a short look back on the last session.

    Only learning content, never conversation content. Done stations can be played again (repetition), the
    station the course is at starts as usual; later stations are only shown (no locks, no rewards but the
    journey itself: the look back on the stage opens the next stage, at most one school year ahead). No numbers,
    rows or percentages for the child (no pressure); the parents see them. A stage may have a drawn picture
    with one place per station (reise.json); a station's place and its sentence are home knowledge only.
    """
    klasse = pos.get("klasse", 5)
    e = etappe(klasse, reise)
    aktiv_lp = bool(pos.get("aktiv"))
    liste = katalog.bausteine(klasse) if aktiv_lp else []
    fortschritt = (pos.get("fortschritt") or {}).get(str(klasse), {})
    w = pos.get("wiederholung")
    w_hier = w if w and w.get("klasse", klasse) == klasse else None
    check = pos.get("check")
    # Station 0 (placement) comes first in every stage; until it is played it is the only current station.
    einordnen = aktiv_lp and bool(liste) and str(klasse) not in (pos.get("eingeordnet") or {})
    # The journey position stays where it is during a repetition: the repeated station is only marked,
    # and the current station (or the look back) stays reachable, so nothing seems lost.
    im_check = check is not None
    aktiv = None if im_check or einordnen else pos.get("baustein", 0)
    wdh_nr = w_hier["baustein"] if w_hier else None
    stationen, zuletzt = [], None
    if liste:
        stationen.append({"nr": EINORDNUNG_NR, "titel": EINORDNUNG_TITEL, "einordnung": True,
                          "status": "aktuell" if einordnen else "erledigt", "wiederholung": False,
                          "waehlbar": True, "ort": None})
    orte = e.get("orte") or []
    for i, b in enumerate(liste):
        f = fortschritt.get(b["titel"]) or {}
        erledigt = i < pos.get("baustein", 0) or bool(f.get("abgeschlossen")) or check is not None
        status = "aktuell" if i == aktiv else ("erledigt" if erledigt or i == wdh_nr else "kommt")
        stationen.append({"nr": i, "titel": b["titel"], "status": status,
                          "wiederholung": i == wdh_nr,
                          "nach_start": einordnen and i == pos.get("baustein", 0),  # goes on here after station 0
                          "waehlbar": status in ("aktuell", "erledigt"),
                          "ort": orte[i] if i < len(orte) else None})
        if f.get("zuletzt") and (zuletzt is None or f["zuletzt"] > zuletzt[0]):
            zuletzt = (f["zuletzt"], b["titel"])
    if liste and not pos.get("extratour"):
        geschafft = str(klasse) in (pos.get("geschafft") or {})
        stationen.append({"nr": len(liste), "titel": CHECK_TITEL, "check": True,
                          "status": "aktuell" if im_check and not einordnen else ("erledigt" if geschafft else "kommt"),
                          "wiederholung": False, "waehlbar": im_check and not einordnen,
                          "bestanden": bool((check or {}).get("bestanden")),
                          "ort": e.get("rueckblick_ort")})
    # earlier stages of the school type: each station can be played once more
    erlaubt = katalog.schulformen.get(pos.get("schulform"), {}).get("klassen", [])
    frueher = []
    if aktiv_lp:
        for k in sorted((x for x in erlaubt if x < klasse), reverse=True):
            ek = etappe(k, reise)
            frueher.append({"klasse": k, "ziel": ek["ziel"], "titel": ek["titel"],
                            "stationen": [{"nr": i, "titel": b["titel"]} for i, b in enumerate(katalog.bausteine(k))]})
    an = pos.get("angekommen")
    schulklasse = pos.get("schulklasse") or klasse
    return {
        "etappe": {"klasse": klasse, "ziel": e["ziel"], "titel": e["titel"], "reise": e["reise"]},
        # the drawn map of the stage (only if every station has its place there); the list stays below it
        "bild": e.get("bild") if liste and len(e.get("orte") or []) >= len(liste) else None,
        "lehrplan": aktiv_lp,
        "stationen": stationen,
        "extratour": bool(pos.get("extratour")) and aktiv_lp,
        "vorsprung": max(0, klasse - schulklasse) if aktiv_lp else 0,
        "angekommen": {"von": etappe(an, reise)["ziel"], "nach": e["ziel"]} if an and aktiv_lp else None,
        "frueher": frueher,
        "rueckblick": {"zuletzt": zuletzt[1] if zuletzt else None, "woerter": woerter},
    }


# ---------- Talking on the map (no API: fixed sentences, the child's answer matched after speech recognition)

# What the map says. Neutral on purpose: no name of the figure, no "I missed you" (prompt section 7.1).
KARTE_SAETZE = {
    "begruessung": [("en", "Hello! Where do you want to go today?"),
                    ("de", "Sag zum Beispiel: weiter, Station zwei, Vokabeln oder freies Training.")],
    "vokabeln": [("en", "Hello! Let's practise some words first."),
                 ("de", "Viele Wörter warten auf dich.")],
    "vokabeln_los": [("en", "Great, let's practise some words!")],
    "los": [("en", "Okay, let's go!")],
    "angekommen": [("en", "Well done! A new part of your journey starts here."),
                   ("de", "Du hast die letzte Etappe geschafft. Sag weiter, und es geht los.")],
    "frei": [("en", "Free practice. Okay, let's go!")],
    "kommt_noch": [("en", "That stop comes later."),
                   ("de", "Diese Station kommt noch. Sag weiter oder eine Station, die du schon kennst.")],
    "nicht_verstanden": [("en", "Sorry, I didn't get that."),
                         ("de", "Sag: weiter, eine Nummer, Vokabeln oder freies Training.")],
}

_ZAHLEN = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16,
    "first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7, "eighth": 8,
    "zero": 0, "null": 0,
    "eins": 1, "ein": 1, "eine": 1, "zwei": 2, "zwo": 2, "drei": 3, "vier": 4, "fünf": 5, "sechs": 6, "sieben": 7,
    "acht": 8, "neun": 9, "zehn": 10, "elf": 11, "zwölf": 12, "dreizehn": 13, "vierzehn": 14, "fünfzehn": 15,
    "sechzehn": 16, "erste": 1, "ersten": 1, "zweite": 2, "zweiten": 2, "dritte": 3, "dritten": 3, "vierte": 4,
    "vierten": 4, "fünfte": 5, "fünften": 5,
}
# "beiter", "leiter": how the recognition sometimes hears "weiter"
_WEITER = {"weiter", "beiter", "leiter", "next", "continue", "los", "weitermachen", "go", "on", "aktuell", "today",
           "heute"}
_VOKABELN = re.compile(r"vo[kc]ab|abfrage|^(?:wörter|worte|words?)$")
_FREI = {"frei", "freies", "free", "freie"}
# Words that say nothing about a station title
_LEER = {"the", "a", "an", "and", "my", "i", "want", "to", "please", "station", "stop", "number", "nummer", "die",
         "der", "das", "und", "ich", "will", "möchte", "bitte", "zu", "zur", "zum", "in", "im", "mit", "von", "nach",
         "mein", "meine", "meinen", "noch", "mal", "einmal", "go", "let's", "lets", "us", "mach", "machen",
         "hello", "hallo", "hi", "okay", "yes", "ja"}


def _woerter_aus(text: str) -> list[str]:
    return re.findall(r"[a-zäöüß0-9']+", (text or "").lower())


def karte_hinweis(k: dict) -> str:
    """The possible answers on the map as a hint for the speech recognition: without it "Vokabeln" comes out as
    "For Carbon" and "Startpunkt" as "Stadtpunkt"."""
    titel = [s["titel"] for s in k.get("stationen") or []]
    return ", ".join(["Weiter", "Vokabeln", "Vokabel-Abfrage", "freies Training", "Station", *titel]) + "."


def karte_wahl(text: str, k: dict) -> tuple[str, dict | None]:
    """The child's spoken answer on the map -> (sentence key of KARTE_SAETZE, choice for /api/start or None).

    Understood: free practice, "weiter" (the current station), a number, or words of a station title.
    """
    woerter = _woerter_aus(text)
    wset = set(woerter)
    stationen = k.get("stationen") or []
    if wset & _FREI:
        return "frei", {"frei": True}
    if any(_VOKABELN.search(w) for w in woerter):
        return "vokabeln_los", {"abfrage": True}
    # "Station null" is the placement (nr -1); the course blocks are said as 1, 2, ...
    nummern = [int(w) for w in woerter if w.isdigit()] + [_ZAHLEN[w] for w in woerter if w in _ZAHLEN]
    if nummern and stationen:
        st = next((s for s in stationen if s["nr"] == nummern[0] - 1), None)
        if st is not None:
            return ("los", {"station": st["nr"]}) if st["waehlbar"] else ("kommt_noch", None)
    # words of a station title ("Meine Schule", "Hello! Das bin ich")
    inhalt = {w for w in wset if w not in _LEER and len(w) > 2 and not w.isdigit()}
    bewertet = []
    for st in stationen:
        titel = {w for w in _woerter_aus(st["titel"]) if w not in _LEER and len(w) > 2}
        treffer = len(inhalt & titel)
        if treffer:
            bewertet.append((treffer, st))
    if bewertet:
        bewertet.sort(key=lambda x: -x[0])
        if len(bewertet) == 1 or bewertet[0][0] > bewertet[1][0]:
            st = bewertet[0][1]
            return ("los", {"station": st["nr"]}) if st["waehlbar"] else ("kommt_noch", None)
    if wset & _WEITER:
        aktuell = next((s for s in stationen if s["status"] == "aktuell"), None)
        return ("los", {"station": aktuell["nr"]}) if aktuell else ("frei", {"frei": True})
    return "nicht_verstanden", None
