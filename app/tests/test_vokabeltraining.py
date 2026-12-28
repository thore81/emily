"""Listen to one word of the Vokabelbuch and say it: speech output and recognition only, no Claude, no points."""
from emily.aussprache import DEUTSCH, FAST, GUT, NOCHMAL, VERSTANDEN, klingt_wie

WEBM = {"content-type": "audio/webm"}


def test_recognised_word_counts_small_slips_too():
    assert klingt_wie("Yesterday.", "yesterday")
    assert klingt_wie("I said grandma", "grandma")
    assert klingt_wie("color", "colour")
    assert klingt_wie("visit", "to visit")
    assert not klingt_wie("Yes, the day.", "yesterday")
    assert not klingt_wie("dog", "cat")
    assert not klingt_wie("", "cat")
    assert klingt_wie("hous", "house") and not klingt_wie("hat", "cat")


def test_saying_and_quiz_judge_alike():
    from emily.abfrage import bewerte
    for gehoert, wort in [("Dog.", "dog"), ("hous", "house"), ("doc", "dog"), ("Yes, the day.", "yesterday")]:
        assert klingt_wie(gehoert, wort) == (bewerte(gehoert, wort) != "falsch")


def test_listen_only_to_words_of_the_vokabelbuch(env):
    client, fake, app = env
    app.state.kontext.kinder.standard().wiederholung.buch_aufnehmen("yesterday", "gestern")
    r = client.get("/api/vokabel/ton", params={"en": "Yesterday"})
    assert r.status_code == 200 and r.headers["content-type"] == "audio/wav"
    assert app.state.kontext.speech.spoken[-1] == ("en", "yesterday")
    assert client.get("/api/vokabel/ton", params={"en": "Say something rude"}).status_code == 404
    assert len(app.state.kontext.speech.spoken) == 1


def test_say_a_word_gets_a_friendly_fixed_sentence(env):
    client, fake, app = env
    app.state.kontext.kinder.standard().wiederholung.buch_aufnehmen("yesterday", "gestern")
    vorher = app.state.kontext.kinder.standard().wiederholung.buch()
    app.state.kontext.speech.transcript = "Yesterday."
    r = client.post("/api/vokabel/sprechen", params={"en": "yesterday"}, content=b"x", headers=WEBM)
    assert r.status_code == 200 and r.json()["gut"]
    assert r.json()["satz"] == VERSTANDEN.format(wort="yesterday")  # nobody checked how it sounded
    assert app.state.kontext.speech.sprache == "en"  # one English word: no language detection
    assert app.state.kontext.speech.kontext == "Say the word: yesterday."
    app.state.kontext.speech.transcript = "Yes, the day."
    d = client.post("/api/vokabel/sprechen", params={"en": "yesterday"}, content=b"x", headers=WEBM).json()
    assert not d["gut"] and d["satz"] == NOCHMAL and d["gehoert"] == "Yes, the day."
    assert app.state.kontext.kinder.standard().wiederholung.buch() == vorher  # no points, the word's progress does not change
    assert not fake.calls  # Claude is not asked


def test_word_read_the_german_way_gets_one_tip(env):
    client, fake, app = env
    app.state.kontext.kinder.standard().wiederholung.buch_aufnehmen("knife", "Messer")
    speech = app.state.kontext.speech
    speech.transcript, speech.laut = "Knife.", (-6.0, -1.0)
    d = client.post("/api/vokabel/sprechen", params={"en": "knife"}, content=b"x", headers=WEBM).json()
    assert speech.laute == (["n aɪ f|v"], ["k n aɪ|iː f"])
    assert not d["gut"] and d["tipp"] and "Das k am Anfang hört man nicht." in d["satz"]
    speech.laut = None  # check switched off (default) or an older stt service
    d = client.post("/api/vokabel/sprechen", params={"en": "knife"}, content=b"x", headers=WEBM).json()
    assert d["gut"] and not d["tipp"] and d["satz"] == VERSTANDEN.format(wort="knife")
    assert not fake.calls


def test_other_words_are_checked_with_automatic_readings(env):
    client, _, app = env
    speech = app.state.kontext.speech
    for en, de in (("council", "Rat"), ("green card", "Aufenthaltserlaubnis")):
        app.state.kontext.kinder.standard().wiederholung.buch_aufnehmen(en, de)
    speech.transcript, speech.laut = "Council.", (-6.0, -1.0)

    def sag(en):
        return client.post("/api/vokabel/sprechen", params={"en": en}, content=b"x", headers=WEBM).json()
    d = sag("council")
    assert not d["gut"] and d["tipp"] and d["satz"] == FAST.format(tipp=DEUTSCH)
    speech.laut = (4.0, -1.0)
    assert sag("council")["satz"] == GUT
    speech.transcript = "Green card."
    assert sag("green card")["satz"] == VERSTANDEN.format(wort="green card") and speech.laute is None
    speech.schrift, speech.transcript = {}, "Council."  # speech output not ready or older: no check, no error
    assert sag("council")["satz"] == VERSTANDEN.format(wort="council") and speech.laute is None


def test_say_an_unknown_word_is_refused(env):
    client, _, app = env
    r = client.post("/api/vokabel/sprechen", params={"en": "dog"}, content=b"x", headers=WEBM)
    assert r.status_code == 404 and app.state.kontext.speech.heard == []
