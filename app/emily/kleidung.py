"""The wardrobe of „Mein Bereich“: the child dresses its avatar by saying in English what it would like to wear.

Everything is there from the start: no prices, no points, nothing to unlock and nothing that depends on how much or
how often a child practises. The sentence is checked with fixed rules, never with Claude. A short answer ("red hat")
counts too: the avatar gets the hat, and the child sees the whole sentence (courage before perfection).
"""
from __future__ import annotations

import re

PLAETZE = {"schal": "scarf", "brille": "glasses", "hut": "hat"}  # in drawing order; one thing per place
FARBEN = {"rot": "red", "blau": "blue", "gruen": "green", "schwarz": "black", "gelb": "yellow"}
TEILE = ("hut-rot", "hut-blau", "brille-schwarz", "brille-gruen", "schal-rot", "schal-gelb")

# The pieces are drawn for a usual head. Where an avatar differs: place -> (right, down, size) in the 120 x 120 grid,
# grown from the middle. Any new piece at that place fits at once.
SITZ: dict[str, dict[str, tuple[float, float, float]]] = {
    "skaterin": {"hut": (0, 4, 1.05)},
    "kitsune": {"brille": (0, -3, 1.1)},
    "vampirin": {"brille": (0, -3, 1.1)},
    "oni": {"brille": (0, -3, 1.1)},
    "werwolf": {"brille": (0, -9, 1.3), "hut": (0, -4, 1)},
    "schatten": {"hut": (0, -2, 1.08)},
}
VORN = {"kitsune": "hut", "werwolf": "hut", "oni": "hut"}  # ears and horns come through the piece at this place

BEISPIEL = "I'd like the red hat."
HINWEIS_STT = "I'd like the red hat. Can I have the green glasses, please? I'd like the yellow scarf. Blue, black."

_ALLE_FARBEN = ("red", "blue", "green", "black", "yellow", "white", "pink", "purple", "orange", "brown", "grey", "gray")
_WORT = {"hat": "hut", "hats": "hut", "glasses": "brille", "glass": "brille", "scarf": "schal", "scarfs": "schal",
         "scarves": "schal"}
_PAAR = re.compile(rf"\b({'|'.join(_ALLE_FARBEN)}) ({'|'.join(_WORT)})\b")
# How a whole sentence can begin. Polite wishes first, then everything else that is correct English.
_SATZ = re.compile(r"\b(i'd like|i would like|(?:can|could|may) i (?:have|wear|try|get)|i(?:'m| am) wearing|"
                   r"i(?:'ll| will) (?:take|wear)|i want|i (?:wear|choose|need)|put on|give me|let me have|"
                   r"i(?:'m| am) putting on)\b")
# "Take off the red hat", "take my hat off", "I don't want the hat": only this thing, the rest of the sentence counts.
_DING = rf"(?:[a-z']+ ){{0,3}}?({'|'.join(_WORT)})\b"
_AUS = re.compile(rf"\b(?:take off|don't (?:want|like)|do not (?:want|like)|without) {_DING}|\btake {_DING} off\b")
_BEGLEITER = re.compile(rf"\b(?:the|a|my|this|that|your|these|those) (?:{'|'.join(_ALLE_FARBEN)}) |glasses\b")


def bild(teil: str) -> str:
    """File name in app/static/bilder."""
    return f"kleidung_{teil.replace('-', '_')}.svg"


def ebenen(avatar: str | None, an: dict[str, str]) -> list[str]:
    """The pictures to draw on top of the avatar, in this order. Without an avatar (first letter) there are none."""
    if avatar is None:
        return []
    bilder = []
    for platz, teil in an.items():
        x, y, g = SITZ.get(avatar, {}).get(platz, (0, 0, 1))
        feld = [60 - (60 + x) / g, 60 - (60 + y) / g, 120 / g, 120 / g]
        passt = "" if (x, y, g) == (0, 0, 1) else f"#svgView(viewBox({','.join(f'{v:.2f}' for v in feld)}))"
        bilder.append(bild(teil) + passt)
        if VORN.get(avatar) == platz:
            bilder.append(f"avatar_vorn_{avatar}.svg")
    return bilder


def name(teil: str) -> str:
    """English name: "red hat"."""
    platz, farbe = teil.split("-")
    return f"{FARBEN[farbe]} {PLAETZE[platz]}"


def wunsch(teil: str) -> str:
    """The whole sentence a child can say."""
    return f"I'd like the {name(teil)}."


def pruefe(roh: object) -> dict[str, str]:
    """Only known pieces, each at its own place (also for settings files and backups)."""
    if not isinstance(roh, dict):
        return {}
    return {p: roh[p] for p in PLAETZE if roh.get(p) in TEILE and roh[p].startswith(p + "-")}


def liste() -> list[dict]:
    return [{"id": t, "platz": t.split("-")[0], "name": name(t), "wunsch": wunsch(t), "bild": bild(t)} for t in TEILE]


def _norm(text: str) -> str:
    text = str(text or "").lower().replace("’", "'")
    text = " ".join(re.sub(r"[^a-z' ]+", " ", text).split())
    return re.sub(r"\bread (?=hat|glass|scar)", "red ", text)  # heard, not misspelled: "read" sounds like "red"


def _farben_von(platz: str) -> list[str]:
    return [FARBEN[t.split("-")[1]] for t in TEILE if t.startswith(platz + "-")]


def verstehe(text: str, an: dict[str, str]) -> dict:
    """What the child said -> {"an": what the avatar wears now, "satz": English answer, "tipp": whole sentence or None,
    "geaendert": bool}. an is what it wears so far."""
    t = _norm(text)
    an = dict(an)
    aus = [_WORT[a or b] for a, b in _AUS.findall(t)]
    weg = [p for p in dict.fromkeys(aus) if an.pop(p, None)]
    t = _AUS.sub(" ", t)
    paare = [(f, _WORT[w]) for f, w in _PAAR.findall(t)]
    genannt = [_WORT[w] for w in t.split() if w in _WORT]

    if aus and not genannt:
        satz = f"OK, no {PLAETZE[weg[0]]}." if weg else f"You aren't wearing {_artikel(aus[0])}."
        return {"an": an, "satz": satz, "tipp": None, "geaendert": bool(weg)}

    teile = []
    for farbe, platz in paare:
        teil = next((x for x in TEILE if x.startswith(platz + "-") and name(x).startswith(farbe + " ")), None)
        if teil is None:
            a, b = _farben_von(platz)
            return {"an": an, "satz": f"Sorry, no {farbe} {PLAETZE[platz]}. Would you like {a} or {b}?", "tipp": None,
                    "geaendert": bool(weg)}
        teile.append(teil)
    if teile:
        for teil in teile:
            an[teil.split("-")[0]] = teil
        # whole: a wish and "the/a" before every thing ("glasses" can stand without)
        ganz = bool(_SATZ.search(t)) and len(_BEGLEITER.findall(t)) >= len(paare)
        wer = " and the ".join(name(x) for x in dict.fromkeys(teile))
        return {"an": an, "satz": f"Great! You're wearing the {wer}.",
                "tipp": None if ganz else wunsch(teile[-1]), "geaendert": True}
    if genannt:  # the thing without its colour
        a, b = _farben_von(genannt[0])
        return {"an": an, "satz": f"Which colour would you like, {a} or {b}?",
                "tipp": wunsch(next(x for x in TEILE if x.startswith(genannt[0] + "-"))), "geaendert": bool(weg)}
    return {"an": an, "satz": "What would you like to wear?", "tipp": BEISPIEL, "geaendert": False}


def _artikel(platz: str) -> str:
    return "glasses" if platz == "brille" else f"a {PLAETZE[platz]}"
