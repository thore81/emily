"""The pages and their scripts fit together: every element the script looks up by id exists in its page."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

STATIC = Path(__file__).resolve().parent.parent / "static"
ID_IM_SKRIPT = re.compile(r"""(?:\$|getElementById)\("([A-Za-z0-9_-]+)"\)""")


@pytest.mark.parametrize(("seite", "skript"), [("index.html", "app.js"), ("eltern.html", "eltern.js")])
def test_every_id_of_the_script_is_in_the_page(seite, skript):
    html = (STATIC / seite).read_text(encoding="utf-8")
    ids = set(re.findall(r'\bid="([^"]+)"', html))
    gesucht = set(ID_IM_SKRIPT.findall((STATIC / skript).read_text(encoding="utf-8")))
    assert gesucht - ids == set()


@pytest.mark.parametrize("seite", ["index.html", "eltern.html"])
def test_ids_are_unique(seite):
    ids = re.findall(r'\bid="([^"]+)"', (STATIC / seite).read_text(encoding="utf-8"))
    assert len(ids) == len(set(ids))


def test_tabs_of_the_parents_area_have_their_section():
    html = (STATIC / "eltern.html").read_text(encoding="utf-8")
    reiter = re.findall(r'data-reiter="([a-z]+)"', html)
    assert reiter == ["uebersicht", "lernstand", "heute", "lernweg", "woerter", "schulstoff", "figur",
                      # the Einstellungen of the family, opened with the button in the header
                      "kinder", "schutz", "sicherung", "pinwechsel", "sprachmodell", "spracherkennung", "system"]
    for r in reiter:
        assert f'<section id="{r}" class="reiter-inhalt"' in html
