"""A word the child asks about always lands in its Vokabelbuch."""
import pytest

from emily.llm import LLMError
from emily.parser import wortfrage

from .conftest import start


def _buch(app):
    b = app.state.kontext.kinder.standard().wiederholung.buch()
    return {(w["en"], w["de"]) for w in b["ueben"]}


@pytest.mark.parametrize("frage, antwort, paar", [
    ("Was heißt Eule auf Englisch?", "EN: It's an owl.\nWORT: owl = Eule", ("owl", "Eule")),
    # the model names another word first: still the one the child asked for
    ("Was heißt Eule auf Englisch?", "EN: An owl is a bird.\nWORT: bird = Vogel\nWORT: owl = Eule", ("owl", "Eule")),
    # no usable pair in the answer: the app knows the word from the curricula
    ("Was heißt Schwester auf Englisch?", "EN: You know that one, I think! It is in your family.", ("sister", "Schwester")),
    # asked in passing
    ("hä, visit? what", "DE: «Visit» heißt besuchen.\nEN: Do you visit your grandma?", ("visit", "besuchen")),
])
def test_erfragte_woerter_stehen_im_vokabelbuch(env, frage, antwort, paar):
    client, fake, app = env
    start(client)
    fake.replies = [antwort]
    client.post("/api/chat", json={"text": frage})
    assert paar in {(en.lower(), de) for en, de in _buch(app)}


def test_auch_bei_vollem_gedaechtnis_und_ohne_claude(env, monkeypatch):
    client, fake, app = env
    w = app.state.kontext.kinder.standard().wiederholung
    for i in range(60):
        w.neu("vokabel", f"w{i}", sofort=True, de=f"d{i}")
    start(client)

    async def kaputt(*a, **k):
        raise LLMError("limit")
    monkeypatch.setattr(fake, "complete", kaputt)
    client.post("/api/chat", json={"text": "Was heißt Schwester auf Englisch?"})
    assert "sister" in {en.lower() for en, _ in _buch(app)}


def test_aussage_ist_keine_wortfrage(env):
    client, fake, app = env
    start(client)
    fake.replies = ["EN: Nice!\nWORT: dog = Hund"]
    client.post("/api/chat", json={"text": "i have a dog"})
    assert _buch(app) == set()


def test_wortfrage_formen():
    assert wortfrage("Wie sagt man Hund?") == ("Hund", "de")
    assert wortfrage("Was heißt Hund auf english") == ("Hund", "de")
