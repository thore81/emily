"""The child asks for a word: it must land in the word list, even without a WORT line."""
import pytest

from emily.parser import Line, answer_word, wortfrage

from .conftest import start


@pytest.mark.parametrize("text, erwartet", [
    ("Was heißt Hund auf Englisch?", ("Hund", "de")),
    ("wie sagt man Schmetterling auf englisch", ("Schmetterling", "de")),
    ("Hund auf Englisch?", ("Hund", "de")),
    ("How do you say Eichhörnchen in English?", ("Eichhörnchen", "de")),
    ("What is a Fledermaus in English?", ("Fledermaus", "de")),
    ("What does chase mean?", ("chase", "en")),
    ("was bedeutet whiskers?", ("whiskers", "en")),
    ('Was heißt "giraffe"?', ("giraffe", "en")),
    ("was heißt das Wort brave auf deutsch", ("brave", "en")),
    ("what means scary", ("scary", "en")),
    ("what is your name?", None),
    ("Was ist dein Lieblingstier?", None),
    ("I like dogs", None),
    ("Was heißt das?", None),
])
def test_wortfrage(text, erwartet):
    assert wortfrage(text) == erwartet


def test_answer_word_german_question():
    lines = [Line("de", "Hund heißt auf Englisch «dog»."), Line("en", "Do you have a dog?")]
    assert answer_word(lines, ("Hund", "de")) == ("dog", "Hund")
    assert answer_word([Line("en", "Dog!"), Line("de", "Das ist der Hund.")], ("Hund", "de")) == ("Dog", "Hund")


def test_answer_word_english_question():
    assert answer_word([Line("de", "«Chase» ist jagen.")], ("chase", "en")) == ("chase", "jagen")
    assert answer_word([Line("de", "«Brave» bedeutet so viel wie mutig.")], ("brave", "en")) == ("brave", "mutig")
    assert answer_word([Line("en", "Chase means to run after.")], ("chase", "en")) is None


def test_word_question_lands_in_list_without_word_line(env):
    client, fake, _ = env
    fake.replies = ["EN: Hi!", "DE: Auf Englisch sagt man «butterfly».\nEN: Do you like butterflies?"]
    start(client)
    r = client.post("/api/chat", json={"text": "Was heißt Schmetterling auf Englisch?"})
    assert r.json()["woerter"] == [{"en": "butterfly", "de": "Schmetterling"}]
    # The hint went to the model for this one reply.
    system = fake.calls[-1][0]
    assert 'WORTFRAGE: Das Kind fragt nach dem deutschen Wort "Schmetterling"' in system[1]["text"]
    assert "WORTFRAGE" not in system[0]["text"]  # not in the cached block


def test_word_line_of_the_model_wins(env):
    client, fake, _ = env
    fake.replies = ["EN: Hi!", "DE: «Chase» ist jagen.\nWORT: chase = jagen, verfolgen"]
    start(client)
    r = client.post("/api/chat", json={"text": "What does chase mean?"})
    assert r.json()["woerter"] == [{"en": "chase", "de": "jagen, verfolgen"}]


def test_no_hint_for_normal_messages(env):
    client, fake, _ = env
    fake.replies = ["EN: Hi!", "EN: Cool!"]
    start(client)
    client.post("/api/chat", json={"text": "I like dogs"})
    assert "WORTFRAGE" not in fake.calls[-1][0][1]["text"]
