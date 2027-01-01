"""The child's safety page "So bleibst du sicher": fixed text with the figure's name."""
from __future__ import annotations

import re
from pathlib import Path

from emily import sicher

STATIC = Path(__file__).resolve().parent.parent / "static"


def test_text_uses_the_figure_name_and_its_pronouns():
    mia = sicher.abschnitte({"name": "Mia", "geschlecht": "maedchen"})
    text = " ".join([a["titel"] for a in mia] + [t for a in mia for t in a["absaetze"]])
    assert "Mia ist kein Mensch" in text and "keine echte Freundin" in text and "{" not in text
    aaron = sicher.abschnitte({"name": "Aaron", "geschlecht": "junge"})
    text = " ".join(t for a in aaron for t in a["absaetze"])
    assert "Er kann nett" in text and "kein echter Freund" in text and "Emily" not in text


def test_text_names_help_without_alarm():
    text = " ".join(t for a in sicher.abschnitte({"name": "Emily"}) for t in a["absaetze"])
    assert "116 111" in text and "14 bis 20 Uhr" in text and "nummergegenkummer.de" in text and "110" in text
    assert "**Im Chat: nummergegenkummer.de, Montag bis Donnerstag" in text and "Montag bis Samstag" in text
    assert "Die Antwort kommt später" in text and "112" in text and "Nimm nicht deinen echten Namen" in text
    assert "SOS" not in text and "!" not in text  # calm: no alarm words, no exclamation marks


def test_page_and_api_need_no_child_and_never_ask_claude(env):
    client, fake, _ = env
    assert client.get("/sicher").status_code == 200
    d = client.get("/api/sicher").json()
    assert d["name"] == "Emily" and len(d["abschnitte"]) == len(sicher.ABSCHNITTE)
    assert fake.calls == []


def test_every_info_page_has_the_same_footer_with_the_safety_page():
    zeilen = {s: re.search(r'<p class="info-links">.*?</p>', (STATIC / s).read_text(encoding="utf-8")).group(0)
              for s in ["index.html", "eltern.html", "regeln.html", "didaktik.html", "impressum.html", "sicher.html"]}
    assert len(set(zeilen.values())) == 1
    assert '<a href="sicher">So bleibst du sicher</a>' in zeilen["index.html"]


def test_every_id_of_the_safety_script_is_in_its_page():
    html = (STATIC / "sicher.html").read_text(encoding="utf-8")
    ids = set(re.findall(r'\bid="([^"]+)"', html))
    gesucht = set(re.findall(r'getElementById\("([A-Za-z0-9_-]+)"\)', (STATIC / "sicher.js").read_text(encoding="utf-8")))
    assert gesucht and gesucht - ids == set()

