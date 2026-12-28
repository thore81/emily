"""Makes the accepted sounds and the likely German readings of an English word automatically (a trial).

Accepted: the English sounds from espeak-ng, each with the forms of a German accent (v for w, t for d at the end).
German reading: the spelling read by German rules. Children mostly read only one part the German way ("k-nife" with an
English i), so every single deviation is also a reading of its own. A form is a list of positions, each a set of sounds;
"-" = may be missing. The rules are general and not fitted to the test words.
"""
from __future__ import annotations

import re

R, OHNE = "ɹ|r|ʁ", "-"
AKZENT = {
    "eɪ": "eɪ|eː|ɛ|e|ɛɪ", "iː": "iː|i", "i": "i|iː|ɪ", "ɪ": "ɪ|i|ᵻ|ə|ɛ|e", "ᵻ": "ɪ|i|ᵻ|ə|ɛ|e", "uː": "uː|u", "u": "uː|u", "ʊ": "ʊ|u",
    "ʌ": "ʌ|a|ɐ", "æ": "æ|ɛ|a|æː", "ɑː": "ɑː|aː|a|ɑ|æ", "ɒ": "ɔ|ɒ|ɑː|ɑ|a", "ɔː": "ɔː|oː|ɔ", "ɔ": "ɔ|ɔː|oː|ɒ", "oː": "oː|ɔː|ɔ",
    "ɛ": "ɛ|e|æ", "e": "ɛ|e|æ", "ɜː": "ɜː|ɜ|ɚ|œ|øː|ɛ", "ɜ": "ɜː|ɜ|ɚ|œ|øː|ɛ", "ə": "ə|ɐ|ɛ|a|ɪ|ʌ|e", "ɐ": "ɐ|ə|ɚ|ɜ|a|ʌ", "ɚ": "ɚ|ɐ|ə|ɜ",
    "əʊ": "oʊ|əʊ|oː|ɔ|o", "oʊ": "oʊ|əʊ|oː|ɔ|o", "ɔɪ": "ɔɪ|ɔø|oɪ", "aɪ": "aɪ|ai", "aʊ": "aʊ|au",
    "w": "w|v|ʋ", "v": "v|f|ʋ|w", "z": "z|s", "s": "s|z", "ʒ": "ʒ|ʃ|dʒ", "dʒ": "dʒ|tʃ|ʒ", "θ": "θ|s|t|f", "ð": "ð|d|s|z",
    "ɹ": R, "r": R, "ɾ": "ɾ|t|d", "t": "t|ɾ|d", "ʃ": "ʃ", "tʃ": "tʃ|ʃ", "j": "j", "x": "x|ç|k",
}
ENDE = {"d": "d|t", "b": "b|p", "ɡ": "ɡ|k"}
ZWEIT = {"eə": "ɛ ɐ", "ɛə": "ɛ ɐ", "iə": "iː ɐ", "ɪə": "iː ɐ", "ʊə": "ʊ ɐ", "aɪə": "aɪ ɐ", "aʊə": "aʊ ɐ", "əl": "ə l", "ju": "j uː",
         "ɑːɹ": "ɑː ɹ", "ɔːɹ": "ɔː ɹ", "oːɹ": "oː ɹ", "ɛɹ": "ɛ ɹ", "ɪɹ": "ɪ ɹ", "ʊɹ": "ʊ ɹ", "aɪɚ": "aɪ ɚ"}
BEKANNT = {*AKZENT, *ZWEIT, *"bdfhklmnpŋɡ"}
VOKAL = set("aeiouyæɐɑɒɔəɚɛɜɪʊʌœøᵻ")

# German spelling -> sounds; first match wins, longest first. ^ = start, $ = end, V = before a vowel letter
REGELN = [(re.compile(m), laute) for m, laute in [
    (r"tion", "ts|t i|iː oː|ɔ n"), (r"sch", "ʃ"), (r"chs", "k s"), (r"tch", "tʃ|t"), (r"ch", "x|ç|k|ʃ|tʃ"), (r"ck", "k"), (r"ph", "f"),
    (r"^sh|sh", "ʃ"), (r"^st", "ʃ t"), (r"^sp", "ʃ p"), (r"th", "t"), (r"tz", "ts"), (r"qu", "k v|w"), (r"dg", "t|d ɡ|k"), (r"gh", "ɡ|k|x|ç"),
    (r"^wh|wh", "v|w"), (r"nk", "ŋ|n k"), (r"ng", "ŋ|n -|ɡ|k"),
    (r"([bdfgklmnprstz])\1", None),
    (r"ie", "iː|i"), (r"ei|ai|ey|ay", "aɪ"), (r"eu|äu", "ɔø|ɔɪ|ɔʏ"), (r"au|ow$|ow", "aʊ|oː|oʊ"), (r"ee", "eː|e|iː"), (r"oo", "oː|uː"), (r"aa", "aː"),
    (r"er$", "ɐ|ə|ɚ|ɜ"), (r"e(?=[ln]$)", "ə|-"), (r"e$", "ə"), (r"(?<=[aeiouy])h", "-"),
    (r"c(?=[eiy])", "ts"), (r"c", "k"), (r"x", "k s"), (r"z", "ts"), (r"s$", "s"), (r"^s(?=[aeiouy])", "z|s"), (r"s", "s|z"),
    (r"v", "f|v"), (r"w", "v|w"), (r"j", "j"), (r"^y", "j"), (r"y", "yː|y|ɪ|i|iː"), (r"q", "k"),
    (r"[bp]$", "p|b"), (r"[dt]$", "t|d"), (r"[gk]$", "k|ɡ"), (r"g", "ɡ"), (r"(?<=[aeiouy])r(?![aeiouy])", R + "|ɐ|-"), (r"r", R),
    *((rf"{k}", k) for k in "bdfhklmnpt"),
    (r"a", "a|aː|ɑː"), (r"e", "ɛ|eː|e|ə"), (r"i", "ɪ|iː|i"), (r"o", "ɔ|oː|o"), (r"u", "ʊ|uː|u"),
]]


def deutsch(wort: str) -> list[str]:
    """The spelling read by German rules."""
    aus: list[str] = []
    i = 0
    while i < len(wort):
        for muster, laute in REGELN:
            m = muster.match(wort, i)
            if not m or not m.group():
                continue
            if laute is None:  # double consonant = one sound
                i += 1
            else:
                aus += laute.split()
                i = m.end()
            break
        else:
            i += 1  # not a letter
    return [a for a in aus if a != OHNE]


def zerlege(ipa: str) -> list[str]:
    """espeak output -> single sounds, without stress marks."""
    ipa = re.sub(r"[ˈˌ‍ ]", "", ipa)
    aus, i = [], 0
    while i < len(ipa):
        n = next((n for n in (3, 2, 1) if ipa[i:i + n] in BEKANNT), 0)
        if n:
            aus += ZWEIT.get(ipa[i:i + n], ipa[i:i + n]).split()
        i += n or 1
    return aus


def englisch(ipa: str) -> list[str]:
    """English sounds with the accepted forms of a German accent."""
    laute = zerlege(ipa)
    aus = []
    for i, x in enumerate(laute):
        o = AKZENT.get(x, x)
        if i == len(laute) - 1 or laute[i + 1:] in (["s"], ["z"]):
            o = ENDE.get(x, o)
        if x == "ə" and laute[i + 1:] in (["l"], ["n"]):
            o += "|-"
        if x in "ɹr" and i and laute[i - 1][0] in VOKAL and (i == len(laute) - 1 or laute[i + 1][0] not in VOKAL):
            o += "|-"  # American r at the end of a syllable
        aus.append(o)
    return aus


def _menge(stelle: str) -> set[str]:
    return set(stelle.split("|"))


def _vokal(stelle: str) -> bool:
    return next(x for x in stelle.split("|") if x != OHNE)[0] in VOKAL


def unterschiede(en: list[str], de: list[str]) -> list[tuple[list[str], list[str]]]:
    """Aligns both forms: pairs (English part, German part); equal parts have the same list twice."""
    n, m = len(en), len(de)

    def kosten(i, j):
        if _menge(en[i]) & _menge(de[j]) - {OHNE}:
            return 0
        return 1 if _vokal(en[i]) == _vokal(de[j]) else 3

    def weg(s):
        return 0 if OHNE in _menge(s) else 1
    d = [[0.0] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        for j in range(m + 1):
            if i or j:
                d[i][j] = min([d[i - 1][j] + weg(en[i - 1])] * (i > 0) + [d[i][j - 1] + weg(de[j - 1])] * (j > 0)
                              + ([d[i - 1][j - 1] + kosten(i - 1, j - 1)] if i and j else []))
    schritte, i, j = [], n, m
    while i or j:
        if i and j and d[i][j] == d[i - 1][j - 1] + kosten(i - 1, j - 1):
            i, j = i - 1, j - 1
            schritte.append(([en[i]], [en[i]] if kosten(i, j) == 0 else [de[j]]))
        elif i and d[i][j] == d[i - 1][j] + weg(en[i - 1]):
            i -= 1
            schritte.append(([en[i]], [en[i]] if weg(en[i]) == 0 else []))
        else:
            j -= 1
            schritte.append(([], [de[j]] if weg(de[j]) else []))
    aus: list[tuple[list[str], list[str]]] = []
    for e, g in reversed(schritte):
        # neighbouring vowel deviations belong together (council: "au" -> "o-u")
        if aus and e != g and aus[-1][0] != aus[-1][1] and all(map(_vokal, e + g + aus[-1][0] + aus[-1][1])):
            aus[-1] = (aus[-1][0] + e, aus[-1][1] + g)
        else:
            aus.append((e, g))
    return aus


def _klein(e: list[str], g: list[str]) -> bool:
    """Too small for a tip: another vowel in an unstressed syllable."""
    return len(e) == 1 == len(g) and _vokal(e[0]) and _vokal(g[0]) and bool(_menge(e[0]) & {"ə", "ᵻ"})


def lesarten(en: list[str], de: list[str], einzeln: bool = True) -> list[list[str]]:
    """The German reading as a whole and, if wanted, every single deviation in the otherwise English word."""
    teile = unterschiede(en, de)
    anders = [k for k, (e, g) in enumerate(teile) if e != g and not _klein(e, g)]
    if not anders:
        return []
    aus = [[x for _, g in teile for x in g]]
    if einzeln:
        aus += [[x for i, (e, g) in enumerate(teile) for x in (g if i == k else e)] for k in anders]
    return [list(a) for a in dict.fromkeys(map(tuple, aus)) if a]


def formen(wort: str, lautschrift: list[str]) -> tuple[list[str], list[str]] | None:
    """Accepted forms and German readings of a word, None if a German reading would sound (nearly) the same.
    lautschrift: the word in the sounds of espeak-ng, British first."""
    gut = list(dict.fromkeys(tuple(englisch(x)) for x in lautschrift))
    if not gut or not all(gut):
        return None
    falsch = lesarten(list(gut[0]), deutsch(wort))
    return ([" ".join(g) for g in gut], [" ".join(f) for f in falsch]) if falsch else None
