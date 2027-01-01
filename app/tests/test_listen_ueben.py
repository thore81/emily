"""Practising the level lists: switched on by the parents, a memory of their own, synonyms are no mistake."""
import random

import pytest

from emily import abfrage
from emily.dienste import listen
from emily.wortlisten import lies_csv

from .conftest import eltern

LISTE = """aktion;wort;wortart;stufe;de;thema
neu;book;noun;A1;Buch;Schule
neu;book;verb;A1;buchen;
neu;angry;adjective;A1;wütend;
neu;furious;adjective;A1;wütend;
neu;angrily;adverb;A1;wütend;
neu;'re;verb;A1;bist, sind;
neu;hearted;adjective;A1;-herzig;
neu;serendipity;noun;C2;glücklicher Zufall;
neu;sexy;adjective;C2;sexy, reizvoll;
"""


@pytest.fixture
def welt(env):
    client, fake, app = env
    k = app.state.kontext
    k.wortlisten.uebernehmen(lies_csv(LISTE.encode()))
    p = k.kinder.standard()
    p.einstellungen.save({"uebe_stufen": ["A1"]})
    return client, k, p


def _start(client, **wahl):
    return client.post("/api/abfrage/start", json=wahl)


def _runde(k, d):
    return k.abfragen.hole(d["id"], k.uhr.jetzt())


def test_only_switched_on_levels(welt):
    client, k, p = welt
    a = client.get("/api/abfrage/auswahl").json()["stufen"]
    assert [s["stufe"] for s in a] == ["A1"] and {x["name"] for x in a[0]["wortarten"]} == {
        "Nomen", "Verb", "Adjektiv", "Adverb"}
    assert _start(client, stufe="C2").status_code == 403
    assert _start(client, stufe="X9").status_code == 422
    p.einstellungen.save({"uebe_stufen": []})
    assert client.get("/api/abfrage/auswahl").json() == {"stufen": [], "zaehler": []}
    assert _start(client, stufe="A1").status_code == 403
    assert _start(client).status_code == 404  # the lists never slip into the child's own words


def test_questions_of_one_level(welt):
    client, k, p = welt
    r = _runde(k, _start(client, stufe="A1").json())
    assert {f["en"] for f in r.fragen} == {"book", "angry", "furious", "angrily"}  # no "'re", no "-herzig"
    assert {f["de"] for f in r.fragen if f["en"] == "book"} == {"Buch", "buchen"}
    hinweis = {f["en"]: f["hinweis"] for f in r.fragen}
    assert hinweis["angry"] == "beginnt mit „a“" and not hinweis["angrily"] and not hinweis["book"]
    nur = _runde(k, _start(client, stufe="A1", wortart="verb").json())
    assert {f["de"] for f in nur.fragen} == {"buchen"}
    assert _start(client, stufe="A1", thema="Tiere").status_code == 404


def test_a_topic_across_all_levels_the_child_may_practise(welt):
    client, k, p = welt
    k.wortlisten.uebernehmen(lies_csv(("wort;wortart;stufe;de;thema\n" + "".join(
        f"animal{c};noun;{s};Tier{c};Tiere\n" for c, s in zip("abcdef", ("A1", "A1", "A2", "A2", "C2", "C2"), strict=True)
    )).encode()))
    assert [s["stufe"] for s in client.get("/api/abfrage/auswahl").json()["stufen"]] == ["A1"]  # one level: no "alle"
    p.einstellungen.save({"uebe_stufen": ["A1", "A2", "B1", "C2"]})
    a = {s["stufe"]: s["themen"] for s in client.get("/api/abfrage/auswahl").json()["stufen"]}
    assert a == {"A1": [], "A2": [], "C2": [], "alle": ["Tiere"]}  # enough words only together
    tiere = lambda: {f["en"] for f in _runde(k, _start(client, stufe="alle", thema="Tiere").json()).fragen}  # noqa: E731
    assert tiere() == {f"animal{c}" for c in "abcdef"}
    p.einstellungen.save({"uebe_stufen": ["A1", "A2"]})
    assert tiere() == {f"animal{c}" for c in "abcd"}  # never a level that is switched off
    p.einstellungen.save({"uebe_stufen": []})
    assert _start(client, stufe="alle").status_code == 403


def test_locked_and_switched_off_words_are_not_asked(welt):
    client, k, p = welt
    p.einstellungen.save({"uebe_stufen": ["C2"]})
    def woerter():
        return {f["en"] for f in _runde(k, _start(client, stufe="C2").json()).fragen}
    assert woerter() == {"serendipity"}
    k.wortlisten.uebernehmen(lies_csv(b"aktion;wort;wortart\nfrei;sexy;adjective\naus;serendipity;noun\n",
                                      sicherung=True))
    d = _start(client, stufe="C2").json()
    assert {f["en"] for f in _runde(k, d).fragen} == {"sexy"}
    client.post("/api/abfrage/text", params={"id": d["id"]}, json={"text": "sexy"})
    r = client.post("/api/abfrage/merken", params={"id": d["id"]}, json={"en": "sexy"})
    assert r.status_code == 403 and not p.wiederholung.all()  # the Vokabelbuch would bring it into the conversation


def test_a_synonym_is_no_mistake(welt):
    client, k, p = welt
    d = _start(client, stufe="A1", wortart="adjective").json()
    f = _runde(k, d).fragen[0]
    anderes = {"angry": "furious", "furious": "angry"}[f["en"]]
    s = client.post("/api/abfrage/text", params={"id": d["id"]}, json={"text": anderes}).json()
    assert s["ergebnis"] == "auch" and f["en"] in s["satz"].lower()
    x = next(iter(p.listen.all().values()))
    assert (x["box"], x["falsch"], x["richtig"]) == (1, 0, 0)  # the asked word was not recalled
    assert abfrage.bewerte("angrily", "angry", ["furious"]) == "falsch"


def test_state_stays_out_of_the_learning_memory(welt):
    client, k, p = welt
    d = _start(client, stufe="A1", wortart="noun").json()
    client.post("/api/abfrage/text", params={"id": d["id"]}, json={"text": "book"})
    assert not p.wiederholung.all() and [x["box"] for x in p.listen.all().values()] == [2]
    assert listen.stand(k, p)[0] == {"stufe": "A1", "gesamt": 5, "uebt": 1, "sitzt": 0}
    verb = _runde(k, _start(client, stufe="A1", wortart="verb").json())
    assert listen._gedaechtnis(p.wiederholung.all(), verb.fragen[0]) is None


def test_a_known_word_keeps_its_one_state(welt):
    client, k, p = welt
    p.wiederholung.buch_aufnehmen("book", "Buch")
    for art, text in (("noun", "book"), ("verb", "book")):
        d = _start(client, stufe="A1", wortart=art).json()
        client.post("/api/abfrage/text", params={"id": d["id"]}, json={"text": text})
    assert [x["box"] for x in p.wiederholung.all().values()] == [2]  # the noun counts there
    assert [x["inhalt"] for x in p.listen.all().values()] == ["verb:book"]  # the verb is another word


def test_due_words_come_first(welt):
    client, k, p = welt
    k.wortlisten.uebernehmen(lies_csv(("wort;wortart;stufe;de\n" + "".join(
        f"word{chr(97 + i // 26)}{chr(97 + i % 26)};noun;A1;Wort{i}\n" for i in range(200))).encode()))
    for w in ("wordaa", "wordab", "wordac"):
        p.listen.ergebnis("vokabel", f"noun:{w}", "falsch")
    fragen = {f["en"] for f in listen.fragen(k, p, 8, "A1", rng=random.Random(1))}
    assert {"wordaa", "wordab", "wordac"} < fragen and len(fragen) == 8


def test_synonyms_count_in_the_childs_own_round_too(welt):
    client, k, p = welt
    p.wiederholung.buch_aufnehmen("furious", "wütend")
    d = _start(client).json()
    assert client.post("/api/abfrage/text", params={"id": d["id"]}, json={"text": "angry"}).json()["ergebnis"] == "auch"


def test_parents_switch_levels_on_and_see_the_state(welt):
    client, k, p = welt
    eltern(client)
    e = "/api/eltern/"
    assert client.post(e + "einstellungen", json={"uebe_stufen": ["A1", "C2"]}).status_code == 200
    assert client.get(e + "uebersicht").json()["einstellungen"]["uebe_stufen"] == ["A1", "C2"]
    assert client.post(e + "einstellungen", json={"uebe_stufen": ["D1"]}).status_code == 422
    p.listen.ergebnis("vokabel", "noun:book", "richtig")
    assert client.get(e + "verlauf").json()["wortschatz"] == [  # "'re", "-herzig" and the locked word do not count
        {"stufe": "A1", "gesamt": 5, "uebt": 1, "sitzt": 0}, {"stufe": "C2", "gesamt": 1, "uebt": 0, "sitzt": 0}]
    sicherung = client.get(e + "sicherung").json()
    vorher = p.listen.all()
    p.listen.replace({})
    assert client.post(e + "sicherung", json=sicherung).status_code == 200
    neu = k.kinder.standard()
    assert neu.listen.all().keys() == vorher.keys() and neu.einstellungen.get()["uebe_stufen"] == ["A1", "C2"]


def test_counter_adds_both_stores_and_the_child_sees_it_only_when_switched_on(welt):
    client, k, p = welt
    p.listen.replace({"a": {"art": "vokabel", "inhalt": "verb:book", "de": "buchen", "box": 4},
                      "b": {"art": "vokabel", "inhalt": "noun:book", "de": "Buch", "box": 1}})
    p.wiederholung.replace({"c": {"art": "vokabel", "inhalt": "book", "de": "Buch", "box": 5},
                            "d": {"art": "vokabel", "inhalt": "angry", "de": "böse", "box": 5}})  # another meaning
    assert listen.stand(k, p)[0] == {"stufe": "A1", "gesamt": 5, "uebt": 0, "sitzt": 2}  # "book" (Buch) only once
    assert client.get("/api/abfrage/auswahl").json()["zaehler"] == []
    eltern(client)
    assert client.post("/api/eltern/einstellungen", json={"wortzahl": True}).status_code == 200
    a = client.get("/api/abfrage/auswahl").json()
    assert a["zaehler"] == [{"stufe": "A1", "uebt": 0, "sitzt": 2}]  # no total, no level it has nothing to do with


def test_parents_sort_and_filter_the_lists(welt):
    client, _, _ = welt
    eltern(client)

    def hole(**q):
        d = client.get("/api/eltern/wortlisten/eintraege", params=q)
        assert d.status_code == 200, d.text
        return [x["wort"] for x in d.json()["eintraege"]]
    assert hole(sortiert="wort") == ["angrily", "angry", "book", "book", "furious", "hearted", "'re", "serendipity", "sexy"]
    assert hole(sortiert="wort", absteigend=True)[0] == "sexy"
    assert hole(sortiert="thema")[0] == hole(sortiert="thema", absteigend=True)[0] == "book"  # empty ones last
    assert hole(sortiert="stufe", absteigend=True)[-1] not in ("sexy", "serendipity")
    assert hole(sortiert="wortart")[:2] == ["angry", "furious"]  # Adjektiv, as shown
    assert hole(zustand="gesperrt") == ["sexy"] and hole(zustand="gesperrt", stufe="A1") == []
    assert client.get("/api/eltern/wortlisten/eintraege?sortiert=x").status_code == 422


def test_entries_are_read_again_after_a_change(welt):
    _, k, _ = welt
    assert k.wortlisten.alle() is k.wortlisten.alle()
    k.wortlisten.uebernehmen(lies_csv(b"aktion;wort;wortart\naus;angry;adjective\n"))
    assert next(e for e in k.wortlisten.alle() if e["wort"] == "angry")["zustand"] == "aus"
