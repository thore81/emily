"""The check of the sounds (stt/laute.py, standard library part) and its word list. No model, no audio."""
import itertools
import math
import random
import sys
from pathlib import Path

import pytest

from emily.aussprache import FAST, GUT, NOCHMAL, WOERTER, beurteile, laute

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "stt"))
from laute import bewerte, ctc, folgen  # noqa: E402

V = {"<pad>": 0, "n": 1, "k": 2, "aɪ": 3, "f": 4, "v": 5}
KNIFE = ("n aɪ f|v", "k n aɪ f")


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
        assert ctc(logp, ziel) == pytest.approx(math.log(summe))


def test_bewerte_trennt_lesart_von_akzent():
    assert bewerte(zeilen([0, 1, 1, 3, 3, 4, 0]), *KNIFE, V)[0] > 1
    assert bewerte(zeilen([0, 1, 1, 3, 3, 5, 0]), *KNIFE, V)[0] > 1  # accent: v instead of f
    assert bewerte(zeilen([0, 2, 1, 3, 3, 4, 0]), *KNIFE, V)[0] < -1
    assert bewerte(zeilen([0]), *KNIFE, V)[0] == 0.0  # too short


def test_folgen():
    assert folgen("k|- n", V) == [[2, 1], [1]]
    with pytest.raises(ValueError):
        folgen("x", V)


def test_fit_tells_another_word_apart():
    assert bewerte(zeilen([0, 1, 3, 4, 0]), *KNIFE, V)[1] > -1
    assert bewerte(zeilen([0, 2, 2, 5, 5]), *KNIFE, V)[1] < -4


def test_word_list_is_clear():
    assert len(WOERTER) == 20
    for w in WOERTER.values():  # no sound sequence may be good and wrong at the same time
        ids = {x: i for i, x in enumerate(sorted({x for ipa in (w["ipa"], w["lesart"]["ipa"])
                                                  for s in ipa.split() for x in s.split("|")}))}
        gut, lesart = ({tuple(f) for f in folgen(i, ids)} for i in (w["ipa"], w["lesart"]["ipa"]))
        assert not gut & lesart, w["wort"]
        assert w["lesart"]["tipp"]


def test_only_single_listed_words_are_checked():
    assert laute("Knife") == laute("to knife") == ("n aɪ f|v", "k n aɪ|iː f")
    assert laute("dog") is None and laute("knife, fork") is None and laute("") is None


def test_tip_only_when_it_is_clear():
    tipp = beurteile("Knife.", "knife", (-6.0, -1.0))  # the recognition hears "knife" also in "k-nife"
    assert not tipp.gut and tipp.tipp and tipp.satz == FAST.format(tipp=WOERTER["knife"]["lesart"]["tipp"])
    assert beurteile("Knife.", "knife", (-2.0, -1.0)).satz == GUT  # in doubt no tip
    assert beurteile("Nice.", "knife", (4.0, -1.0)).satz == GUT  # the sounds are right
    fremd = beurteile("Tuesday.", "knife", (-6.0, -20.0))  # another word: the sounds say nothing
    assert fremd.satz == NOCHMAL and not fremd.tipp
    assert beurteile("Knife.", "knife", None).satz == GUT and beurteile("Dog.", "dog", None).satz == GUT
