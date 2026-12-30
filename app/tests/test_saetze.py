""""Meine Sätze von heute": the child improves its own sentences after the conversation."""
import pytest

from emily.llm import LLMError
from emily.sprachstand import pruefe_saetze, unterschied, vergleiche_satz

from .conftest import start

SATZ, BESSER = "My sister go to school by bus", "My sister goes to school by bus."
WEBM = {"Content-Type": "audio/webm"}


def _kind(app):
    return app.state.kontext.kinder.standard()


def _sag(client, fake, text, antwort="EN: Oh nice!"):
    fake.replies = [antwort]
    assert client.post("/api/chat", json={"text": text}).status_code == 200


@pytest.fixture
def fertig(env):
    """A conversation with one mistake, now on the closing page."""
    client, fake, app = env
    start(client)
    _sag(client, fake, SATZ)
    _sag(client, fake, "I like it very much")
    fake.struktur["saetze"] = {"saetze": [{"nr": 1, "gesagt": SATZ, "besser": BESSER}]}
    assert client.post("/api/sitzung/abschluss", json={}).json() == {"mitschrift": True, "saetze": True}
    return client, fake, app


def _saetze_aufrufe(fake):
    return [a for art, a in fake.struktur_calls if art == "saetze"]


def test_first_try_then_the_suggestion(fertig):
    client, fake, app = fertig
    r = client.post("/api/saetze/start", json={})
    assert r.json() == {"saetze": [{"gesagt": SATZ}]} and "goes" not in r.text  # the solution stays on the server
    assert client.get("/api/saetze/ton", params={"nr": 0}).status_code == 404
    d = client.post("/api/saetze/text", json={"nr": 0, "text": SATZ + "."}).json()
    assert d["ergebnis"] == "gleich" and "besser" not in d
    assert [t["text"] for t in d["gesagt"] if t["neu"]] == ["go"]  # a hint where to look
    assert _kind(app).nachbereitung.all() == {}
    d = client.post("/api/saetze/text", json={"nr": 0, "text": "my sister goes to school by bus"}).json()
    assert d["ergebnis"] == "richtig" and [t["text"] for t in d["besser"] if t["neu"]] == ["goes"]
    client.post("/api/saetze/text", json={"nr": 0, "text": "She goes by bus"})
    assert list(_kind(app).nachbereitung.all().values()) == [{"mitschrift": 0, "saetze": 1}]  # once per sentence
    assert client.get("/api/saetze/ton", params={"nr": 0}).status_code == 200
    assert app.state.kontext.speech.spoken[-1] == ("en", BESSER)
    client.post("/api/saetze/start", json={})
    assert len(_saetze_aufrufe(fake)) == 1  # one call per conversation
    assert "goes by bus" not in str(fake.struktur_calls)  # attempts never go to the model


def test_spoken_attempt(fertig):
    client, _, app = fertig
    client.post("/api/saetze/start", json={})
    app.state.kontext.speech.transcript = "My sister goes to school by bus"
    d = client.post("/api/saetze/sprache", params={"nr": 0}, content=b"x", headers=WEBM).json()
    assert d["ergebnis"] == "richtig" and d["gehoert"] == "My sister goes to school by bus"


def test_showing_the_suggestion_is_no_practice(fertig):
    client, _, app = fertig
    client.post("/api/saetze/start", json={})
    assert client.post("/api/saetze/vorschlag", json={"nr": 0}).json()["besser"]
    client.post("/api/saetze/text", json={"nr": 0, "text": BESSER})
    assert _kind(app).nachbereitung.all() == {}
    assert client.post("/api/saetze/vorschlag", json={"nr": 1}).status_code == 404


def test_a_worry_instead_of_a_sentence_gets_help(fertig):
    client, fake, app = fertig
    client.post("/api/saetze/start", json={})
    d = client.post("/api/saetze/text", json={"nr": 0, "text": "My dad hits me"}).json()
    assert d["ergebnis"] == "schutz" and "116 111" in " ".join(d["zeilen"])
    d = client.post("/api/saetze/text", json={"nr": 0, "text": "Mama wacht nicht auf"}).json()
    assert "112" in " ".join(d["zeilen"])
    assert _kind(app).nachbereitung.all() == {} and "hits" not in str(fake.struktur_calls)


def test_nothing_from_a_protective_conversation(env):
    client, fake, _ = env
    start(client)
    _sag(client, fake, SATZ)
    _sag(client, fake, "It is very hard at home", "META: SCHUTZ\nDE: Das ist nicht deine Schuld.")
    _sag(client, fake, "My cat are very funny")
    client.post("/api/sitzung/abschluss", json={})
    client.post("/api/saetze/start", json={})
    (auftrag,) = _saetze_aufrufe(fake)
    assert "sister" in auftrag and "home" not in auftrag and "cat" not in auftrag


def test_not_offered_without_english_sentences(env):
    client, fake, _ = env
    start(client)
    _sag(client, fake, "Yes I do")
    assert client.post("/api/sitzung/abschluss", json={}).json() == {"mitschrift": True, "saetze": False}
    assert client.post("/api/saetze/start", json={}).json() == {"saetze": []}
    assert not _saetze_aufrufe(fake)


def test_only_after_the_conversation_also_when_the_time_is_up(env):
    client, fake, app = env
    assert client.post("/api/saetze/start", json={}).status_code == 404
    start(client)
    _sag(client, fake, SATZ)
    assert client.post("/api/saetze/start", json={}).status_code == 409
    _kind(app).usage.add(3600)
    vorher = _kind(app).usage.all()
    assert client.get("/api/status").json()["saetze"]
    assert client.post("/api/saetze/start", json={}).status_code == 200
    assert _kind(app).usage.all() == vorher  # does not count


def test_model_down_can_be_tried_again_but_not_forever(fertig, monkeypatch):
    client, fake, _ = fertig
    rufe = []

    async def kaputt(*a):
        rufe.append(a)
        raise LLMError()
    monkeypatch.setattr(fake, "strukturiert", kaputt)
    for _ in range(5):
        assert client.post("/api/saetze/start", json={}).status_code == 503
    assert len(rufe) == 3


def test_only_suggestions_that_hold():
    liste = [{"frage": "", "text": SATZ + " and I walk", "korrektur": []}]

    def eins(**k):
        return pruefe_saetze({"saetze": [{"nr": 1, "gesagt": SATZ, "besser": BESSER, **k}]}, liste, [])
    assert eins()
    assert not eins(nr=2) and not eins(nr=0)
    assert not eins(gesagt="My brother go to school")  # never said
    assert not eins(besser="my sister go to school, by bus!")  # only punctuation
    assert not eins(besser=" ".join(["word"] * 40))
    assert not eins(besser="My sister hits me by bus")
    assert not pruefe_saetze({}, liste, [])


def test_comparing():
    assert vergleiche_satz("I don't like it", "I not like it", "I do not like it.") == "richtig"
    assert vergleiche_satz("i not like it!", "I not like it", "I do not like it.") == "gleich"
    assert vergleiche_satz("I hate it", "I not like it", "I do not like it.") == "vergleich"
    assert [t["text"] for t in unterschied("I like dog", "I like the dogs.") if t["neu"]] == ["the", "dogs."]
