"""Vokabel-Abfrage: the German voice gives a word, the child says it in English, the figure answers.

No Claude: the speech recognition (English) hears the answer, the app compares it with the word and the
figure says a fixed English sentence with the word in it (praise, or the right word). Words come from the
Vokabelbuch, the parents' Schulstoff, the course blocks the child has reached and every other word of the
learning memory with a German meaning, in random order, mixed (interleaving). The first answer to each
word goes to the one learning memory (store.WiederholStore), like every other exercise; a word sits after
right answers on three different days. The child never sees a counter.
"""
from __future__ import annotations

import random
import re
from collections.abc import Iterable

from .aussprache import vergleiche

# What an answer means for the learning memory (store.WiederholStore): almost right counts as partly right.
FUERS_GEDAECHTNIS = {"richtig": "richtig", "auch": "teilweise", "fast": "teilweise", "falsch": "falsch",
                     "weiss_nicht": "falsch"}
ANZAHL_STANDARD = 20  # questions per round; the parents set 5 to 50
PRO_WORT = 3  # a word comes at most this often in one round (small word lists give shorter rounds)
WIEDER_NACH = 4  # a word answered wrongly comes again this many questions later

ERGEBNISSE = ("richtig", "auch", "fast", "falsch", "weiss_nicht")
_ZUFALL = random.Random()

# The German voice: once at the start of a round, then only the German word.
EINLEITUNG = "Ich sage dir ein deutsches Wort. Sag es auf Englisch."

# The figure's answer: English, short, with the word (so the child hears it right after its own try).
SAETZE = {
    "richtig": ["Great! {w}.", "Yes! {w}.", "Well done! {w}.", "That's right! {w}.", "Perfect! {w}."],
    "auch": ["That's right too! Another word is {w}.", "Good! Another word is {w}."],
    "fast": ["Almost! Listen: {w}.", "Nearly! Say it like this: {w}.", "Close! It's {w}."],
    "falsch": ["Good try! The word is {w}.", "Not quite. It's {w}.", "Nice try! It's {w}."],
    "weiss_nicht": ["No problem. It's {w}.", "That's okay. The word is {w}."],
}
ENDE = "That's the end of this round. Well done!"
# Every word of the figure's fixed sentences with its meaning here: the child may tap any of them and put it in
# its Vokabelbuch (no Claude needed). A test checks that no word is missing.
GLOSSAR = {
    "almost": "fast", "another": "ein anderes, noch ein",
    "close": "nah dran", "done": "gemacht (well done: gut gemacht)", "end": "Ende",
    "good": "gut", "great": "toll", "is": "ist", "it": "es", "it's": "es ist", "like": "wie", "listen": "hör zu",
    "nearly": "beinahe", "nice": "schön", "no": "kein, nein", "not": "nicht", "of": "von", "okay": "in Ordnung",
    "perfect": "perfekt", "problem": "Problem", "quite": "ganz", "right": "richtig", "round": "Runde",
    "say": "sagen", "that": "das", "that's": "das ist", "the": "der, die, das", "this": "dies, diese",
    "too": "auch", "try": "Versuch; versuchen", "well": "gut (well done: gut gemacht)", "word": "Wort", "yes": "ja",
}
NICHTS = "Ich habe nichts gehört. Halte die Taste beim Sprechen gedrückt."


def bewerte(antwort: str, wort: str, auch: Iterable[str] = ()) -> str:
    """richtig, fast (pronunciation or spelling one letter off) or falsch: the same rule as saying a word. auch:
    another word with the same meaning (``auch``): no mistake, but the asked word was not recalled."""
    ergebnis = vergleiche(antwort, wort)
    if ergebnis != "richtig" and any(vergleiche(antwort, w) == "richtig" for w in auch):
        return "auch"
    return ergebnis


def form(wort: str) -> str:
    """The form of a word the figure says: the first if there are several ("mum / mom")."""
    return re.split(r"[/;,]", wort)[0].strip() or wort


def satz(ergebnis: str, wort: str, rng: random.Random | None = None) -> str:
    """The figure's English answer; the word as given (first form if there are several)."""
    rng = rng or _ZUFALL
    zeige = form(wort)
    vorlage = rng.choice(SAETZE[ergebnis])
    if "! {w}" in vorlage:  # a new sentence: "Great! Dog."
        zeige = zeige[:1].upper() + zeige[1:]
    return vorlage.format(w=zeige)


def vorrat(*quellen: list[dict]) -> list[dict]:
    """All words with English and German, each once (first source wins, e.g. Vokabelbuch before Schulstoff)."""
    out, seen = [], set()
    for quelle in quellen:
        for w in quelle or []:
            en, de = " ".join(str(w.get("en") or "").split()), " ".join(str(w.get("de") or "").split())
            key = en.lower()
            if en and de and key not in seen:
                seen.add(key)
                out.append({"en": en, "de": de})
    return out


def runde(woerter: list[dict], gelernt: set[str], anzahl: int, rng: random.Random | None = None,
          zuerst: list[str] | None = None, schule: list[str] | None = None) -> list[dict]:
    """The questions of one round, random and mixed. Words not yet learned come first, each about equally
    often; learned ones come back now and then so they stay: about one in five, up to half the round while
    learned words are due (``zuerst``). If not all words fit into the
    round, the due ones (``zuerst``, lower case, most urgent first) get at most three of four places. The other
    places go to the school's words the child has not met yet (``schule``, lower case, in the parents' order), then
    at random. Never the same word twice in a row if it can be helped."""
    rng = rng or _ZUFALL
    if not woerter:
        return []
    offen = [w for w in woerter if w["en"].lower() not in gelernt]
    sitzt = [w for w in woerter if w["en"].lower() in gelernt]
    anzahl = max(1, min(anzahl, len(woerter) * PRO_WORT))
    if not offen:
        offen, sitzt = sitzt, []
    dran_jetzt = set(zuerst or [])
    auffrischen = sum(1 for w in sitzt if w["en"].lower() in dran_jetzt)
    n_sitzt = min(len(sitzt), max(anzahl // 5, min(anzahl // 2, auffrischen)))
    n_offen = min(anzahl - n_sitzt, len(offen) * PRO_WORT)
    n_sitzt = min(anzahl - n_offen, len(sitzt) * PRO_WORT)
    wie_oft: dict[str, int] = {}
    for gruppe, n in ((offen, n_offen), (sitzt, n_sitzt)):
        if not gruppe or not n:
            continue
        je, rest = divmod(n, len(gruppe))
        extra: set[str] = set()
        if not je:
            extra = {w["en"] for w in _der_reihe_nach(gruppe, zuerst)[: (rest * 3 + 3) // 4]}
            neu = [w["en"] for w in _der_reihe_nach(gruppe, schule) if w["en"] not in extra]
            extra |= set(neu[: rest - len(extra)])
        uebrig = [w for w in gruppe if w["en"] not in extra]
        extra |= {w["en"] for w in rng.sample(uebrig, min(rest - len(extra), len(uebrig)))}
        for w in gruppe:
            if je + (w["en"] in extra):
                wie_oft[w["en"]] = je + (w["en"] in extra)
    nach_en = {w["en"]: w for w in woerter}
    return [nach_en[en] for en in _mischen(wie_oft, rng)]


def _der_reihe_nach(gruppe: list[dict], reihe: list[str] | None) -> list[dict]:
    """The words of the group that stand in ``reihe`` (lower case), in that order."""
    rang = {en: i for i, en in enumerate(reihe or [])}
    return sorted((w for w in gruppe if w["en"].lower() in rang), key=lambda w: rang[w["en"].lower()])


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
    if any(f.get("id", f["en"]) == wort.get("id", wort["en"]) for f in fragen[nr + 1:]):
        return fragen  # it comes again anyway
    pos = min(len(fragen), nr + 1 + WIEDER_NACH)
    if pos >= len(fragen):
        return fragen  # too close to the end: it comes in the next round
    return fragen[:pos] + [wort] + fragen[pos:-1]
