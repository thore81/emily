from emily.dienste.gespraech import ist_kurz, kuerze, verabschiedet_sich
from emily.stufen import ANTWORT, ANTWORT_MAX_SEKUNDEN, antwort_grenze

from .conftest import start

WEBM = {"content-type": "audio/webm;codecs=opus"}


def say(client, data=b"\x1aE\xdf\xa3fakewebm", headers=WEBM):
    return client.post("/api/sprache", content=data, headers=headers)


def test_voice_turn_and_speech(env):
    client, fake, app = env
    start(client)
    fake.replies = ["EN: Hi!\nDE: Hallo!\nMETA: MANIPULATION"]
    r = say(client)
    assert r.status_code == 200
    d = r.json()
    assert d["gesendet"] == "Hello Emily"
    assert [z["lang"] for z in d["zeilen"]] == ["en", "de"]
    for n in range(2):
        t = client.get(f"/api/ton/{d['ton']}/{n}")
        assert t.status_code == 200 and t.headers["content-type"] == "audio/wav"
    assert client.get(f"/api/ton/{d['ton']}/2").status_code == 404
    spoken = app.state.kontext.speech.spoken
    assert spoken == [("en", "Hi!"), ("de", "Hallo!")]
    assert not any("META" in t or "MANIPULATION" in t for _, t in spoken)  # META never read aloud


def test_speech_recognition_gets_emilys_last_english_line(env):
    """Context for Whisper (accented English): Emily's last English sentence, never her German lines."""
    client, fake, app = env
    start(client)
    fake.replies = ["EN: Nice! What did you do yesterday?\nDE: Hm, das ist eine schwere Frage."]
    say(client)
    say(client)
    kontext = app.state.kontext.speech.kontext
    assert kontext.startswith("Nice! What did you do yesterday?")
    assert "schwere" not in kontext


def test_old_reply_cannot_be_spoken(env):
    client, fake, _ = env
    first = start(client).json()["ton"]
    say(client)
    assert client.get(f"/api/ton/{first}/0").status_code == 404


def test_audio_over_2mb_rejected(env):
    client, _, app = env
    start(client)
    r = say(client, data=b"0" * (4 * 1024 * 1024 + 1))
    assert r.status_code == 413
    assert app.state.kontext.speech.heard == []


def test_long_answer_is_heard(env):
    client, fake, app = env
    start(client)
    app.state.kontext.speech.seconds = 100.0  # never refused for its length: the stt service cuts at its limit
    assert say(client).status_code == 200


def test_limits_follow_level_or_grade(env):
    client, _, app = env
    assert [client.get("/api/status").json()[x] for x in ("max_sekunden", "max_zeichen")] == [45, 600]
    dreizehn = {"aktiv": True, "klasse": 13, "schulform": "gymnasium"}
    assert antwort_grenze("S5", dreizehn) == (120, 1800)  # placed too low: the grade counts
    assert antwort_grenze("S8", None) == (120, 1800) and antwort_grenze("S5", None) == (90, 1200)
    assert antwort_grenze("S2", {**dreizehn, "aktiv": False}) == (45, 600)
    assert max(ANTWORT.values())[0] == ANTWORT_MAX_SEKUNDEN


def test_answer_begun_in_time_is_not_lost(env):
    client, _, app = env
    start(client)
    app.state.kontext.kinder.standard().usage.add(15 * 60 - 1)
    for sess in app.state.kontext.sessions.offen():
        sess.last_tick -= 40  # the child spoke for 40 seconds
    assert say(client).status_code == 200
    app.state.kontext.kinder.standard().usage.add(60)
    assert say(client).status_code == 403


def test_audio_only_on_voice_endpoint(env):
    client, _, _ = env
    start(client)
    assert say(client, headers={"content-type": "application/json"}).status_code == 415
    assert say(client, headers={"content-type": "image/png"}).status_code == 415
    assert client.post("/api/chat", content=b"x", headers=WEBM).status_code == 415


def test_too_long_answer_is_kept_up_to_the_last_sentence(env):
    client, _, app = env
    start(client)
    satz = "I like my school because my friends are there. "
    app.state.kontext.speech.transcript = satz * 30
    d = say(client).json()
    assert d["gekuerzt"] and d["gesendet"] == (satz * 19).strip()  # 19 whole sentences fit into 900 characters
    app.state.kontext.speech.transcript = satz * 15  # a fast speaker: more than the 600 typed characters
    assert not say(client).json()["gekuerzt"]


def test_shortening(env):
    k = env[2].state.kontext
    ohne, gekuerzt = kuerze(k, "word " * 200, 600)  # no full stop: at a whole word
    assert gekuerzt and ohne.endswith("word") and 590 < len(ohne) <= 600
    lang = "I went to the park. " * 40
    assert kuerze(k, lang + "Mein Papa schlägt mich", 600) == (lang + "Mein Papa schlägt mich", False)  # stays whole
    text, _ = kuerze(k, "x" * 580 + " call 0176 1234567 now " + "y" * 50, 600)
    assert "0176" not in text


def test_transcript_goes_through_privacy_filter(env):
    client, fake, app = env
    start(client)
    app.state.kontext.speech.transcript = "My phone number is 0176 1234567"
    say(client)
    assert "1234567" not in fake.calls[-1][1][-1]["content"]


def test_empty_transcript_is_not_sent(env):
    client, fake, app = env
    start(client)
    n = len(fake.calls)
    app.state.kontext.speech.transcript = "  "
    assert say(client).status_code == 422
    assert len(fake.calls) == n


def test_a_long_recording_counts_in_full(env):
    """While the child speaks the page sends no sign of life; an idle page still counts at most a minute."""
    client, _, app = env
    start(client)
    k = app.state.kontext
    sess = k.sessions.offen()[0]
    p = k.profil(sess.profil)
    for pause, gesprochen, zaehlt in ((130, 110.0, 130), (600, 2.0, 62), (10, 5.0, 10)):
        vorher = p.usage.seconds_today()
        sess.last_tick -= pause
        k.speech.seconds = gesprochen
        assert say(client).status_code == 200
        assert abs(p.usage.seconds_today() - vorher - zaehlt) < 3


def test_signals_of_short_answers_do_not_count_in_long_ones():
    lang = ("On the one hand students could get help at any time, on the other hand we stop thinking. I don't know how "
            "governments should react. At the end Winston says goodbye to his own thoughts, and that made me sad.")
    assert not ist_kurz(lang) and ist_kurz("I don't know what to say")
    assert not verabschiedet_sich(lang)
    assert verabschiedet_sich("Bye!") and verabschiedet_sich(lang + " But now I have to stop, bye Emily!")


def test_the_longest_typed_answer_fits_with_any_letters(env):
    client, _, app = env
    k = app.state.kontext
    start(client)
    k.profil(k.sessions.offen()[0].profil).lehrplan.setze(aktiv=True, schulform="gymnasium", klasse=13, baustein=0)
    assert client.post("/api/chat", json={"text": "’ä" * 900}).status_code == 200
