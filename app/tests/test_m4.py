import json
import time

from emily.lernstand import clean_file, merge_session
from emily.parser import parse_reply

from .conftest import eltern, start

RESULT = {
    "aktuelle_stufe": "S3",
    "themen": ["animals", "weekend"],
    "verstaendnis": "teils mit Hilfe",
    "antwortlaenge": "kurze Sätze",
    "deutschanteil": "manchmal",
    "neue_woerter": [{"wort": "whiskers", "de": "Schnurrhaare", "verstanden": "ja"},
                     {"wort": "chase", "de": "jagen", "verstanden": "vielleicht"},
                     {"wort": "tail", "verstanden": "ja"}],
    "neue_strukturen": ["because"],
    "pruefungen_nach_oben": [],
    "fokusfehler": ["3rd person s"],
    "selbstkorrektur": "teilweise",
    "hilfe_noetig": ["simple past", "Lotta wohnt in Kirchweg 3"],
    "uebungen": [{"art": "vokabel", "inhalt": "whiskers", "ergebnis": "richtig"},
                 {"art": "grammatik", "inhalt": "simple past", "ergebnis": "teilweise"}],
    "wortschatz_wiederholen": ["whiskers"],
    "wiederkehrende_fehler": ["3rd person s"],
    "stufenwechsel_begruendung": "Versteht S3-Fragen meist ohne Hilfe.",
    "lieblingsfarbe": "blau",
}


def wait_for(path, timeout=3.0):
    end = time.time() + timeout
    while time.time() < end:
        if path.exists():
            return True
        time.sleep(0.02)
    return False


def chat_a_bit(client, n=3):
    for _ in range(n):
        assert client.post("/api/chat", json={"text": "I like cats"}).status_code == 200


def test_time_up_writes_cleaned_lernstand(env):
    client, fake, app = env
    app.state.kontext.config.save({"sperrliste": ["Lotta"]})
    fake.lernstand_result = RESULT
    start(client)
    chat_a_bit(client)
    app.state.kontext.kinder.standard().usage.add(15 * 60)
    assert client.post("/api/chat", json={"text": "bye"}).status_code == 403
    path = app.state.kontext.kinder.standard().ordner / "lernstand.json"
    assert wait_for(path)
    data = json.loads(path.read_text(encoding="utf-8"))
    s = data["sitzungen"][-1]
    assert data["version"] == 4 and data["aktuelle_stufe"] == "S3"
    assert "lieblingsfarbe" not in json.dumps(data)                       # unknown field dropped
    assert s["neue_woerter"] == [{"wort": "whiskers", "de": "Schnurrhaare", "verstanden": "ja"}]  # invalid enum
    # and a word without its meaning are dropped; the meaning goes into the one learning memory
    assert app.state.kontext.kinder.standard().wiederholung.bedeutung("whiskers") == "Schnurrhaare"
    assert "Lotta" not in json.dumps(data) and "Kirchweg" not in json.dumps(data)  # privacy filter
    assert s["uebungen"][1] == {"art": "grammatik", "inhalt": "simple past", "ergebnis": "teilweise"}
    assert data["stufenwechsel"] == []  # first session: no change recorded
    # the closing call is made once, with the conversation and the end instruction
    assert len(fake.finished) == 1
    assert "Lernstandsdatei" in fake.finished[0][1][-1]["content"]


def test_idle_session_is_finalized(env):
    client, fake, app = env
    fake.lernstand_result = RESULT
    start(client)
    chat_a_bit(client)
    for sess in app.state.kontext.sessions._s.values():
        sess.last_active -= 3600
    client.get("/api/status")  # cleanup runs on the next request
    assert wait_for(app.state.kontext.kinder.standard().ordner / "lernstand.json")
    assert app.state.kontext.sessions._s == {}


def test_short_session_writes_nothing(env):
    client, fake, app = env
    fake.lernstand_result = RESULT
    start(client)
    client.post("/api/chat", json={"text": "hi"})
    app.state.kontext.sessions.drop_all()
    time.sleep(0.2)
    assert fake.finished == []


def test_demo_never_writes_lernstand(env):
    client, fake, app = env
    fake.lernstand_result = RESULT
    eltern(client)
    client.post("/api/eltern/demo", json={})
    start(client)
    chat_a_bit(client)
    app.state.kontext.sessions.drop_all()
    time.sleep(0.2)
    assert fake.finished == [] and not (app.state.kontext.kinder.standard().ordner / "lernstand.json").exists()


def test_unknown_fields_cleaned():
    raw = {"version": 3, "aktuelle_stufe": "S2", "geheim": "x", "sitzungen": [
        {"datum": "2026-12-01", "dauer_min": 12, "themen": ["animals"], "zitat": "Ich heiße Max",
         "neue_woerter": [{"wort": "vet", "verstanden": "ja", "notiz": "x"}]}],
        "wortschatz_wiederholen": ["vet"], "wiederkehrende_fehler": [], "stufenwechsel": []}
    out = clean_file(raw)
    assert "geheim" not in out and "zitat" not in out["sitzungen"][0]
    assert out["sitzungen"][0]["neue_woerter"] == [{"wort": "vet", "verstanden": "ja"}]  # older files: no "de"
    assert out["version"] == 4


def test_level_change_recorded():
    first = merge_session(None, {**RESULT, "aktuelle_stufe": "S2"}, "2026-12-01", 10, [])
    second = merge_session(first, RESULT, "2026-12-02", 14, [])
    assert second["aktuelle_stufe"] == "S3"
    assert second["stufenwechsel"][-1]["von"] == "S2" and second["stufenwechsel"][-1]["nach"] == "S3"
    assert len(second["sitzungen"]) == 2 and second["sitzungen"][1]["dauer_min"] == 14


def test_report(env):
    client, fake, app = env
    from emily.store import today
    d = today(app.state.kontext.settings.tz).isoformat()
    app.state.kontext.kinder.standard().lernstand.save(merge_session(None, RESULT, d, 15, []))
    eltern(client)
    r = client.get("/api/eltern/bericht").json()
    assert r["stufe"] == "S3"
    assert r["neue_woerter"][0]["wort"] == "whiskers"
    assert {"bereich": "simple past", "mal": 1, "erklaerung": "einfache Vergangenheit: I played, I went"} in r["hilfe"]
    assert r["bilanz"]["vokabel"]["quote"] == 100 and r["bilanz"]["grammatik"]["quote"] == 50
    assert client.get("/api/eltern/lernstand/export").json()["aktuelle_stufe"] == "S3"


def test_json_never_shown_or_spoken():
    p = parse_reply('EN: Bye bye!\n{\n"aktuelle_stufe": "S2",\n}')
    assert [ln.text for ln in p.lines] == ["Bye bye!"]
