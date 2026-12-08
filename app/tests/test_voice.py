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
    r = say(client, data=b"0" * (2 * 1024 * 1024 + 1))
    assert r.status_code == 413
    assert app.state.kontext.speech.heard == []


def test_audio_over_30s_rejected(env):
    client, fake, app = env
    start(client)
    n = len(fake.calls)
    app.state.kontext.speech.error = "dauer"
    assert say(client).status_code == 413
    app.state.kontext.speech.error = None
    app.state.kontext.speech.seconds = 31.0
    assert say(client).status_code == 413
    assert len(fake.calls) == n


def test_audio_only_on_voice_endpoint(env):
    client, _, _ = env
    start(client)
    assert say(client, headers={"content-type": "application/json"}).status_code == 415
    assert say(client, headers={"content-type": "image/png"}).status_code == 415
    assert client.post("/api/chat", content=b"x", headers=WEBM).status_code == 415


def test_transcript_length_limit(env):
    client, fake, app = env
    start(client)
    n = len(fake.calls)
    app.state.kontext.speech.transcript = "a" * 301
    assert say(client).status_code == 422
    assert len(fake.calls) == n  # rejected, not truncated and sent
    app.state.kontext.speech.transcript = "a" * 300
    assert say(client).status_code == 200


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
