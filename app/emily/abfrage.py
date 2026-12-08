"""Vokabel-Abfrage: the German voice gives a word, the child says it in English, the figure answers.

No Claude: the speech recognition (English) hears the answer, the app compares it with the word and the
figure says a fixed English sentence with the word in it (praise, or the right word). Words come from the
Vokabelbuch and the parents' Schulstoff, in random order, mixed (interleaving). A word counts as learned
after GELERNT right answers, at most one per round (a little spacing); the child never sees a counter.
"""
from __future__ import annotations

import random
import re

from .aussprache import _abstand

GELERNT = 3  # right answers (in different rounds) after which a word counts as learned
ANZAHL_STANDARD = 20  # questions per round; the parents set 5 to 50
PRO_WORT = 3  # a word comes at most this often in one round (small word lists give shorter rounds)
WIEDER_NACH = 4  # a word answered wrongly comes again this many questions later

ERGEBNISSE = ("richtig", "fast", "falsch", "weiss_nicht")

# The German voice: once at the start of a round, then only the German word.
EINLEITUNG = "Ich sage dir ein deutsches Wort. Sag es auf Englisch."

# The figure's answer: English, short, with the word (so the child hears it right after its own try).
SAETZE = {
    "richtig": ["Great! {w}.", "Yes! {w}.", "Well done! {w}.", "That's right! {w}.", "Perfect! {w}."],
    "fast": ["Almost! Listen: {w}.", "Nearly! Say it like this: {w}.", "Close! It's {w}."],
    "falsch": ["Good try! The word is {w}.", "Not quite. It's {w}.", "Nice try! It's {w}."],
    "weiss_nicht": ["No problem. It's {w}.", "That's okay. The word is {w}."],
}
ENDE = "That's the end of this round. Well done!"
NICHTS = "Ich habe nichts gehört. Halte die Taste beim Sprechen gedrückt."

_ARTIKEL = re.compile(r"^(?:to|a|an|the)\s+")


def _norm(text: str) -> str:
    text = str(text or "").lower().replace("’", "'")
    text = re.sub(r"\([^)]*\)", " ", text)  # "(to) swim" -> "swim"
    text = " ".join(re.sub(r"[^a-z' ]+", " ", text).split())
    return _ARTIKEL.sub("", text)


def varianten(wort: str) -> list[str]:
    """Accepted forms of a word: "mum / mom", "big, large" -> each one; articles and "to" do not count."""
    out = []
    for teil in re.split(r"[/;,]", str(wort or "")):
        n = _norm(teil)
        if n and n not in out:
            out.append(n)
    return out


def bewerte(antwort: str, wort: str) -> str:
    """richtig: the word (or one of its forms) is in the answer. fast: one or two letters off (pronunciation
    or spelling not quite right). falsch: anything else."""
    a = _norm(antwort)
    if not a:
        return "falsch"
    woerter = a.split()
    fast = False
    for v in varianten(wort):
        if re.search(rf"(?<![a-z']){re.escape(v)}(?![a-z'])", a) or a.replace(" ", "") == v.replace(" ", ""):
            return "richtig"
        n = len(v.split())
        ziel = v.replace(" ", "")
        grenze = 2 if len(ziel) >= 8 else 1 if len(ziel) >= 3 else 0
        stuecke = {"".join(woerter[i:i + n]) for i in range(max(1, len(woerter) - n + 1))} | {a.replace(" ", "")}
        if grenze and any(_abstand(s, ziel) <= grenze for s in stuecke):
            fast = True
    return "fast" if fast else "falsch"


def satz(ergebnis: str, wort: str, rng: random.Random | None = None) -> str:
    """The figure's English answer; the word as given (first form if there are several)."""
    rng = rng or random
    zeige = re.split(r"[/;,]", wort)[0].strip() or wort
    vorlage = rng.choice(SAETZE[ergebnis])
    if "! {w}" in vorlage:  # a new sentence: "Great! Dog."
        zeige = zeige[:1].upper() + zeige[1:]
    return vorlage.format(w=zeige)


def vorrat(*quellen: list[dict]) -> list[dict]:
    """All words with English and German, each once (first source wins): Vokabelbuch, then Schulstoff."""
    out, seen = [], set()
    for quelle in quellen:
        for w in quelle or []:
            en, de = " ".join(str(w.get("en") or "").split()), " ".join(str(w.get("de") or "").split())
            key = en.lower()
            if en and de and key not in seen:
                seen.add(key)
                out.append({"en": en, "de": de})
    return out


def runde(woerter: list[dict], gelernt: set[str], anzahl: int, rng: random.Random | None = None) -> list[dict]:
    """The questions of one round, random and mixed. Words not yet learned come first, each about equally
    often; learned ones come back now and then (about one in five) so they stay. Never the same word twice
    in a row if it can be helped."""
    rng = rng or random
    if not woerter:
        return []
    offen = [w for w in woerter if w["en"].lower() not in gelernt]
    sitzt = [w for w in woerter if w["en"].lower() in gelernt]
    anzahl = max(1, min(anzahl, len(woerter) * PRO_WORT))
    if not offen:
        offen, sitzt = sitzt, []
    n_sitzt = min(len(sitzt), anzahl // 5)
    n_offen = min(anzahl - n_sitzt, len(offen) * PRO_WORT)
    n_sitzt = min(anzahl - n_offen, len(sitzt) * PRO_WORT)
    wie_oft: dict[str, int] = {}
    for gruppe, n in ((offen, n_offen), (sitzt, n_sitzt)):
        if not gruppe or not n:
            continue
        je, rest = divmod(n, len(gruppe))
        extra = set(w["en"] for w in rng.sample(gruppe, rest))
        for w in gruppe:
            if je + (w["en"] in extra):
                wie_oft[w["en"]] = je + (w["en"] in extra)
    nach_en = {w["en"]: w for w in woerter}
    return [nach_en[en] for en in _mischen(wie_oft, rng)]


def _mischen(wie_oft: dict[str, int], rng: random.Random) -> list[str]:
    """A random order of the words (each as often as given) without the same word twice in a row, as far as
    the numbers allow: a word that would otherwise be left over goes first."""
    rest = dict(wie_oft)
    out: list[str] = []
    while rest:
        uebrig = sum(rest.values())
        letztes = out[-1] if out else None
        muss = [w for w, n in rest.items() if n > uebrig - n and w != letztes]
        kandidaten = muss or [w for w in rest if w != letztes] or list(rest)
        w = rng.choices(kandidaten, weights=[rest[k] for k in kandidaten])[0]
        out.append(w)
        rest[w] -= 1
        if not rest[w]:
            del rest[w]
    return out


def nochmal(fragen: list[dict], nr: int, wort: dict) -> list[dict]:
    """A word that was not right comes again a few questions later; the round keeps its length."""
    if any(f["en"] == wort["en"] for f in fragen[nr + 1:]):
        return fragen  # it comes again anyway
    pos = min(len(fragen), nr + 1 + WIEDER_NACH)
    if pos >= len(fragen):
        return fragen  # too close to the end: it comes in the next round
    return fragen[:pos] + [wort] + fragen[pos:-1]
