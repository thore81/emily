"""Tests without a model and without recordings: python -m pytest -q (in this folder)."""
import math
import random

import aufnehmen
import pytest
from auswerten import bericht, evidenz, grenze, nullpunkte, pruefe


def messung(urteil, wert, person="E1", wort="knife", varianten=None, ohne="falsch", heute="richtig"):
    return {"id": "x", "person": person, "filter": "an", "wort": wort, "urteil": urteil, "abstand": wert,
            "varianten": varianten or [wert], "whisper": {"ohne": ohne, "heute": heute},
            "ms": {"laut": 100, "whisper": 200, "varianten": 300}}


def test_wege():
    assert evidenz(messung("richtig", -5), 1, {}) == -5
    assert evidenz(messung("richtig", -1), 2, {"knife": -3}) == 2
    assert evidenz(messung("richtig", -5, varianten=[-3, 1]), 3, {}) == 0
    assert evidenz(messung("richtig", -5, varianten=[-3, -9]), 3, {}) == -3
    assert evidenz(messung("richtig", -5, ohne="richtig"), 4, {}) == 0
    assert evidenz(messung("richtig", -5), 4, {}) == -5


def test_nullpunkt_je_wort():
    ms = [messung("richtig", -1), messung("akzent", -1.4), messung("lesart", -4.6), messung("anders", 50)]
    assert nullpunkte(ms) == {"knife": pytest.approx(-2.9)}


def test_grenze():
    werte = [9, 8, 7] + [-1] * 37
    assert sum(w > grenze(werte, 0.05) for w in werte) == 2  # 5 % of 40
    assert grenze([-3, -2], 0.05) == 0.0
    assert grenze([], 0.05) == math.inf


def test_bericht():
    z = random.Random(1)
    ms = [messung(u, z.gauss(m, 1), p) for p in ("E1", "K1", "K2") for _ in range(20)
          for u, m in (("richtig", 5), ("akzent", 4), ("lesart", -5), ("anders", 0))]
    p = pruefe(ms, 1)
    assert len(p) == len(ms)
    assert sum(m["ergebnis"] == "tipp" for m in p if m["urteil"] == "lesart") >= 55
    text = bericht(ms)
    assert "| 4 Laute + Whisper |" in text and "Nur eine Person" not in text
    assert "Nur eine Person" in bericht([m for m in ms if m["person"] == "E1"])


def test_speichern_prueft_alles(tmp_path):
    gut = {"person": "K1", "filter": "an", "wort": "knife", "art": "frei", "urteil": "lesart"}
    aufnehmen.speichere(tmp_path, b"x", gut)
    assert [e["urteil"] for e in aufnehmen.lies(tmp_path)] == ["lesart"]
    for schlecht in ({"person": "../x"},
                     {"person": "Anna"}, {"wort": "x"}, {"filter": ""}, {"art": ""}, {"urteil": "x"}):
        with pytest.raises(ValueError):
            aufnehmen.speichere(tmp_path, b"x", {**gut, **schlecht})
    with pytest.raises(ValueError):
        aufnehmen.speichere(tmp_path, b"", gut)
