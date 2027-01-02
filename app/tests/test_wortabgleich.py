"""Words the child uses by itself count in the level lists, without a model; whatever is not sure waits."""
from datetime import date, timedelta

import pytest

from emily.dienste import gespraech, listen, wortabgleich
from emily.wortlisten import lies_csv

from .conftest import start

LISTE = """wort;wortart;stufe;de
hungry;adjective;A1;hungrig
always;adverb;A1;immer
pizza;noun;A1;Pizza
garden;noun;A1;Garten
rose;noun;A1;Rose, Blume
banana;noun;A1;Banane
book;noun;A1;Buch
book;verb;A1;buchen
March;noun;A1;März
march;noun;B1;Marsch
ice;noun;A1;Eis (gefroren)
ice cream;noun;A1;Eis, Speiseeis
play;verb;A1;spielen
Monday;noun;A1;Montag
sexy;adjective;B2;sexy, reizvoll
"""


@pytest.fixture
def welt(env):
    client, fake, app = env
    k = app.state.kontext
    k.wortlisten.uebernehmen(lies_csv(LISTE.encode()))
    return client, fake, k, k.kinder.standard()


def _sicher(k, text, **x):
    return [e["wort"] for e in wortabgleich.sichere_woerter(wortabgleich._verzeichnis(k), text, **x)]


@pytest.mark.parametrize("text, woerter", [
    ("My dad is always hungry.", ["always", "hungry"]),
    ("Always be nice to me", ["always"]),  # a capital at the start
    ("I like ice cream on monday", ["ice cream", "Monday"]),  # the longest entry, not "ice"
    ("I eat a banana, it's great", ["banana"]),
    ("I read a book in march", []),  # several entries
    ("I eat a pizza now", []),  # the same word in German
    ("We have two gardens here", []),  # another form
    ("My friend Rose is here", []), ("Rose is my friend", []),  # a name
    ("hungry", []), ("very hungry", []),  # too short
    ("Ich bin always hungry heute", []), ("I am hungry und müde", []),  # partly German
    ("What does hungry mean?", []), ("I don't know hungry", []),  # asks about it
    ("You are so sexy today", []),  # locked
])
def test_only_sure_words(welt, text, woerter):
    assert _sicher(welt[2], text) == woerter


def test_echo_and_corrected_passages_do_not_count(welt):
    k = welt[2]
    assert _sicher(k, "Yes, I am always hungry", vorher="Are you hungry?") == ["always"]
    assert _sicher(k, "I play always in the garden", falsch="play always") == ["garden"]


def _chat(client, *texte):
    for t in texte:
        assert client.post("/api/chat", json={"text": t}).status_code == 200
        assert client.post("/api/puls", json={}).status_code == 200  # by then the quiet correction is known


def test_three_days_make_a_word_known(welt, monkeypatch):
    client, fake, k, p = welt
    tag = {"d": date(2027, 1, 4)}
    monkeypatch.setattr(k.uhr, "heute", lambda: tag["d"])
    for n in range(3):
        start(client)
        fake.replies = ["EN: Nice!", "EN: Oh, really?"]
        _chat(client, "My dad is always tired", "He is always at home")
        sess = k.sessions.offen()[-1]
        aufrufe = len(fake.calls)
        sess.abgeglichen.clear()
        wortabgleich.gleiche_ab(k, p, sess)  # once a day only
        assert len(fake.calls) == aufrufe  # no model
        x = p.listen.all()["vokabel|adverb:always"]
        assert x["box"] == n + 2 and x["richtig"] == n + 1
        k.sessions.drop_all()
        tag["d"] += timedelta(days=5)
    assert listen.stand(k, p)[0]["sitzt"] == 1
    assert set(p.listen.all()) == {"vokabel|adverb:always"}  # nothing but the word


def test_runs_when_the_conversation_ends(welt):
    client, fake, k, p = welt
    start(client)
    fake.replies = ["EN: Nice!", "EN: Oh!"]
    _chat(client, "My dad is always tired", "I am so hungry now")
    assert client.post("/api/sitzung/ende", json={}).status_code == 200
    assert {"vokabel|adverb:always", "vokabel|adjective:hungry"} == set(p.listen.all())
    assert not any("hungry" in x for x in p.wiederholung.all())  # the conversation does not get them


def test_words_count_during_the_conversation_and_after_an_unscored_exercise(welt):
    """The model often reports no result for an exercise: only the message right after it is an answer."""
    client, fake, k, p = welt
    start(client)
    sess = k.sessions.offen()[-1]
    fake.replies = ["EN: Nice!"] * 3
    _chat(client, "My dad is always tired")
    assert set(p.listen.all()) == {"vokabel|adverb:always"}  # seen at once, without ending the conversation
    sess.exercise_scored, sess.turns_since_exercise = False, 0
    _chat(client, "I think it is banana")
    assert len(p.listen.all()) == 1
    sess.exercise_scored = False  # still no result
    assert sess.turns_since_exercise >= 1
    _chat(client, "I am so hungry now")
    assert set(p.listen.all()) == {"vokabel|adverb:always", "vokabel|adjective:hungry"}
    assert listen.stand(k, p)[0]["uebt"] == 2


def test_waits_for_the_quiet_correction(welt, monkeypatch):
    client, fake, k, p = welt
    start(client)
    sess = k.sessions.offen()[-1]
    fake.replies = ["EN: Nice!"]

    class Laeuft:
        fertig = False

        def done(self):
            return self.fertig

    monkeypatch.setattr(gespraech, "korrektur_planen", lambda *a: None)
    sess.korrektur_tasks[1] = task = Laeuft()
    _chat(client, "I play always in the garden")
    assert not p.listen.all()
    next(x for x in sess.display if x["wer"] == "kind")["korrektur"] = [{"gesagt": "play always"}]
    task.fertig = True
    assert client.post("/api/puls", json={}).status_code == 200
    assert set(p.listen.all()) == {"vokabel|noun:garden"}
    sess.korrektur_tasks.clear()


def test_known_words_and_protection(welt):
    client, fake, k, p = welt
    p.wiederholung.buch_aufnehmen("garden", "Garten")
    start(client)
    sess = k.sessions.offen()[-1]
    fake.replies = ["EN: Nice!"] * 4
    _chat(client, "I am in the garden")  # the learning memory decides about this one
    _chat(client, "My dad is always tired")
    sess.schutz_ab = len(sess.display)
    _chat(client, "I am very hungry here")
    assert set(p.listen.all()) == {"vokabel|adverb:always"}


def test_new_words_of_the_conversation_and_the_demo_do_not_count(welt):
    client, fake, k, p = welt
    start(client)
    sess = k.sessions.offen()[-1]
    fake.replies = ["EN: Nice!\nWORT: hungry = hungrig", "EN: Nice!"]
    _chat(client, "I am always so hungry")
    assert set(p.listen.all()) == {"vokabel|adverb:always"}
    sess.modus = "DEMO"
    _chat(client, "I eat a banana now")
    assert len(p.listen.all()) == 1
