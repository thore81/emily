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
                      # Familie and Einstellungen, opened with the buttons in the header
                      "kinder", "wortlisten", "schutz", "sicherung", "pinwechsel", "sprachmodell", "spracherkennung", "system"]
    # every view has its tabs in its own bar, and the script knows the same ones
    js = (STATIC / "eltern.js").read_text(encoding="utf-8")
    for ansicht, erwartet in (("familie", reiter[7:12]), ("einstellungen", reiter[12:])):
        leiste = re.search(rf'<nav id="reiter-{ansicht}".*?</nav>', html, re.S).group(0)
        assert re.findall(r'data-reiter="([a-z]+)"', leiste) == erwartet
        assert re.findall(r'"([a-z]+)"', re.search(rf"^  {ansicht}: \[(.*?)\]", js, re.M).group(1)) == erwartet
        assert f'id="{ansicht}-knopf"' in html
    for r in reiter:
        assert f'<section id="{r}" class="reiter-inhalt"' in html


def test_the_worry_card_for_parents_is_fixed_text():
    """The card must never depend on what a child told the figure: no element the page script could fill."""
    import re
    from pathlib import Path
    html = (Path(__file__).parent.parent / "static" / "eltern.html").read_text(encoding="utf-8")
    karte = re.search(r'<div id="sorgen".*?</div>', html, re.S).group(0)
    assert karte.count(" id=") == 1  # only the card itself
    assert "0800 111 0 550" in karte and "0800 22 55 530" in karte
    js = (Path(__file__).parent.parent / "static" / "eltern.js").read_text(encoding="utf-8")
    assert "sorgen" not in js
