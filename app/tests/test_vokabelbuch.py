"""One learning memory: the Vokabelbuch, exercises in the conversation and the Vokabel-Abfrage share one state
per word (Leitner box, one box up per day, a mistake costs one box, a word sits from box 4)."""
import json
from datetime import date, timedelta

from emily.store import SITZT_AB, WiederholStore

from .conftest import eltern, start


def _store(tmp_path, tag):
    return WiederholStore(tmp_path, lambda: tag["d"])  # the store takes the clock


def test_right_on_three_days_makes_a_word_sit_and_a_mistake_costs_one_step(tmp_path, monkeypatch):
    tag = {"d": date(2026, 12, 7)}
    gd = _store(tmp_path, tag)
    assert gd.buch_aufnehmen("butterfly", "Schmetterling")
    assert gd.buch_dran() == {"en": "butterfly", "de": "Schmetterling"}  # asked for: due today
    gd.ergebnis("vokabel", "butterfly", "richtig")
    gd.ergebnis("vokabel", "butterfly", "richtig")  # the same day counts once
    assert gd.buch()["ueben"][0]["box"] == 2 and gd.buch_dran() is None
    tag["d"] += timedelta(days=2)
    gd.ergebnis("vokabel", "butterfly", "richtig")
    gd.ergebnis("vokabel", "butterfly", "falsch")  # one step back, due again today
    assert gd.buch()["ueben"][0]["box"] == 2 and gd.buch_dran()["en"] == "butterfly"
    assert gd.buch_dran(ausser={"butterfly"}) is None  # not twice in a row in the same session
    for _ in range(2):
        tag["d"] += timedelta(days=5)
        gd.ergebnis("vokabel", "butterfly", "richtig")
    b = gd.buch()
    assert b["ueben"] == [] and b["sicher"][0]["box"] == SITZT_AB and b["sitzt_ab"] == SITZT_AB
    assert gd.buch_dran() is None and "butterfly" in gd.sitzt()


def test_child_removes_only_words_that_sit_and_may_put_them_back(tmp_path):
    gd = WiederholStore(tmp_path, __import__("zoneinfo").ZoneInfo("Europe/Berlin"))
    gd.buch_aufnehmen("aunt", "Tante")
    assert not gd.buch_entfernen("aunt")  # still practising
    data = gd.all()
    data["vokabel|aunt"]["box"] = SITZT_AB
    gd.replace(data)
    assert gd.buch()["sicher"]
    assert gd.buch_entfernen("aunt") and gd.buch()["sicher"] == []
    assert gd.bekannt("vokabel", "aunt")  # out of the Vokabelbuch, still in the memory
    gd.buch_aufnehmen("aunt", gd.bedeutung("aunt"))  # asked again: it sat, so it is practised from the start
    assert gd.buch()["ueben"][0]["box"] == 1


def test_word_question_fills_the_vokabelbuch_and_comes_back_as_exercise(env):
    client, fake, app = env
    app.state.kontext.kinder.standard().lehrplan.setze(True, "gymnasium", 5, 0)
    start(client)
    fake.replies = ["DE: «Butterfly» heißt Schmetterling.\nWORT: butterfly = Schmetterling"]
    client.post("/api/chat", json={"text": "Was heißt «butterfly»?"})
    assert [w["en"] for w in app.state.kontext.kinder.standard().wiederholung.buch()["ueben"]] == ["butterfly"]
    # the next turn has an exercise: the word from the Vokabelbuch comes first
    fake.replies = ["EN: How do you say Schmetterling in English?"]
    client.post("/api/chat", json={"text": "I like summer"})
    hinweis = fake.calls[-1][0][1]["text"]
    assert "Vokabelbuch des Kindes" in hinweis and "butterfly" in hinweis
    fake.replies = ["EN: Yes, butterfly! Well done.\nMETA: UEBUNG VOKABEL RICHTIG"]
    client.post("/api/chat", json={"text": "butterfly"})
    assert app.state.kontext.kinder.standard().wiederholung.buch()["ueben"][0]["box"] == 2  # the same memory as everywhere


def test_words_are_woven_in_as_a_light_hint(env):
    client, fake, app = env
    app.state.kontext.kinder.standard().wiederholung.buch_aufnehmen("aunt", "Tante")
    start(client)
    client.post("/api/chat", json={"text": "hi"})
    volatile = fake.calls[-1][0][1]["text"]
    assert "VOKABELBUCH: Nach diesen Wörtern hat das Kind früher im Gespräch gefragt" in volatile
    assert "aunt (Tante)" in volatile
    assert "VOKABELBUCH" not in fake.calls[-1][1][-1]["content"]  # a hint, not a task next to the message


def test_protective_answer_puts_nothing_in_the_vokabelbuch(env):
    client, fake, app = env
    start(client)
    fake.replies = ["META: SCHUTZ\nDE: Danke, dass du mir das sagst.\nWORT: hit = schlagen"]
    client.post("/api/chat", json={"text": "Was heißt «hit»?"})
    assert app.state.kontext.kinder.standard().wiederholung.buch()["ueben"] == []


def test_child_endpoints(env):
    client, fake, app = env
    start(client)
    fake.replies = ["EN: A cat has whiskers.\nWORT: whiskers = Schnurrhaare"]
    client.post("/api/chat", json={"text": "my cat"})
    assert client.get("/api/vokabelbuch").json()["ueben"] == []
    # only words of this session's word list (or of the Vokabelbuch) can be added
    assert client.post("/api/vokabelbuch/aufnehmen", json={"en": "anything", "de": "x"}).status_code == 404
    r = client.post("/api/vokabelbuch/aufnehmen", json={"en": "whiskers", "de": "egal"})
    assert r.status_code == 200 and r.json()["ueben"][0]["de"] == "Schnurrhaare"
    assert client.post("/api/vokabelbuch/entfernen", json={"en": "whiskers"}).status_code == 409


def test_parents_see_one_table_of_words(env):
    client, fake, app = env
    assert client.get("/api/eltern/woerter").status_code == 401
    eltern(client)
    app.state.kontext.kinder.standard().lernstoff.save({"vokabeln": [{"en": "cat", "de": "Katze"}], "themen": [], "grammatik": []})
    d = client.post("/api/eltern/woerter/aufnehmen", json={"en": "aunt", "de": "Tante"}).json()
    w = {x["en"]: x for x in d["woerter"]}
    assert w["aunt"]["buch"] and w["aunt"]["box"] == 1 and d["sitzt_ab"] == SITZT_AB
    assert w["cat"]["schulstoff"] and w["cat"]["box"] == 0  # Schulstoff not practised yet
    assert client.post("/api/eltern/woerter/aufnehmen", json={"en": "uncle"}).status_code == 422
    app.state.kontext.kinder.standard().wiederholung.ergebnis("vokabel", "dog", "richtig", de="Hund")  # e.g. from the Vokabel-Abfrage
    d = client.post("/api/eltern/woerter/aufnehmen", json={"en": "dog"}).json()  # meaning known: state stays
    assert {x["en"]: x for x in d["woerter"]}["dog"]["buch"] and {x["en"]: x for x in d["woerter"]}["dog"]["box"] == 2
    d = client.post("/api/eltern/woerter/aus-dem-buch", json={"en": "aunt"}).json()
    assert not {x["en"]: x for x in d["woerter"]}["aunt"]["buch"]
    d = client.post("/api/eltern/woerter/vergessen", json={"en": "aunt"}).json()
    assert "aunt" not in {x["en"] for x in d["woerter"]}


def test_backup_carries_the_memory_and_old_backups_are_merged(env):
    client, fake, app = env
    eltern(client)
    app.state.kontext.kinder.standard().wiederholung.buch_aufnehmen("aunt", "Tante")
    sicherung = client.get("/api/eltern/sicherung").json()
    kind = sicherung["kinder"][0]
    assert kind["wiederholung"]["vokabel|aunt"]["buch"]
    assert "vokabelbuch" not in kind and "abfrage" not in kind
    app.state.kontext.kinder.standard().wiederholung.vergessen("vokabel", "aunt")
    assert client.post("/api/eltern/sicherung", json=sicherung).status_code == 200
    assert app.state.kontext.kinder.standard().wiederholung.buch()["ueben"][0]["en"] == "aunt"
    # a backup from before 0.6 (format version 1): Vokabelbuch and Vokabel-Abfrage come separately
    teile = {x: v for x, v in kind.items() if x not in ("name", "einstellungen")}
    alt = {"format": "emily-sicherung", "version": 1,
           "einstellungen": {**sicherung["einstellungen"], **kind["einstellungen"]}, **teile,
           "wiederholung": {}, "vokabelbuch": {"cat": {
               "en": "cat", "de": "Katze", "seit": "2026-12-01", "tage": 2, "richtig": 2, "falsch": 1,
               "sicher": False}},
           "abfrage": {"dog": {"en": "dog", "de": "Hund", "richtig": 3, "falsch": 0, "gelernt": True}}}
    assert client.post("/api/eltern/sicherung", json=alt).status_code == 200
    w = {x["en"]: x for x in app.state.kontext.kinder.standard().wiederholung.woerter()}
    assert w["cat"]["buch"] and w["cat"]["box"] == 3 and w["cat"]["falsch"] == 1
    assert w["dog"]["sitzt"] and not w["dog"]["buch"]


def test_old_word_lists_move_into_the_memory_once(tmp_path):
    (tmp_path / "wiederholung.json").write_text(json.dumps({"vokabel|aunt": {
        "art": "vokabel", "inhalt": "aunt", "box": 2, "faellig": "2026-12-09", "richtig": 1, "falsch": 0,
        "zuletzt": "2026-12-07"}}), encoding="utf-8")
    (tmp_path / "vokabelbuch.json").write_text(json.dumps({
        "aunt": {"en": "aunt", "de": "Tante", "seit": "2026-12-01", "folge": 2, "richtig": 2, "falsch": 0,
                 "sicher": False, "zuletzt": "2026-12-05", "letztes": "richtig"},
        "owl": {"en": "owl", "de": "Eule", "seit": "2026-12-02", "tage": 3, "sicher": True}}), encoding="utf-8")
    (tmp_path / "abfrage.json").write_text(json.dumps({
        "dog": {"en": "dog", "de": "Hund", "richtig": 1, "falsch": 2, "gelernt": False}}), encoding="utf-8")
    gd = WiederholStore(tmp_path, __import__("zoneinfo").ZoneInfo("Europe/Berlin"))
    w = {x["en"]: x for x in gd.woerter()}
    assert w["aunt"]["buch"] and w["aunt"]["de"] == "Tante" and w["aunt"]["box"] == 3  # older row of 2 days
    assert w["owl"]["sitzt"] and w["owl"]["buch"]
    assert w["dog"]["box"] == 2 and w["dog"]["falsch"] == 2 and not w["dog"]["buch"]
    assert not (tmp_path / "vokabelbuch.json").exists() and (tmp_path / "vokabelbuch.alt.json").exists()
    assert (tmp_path / "abfrage.alt.json").exists()
    WiederholStore(tmp_path, __import__("zoneinfo").ZoneInfo("Europe/Berlin"))  # a second start changes nothing
    assert {x["en"]: x for x in gd.woerter()}["aunt"]["richtig"] == 3
