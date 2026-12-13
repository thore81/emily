"""Parents' overview in pictures: weekly trends and the assessment in plain words."""
from datetime import date

from emily.dienste.bericht import build_verlauf, einschaetzung

from .conftest import eltern

HEUTE = date(2026, 12, 11)


def _tage(werte: dict[int, object]) -> dict:
    """Days back from HEUTE (0 = today) -> value."""
    return {date.fromordinal(HEUTE.toordinal() - d).isoformat(): v for d, v in werte.items()}


def test_weeks_sum_minutes_quotes_and_spoken_share():
    nutzung = _tage({0: 10, 2: 5, 8: 7})
    uebungen = _tage({0: {"vokabel": {"richtig": 3, "falsch": 1}}, 9: {"grammatik": {"teilweise": 2}}})
    sprechen = _tage({0: {"gesprochen": 3, "geschrieben": 1}, 8: {"gesprochen": 1, "geschrieben": 3}})
    w = build_verlauf(nutzung, uebungen, sprechen, HEUTE)
    assert len(w) == 6 and w[-1]["bis"] == HEUTE.isoformat() and w[-1]["von"] == "2026-12-05"
    assert (w[-1]["minuten"], w[-1]["tage"], w[-1]["vokabel"], w[-1]["grammatik"], w[-1]["gesprochen"]) == (15, 2, 75, None, 75)
    assert (w[-2]["minuten"], w[-2]["grammatik"], w[-2]["gesprochen"]) == (7, 50, 25)
    assert w[0]["minuten"] == 0 and w[0]["gesprochen"] is None


def test_assessment_in_plain_words():
    leer = {"minuten": 0, "tage": 0, "vokabel": None, "grammatik": None, "gesprochen": None}
    gut = {**leer, "minuten": 40, "tage": 4, "vokabel": 80, "gesprochen": 60}
    vorher = {**leer, "minuten": 20, "tage": 2, "vokabel": 60, "gesprochen": 40}
    e = einschaetzung([vorher, gut], [{"bereich": "have got", "mal": 1}], "Ben")
    assert e["ton"] == "gut"
    assert e["saetze"][0] == "An 4 von 7 Tagen geübt, zusammen 40 Minuten."
    assert "Ben spricht mehr Englisch als in der Vorwoche." in e["saetze"]
    assert any("Vokabel-Übungen: 80 % richtig (besser" in x for x in e["saetze"])
    assert e["saetze"][-1] == "Braucht Hilfe bei: have got (haben, besitzen: I have got a dog, she has got a cat)."
    assert e["titel"] == "Läuft gut" and "have got" in e["empfehlung"]
    assert "wort, ding" in einschaetzung([vorher, gut], [], "Ben", ["wort", "ding"])["empfehlung"]
    assert einschaetzung([gut, leer], [], "Ben")["ton"] == "achtung"  # stopped practising
    assert einschaetzung([leer, leer], [], "Ben")["titel"] == "Ruhige Woche"
    selten = einschaetzung([leer, {**leer, "minuten": 5, "tage": 1}], [], "Ben")
    assert selten["ton"] == "achtung" and selten["empfehlung"].startswith("Öfter kurz üben")


def test_overview_endpoint(env):
    client, _, app = env
    p = app.state.kontext.kinder.standard()
    p.usage.add(600)
    p.uebungen.add([("vokabel", "richtig"), ("vokabel", "falsch")])
    p.sprechen.add(True)
    eltern(client)
    d = client.get("/api/eltern/verlauf").json()
    assert d["wochen"][-1]["minuten"] == 10 and d["wochen"][-1]["vokabel"] == 50 and d["wochen"][-1]["gesprochen"] == 100
    assert d["einschaetzung"]["ton"] == "achtung" and d["einschaetzung"]["saetze"]
    assert d["lernweg"]["station"] >= 1 and d["lernweg"]["stationen"] >= d["lernweg"]["station"]
    assert len(d["nutzung"]) == 30 and set(d["wiederholung"]) >= {"gesamt", "gefestigt", "faellig", "boxen"}
    assert d["sprachstand"]["vorlaeufig"] and d["sprachstand"]["grammatik"] is None and isinstance(d["zu_hause"], list)


def test_grammar_terms_are_explained_for_parents():
    from emily.dienste.bericht import erklaerung

    assert erklaerung("3rd person s").startswith("s bei he, she, it")
    assert erklaerung("if-clauses").startswith("Bedingungssätze") and erklaerung("Simple Past").startswith("einfache")
    assert erklaerung("ifs") == "" and erklaerung("Lotta wohnt in Kirchweg 3") == ""
