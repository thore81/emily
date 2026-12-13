"""Spaced repetition (Leitner), exercise targets, speaking share: the teaching methods of prompt section 12a."""
from datetime import date, timedelta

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
    assert d["satz"] == "vokabeln" and any("Vokabel-Abfrage" in z["text"] for z in d["zeilen"])


def test_exercises_alternate_and_due_items_come_first(env):
    client, fake, app = env
    app.state.kontext.kinder.standard().lernstoff.save({"vokabeln": [{"en": "aunt", "de": "Tante"}], "themen": [],
                              "grammatik": [{"thema": "have got / has got", "hinweis": ""}]})
    app.state.kontext.kinder.standard().wiederholung.ergebnis("vokabel", "uncle", "falsch")  # due today
    start(client)
    ziele = []
    fake.replies = ["EN: a", "EN: ex1", "EN: ok\nMETA: UEBUNG vokabel richtig", "EN: b", "EN: ex2",
                    "EN: no\nMETA: UEBUNG grammatik falsch", "EN: c", "EN: ex3"]
    for _ in range(8):
        client.post("/api/chat", json={"text": "hi"})
        v = fake.calls[-1][0][1]["text"]
        if "UEBUNG_FAELLIG" in v:
            ziele.append(v)
    assert len(ziele) == 3
    assert 'WIEDERHOLUNG des Wortes "uncle"' in ziele[0]  # due item first, vocabulary first
    assert 'NEUE Struktur "have got / has got"' in ziele[1]  # then grammar (interleaved), new material
    # the wrong grammar answer comes back two exercises later (spacing within a unit) before new words
    assert 'WIEDERHOLUNG der Struktur "have got / has got"' in ziele[2]
    w = app.state.kontext.kinder.standard().wiederholung.all()
    assert w["vokabel|uncle"]["box"] == 2 and w["grammatik|have got / has got"]["box"] == 1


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
