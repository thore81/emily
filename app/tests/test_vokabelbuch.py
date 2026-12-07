"""Mein Vokabelbuch: words the child asked about come up more often until they sit (right on 3 different days)."""
from zoneinfo import ZoneInfo

from emily.store import VOKABELBUCH_TAGE, VokabelbuchStore

from .conftest import eltern, start

TZ = ZoneInfo("Europe/Berlin")


def _gestern(vb: VokabelbuchStore, en: str) -> None:
    """Pretend the last check was on an earlier day (one check a day, one day counts once)."""
    data = vb.all()
    data[en]["zuletzt"] = "2000-01-01"
    if data[en].get("richtig_am"):
        data[en]["richtig_am"] = "2000-01-01"
    vb.replace(data)


def test_right_on_three_days_makes_a_word_sit_and_mistakes_reset_nothing(tmp_path):
    vb = VokabelbuchStore(tmp_path, TZ)
    assert vb.aufnehmen("butterfly", "Schmetterling")
    for i in range(VOKABELBUCH_TAGE):
        assert vb.dran() == {"en": "butterfly", "de": "Schmetterling"}
        vb.ergebnis("butterfly", "richtig")
        assert vb.dran() is None  # once a day only
        if i == 1:  # a wrong or half right answer resets nothing: the word only comes again
            _gestern(vb, "butterfly")
            vb.ergebnis("butterfly", "falsch")
            vb.ergebnis("butterfly", "teilweise")
            assert vb.liste()["ueben"][0]["tage"] == 2
        _gestern(vb, "butterfly")
    liste = vb.liste()
    assert liste["ueben"] == [] and liste["sicher"][0]["en"] == "butterfly"
    assert vb.dran() is None  # secure words are not checked any more


def test_a_wrong_answer_may_come_again_today_but_a_day_counts_once(tmp_path):
    vb = VokabelbuchStore(tmp_path, TZ)
    vb.aufnehmen("aunt", "Tante")
    vb.ergebnis("aunt", "richtig")
    _gestern(vb, "aunt")
    vb.ergebnis("aunt", "falsch")
    assert vb.liste()["ueben"][0]["tage"] == 1
    assert vb.dran()["en"] == "aunt"
    vb.ergebnis("aunt", "richtig")
    vb.ergebnis("aunt", "richtig")
    assert vb.liste()["ueben"][0]["tage"] == 2  # today counts once
    vb.ergebnis("aunt", "falsch")
    assert vb.dran()["en"] == "aunt"
    assert vb.dran(ausser={"aunt"}) is None  # but not twice in a row in the same session


def test_child_removes_only_secure_words_and_may_put_them_back(tmp_path):
    vb = VokabelbuchStore(tmp_path, TZ)
    vb.aufnehmen("aunt", "Tante")
    assert not vb.entfernen("aunt")  # still practising
    data = vb.all()
    data["aunt"]["tage"] = VOKABELBUCH_TAGE
    vb.replace(data)  # import makes it secure
    assert vb.liste()["sicher"]
    assert vb.wieder("aunt") and vb.liste()["ueben"][0]["tage"] == 0
    assert vb.entfernen("aunt", eltern=True) and vb.liste()["ueben"] == []


def test_asking_again_for_a_secure_word_puts_it_back(tmp_path):
    vb = VokabelbuchStore(tmp_path, TZ)
    vb.aufnehmen("aunt", "Tante")
    data = vb.all()
    data["aunt"]["sicher"] = True
    vb.replace(data)
    vb.aufnehmen("aunt", "Tante")
    assert [w["en"] for w in vb.liste()["ueben"]] == ["aunt"]


def test_word_question_fills_the_vokabelbuch_and_comes_back_as_exercise(env):
    client, fake, app = env
    app.state.lehrplan.setze(True, "gymnasium", 5, 0)
    start(client)
    fake.replies = ["DE: «Butterfly» heißt Schmetterling.\nWORT: butterfly = Schmetterling"]
    client.post("/api/chat", json={"text": "Was heißt «butterfly»?"})
    assert [w["en"] for w in app.state.vokabelbuch.liste()["ueben"]] == ["butterfly"]
    # the next turn has an exercise: the word from the Vokabelbuch comes first
    fake.replies = ["EN: How do you say Schmetterling in English?"]
    client.post("/api/chat", json={"text": "I like summer"})
    hinweis = fake.calls[-1][0][1]["text"]
    assert "Vokabelbuch des Kindes" in hinweis and "butterfly" in hinweis
    fake.replies = ["EN: Yes, butterfly! Well done.\nMETA: UEBUNG VOKABEL RICHTIG"]
    client.post("/api/chat", json={"text": "butterfly"})
    assert app.state.vokabelbuch.liste()["ueben"][0]["tage"] == 1


def test_words_are_woven_in_as_a_light_hint(env):
    client, fake, app = env
    app.state.vokabelbuch.aufnehmen("aunt", "Tante")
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
    assert app.state.vokabelbuch.liste()["ueben"] == []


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


def test_parent_endpoints_and_backup(env):
    client, fake, app = env
    assert client.get("/api/eltern/vokabelbuch").status_code == 401
    eltern(client)
    r = client.post("/api/eltern/vokabelbuch/aufnehmen", json={"en": "aunt", "de": "Tante"})
    assert r.json()["ueben"][0]["en"] == "aunt"
    assert client.post("/api/eltern/vokabelbuch/aufnehmen", json={"en": "uncle"}).status_code == 422
    sicherung = client.get("/api/eltern/sicherung").json()
    assert "aunt" in sicherung["vokabelbuch"]
    assert client.post("/api/eltern/vokabelbuch/entfernen", json={"en": "aunt"}).json()["ueben"] == []
    assert client.post("/api/eltern/sicherung", json=sicherung).status_code == 200
    assert client.get("/api/eltern/vokabelbuch").json()["ueben"][0]["en"] == "aunt"


def test_older_entries_turn_their_row_into_days(tmp_path):
    vb = VokabelbuchStore(tmp_path, TZ)
    (tmp_path / "vokabelbuch.json").write_text(
        '{"aunt": {"en": "aunt", "de": "Tante", "seit": "2026-12-01", "folge": 2, "richtig": 2, "falsch": 0, '
        '"sicher": false, "zuletzt": "2026-12-05", "letztes": "richtig"}}', encoding="utf-8")
    assert vb.liste()["ueben"][0]["tage"] == 2
    vb.ergebnis("aunt", "richtig")
    assert vb.liste()["sicher"][0]["en"] == "aunt"
