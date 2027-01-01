"""Spaced repetition (Leitner), exercise targets, speaking share: the teaching methods of prompt section 12a."""
from datetime import date, timedelta
from types import SimpleNamespace

import pytest

from emily.abfrage import runde
from emily.dienste.gespraech import falsch_merken, uebung_festlegen, uebungsziel
from emily.dienste.sitzungen import Session
from emily.lehrplan import heute_dran
from emily.store import WiederholStore

from .conftest import eltern, start


def _store(tmp_path, tag):
    return WiederholStore(tmp_path, lambda: tag["d"])  # the store takes the clock


def test_leitner_boxes_and_intervals(tmp_path, monkeypatch):
    tag = {"d": date(2026, 12, 7)}
    w = _store(tmp_path, tag)
    w.ergebnis("vokabel", "aunt", "richtig")  # new and right: box 2, again in 2 days
    e = w.all()["vokabel|aunt"]
    assert e["box"] == 2 and e["faellig"] == "2026-12-09"
    assert w.faellig() == []
    tag["d"] = date(2026, 12, 9)
    assert w.faellig()[0]["inhalt"] == "aunt"
    w.ergebnis("vokabel", "aunt", "richtig")
    assert w.all()["vokabel|aunt"]["faellig"] == "2026-12-13"  # box 3: 4 days
    w.ergebnis("vokabel", "aunt", "richtig")  # the same day: no second step
    assert w.all()["vokabel|aunt"]["box"] == 3
    w.ergebnis("vokabel", "Aunt ", "falsch")  # same item, one box back, due again today
    e = w.all()["vokabel|aunt"]
    assert e["box"] == 2 and e["faellig"] == "2026-12-09" and e["falsch"] == 1
    w.neu("grammatik", "have got / has got")
    assert [x["inhalt"] for x in w.faellig()] == ["aunt"]  # new item: due tomorrow
    tag["d"] += timedelta(days=1)
    assert {x["art"] for x in w.faellig()} == {"vokabel", "grammatik"}
    u = w.uebersicht()
    assert u["gesamt"] == 2 and u["faellig"] == 2 and u["schwach"] == [{"art": "vokabel", "inhalt": "aunt"}]


def test_begonnene_und_schwache_woerter_wechseln_sich_ab(tmp_path):
    tag = {"d": date(2026, 12, 7)}
    w = WiederholStore(tmp_path, lambda: tag["d"])
    w.ergebnis("vokabel", "aunt", "richtig")  # begun: box 2
    tag["d"] += timedelta(days=3)
    for neu in ("jumper", "village", "uncle"):
        w.neu("vokabel", neu, sofort=True)
    geuebt: set[str] = set()
    folge = []
    while (v := w.naechstes("vokabel", geuebt)) is not None:
        folge.append(v["inhalt"])
        geuebt.add(f"vokabel|{v['inhalt']}")
    assert folge[0] == "aunt" and set(folge[1:]) == {"jumper", "village", "uncle"}


def test_ab_mehr_als_30_wartenden_woertern_wird_die_abfrage_empfohlen(env):
    client, _, app = env
    w = app.state.kontext.kinder.standard().wiederholung
    for i in range(30):
        w.neu("vokabel", f"w{i}", sofort=True, de=f"d{i}")
    w.neu("vokabel", "ohne", sofort=True)  # without a meaning the Abfrage cannot ask it
    assert client.get("/api/karte").json()["satz"] == "begruessung"
    w.neu("vokabel", "owl", sofort=True, de="Eule")
    d = client.get("/api/karte").json()
    assert d["vokabeln"] and d["satz"] == "vokabeln" and any("Viele Wörter" in z["text"] for z in d["zeilen"])


def test_nachschub_dosiert_aber_erfragte_woerter_immer(env):
    """Words the figure brings along come in doses; a word the child asks for always goes in."""
    _, _, app = env
    w = app.state.kontext.kinder.standard().wiederholung
    sitzung = lambda s: [{"wort": f"{s}{i}", "de": f"d{s}{i}", "verstanden": "ja" if i < 4 else "nein"}  # noqa: E731
                         for i in range(8)]
    assert w.neue_woerter(sitzung("a")) == 5
    assert all(w.bekannt("vokabel", f"a{i}") for i in range(4, 8))  # not understood yet: first
    for i in range(10):
        w.neu("vokabel", f"b{i}", sofort=True, de=f"d{i}")
    assert w.neue_woerter(sitzung("c")) == 2
    for i in range(12):
        w.neu("vokabel", f"e{i}", sofort=True, de=f"d{i}")
    assert w.neue_woerter(sitzung("f")) == 0
    w.buch_aufnehmen("owl", "Eule")
    assert w.bekannt("vokabel", "owl") and any(x["en"] == "owl" for x in w.buch()["ueben"])


def test_exercises_alternate_and_mix_due_items_with_current_material(env):
    client, fake, app = env
    app.state.kontext.kinder.standard().lernstoff.save({"vokabeln": [{"en": "aunt", "de": "Tante"}], "themen": [],
                              "grammatik": [{"thema": "have got / has got", "hinweis": ""}]})
    app.state.kontext.kinder.standard().wiederholung.ergebnis("vokabel", "uncle", "falsch")  # due today
    start(client)
    ziele = []
    fake.replies = ["EN: a", "EN: ex1", "EN: ok\nMETA: UEBUNG vokabel richtig", "EN: b", "EN: ex2",
                    "EN: no\nMETA: UEBUNG grammatik falsch", "EN: c", "EN: ex3",
                    "EN: ok\nMETA: UEBUNG vokabel richtig", "EN: d", "EN: ex4"]
    for _ in range(11):
        client.post("/api/chat", json={"text": "hi"})
        v = fake.calls[-1][0][1]["text"]
        if "UEBUNG_FAELLIG" in v:
            ziele.append(v)
    assert len(ziele) == 4
    assert 'WIEDERHOLUNG des Wortes "uncle"' in ziele[0]  # due item first, vocabulary first
    assert 'NEUE Struktur "have got / has got"' in ziele[1]  # then grammar (interleaved), new material
    assert 'NEUES Wort "aunt"' in ziele[2]  # two of four exercises are for the current material
    # the wrong grammar answer comes back two exercises later (spacing within a unit)
    assert 'WIEDERHOLUNG der Struktur "have got / has got"' in ziele[3]
    w = app.state.kontext.kinder.standard().wiederholung.all()
    assert w["vokabel|uncle"]["box"] == 2 and w["grammatik|have got / has got"]["box"] == 1


@pytest.mark.parametrize("stoff", [{}, {"vokabeln": [{"en": f"school{i}", "de": f"s{i}"} for i in range(9)],
                                        "grammatik": [{"thema": f"rule {i}"} for i in range(9)]}])
@pytest.mark.parametrize("nr", range(4))
def test_a_wrong_answer_comes_back_two_exercises_later_once(env, stoff, nr):
    k = env[2].state.kontext
    p = k.kinder.standard()
    for i in range(6):
        p.wiederholung.neu("vokabel", f"oldword{i}", sofort=True, de=f"alt{i}")
        p.wiederholung.neu("grammatik", f"old rule {i}", sofort=True)
    heute = heute_dran(p.lehrplan.get(), k.katalog)
    sess = Session("x", profil=p.id)
    folge = []
    for i in range(nr + 5):
        z = uebungsziel(k, p, sess, stoff, heute)
        sess.uebung_ziel = z
        uebung_festlegen(p, sess, SimpleNamespace(meta=set(), wahl=1, lines=[], uebungen=[], woerter=[]))
        z = sess.uebung_ziel or z
        folge.append(z["inhalt"])
        sess.exercises_given += 1
        falsch = i in (nr, nr + 2)
        p.wiederholung.ergebnis(z["art"], z["inhalt"], "falsch" if falsch else "richtig")
        if falsch:
            falsch_merken(sess, z)
    assert folge[nr + 2] == folge[nr] and folge.count(folge[nr]) <= 3 and folge[nr + 1] != folge[nr]


def test_due_words_do_not_crowd_out_the_block(env):
    """The block's words get their exercise although many old words are due; a begun word of the block comes back
    before the block's next new one."""
    k = env[2].state.kontext
    p = k.kinder.standard()
    for i in range(40):
        p.wiederholung.neu("vokabel", f"oldword{i}", sofort=True, de=f"alt{i}")
        p.wiederholung.neu("grammatik", f"old rule {i}", sofort=True)
    heute = heute_dran(p.lehrplan.get(), k.katalog)
    sess = SimpleNamespace(exercises_given=0, reply_lines=[], geuebt=set(), vokabelbuch_n=0, nochmal={})
    quellen = []
    for i in range(4):
        sess.exercises_given = i
        z = uebungsziel(k, p, sess, {}, heute)
        quellen.append(z["inhalt"] in heute["woerter"] + heute["grammatik"])
    assert quellen == [False, True, True, False]
    p.wiederholung.ergebnis("vokabel", heute["woerter"][-1], "falsch")
    sess.exercises_given = 2
    assert uebungsziel(k, p, sess, {}, heute)["inhalt"] == heute["woerter"][-1]


def test_words_that_sit_hold_up_no_new_ones_but_still_ask_for_a_round(tmp_path):
    tag = [date(2026, 1, 1)]
    w = WiederholStore(tmp_path, lambda: tag[0])
    for i in range(31):
        w.neu("vokabel", f"word{i}", de=f"wort{i}")
    for _ in range(9):
        for i in range(31):
            w.ergebnis("vokabel", f"word{i}", "richtig")
        tag[0] += timedelta(days=310)
    assert {x["box"] for x in w.all().values()} == {9}  # the last gap: 300 days
    assert w.wartende_woerter() == 0 and w.vokabeln_empfehlen()
    fragen = runde(w.mit_bedeutung() + [{"en": f"new{i}", "de": f"neu{i}"} for i in range(30)], w.sitzt(), 20,
                   zuerst=w.zuerst_fragen())
    assert sum(f["en"].startswith("word") for f in fragen) == 10  # due words that sit: up to half a round


def test_speaking_share_and_repetition_for_parents(env):
    client, fake, app = env
    start(client)
    client.post("/api/chat", json={"text": "hi"})
    app.state.kontext.kinder.standard().sprechen.add(True)
    app.state.kontext.kinder.standard().wiederholung.ergebnis("vokabel", "aunt", "falsch")
    eltern(client)
    d = client.get("/api/eltern/uebersicht").json()
    (tag, sp), = d["sprechen"].items()
    assert sp == {"gesprochen": 1, "geschrieben": 1}
    assert d["wiederholung"]["gesamt"] == 1 and d["wiederholung"]["schwach"][0]["inhalt"] == "aunt"


def test_gaps_grow_up_to_300_days(tmp_path):
    tag = {"d": date(2026, 1, 1)}
    w = WiederholStore(tmp_path, lambda: tag["d"])
    abstaende = []
    for _ in range(10):
        w.ergebnis("vokabel", "owl", "richtig")
        faellig = date.fromisoformat(w.all()["vokabel|owl"]["faellig"])
        abstaende.append((faellig - tag["d"]).days)
        tag["d"] = faellig
    assert abstaende == [2, 4, 8, 16, 35, 70, 150, 300, 300, 300]
    w.ergebnis("vokabel", "owl", "falsch")
    assert w.all()["vokabel|owl"]["box"] == 8  # a mistake costs one step, also at the top


def test_memory_holds_many_words_and_notices_changes_from_outside(tmp_path, monkeypatch):
    from emily import store
    assert store.WIEDERHOL_MAX >= 12000
    monkeypatch.setattr(store, "WIEDERHOL_MAX", 3)
    w = WiederholStore(tmp_path, lambda: date(2026, 1, 1))
    for wort in ("one", "two", "three"):
        w.neu("vokabel", wort, de="x")
    w.ergebnis("vokabel", "two", "richtig")
    w.neu("vokabel", "four", de="x")
    assert set(w.all()) == {"vokabel|one", "vokabel|three", "vokabel|four"}  # the best-known one goes
    vorher = w.all()
    w.ergebnis("vokabel", "one", "richtig")
    assert vorher["vokabel|one"]["box"] == 1 and w.all()["vokabel|one"]["box"] == 2  # a reader keeps its state
    zweiter = WiederholStore(tmp_path, lambda: date(2026, 1, 1))  # same file, other object
    zweiter.vergessen("vokabel", "one")
    assert not w.bekannt("vokabel", "one")
    w.path.unlink()
    assert w.all() == {}
