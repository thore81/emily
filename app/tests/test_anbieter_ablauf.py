"""The whole backend with another provider: the real adapter against a simulated OpenAI-compatible server.

Conversation, Lernstand at the end of the session, worksheet per building block, worksheet photo, switching
providers in the parents' area. No real API is called.
"""
import json
import time
from dataclasses import replace

import httpx2
import pytest
from fastapi.testclient import TestClient

from emily import llm as llm_mod
from emily.config import load_settings
from emily.dienste.gespraech import FALLBACK_LINES
from emily.lernstand import END_SCHEMA_API
from emily.llm import AnthropicLLM, OpenAIKompatibelLLM
from emily.main import create_app

from .conftest import FAKE_KEY, PIN, PIN_HASH, FakeSpeech
from .test_m3 import JPEG
from .test_m4 import RESULT

BLATT = {"vokabeln": [{"en": "hello", "de": "hallo"}],
         "grammatik": [{"thema": "to be", "anleitung": "Setze ein.",
                        "saetze": [{"satz": "I ___ Ben.", "loesung": "am"}]}]}
ANALYSE = {"art": "vokabeln", "zusammenfassung": "Wörter zum Thema Schule.",
           "vokabeln": [{"en": "pencil", "de": "Bleistift"}], "themen": ["Schule"], "grammatik": []}


@pytest.fixture(autouse=True)
def alle_anbieter_frei(monkeypatch):
    """These tests cover the prepared providers: switch them on (main has only Claude, llm.ANBIETER_FREI)."""
    monkeypatch.setattr(llm_mod, "ANBIETER_FREI", llm_mod.ANBIETER)


class Server:
    """Answers like OpenAI or Ollama: JSON for structured requests, conversation lines otherwise."""

    def __init__(self):
        self.anfragen: list[tuple[httpx2.Request, dict]] = []
        self.antwort = "EN: Hello! I'm Emily. What's your name?\nDE: Hallo! Wie heißt du?"
        self.status = 200

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        body = json.loads(request.content)
        self.anfragen.append((request, body))
        if self.status != 200:
            return httpx2.Response(self.status, json={"error": {"message": "nope"}})
        fmt = body.get("response_format")
        if fmt:
            inhalt = json.dumps({"lernstand": RESULT, "blatt": BLATT, "analyse": ANALYSE}[fmt["json_schema"]["name"]])
        else:
            inhalt = self.antwort
        return httpx2.Response(200, json={"model": body["model"], "choices": [
            {"message": {"role": "assistant", "content": inhalt}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 500, "completion_tokens": 20}})

    def letzte(self, art: str | None = None) -> dict:
        for _, body in reversed(self.anfragen):
            name = (body.get("response_format") or {}).get("json_schema", {}).get("name")
            if name == art:
                return body
        raise AssertionError(f"keine Anfrage {art}")


@pytest.fixture
def ablauf(tmp_path, monkeypatch):
    """The app as in production (client made by make_llm), provider Ollama from .env."""
    server = Server()
    original = OpenAIKompatibelLLM.__init__

    def mit_server(self, *args, **kwargs):
        kwargs["transport"] = httpx2.MockTransport(server)
        original(self, *args, **kwargs)

    monkeypatch.setattr(OpenAIKompatibelLLM, "__init__", mit_server)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    settings = replace(load_settings(), data_dir=tmp_path, min_seconds_between_messages=0.0, pin_hash=PIN_HASH,
                       version_file=tmp_path / "version.json", anbieter="ollama",
                       ollama_url="http://ollama.test:11434/v1", ollama_model="gemma3:12b")
    app = create_app(settings, llm=None, speech=FakeSpeech())
    with TestClient(app) as client:
        yield client, server, app


def warte(bedingung) -> None:
    for _ in range(100):
        if bedingung():
            return
        time.sleep(0.02)
    raise AssertionError("Zeit abgelaufen")


def test_conversation_and_lernstand_with_ollama(ablauf):
    client, server, app = ablauf
    k = app.state.kontext
    assert isinstance(k.llm, OpenAIKompatibelLLM) and k.llm.anbieter == "ollama"
    r = client.post("/api/start", json={})
    assert r.status_code == 200
    texte = [z["text"] for z in r.json()["verlauf"][0]["zeilen"]]
    assert "Hello! I'm Emily. What's your name?" in texte and "Hallo! Wie heißt du?" in texte
    req, body = server.anfragen[0]
    assert str(req.url) == "http://ollama.test:11434/v1/chat/completions" and "authorization" not in req.headers
    assert body["model"] == "gemma3:12b"
    # The whole system prompt arrives, with the figure and the safety rules (section 7).
    system = body["messages"][0]
    assert system["role"] == "system" and "Emily" in system["content"] and "# 7" in system["content"]
    assert "cache_control" not in json.dumps(body)

    server.antwort = "EN: Nice to meet you, Ben!\nEN: Do you like football?"
    r = client.post("/api/chat", json={"text": "My name is Ben."})
    assert r.status_code == 200
    assert [z["text"] for z in r.json()["zeilen"]] == ["Nice to meet you, Ben!", "Do you like football?"]
    letzte = server.anfragen[-1][1]["messages"]
    # History as plain text; the runtime hints only next to the child's current message.
    assert [m["role"] for m in letzte] == ["system", "user", "assistant", "user"]
    assert letzte[-1]["content"].startswith("My name is Ben.") and all(isinstance(m["content"], str) for m in letzte)

    for t in ["I like cats.", "Yes.", "I have a dog."]:
        assert client.post("/api/chat", json={"text": t}).status_code == 200
    client.post("/api/sitzung/ende", json={})
    p = k.kinder.standard()
    warte(lambda: p.lernstand.get() is not None)
    assert p.lernstand.get()["aktuelle_stufe"] == "S3"
    body = server.letzte("lernstand")
    assert body["response_format"]["json_schema"]["schema"] == END_SCHEMA_API


def test_parents_area_worksheet_and_photo_with_ollama(ablauf):
    client, server, app = ablauf
    assert client.post("/api/eltern/login", json={"pin": PIN}).status_code == 200
    r = client.get("/api/eltern/lehrplan/blatt", params={"klasse": 5, "baustein": 0})
    assert r.status_code == 200 and r.headers["content-type"] == "application/pdf"
    assert server.letzte("blatt")["messages"][0]["content"] == llm_mod.BLATT_SYSTEM
    r = client.post("/api/eltern/arbeitsblatt", content=JPEG, headers={"content-type": "image/jpeg"})
    assert r.status_code == 200 and r.json()["vokabeln"] == [{"en": "pencil", "de": "Bleistift"}]
    bild = server.letzte("analyse")["messages"][1]["content"][0]["image_url"]["url"]
    assert bild.startswith("data:image/jpeg;base64,")


def test_provider_errors_reach_the_child_as_the_usual_message(ablauf):
    client, server, app = ablauf
    server.status = 500
    r = client.post("/api/start", json={})
    assert r.status_code == 200
    assert "nope" not in r.text  # no details of the provider
    assert r.json()["verlauf"][0]["zeilen"] == [z.as_dict() for z in FALLBACK_LINES["error"]]


def test_switching_providers_in_the_parents_area(ablauf, monkeypatch):
    client, server, app = ablauf
    k = app.state.kontext
    assert client.post("/api/eltern/login", json={"pin": PIN}).status_code == 200
    einst = {"tageslimit_min": 15, "untertitel_standard": True, "ortsliste": [], "sperrliste": []}

    # OpenAI without a key: not ready, the status says so
    client.post("/api/eltern/einstellungen", json={**einst, "anbieter": "openai", "openai_modell": "gpt-5-mini"})
    assert k.llm is None
    assert client.get("/api/eltern/apikey").json()["bereit"] is False

    async def ok(key, url):
        return "ok"

    monkeypatch.setattr(llm_mod, "check_openai_key", ok)
    key = "sk-proj-" + "c" * 40
    assert client.post("/api/eltern/openaikey", json={"key": key}).status_code == 200
    assert isinstance(k.llm, OpenAIKompatibelLLM) and k.llm.anbieter == "openai"
    client.post("/api/start", json={})
    req, body = server.anfragen[-1]
    assert req.headers["authorization"] == f"Bearer {key}" and body["model"] == "gpt-5-mini"
    assert "max_completion_tokens" in body and "max_tokens" not in body

    # Back to Claude (the default): the Claude client, no request to the other server
    monkeypatch.setenv("ANTHROPIC_API_KEY", FAKE_KEY)
    vorher = len(server.anfragen)
    client.post("/api/eltern/einstellungen", json={**einst, "anbieter": "claude"})
    assert isinstance(k.llm, AnthropicLLM) and k.llm.modell() == k.settings.model
    assert len(server.anfragen) == vorher
