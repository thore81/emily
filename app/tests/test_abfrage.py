"""Vokabel-Abfrage: German word, English answer, a fixed sentence from the figure. No Claude, no points."""
import random

from emily import abfrage
from emily.abfrage import bewerte, nochmal, runde, vorrat

from .conftest import eltern

WEBM = {"content-type": "audio/webm"}


def _woerter(n):
    return [{"en": f"word{i}", "de": f"Wort{i}"} for i in range(n)]


def test_answers_are_right_almost_or_wrong():
    assert bewerte("Dog.", "dog") == "richtig"
    assert bewerte("a dog", "the dog") == "richtig"
    assert bewerte("I think it's swim", "(to) swim") == "richtig"
    assert bewerte("mom", "mum / mom") == "richtig"
    assert bewerte("icecream", "ice cream") == "richtig"
    assert bewerte("hous", "house") == "fast"  # one letter off: pronunciation not quite right
    assert bewerte("doc", "dog") == "falsch"  # short words: one letter makes another word (cat, cut, hat)
    assert bewerte("Yes, the day.", "yesterday") == "falsch"
    assert bewerte("grandmather", "grandmother") == "fast"
    assert bewerte("cat", "dog") == "falsch"
    assert bewerte("Hund", "dog") == "falsch"
    assert bewerte("", "dog") == "falsch"


def test_words_come_from_vokabelbuch_and_schulstoff_each_once():
    w = vorrat([{"en": "dog", "de": "Hund"}], [{"en": "Dog", "de": "Hund"}, {"en": "cat", "de": "Katze"},
                                                {"en": "tree", "de": ""}])  # no German: cannot be asked
    assert w == [{"en": "dog", "de": "Hund"}, {"en": "cat", "de": "Katze"}]


def test_round_is_random_mixed_and_never_the_same_word_twice_in_a_row():
    rng = random.Random(1)
    fragen = runde(_woerter(8), set(), 20, rng)
    assert len(fragen) == 20
    assert all(a["en"] != b["en"] for a, b in zip(fragen, fragen[1:]))
    assert max(sum(f["en"] == w["en"] for f in fragen) for w in _woerter(8)) <= abfrage.PRO_WORT
    assert len(runde(_woerter(2), set(), 20, rng)) == 2 * abfrage.PRO_WORT  # few words: a shorter round
    assert runde([], set(), 20, rng) == []


def test_learned_words_come_back_only_now_and_then():
    rng = random.Random(2)
    woerter = _woerter(20)
    gelernt = {f"word{i}" for i in range(10)}
    fragen = runde(woerter, gelernt, 20, rng)
    assert sum(f["en"] in gelernt for f in fragen) == 4  # one in five
    alle_gelernt = runde(woerter, {w["en"] for w in woerter}, 20, rng)
    assert len(alle_gelernt) == 20  # nothing open: the learned words are the round


def test_a_wrong_word_comes_again_later_in_the_round():
    fragen = _woerter(10)
    neu = nochmal(fragen, 1, fragen[1])
    assert len(neu) == 10 and neu[1 + 1 + abfrage.WIEDER_NACH] == fragen[1]
    assert nochmal(fragen, 8, fragen[8]) == fragen  # too close to the end


def _start(client):
    r = client.post("/api/abfrage/start", json={})
    assert r.status_code == 200, r.text
    return r.json()


def _antwort(client, d, text):
    """Type the right answer (looked up from the German word) or the given text."""
    return client.post("/api/abfrage/text", params={"id": d["id"]}, json={"text": text}).json()


def test_no_words_no_round(env):
    client, _, _ = env
    r = client.post("/api/abfrage/start", json={})
    assert r.status_code == 404 and "Schulstoff" in r.json()["fehler"]


def test_a_round_with_german_voice_and_the_figures_answer(env):
    client, fake, app = env
    app.state.vokabelbuch.aufnehmen("dog", "Hund")
    app.state.lernstoff.save({"vokabeln": [{"en": "cat", "de": "Katze"}], "themen": [], "grammatik": []})
    d = _start(client)
    assert d["anzahl"] == 2 * abfrage.PRO_WORT and d["einleitung"] == abfrage.EINLEITUNG
    de_en = {"Hund": "dog", "Katze": "cat"}
    assert client.get("/api/abfrage/ton", params={"id": d["id"], "was": "frage"}).status_code == 200
    assert app.state.speech.spoken[-1] == ("de", d["frage"]["de"])  # the German voice gives the word
    frage, schritte = d["frage"], []
    while frage:
        s = _antwort(client, d, de_en[frage["de"]])
        assert s["ergebnis"] == "richtig" and s["en"] == de_en[frage["de"]]
        assert s["en"] in s["satz"].lower()
        client.get("/api/abfrage/ton", params={"id": d["id"], "was": "antwort"})
        assert ("en", s["satz"]) in app.state.speech.spoken  # the figure answers in English (then cached)
        schritte.append(s)
        frage = s["frage"]
    assert schritte[-1]["fertig"] and schritte[-1]["ende_satz"] == abfrage.ENDE
    assert all(not s["fertig"] for s in schritte[:-1])
    assert client.post("/api/abfrage/text", params={"id": d["id"]}, json={"text": "dog"}).status_code == 404
    assert not fake.calls  # Claude is not asked
    assert app.state.vokabelbuch.liste()["ueben"][0]["tage"] == 0  # the Vokabelbuch keeps its own rule


def test_learned_after_three_right_answers_in_different_rounds(env):
    client, _, app = env
    app.state.vokabelbuch.aufnehmen("dog", "Hund")
    for runde_nr in range(3):
        d = _start(client)
        frage = d["frage"]
        while frage:  # one word: it comes 3 times per round, but counts once
            s = _antwort(client, d, "dog")
            frage = s["frage"]
        stand = {w["en"]: w for w in app.state.abfrage.liste()}["dog"]
        assert stand["richtig"] == runde_nr + 1
        assert stand["gelernt"] == (runde_nr == 2)
    eltern(client)
    d = client.get("/api/eltern/abfrage").json()
    assert d["woerter"][0]["gelernt"] and d["gelernt_ab"] == abfrage.GELERNT
    d = client.post("/api/eltern/abfrage/zuruecksetzen", json={"en": "dog"}).json()
    assert d["woerter"] == [] and app.state.abfrage.gelernt() == set()


def test_wrong_and_dont_know_answers_name_the_word(env):
    client, _, app = env
    app.state.vokabelbuch.aufnehmen("dog", "Hund")
    app.state.vokabelbuch.aufnehmen("cat", "Katze")
    d = _start(client)
    s = _antwort(client, d, "banana")
    assert s["ergebnis"] == "falsch" and s["en"] in s["satz"].lower() and s["gehoert"] == "banana"
    s = client.post("/api/abfrage/text", params={"id": d["id"]}, json={"weiss_nicht": True}).json()
    assert s["ergebnis"] == "weiss_nicht" and s["en"] in s["satz"].lower() and s["gehoert"] == ""
    assert all(w["falsch"] == 1 and not w["gelernt"] for w in app.state.abfrage.liste())
    r = client.post("/api/abfrage/text", params={"id": d["id"]}, json={"text": " "})
    assert r.status_code == 422


def test_spoken_answer_english_with_all_words_of_the_round_as_hint(env):
    client, _, app = env
    app.state.vokabelbuch.aufnehmen("dog", "Hund")
    app.state.vokabelbuch.aufnehmen("cat", "Katze")
    d = _start(client)
    ziel = "dog" if d["frage"]["de"] == "Hund" else "cat"
    app.state.speech.transcript = f"{ziel.capitalize()}."
    s = client.post("/api/abfrage/antwort", params={"id": d["id"]}, content=b"x", headers=WEBM).json()
    assert s["ergebnis"] == "richtig" and s["gehoert"] == f"{ziel.capitalize()}."
    assert app.state.speech.sprache == "en"
    assert "dog" in app.state.speech.kontext and "cat" in app.state.speech.kontext  # not only the right one
    app.state.speech.transcript = ""
    r = client.post("/api/abfrage/antwort", params={"id": d["id"]}, content=b"x", headers=WEBM)
    assert r.status_code == 422 and r.json()["fehler"] == abfrage.NICHTS  # nothing heard: try again
    assert client.post("/api/abfrage/antwort", params={"id": "falsch"}, content=b"x",
                       headers=WEBM).status_code == 404


def test_parents_set_the_number_of_questions(env):
    client, _, app = env
    app.state.lernstoff.save({"vokabeln": [{"en": f"w{i}", "de": f"W{i}"} for i in range(30)],
                              "themen": [], "grammatik": []})
    assert _start(client)["anzahl"] == abfrage.ANZAHL_STANDARD
    app.state.config.save({"abfrage_anzahl": 8})
    assert _start(client)["anzahl"] == 8


def test_time_counts_and_the_limit_ends_the_quiz(env):
    client, _, app = env
    app.state.vokabelbuch.aufnehmen("dog", "Hund")
    d = _start(client)
    app.state.abfragen[d["id"]].last_tick -= 20
    _antwort(client, d, "dog")
    assert 19 <= app.state.usage.seconds_today() <= 21
    app.state.usage.add(60 * 60)
    r = client.post("/api/abfrage/text", params={"id": d["id"]}, json={"text": "dog"})
    assert r.status_code == 403 and r.json()["ende"]
    assert client.post("/api/abfrage/start", json={}).status_code == 403


def test_speech_only_of_the_round(env):
    client, _, app = env
    app.state.vokabelbuch.aufnehmen("dog", "Hund")
    d = _start(client)
    assert client.get("/api/abfrage/ton", params={"id": d["id"], "was": "antwort"}).status_code == 404  # none yet
    assert client.get("/api/abfrage/ton", params={"id": d["id"], "was": "etwas"}).status_code == 404
    assert client.get("/api/abfrage/ton", params={"id": "x", "was": "frage"}).status_code == 404
    client.get("/api/abfrage/ton", params={"id": d["id"], "was": "einleitung"})
    assert app.state.speech.spoken[-1] == ("de", abfrage.EINLEITUNG)


def test_backup_carries_the_quiz(env):
    client, _, app = env
    app.state.abfrage.ergebnis("dog", "Hund", True, abfrage.GELERNT)
    eltern(client)
    data = client.get("/api/eltern/sicherung").json()
    assert data["abfrage"]["dog"]["richtig"] == 1
    app.state.abfrage.zuruecksetzen("dog")
    r = client.post("/api/eltern/sicherung", json=data)
    assert r.status_code == 200, r.text
    assert app.state.abfrage.liste()[0]["richtig"] == 1
