"""Vokabel-Abfrage: German word, English answer, a fixed sentence from the figure. No Claude, no points."""
import random

from emily import abfrage
from emily.abfrage import bewerte, nochmal, runde, vorrat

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
    assert all(a["en"] != b["en"] for a, b in zip(fragen, fragen[1:], strict=False))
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
    app.state.kontext.kinder.standard().wiederholung.buch_aufnehmen("dog", "Hund")
    app.state.kontext.kinder.standard().lernstoff.save({"vokabeln": [{"en": "cat", "de": "Katze"}], "themen": [], "grammatik": []})
    d = _start(client)
    assert d["anzahl"] == 2 * abfrage.PRO_WORT and d["einleitung"] == abfrage.EINLEITUNG
    de_en = {"Hund": "dog", "Katze": "cat"}
    assert client.get("/api/abfrage/ton", params={"id": d["id"], "was": "frage"}).status_code == 200
    assert app.state.kontext.speech.spoken[-1] == ("de", d["frage"]["de"])  # the German voice gives the word
    frage, schritte = d["frage"], []
    while frage:
        s = _antwort(client, d, de_en[frage["de"]])
        assert s["ergebnis"] == "richtig" and s["en"] == de_en[frage["de"]]
        assert s["en"] in s["satz"].lower()
        client.get("/api/abfrage/ton", params={"id": d["id"], "was": "antwort"})
        assert ("en", s["satz"]) in app.state.kontext.speech.spoken  # the figure answers in English (then cached)
        schritte.append(s)
        frage = s["frage"]
    assert schritte[-1]["fertig"] and schritte[-1]["ende_satz"] == abfrage.ENDE
    assert all(not s["fertig"] for s in schritte[:-1])
    assert client.post("/api/abfrage/text", params={"id": d["id"]}, json={"text": "dog"}).status_code == 404
    assert not fake.calls  # Claude is not asked
    w = {x["en"]: x for x in app.state.kontext.kinder.standard().wiederholung.woerter()}
    assert w["dog"]["box"] == 2 and w["cat"]["box"] == 2 and w["dog"]["richtig"] == 1  # first answers count
    assert w["cat"]["de"] == "Katze"  # Schulstoff words enter the one memory with their meaning


def test_a_word_sits_after_right_answers_on_three_days_not_three_rounds(env, monkeypatch):
    from datetime import date, timedelta

    tag = {"d": date(2026, 12, 7)}
    client, _, app = env
    monkeypatch.setattr(app.state.kontext.uhr, "heute", lambda: tag["d"])  # the app's clock
    app.state.kontext.kinder.standard().wiederholung.buch_aufnehmen("dog", "Hund")

    def runde():
        d = _start(client)
        frage = d["frage"]
        while frage:  # one word: it comes 3 times per round, only the first answer counts
            frage = _antwort(client, d, "dog")["frage"]
        return {w["en"]: w for w in app.state.kontext.kinder.standard().wiederholung.woerter()}["dog"]

    for _ in range(3):  # three rounds on one day: one step only
        stand = runde()
    assert stand["box"] == 2 and stand["richtig"] == 3 and not stand["sitzt"]
    for _ in range(2):
        tag["d"] += timedelta(days=5)
        stand = runde()
    assert stand["sitzt"] and "dog" in app.state.kontext.kinder.standard().wiederholung.sitzt()


def test_wrong_and_dont_know_answers_name_the_word(env):
    client, _, app = env
    app.state.kontext.kinder.standard().wiederholung.buch_aufnehmen("dog", "Hund")
    app.state.kontext.kinder.standard().wiederholung.buch_aufnehmen("cat", "Katze")
    d = _start(client)
    s = _antwort(client, d, "banana")
    assert s["ergebnis"] == "falsch" and s["en"] in s["satz"].lower() and s["gehoert"] == "banana"
    s = client.post("/api/abfrage/text", params={"id": d["id"]}, json={"weiss_nicht": True}).json()
    assert s["ergebnis"] == "weiss_nicht" and s["en"] in s["satz"].lower() and s["gehoert"] == ""
    assert all(w["falsch"] == 1 and w["box"] == 1 for w in app.state.kontext.kinder.standard().wiederholung.woerter())
    r = client.post("/api/abfrage/text", params={"id": d["id"]}, json={"text": " "})
    assert r.status_code == 422


def test_spoken_answer_english_with_all_words_of_the_round_as_hint(env):
    client, _, app = env
    app.state.kontext.kinder.standard().wiederholung.buch_aufnehmen("dog", "Hund")
    app.state.kontext.kinder.standard().wiederholung.buch_aufnehmen("cat", "Katze")
    d = _start(client)
    ziel = "dog" if d["frage"]["de"] == "Hund" else "cat"
    app.state.kontext.speech.transcript = f"{ziel.capitalize()}."
    s = client.post("/api/abfrage/antwort", params={"id": d["id"]}, content=b"x", headers=WEBM).json()
    assert s["ergebnis"] == "richtig" and s["gehoert"] == f"{ziel.capitalize()}."
    assert app.state.kontext.speech.sprache == "en"
    assert "dog" in app.state.kontext.speech.kontext and "cat" in app.state.kontext.speech.kontext  # not only the right one
    app.state.kontext.speech.transcript = ""
    r = client.post("/api/abfrage/antwort", params={"id": d["id"]}, content=b"x", headers=WEBM)
    assert r.status_code == 422 and r.json()["fehler"] == abfrage.NICHTS  # nothing heard: try again
    assert client.post("/api/abfrage/antwort", params={"id": "falsch"}, content=b"x",
                       headers=WEBM).status_code == 404


def test_parents_set_the_number_of_questions(env):
    client, _, app = env
    app.state.kontext.kinder.standard().lernstoff.save({"vokabeln": [{"en": f"w{i}", "de": f"W{i}"} for i in range(30)],
                              "themen": [], "grammatik": []})
    assert _start(client)["anzahl"] == abfrage.ANZAHL_STANDARD
    app.state.kontext.kinder.standard().einstellungen.save({"abfrage_anzahl": 8})
    assert _start(client)["anzahl"] == 8


def test_time_never_counts_and_the_quiz_works_after_the_limit(env):
    client, _, app = env
    p = app.state.kontext.kinder.standard()
    p.wiederholung.buch_aufnehmen("dog", "Hund")
    d = _start(client)
    app.state.kontext.abfragen.hole(d["id"], 0).last_tick -= 20
    _antwort(client, d, "dog")
    assert p.usage.seconds_today() == 0
    p.usage.add(60 * 60)  # the time for conversations is up
    assert client.post("/api/start", json={}).status_code == 403
    assert client.post("/api/abfrage/start", json={}).status_code == 200


def test_speech_only_of_the_round(env):
    client, _, app = env
    app.state.kontext.kinder.standard().wiederholung.buch_aufnehmen("dog", "Hund")
    d = _start(client)
    assert client.get("/api/abfrage/ton", params={"id": d["id"], "was": "antwort"}).status_code == 404  # none yet
    assert client.get("/api/abfrage/ton", params={"id": d["id"], "was": "etwas"}).status_code == 404
    assert client.get("/api/abfrage/ton", params={"id": "x", "was": "frage"}).status_code == 404
    client.get("/api/abfrage/ton", params={"id": d["id"], "was": "einleitung"})
    assert app.state.kontext.speech.spoken[-1] == ("de", abfrage.EINLEITUNG)


def test_due_words_come_first_when_not_all_fit():
    woerter = [{"en": f"w{i}", "de": f"d{i}"} for i in range(40)]
    zuerst = [f"w{i}" for i in range(30, 40)]
    fragen = {f["en"] for f in runde(woerter, set(), 8, random.Random(1), zuerst=zuerst)}
    assert len(fragen) == 8 and set(zuerst[:6]) <= fragen  # three of four places for the most urgent words
    # a small list still gives every word its turn
    assert {f["en"] for f in runde(woerter[:5], set(), 8, random.Random(1), zuerst=["w0"])} == {f"w{i}" for i in range(5)}


def test_every_word_of_the_figures_sentences_has_a_meaning():
    import re

    from emily.abfrage import ENDE, GLOSSAR, SAETZE
    saetze = [s.replace("{w}", "") for liste in SAETZE.values() for s in liste] + [ENDE]
    woerter = {w.lower() for s in saetze for w in re.findall(r"[A-Za-z][A-Za-z']*[A-Za-z]", s)}
    assert woerter <= set(GLOSSAR), woerter - set(GLOSSAR)


def test_a_tapped_word_goes_into_the_vokabelbuch(env):
    client, fake, app = env
    kind = app.state.kontext.kinder.standard()
    kind.lernstoff.save({"vokabeln": [{"en": "rubber", "de": "Radiergummi"}, {"en": "dog", "de": "Hund"}],
                         "themen": [], "grammatik": []})
    d = _start(client)
    offen = {"Radiergummi": "rubber", "Hund": "dog"}[d["frage"]["de"]]
    merken = lambda en: client.post("/api/abfrage/merken", params={"id": d["id"]}, json={"en": en})  # noqa: E731
    assert merken(offen).status_code == 404  # the open question gives nothing away
    client.post("/api/abfrage/text", params={"id": d["id"]}, json={"weiss_nicht": True})
    assert merken("Try").json() == {"en": "try", "de": "Versuch; versuchen", "neu": True}
    assert merken("try").json()["neu"] is False
    assert merken(offen).json()["neu"] is True
    assert client.get("/api/vokabel/ton", params={"en": "try"}).status_code == 200  # read out once
    assert app.state.kontext.speech.spoken[-1][1] == "try"
    assert merken("elephant").status_code == 404
    buch = {w["en"]: w["de"] for w in kind.wiederholung.buch()["ueben"]}
    assert buch == {"try": "Versuch; versuchen", offen: {"rubber": "Radiergummi", "dog": "Hund"}[offen]}
    assert client.post("/api/abfrage/merken", params={"id": "vorbei"}, json={"en": "try"}).status_code == 404
    assert not fake.calls


def test_new_school_words_take_the_free_places_in_their_order():
    woerter = [{"en": f"w{i}", "de": f"W{i}"} for i in range(200)]
    schule = [f"w{i}" for i in range(150, 200)]
    fragen = abfrage.runde(woerter, set(), 20, random.Random(3), zuerst=[], schule=schule)
    assert {f["en"] for f in fragen} == set(schule[:20])
    faellig = [f"w{i}" for i in range(40)]
    fragen = {f["en"] for f in abfrage.runde(woerter, set(), 20, random.Random(3), zuerst=faellig, schule=schule)}
    assert fragen == set(faellig[:15]) | set(schule[:5])  # due words still get three of four places
    fragen = {f["en"] for f in abfrage.runde(woerter, set(), 20, random.Random(3), zuerst=[], schule=schule[:4])}
    assert set(schule[:4]) < fragen and len(fragen) == 20  # a short list leaves the rest to chance


def test_quiz_asks_new_school_words_before_course_words(env):
    client, _, app = env
    p = app.state.kontext.kinder.standard()
    p.lehrplan.setze(True, "gymnasium", 7, 1)
    p.lernstoff.save({"vokabeln": [{"en": f"school{i}", "de": f"Schule{i}"} for i in range(60)], "themen": [],
                      "grammatik": []})
    p.wiederholung.ergebnis("vokabel", "school0", "richtig")  # known already: no new word, due in two days
    d = _start(client)
    assert d["anzahl"] == 20
    runde = app.state.kontext.abfragen.hole(d["id"], app.state.kontext.uhr.jetzt())
    assert {f["en"] for f in runde.fragen} == {f"school{i}" for i in range(1, 21)}
