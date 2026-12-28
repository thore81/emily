import os
import sys
from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("EMILY_DATA_DIR", str(Path(__file__).resolve().parent / ".tmpdata"))

from emily.config import load_settings  # noqa: E402
from emily.llm import LLMResult  # noqa: E402
from emily.main import create_app  # noqa: E402
from emily.speech import SpeechError, Transcript  # noqa: E402

FAKE_KEY = "sk-ant-api03-TESTKEY-should-never-leak"
PIN = "4711"
PIN_HASH = __import__("emily.pin", fromlist=["hash_pin"]).hash_pin(PIN)


class FakeLLM:
    def __init__(self):
        self.replies: list[str] = []
        self.stop_reason = "end_turn"
        self.calls: list[tuple[list, list]] = []
        self.max_tokens_calls: list = []
        self.analyse_result: dict = {}
        self.finished: list = []
        self.lernstand_result: dict = {}
        self.images: list[bytes] = []
        self.blatt_result: dict = {}
        self.blatt_calls: list[str] = []
        self.struktur: dict[str, dict] = {}  # answers of the small tasks by kind ("korrektur", "einschaetzung")
        self.struktur_calls: list[tuple[str, str]] = []

    async def baustein_blatt(self, auftrag):
        self.blatt_calls.append(auftrag)
        return self.blatt_result

    async def strukturiert(self, system, auftrag, schema, max_tokens, art):
        self.struktur_calls.append((art, auftrag))
        return self.struktur.get(art, {})

    async def finish_session(self, system, messages):
        self.finished.append((system, messages))
        return self.lernstand_result

    async def analyse_image(self, image, media_type, klasse=5):
        self.images.append(image)
        return self.analyse_result

    async def complete(self, system, messages, max_tokens=None):
        self.max_tokens_calls.append(max_tokens)
        self.calls.append((system, messages))
        text = self.replies.pop(0) if self.replies else "EN: Hello! I'm Emily."
        return LLMResult(text=text, stop_reason=self.stop_reason, api_ms=5)


class FakeSpeech:
    def __init__(self):
        self.transcript = "Hello Emily"
        self.seconds = 2.0
        self.error: str | None = None
        self.laut: tuple[float, float] | None = None  # check of the sounds (STT_LAUTE)
        self.schrift = {"council": ["kˈaʊnsəl", "kˈaʊnsəl"]}  # sounds from the tts service
        self.heard: list[bytes] = []
        self.spoken: list[tuple[str, str]] = []
        self.auswahl: list[str] | None = ["base", "small"]

    async def transcribe(self, audio, content_type, modell=None, kontext="", sprache="", laute=None):
        self.laute = laute
        self.kontext = kontext
        self.sprache = sprache
        self.heard.append(audio)
        self.modell = modell
        if self.error:
            raise SpeechError(self.error)
        return Transcript(self.transcript, "en", self.seconds, 7, self.laut if laute else None)

    async def lautschrift(self, wort):
        return self.schrift.get(wort, [])

    async def stt_auswahl(self):
        return self.auswahl

    async def speak(self, lang, text, stimme="w"):
        self.spoken.append((lang, text))
        self.stimme = stimme
        return b"RIFF....WAVE"


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", FAKE_KEY)
    settings = replace(load_settings(), data_dir=tmp_path, min_seconds_between_messages=0.0, pin_hash=PIN_HASH,
                       version_file=tmp_path / "version.json")  # never the file of a local build
    fake = FakeLLM()
    app = create_app(settings, llm=fake, speech=FakeSpeech())
    with TestClient(app) as client:
        yield client, fake, app


def start(client):
    r = client.post("/api/start", json={})
    assert r.status_code == 200
    return r


def eltern(client):
    r = client.post("/api/eltern/login", json={"pin": PIN})
    assert r.status_code == 200
    return r
