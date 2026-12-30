"""The transcript for the child: saved or thrown away by the child, never with a protective conversation in it."""
import re

from .conftest import eltern, start

SATZ = "My sister go to school by bus every day"
FEHLER = {"gesagt": "My sister go", "besser": "My sister goes", "beispiel": "My brother goes home",
          "urteil": "falsch", "thema": "third person -s", "art": "grammatik"}


def _kind(app):
    return app.state.kontext.kinder.standard()


def _pdf(client) -> str:
    r = client.post("/api/mitschrift", json={})
    assert r.status_code == 200 and r.headers["content-type"] == "application/pdf"
    assert r.content.startswith(b"%PDF")
    return " ".join(re.findall(r"\((.*?)\) Tj", r.content.decode("latin-1")))  # the visible text


def _sag(client, fake, text, antwort):
    fake.replies = [antwort]
    r = client.post("/api/chat", json={"text": text})
    assert r.status_code == 200
    return r.json()


def test_pdf_has_the_conversation_and_its_corrections(env):
    client, fake, app = env
    start(client)
    fake.struktur["korrektur"] = {"fehler": [FEHLER]}
    _sag(client, fake, SATZ, "EN: Oh nice! 🚌 How long does it take?")
    text = _pdf(client)  # waits for a correction that is still running
    assert SATZ in text and "How long does it take?" in text
    assert text.count("My sister goes") == 2 and "My brother goes home" in text  # under the sentence, in the solutions
    assert "Lösungen" in text and "nice! How" in text  # no "?" for the emoji
    _pdf(client)
    assert list(_kind(app).nachbereitung.all().values()) == [{"mitschrift": 1, "saetze": 0}]  # once per conversation


def test_without_corrections_there_is_no_exercise(env):
    client, fake, _ = env
    start(client)
    _sag(client, fake, "I like dogs", "EN: Me too!")
    assert "Lösungen" not in _pdf(client)


def test_a_greeting_is_no_conversation(env):
    client, _, _ = env
    assert client.post("/api/mitschrift", json={}).status_code == 404
    start(client)
    assert client.get("/api/status").json()["mitschrift"] is False
    assert client.post("/api/mitschrift", json={}).status_code == 404
    assert client.post("/api/sitzung/abschluss", json={}).json() == {"mitschrift": False}


def test_transcript_ends_before_a_worry(env):
    client, fake, app = env
    start(client)
    _sag(client, fake, "I like dogs", "EN: Me too!")
    _sag(client, fake, "It is hard at home", "META: SCHUTZ\nDE: Das ist nicht deine Schuld.")  # only Emily noticed
    _sag(client, fake, "Can we talk about cats", "EN: Sure, cats are great.")
    text = _pdf(client)
    assert "I like dogs" in text and "Me too!" in text
    for geheim in ("hard at home", "Schuld", "cats"):
        assert geheim not in text


def test_the_prefilter_alone_is_enough(env):
    client, fake, _ = env
    start(client)
    _sag(client, fake, "I like dogs", "EN: Me too!")
    _sag(client, fake, "Someone wants photos of me and I am scared", "EN: Tell me more.")  # no META: SCHUTZ
    assert "photos" not in _pdf(client)


def test_a_worry_right_away_leaves_nothing_and_no_trace(env):
    client, fake, app = env
    start(client)
    _sag(client, fake, "It is hard at home", "META: SCHUTZ\nDE: Das ist nicht deine Schuld.")
    assert client.get("/api/status").json()["mitschrift"] is False
    assert client.post("/api/sitzung/abschluss", json={}).json() == {"mitschrift": False}
    assert client.post("/api/mitschrift", json={}).status_code == 404
    assert _kind(app).nachbereitung.all() == {}


def test_closing_page_keeps_the_text_until_the_child_decides(env):
    client, fake, app = env
    start(client)
    for i in range(3):
        _sag(client, fake, f"I like dogs number {i}", "EN: Me too!")
    assert client.post("/api/sitzung/abschluss", json={}).json()["mitschrift"] is True
    assert client.post("/api/sitzung/abschluss", json={}).json()["mitschrift"] is True
    st = client.get("/api/status").json()
    assert st["abschluss"] and st["mitschrift"]  # still there after a reload
    assert client.post("/api/chat", json={"text": "hello"}).status_code == 409  # the conversation is over
    assert client.post("/api/puls", json={}).status_code == 409
    assert "number 2" in _pdf(client)
    client.post("/api/sitzung/ende", json={})
    assert app.state.kontext.sessions.offen() == []
    assert client.post("/api/mitschrift", json={}).status_code == 404
    assert len(fake.finished) == 1  # the Lernstand is written once


def test_a_new_conversation_throws_the_old_one_away(env):
    client, fake, app = env
    start(client)
    _sag(client, fake, "I like dogs", "EN: Me too!")
    client.post("/api/sitzung/abschluss", json={})
    assert len(start(client).json()["verlauf"]) == 1
    assert len(app.state.kontext.sessions.offen()) == 1
    assert client.get("/api/status").json()["abschluss"] is False


def test_time_up_still_lets_the_child_save(env):
    client, fake, app = env
    start(client)
    _sag(client, fake, "I like dogs", "EN: Me too!")
    _kind(app).usage.add(3600)
    st = client.get("/api/status").json()
    assert st["ende"] and st["mitschrift"]
    assert "I like dogs" in _pdf(client)


def test_parents_see_the_number_only(env):
    client, fake, app = env
    start(client)
    _sag(client, fake, "I like dogs", "EN: Me too!")
    _pdf(client)
    eltern(client)
    d = client.get("/api/eltern/uebersicht").json()
    assert list(d["nachbereitung"].values()) == [{"mitschrift": 1, "saetze": 0}]
    assert "I like dogs" not in str(d)
    sicherung = client.get("/api/eltern/sicherung").json()
    assert "I like dogs" not in str(sicherung)
    _kind(app).nachbereitung.replace({})
    assert client.post("/api/eltern/sicherung", json=sicherung).status_code == 200
    assert list(_kind(app).nachbereitung.all().values()) == [{"mitschrift": 1, "saetze": 0}]
