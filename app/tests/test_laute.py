"""The check of the sounds (stt/laute.py, standard library part) and its word list. No model, no audio."""
import itertools
import math
import random
import sys
from pathlib import Path

import pytest

from emily.aussprache import DEUTSCH, FAST, GUT, NOCHMAL, VERSTANDEN, WOERTER, beurteile, laute
from emily.lesarten import formen as lesarten_formen

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "stt"))
from laute import bewerte, ctc, formen  # noqa: E402

V = {"<pad>": 0, "n": 1, "k": 2, "aɪ": 3, "f": 4, "v": 5}
KNIFE = (["n aɪ f|v"], ["k n aɪ f"])


def zeilen(folge, p=0.9):
    return [[math.log(p if i == f else (1 - p) / (len(V) - 1)) for i in range(len(V))] for f in folge]


def test_ctc_entspricht_der_aufzaehlung_aller_wege():
    zufall = random.Random(3)
    logp = []
    for _ in range(5):
        r = [zufall.random() for _ in range(3)]
        logp.append([math.log(x / sum(r)) for x in r])
    for ziel in ([1], [1, 2], [1, 1], [2, 1, 2]):
        summe = 0.0
        for weg in itertools.product(range(3), repeat=5):
            if [k for k, _ in itertools.groupby(weg) if k != 0] == ziel:
                summe += math.exp(sum(logp[t][k] for t, k in enumerate(weg)))
        assert ctc(logp, [frozenset({k}) for k in ziel]) == pytest.approx(math.log(summe))


def test_bewerte_trennt_lesart_von_akzent():
    assert bewerte(zeilen([0, 1, 1, 3, 3, 4, 0]), *KNIFE, V)[0] > 1
    assert bewerte(zeilen([0, 1, 1, 3, 3, 5, 0]), *KNIFE, V)[0] > 1  # accent: v instead of f
    assert bewerte(zeilen([0, 2, 1, 3, 3, 4, 0]), *KNIFE, V)[0] < -1
    assert bewerte(zeilen([0]), *KNIFE, V)[0] == 0.0  # too short


def test_formen():
    assert formen("k|- n|unbekannt", V) == [[{2}, {1}], [{1}]]
    with pytest.raises(ValueError):
        formen("x", V)
    with pytest.raises(ValueError):
        formen(" ".join(["n|-"] * 12), V)


def test_best_german_reading_counts():
    knife = (["n aɪ f"], ["n aɪ k", "k n aɪ f"])
    assert bewerte(zeilen([0, 2, 1, 3, 3, 4, 0]), *knife, V)[0] < -1


def test_fit_tells_another_word_apart():
    assert bewerte(zeilen([0, 1, 3, 4, 0]), *KNIFE, V)[1] > -1
    assert bewerte(zeilen([0, 2, 2, 5, 5]), *KNIFE, V)[1] < -4


def folgen(ipa):
    return {tuple(x for x in f if x != "-") for f in itertools.product(*(s.split("|") for s in ipa.split()))}


def test_word_list_is_clear():
    assert len(WOERTER) == 20
    for w in WOERTER.values():  # no sound sequence may be good and wrong at the same time
        assert not folgen(w["ipa"]) & folgen(w["lesart"]["ipa"]), w["wort"]
        assert w["lesart"]["tipp"]


def test_automatic_readings():
    gut, falsch = lesarten_formen("council", ["kˈaʊnsəl", "kˈaʊnsəl"])
    assert len(gut) == 1 and ("k", "aʊ", "n", "s", "l") in folgen(gut[0])
    alle = set().union(*map(folgen, falsch))
    assert ("k", "ɔ", "ʊ", "n", "ts", "l") in alle and ("k", "ɔ", "ʊ", "n", "s", "l") in alle  # all of it, one part only
    assert not alle & folgen(gut[0])
    assert ("k", "n", "aɪ", "f") in set().union(*map(folgen, lesarten_formen("knife", ["nˈaɪf"])[1]))
    assert lesarten_formen("visit", ["vˈɪzɪt"]) is None  # sounds the same when read the German way
    assert lesarten_formen("council", []) is None and lesarten_formen("council", [""]) is None


def test_only_single_words_are_checked():
    assert laute("Knife", []) == laute("to knife", []) == (["n aɪ f|v"], ["k n aɪ|iː f"])
    assert laute("to talk", ["egal"]) == ([WOERTER["talk"]["ipa"]], [WOERTER["talk"]["lesart"]["ipa"]])  # by hand first
    assert laute("council", ["kˈaʊnsəl"]) and laute("council", []) is None
    assert laute("knife, fork", ["nˈaɪf"]) is None and laute("ice cream", ["ˈaɪs"]) is None and laute("", []) is None


def test_tip_only_when_it_is_clear():
    tipp = beurteile("Knife.", "knife", (-6.0, -1.0))  # the recognition hears "knife" also in "k-nife"
    assert not tipp.gut and tipp.tipp and tipp.satz == FAST.format(tipp=WOERTER["knife"]["lesart"]["tipp"])
    assert beurteile("Knife.", "knife", (-2.0, -1.0)).satz == VERSTANDEN.format(wort="knife")  # in doubt no tip, no praise
    assert beurteile("Nice.", "knife", (4.0, -1.0)).satz == GUT  # the sounds are right
    knapp = beurteile("Nice.", "knife", (0.5, -1.0))  # just about right: understood, but no praise for the sound
    assert knapp.gut and knapp.satz == VERSTANDEN.format(wort="knife")
    fremd = beurteile("Tuesday.", "knife", (-6.0, -20.0))  # another word: the sounds say nothing
    assert fremd.satz == NOCHMAL and not fremd.tipp
    assert beurteile("Dog.", "dog", None) == beurteile("Dog.", "dog", (-6.0, -20.0))
    assert beurteile("Dog.", "dog", None).satz == VERSTANDEN.format(wort="dog")
    assert beurteile("Council.", "council", (-6.0, -1.0)).satz == FAST.format(tipp=DEUTSCH)
