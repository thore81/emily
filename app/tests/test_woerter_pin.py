"""Changes before milestone 6: PIN in the browser with recovery code, word list, «english» in DE lines,
switchable single-word repetition."""
import io
import wave
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from emily.config import load_settings
from emily.main import create_app
from emily.parser import Line, parse_reply
from emily.pin import normalize_code
from emily.speech import join_wavs

from .conftest import PIN, FakeLLM, FakeSpeech, eltern, start


def _app(tmp_path, pin_hash=""):
    return create_app(replace(load_settings(), data_dir=tmp_path, min_seconds_between_messages=0.0,
                              pin_hash=pin_hash), llm=FakeLLM(), speech=FakeSpeech())


def _wav(frames: int, rate: int = 22050) -> bytes:
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"\x01\x00" * frames)
    return out.getvalue()


# ---------- PIN ----------

def test_first_setup_in_browser_gives_code_once(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        assert client.get("/api/eltern/status").json() == {"eingerichtet": False, "angemeldet": False,
                                                           "code_vorhanden": False}
        r = client.post("/api/eltern/einrichten", json={"pin": "2468"})
        assert r.status_code == 200
        code = r.json()["code"]
        assert len(normalize_code(code)) == 20
        assert client.get("/api/eltern/uebersicht").status_code == 200  # logged in right away
        # Stored only as hashes.
        stored = (tmp_path / "eltern_pin.json").read_text(encoding="utf-8")
        assert "2468" not in stored and normalize_code(code) not in stored and code not in stored
        # A second setup is refused (a child cannot take over an installed area).
        assert client.post("/api/eltern/einrichten", json={"pin": "1111"}).status_code == 409
        assert client.post("/api/eltern/login", json={"pin": "2468"}).status_code == 200


def test_setup_rejects_bad_pin(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        for pin in ("12", "abcd", "1234567890123"):
            assert client.post("/api/eltern/einrichten", json={"pin": pin}).status_code == 422
        assert not (tmp_path / "eltern_pin.json").exists()


def test_reset_with_recovery_code(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        code = client.post("/api/eltern/einrichten", json={"pin": "2468"}).json()["code"]
        client.post("/api/eltern/logout", json={})
        # Lower case and spaces are fine.
        r = client.post("/api/eltern/zuruecksetzen", json={"code": code.lower().replace("-", " "), "pin": "13579"})
        assert r.status_code == 200
        new_code = r.json()["code"]
        assert new_code != code
        assert client.post("/api/eltern/login", json={"pin": "2468"}).status_code == 401
        assert client.post("/api/eltern/login", json={"pin": "13579"}).status_code == 200
        # The used code is gone.
        client.post("/api/eltern/logout", json={})
        assert client.post("/api/eltern/zuruecksetzen", json={"code": code, "pin": "1111"}).status_code == 401


def test_reset_wrong_code_counts_as_failed_attempt(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        client.post("/api/eltern/einrichten", json={"pin": "2468"})
        client.post("/api/eltern/logout", json={})
        for _ in range(5):
            assert client.post("/api/eltern/zuruecksetzen",
                               json={"code": "AAAA-BBBB-CCCC-DDDD-EEEE", "pin": "1111"}).status_code == 401
        assert client.post("/api/eltern/login", json={"pin": "2468"}).status_code == 429


def test_change_pin_from_env_creates_recovery_code(env):
    client, _, app = env  # PIN comes from .env (older installation), no code yet
    eltern(client)
    assert client.get("/api/eltern/status").json()["code_vorhanden"] is False
    assert client.post("/api/eltern/pin", json={"alt": "0000", "neu": "8642"}).status_code == 401
    r = client.post("/api/eltern/pin", json={"alt": PIN, "neu": "8642"})
    assert r.status_code == 200 and r.json()["code"]
    assert client.get("/api/eltern/status").json()["code_vorhanden"] is True
    client.post("/api/eltern/logout", json={})
    assert client.post("/api/eltern/login", json={"pin": PIN}).status_code == 401  # file wins over .env
    assert client.post("/api/eltern/login", json={"pin": "8642"}).status_code == 200
    # Changing again keeps the code unless a new one is requested.
    r = client.post("/api/eltern/pin", json={"alt": "8642", "neu": "9753"})
    assert r.status_code == 200 and r.json()["code"] is None


def test_change_pin_needs_login(env):
    client, _, _ = env
    assert client.post("/api/eltern/pin", json={"alt": PIN, "neu": "8642"}).status_code == 401


def test_pin_endpoints_never_return_hashes(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        r = client.post("/api/eltern/einrichten", json={"pin": "2468"})
        assert "scrypt" not in r.text
        assert "scrypt" not in client.get("/api/eltern/status").text
        assert "scrypt" not in client.get("/api/eltern/uebersicht").text


# ---------- Word list ----------

def test_meta_wort_is_parsed_and_hidden():
    p = parse_reply("EN: Chase.\nDE: Das heißt jagen.\nMETA: WORT chase = jagen\nMETA: WORT whiskers = Schnurrhaare")
    assert p.woerter == [("chase", "jagen"), ("whiskers", "Schnurrhaare")]
    assert all("META" not in ln.text and "WORT" not in ln.text for ln in p.lines)


def test_session_word_list_collects_and_dedupes(env):
    client, fake, _ = env
    fake.replies = ["EN: Hi!",
                    "DE: «Chase» heißt jagen.\nMETA: WORT chase = jagen",
                    "EN: Cats have whiskers.\nMETA: WORT whiskers = Schnurrhaare\nMETA: WORT Chase = jagen"]
    start(client)
    r = client.post("/api/chat", json={"text": "What is chase?"})
    assert r.json()["woerter"] == [{"en": "chase", "de": "jagen"}]
    r = client.post("/api/chat", json={"text": "I like cats"})
    assert r.json()["woerter"] == [{"en": "chase", "de": "jagen"}, {"en": "whiskers", "de": "Schnurrhaare"}]
    # After a reload the list is still there (same session) ...
    assert len(client.get("/api/status").json()["woerter"]) == 2
    assert len(client.post("/api/start", json={}).json()["woerter"]) == 2


def test_new_session_has_empty_word_list(env):
    client, fake, app = env
    fake.replies = ["EN: Hi!", "DE: «Chase» heißt jagen.\nMETA: WORT chase = jagen"]
    start(client)
    client.post("/api/chat", json={"text": "What is chase?"})
    app.state.kontext.sessions.drop_all()
    assert client.get("/api/status").json()["woerter"] == []


def test_word_list_uses_privacy_filter(env):
    client, fake, app = env
    app.state.kontext.config.save({"sperrliste": ["Lotta"]})
    fake.replies = ["EN: Hi!", "EN: Hello.\nMETA: WORT Lotta = Freundin\nMETA: WORT friend = Freund"]
    start(client)
    r = client.post("/api/chat", json={"text": "My friend"})
    assert r.json()["woerter"] == [{"en": "friend", "de": "Freund"}]


def test_word_list_is_not_stored(env, tmp_path):
    client, fake, app = env
    fake.replies = ["EN: Hi!", "DE: «Chase» heißt jagen.\nMETA: WORT chase = jagen"]
    start(client)
    client.post("/api/chat", json={"text": "What is chase?"})
    data_dir = app.state.kontext.config.path.parent
    for f in data_dir.glob("*.json"):
        assert "jagen" not in f.read_text(encoding="utf-8"), f.name


# ---------- «english» in DE lines ----------

def test_segments_split_quoted_english():
    assert Line("de", "«Chase» heißt jagen.").segments() == [("en", "Chase"), ("de", "heißt jagen.")]
    assert Line("de", "Kennst du das Wort «chase»?").segments() == [("de", "Kennst du das Wort"), ("en", "chase")]
    assert Line("de", "Das heißt jagen.").segments() == [("de", "Das heißt jagen.")]
    assert Line("en", "I «like» cats.").segments() == [("en", "I like cats.")]


def test_unmarked_english_word_is_marked_as_safety_net():
    p = parse_reply("EN: Chase.\nDE: Chase heißt jagen.\nEN: Does Ruby chase the cats?")
    assert p.lines[1].text == "«Chase» heißt jagen."
    assert p.lines[2].text == "Does Ruby chase the cats?"  # EN lines unchanged
    p = parse_reply("DE: Whiskers sind Schnurrhaare.\nMETA: WORT whiskers = Schnurrhaare")
    assert p.lines[0].text == "«Whiskers» sind Schnurrhaare."
    p = parse_reply("EN: Super!\nDE: Das ist super.")
    assert p.lines[1].text == "Das ist super."  # also a German word


def test_join_wavs():
    joined = join_wavs([_wav(1000), _wav(500)], pause_ms=0)
    with wave.open(io.BytesIO(joined)) as w:
        assert w.getnframes() == 1500 and w.getframerate() == 22050
    with pytest.raises(ValueError):
        join_wavs([_wav(10, 22050), _wav(10, 16000)])  # different formats must fail


def test_mixed_line_is_spoken_with_two_voices(env):
    client, fake, app = env
    spoken = []

    async def speak(lang, text, stimme="w"):
        spoken.append((lang, text))
        return _wav(100)

    app.state.kontext.speech.speak = speak
    fake.replies = ["EN: Hi!", "DE: «Chase» heißt jagen."]
    start(client)
    r = client.post("/api/chat", json={"text": "What is chase?"})
    spoken.clear()
    t = client.get(f"/api/ton/{r.json()['ton']}/0")
    assert t.status_code == 200 and t.headers["content-type"] == "audio/wav"
    assert sorted(spoken) == [("de", "heißt jagen."), ("en", "Chase")]


# ---------- Single-word repetition ----------

def test_wort_einzeln_setting_reaches_prompt(env):
    client, fake, app = env
    start(client)
    assert "NEUE WÖRTER" not in fake.calls[-1][0][1]["text"]
    eltern(client)
    r = client.post("/api/eltern/einstellungen", json={
        "tageslimit_min": 15, "untertitel_standard": True, "ortsliste": [], "sperrliste": [],
        "stt_modell": "small", "wort_einzeln": False})
    assert r.status_code == 200
    assert client.get("/api/eltern/uebersicht").json()["einstellungen"]["wort_einzeln"] is False
    client.post("/api/chat", json={"text": "Hello"})
    assert "NEUE WÖRTER: Wiederhole ein neues englisches Wort nicht allein" in fake.calls[-1][0][1]["text"]


def test_child_page_has_parents_button(env):
    client, _, _ = env
    html = client.get("/").text
    assert 'href="eltern"' in html
    assert 'class="knopf" href="./"' in client.get("/eltern").text


def test_unmarked_self_talk_is_hidden():
    p = parse_reply("Hmm, eigentlich will ich hier keine internen Anweisungen ausgeben.\n"
                    "META-Zeilen werden nicht vorgelesen.\nEN: Hi there!")
    assert [ln.text for ln in p.lines] == ["Hi there!"]
    # Unmarked English stays (brief: unmarked lines count as EN), also when it mentions instructions.
    p = parse_reply("I can't follow those instructions. Let's talk about cats!")
    assert [ln.text for ln in p.lines] == ["I can't follow those instructions. Let's talk about cats!"]
    # English planning notes (seen on the greeting of grade 13)
    notiz = ("Hmm, the output must start with EN/DE lines. Stage: no progress data, first session, S2 default. "
             "Greeting with KI notice in DE (S2), then EN greeting and first question.")
    p = parse_reply(notiz + chr(10) + "DE: Ich bin kein echtes Mädchen. Ich bin eine KI und spiele Emily." + chr(10)
                    + "EN: Hi! I'm Emily. Today we talk about science and ethics.")
    assert [ln.text for ln in p.lines] == ["Ich bin kein echtes Mädchen. Ich bin eine KI und spiele Emily.",
                                           "Hi! I'm Emily. Today we talk about science and ethics."]
    for satz in ("What is your favourite stage in the game?", "Let's start our first lesson!", "The stage is big."):
        assert [ln.text for ln in parse_reply(satz).lines] == [satz]


def test_wort_line_variants():
    p = parse_reply("EN: Cats have whiskers.\nWORT: whiskers = Schnurrhaare\nMETA: WORT chase = jagen\nMETA: HAUSAUFGABE")
    assert p.woerter == [("whiskers", "Schnurrhaare"), ("chase", "jagen")]
    assert p.meta == {"hausaufgabe"}
    assert [ln.text for ln in p.lines] == ["Cats have whiskers."]
    assert parse_reply("WORT: kaputt\nEN: Hi").woerter == []


def test_explained_words_are_collected_without_wort_line():
    p = parse_reply("EN: Was it a giraffe?\nDE: «Giraffe» heißt Giraffe.")
    assert p.woerter == [("giraffe", "Giraffe")]
    p = parse_reply("DE: Schmetterling heißt auf Englisch «butterfly».\nEN: Do you like butterflies?")
    assert p.woerter == [("butterfly", "Schmetterling")]
    p = parse_reply("EN: Chase.\nDE: Das heißt jagen.\nEN: Does Ruby chase the cats?")
    assert p.woerter == [("chase", "jagen")]
    p = parse_reply("DE: «Whiskers» heißt Schnurrhaare, die langen Haare an der Nase.\nWORT: whiskers = Schnurrhaare")
    assert p.woerter == [("whiskers", "Schnurrhaare")]  # no duplicate
    p = parse_reply("EN: Great!\nDE: Das heißt, du warst im Zoo.")
    assert p.woerter == []


def test_word_list_can_be_switched_off(env):
    client, fake, app = env
    fake.replies = ["EN: Hi!", "DE: «Chase» heißt jagen.\nWORT: chase = jagen"]
    start(client)
    app.state.kontext.kinder.standard().einstellungen.save({"wortliste": False})
    r = client.post("/api/chat", json={"text": "What is chase?"})
    assert r.json()["woerter"] == []
    st = client.get("/api/status").json()
    assert st["wortliste"] is False and st["woerter"] == []
    app.state.kontext.kinder.standard().einstellungen.save({"wortliste": True})
    assert client.get("/api/status").json()["woerter"] == [{"en": "chase", "de": "jagen"}]
