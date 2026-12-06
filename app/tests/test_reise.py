"""The journey: one stage per grade, knowledge about home by age, and its place in the prompt."""
import json
from pathlib import Path

from emily.lehrplan import EINGEBAUT, pruefe_katalog
from emily.llm import PromptBuilder
from emily.reise import DATEI, etappe, format_reise, heimatwissen, lade_reise, pruefe_reise

PROMPT = Path(__file__).resolve().parent.parent / "prompt" / "systemprompt.txt"


def test_built_in_journey_file_is_valid_and_covers_every_grade():
    reise = lade_reise()
    katalog = pruefe_katalog(json.loads(EINGEBAUT.read_text(encoding="utf-8")))
    assert set(katalog["klassen"]) <= set(reise["etappen"])
    assert etappe(5)["ziel"] == "Leiningerland" and not etappe(5)["reise"]
    assert [etappe(k)["ziel"] for k in (6, 7, 8, 9, 10, 11)] == [
        "London", "Schottland und Wales", "Malta", "USA und Kanada", "Südafrika", "Australien und Indien"]
    assert etappe(12)["ziel"] == etappe(13)["ziel"] == "Literatur"


def test_stages_and_course_blocks_fit_together():
    """The travel blocks of the course sit in the grade of their stage."""
    klassen = pruefe_katalog(json.loads(EINGEBAUT.read_text(encoding="utf-8")))["klassen"]
    titel = {k: " ".join(b["titel"] for b in v) for k, v in klassen.items()}
    assert "Malta" in titel[8] and "USA" not in titel[8] and "Kanada" not in titel[8]
    assert "USA" in titel[9] and "Kanada" in titel[9] and "Australien" not in titel[9]
    assert "Australien" in titel[11] and "Indien" in titel[11]


def test_home_knowledge_grows_with_age():
    jung = {h["thema"] for h in heimatwissen(5)}
    mittel = {h["thema"] for h in heimatwissen(7)}
    alt = {h["thema"] for h in heimatwissen(10)}
    assert {"Die Elwedritsche", "Weinbau als Brauchtum", "Burgen"} <= jung
    assert "Segelfliegen" not in jung and "Neustadt und das Hambacher Schloss" not in jung
    assert {"Segelfliegen", "Klettern", "Das Felsenmeer"} <= mittel and "Heidelberg" not in mittel
    assert {"Mannheim", "Ludwigshafen", "Heidelberg", "Neustadt und das Hambacher Schloss"} <= alt
    assert jung < mittel < alt
    wein = next(h["text"] for h in heimatwissen(5) if h["thema"] == "Weinbau als Brauchtum")
    assert "nur für Erwachsene" in wein and "Traubensaft" in wein


def test_journey_text_in_the_prompt():
    text = format_reise(8)
    assert text.startswith("Etappe 8: Nach Malta") and "vom Leiningerland nach Malta" in text
    assert "Maltesisch als Muttersprache" in text and "Hambacher" not in text
    blocks = PromptBuilder(PROMPT).system_blocks(
        modus="LERNEN", ortsliste=["Grünstadt"], lernstand=None, restminuten=10, reise=text)
    system = "".join(b["text"] for b in blocks)
    assert "{REISE}" not in system and "Etappe 8: Nach Malta" in system and "- Grünstadt" in system
    # the rules that go with it: guide, not companion; wine only as custom
    assert "Reiseleitung, keine Reisebegleitung" in system and "Wein ist nur für Erwachsene" in system


def test_invalid_journey_files_are_refused(tmp_path):
    gut = json.loads(DATEI.read_text(encoding="utf-8"))
    assert isinstance(pruefe_reise(gut), dict)
    for kaputt in ({**gut, "format": "x"}, {**gut, "heimat": []},
                   {**gut, "etappen": {"5": {"ziel": "", "titel": "x", "reise": False, "wissen": []}}},
                   {**gut, "heimat": [{"thema": "x", "text": "y", "ab_klasse": 20}]}):
        assert isinstance(pruefe_reise(kaputt), str)
