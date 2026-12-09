"""Other language model providers (OpenAI, Ollama) next to Claude, the default. No real API is called."""
import asyncio
import json
from dataclasses import replace

import httpx2
import pytest

from emily import llm as llm_mod
from emily.llm import AnthropicLLM, LLMError, OpenAIKompatibelLLM
from emily.web.eltern.einstellungen import aktiver_anbieter, make_llm

from .conftest import eltern

EINST = {"tageslimit_min": 15, "untertitel_standard": True, "ortsliste": [], "sperrliste": []}
SYSTEM = [{"type": "text", "text": "Regeln", "cache_control": {"type": "ephemeral"}},
          {"type": "text", "text": "Lernstand"}]


def antwort(text: str, grund: str = "stop") -> dict:
    return {"model": "testmodell", "choices": [{"message": {"role": "assistant", "content": text},
                                                "finish_reason": grund}],
            "usage": {"prompt_tokens": 120, "completion_tokens": 9,
                      "prompt_tokens_details": {"cached_tokens": 100}}}


def client_mit(settings, anbieter: str, antworten: list, wahl=None):
    """Adapter whose requests land in `gesendet` and get the next of `antworten` (dict or status code)."""
    gesendet: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        gesendet.append(request)
        a = antworten.pop(0)
        return httpx2.Response(a, json={"error": "x"}) if isinstance(a, int) else httpx2.Response(200, json=a)

    llm = OpenAIKompatibelLLM(settings, anbieter, "http://modell.test/v1", "standard-modell",
                              api_key="sk-test" if anbieter == "openai" else "", wahl=wahl,
                              transport=httpx2.MockTransport(handler))
    return llm, gesendet


def test_conversation_through_the_openai_compatible_endpoint(env):
    _, _, app = env
    s = app.state.kontext.settings
    llm, gesendet = client_mit(s, "openai", [antwort("EN: Hi!\nDE: Hallo!")])
    r = asyncio.run(llm.complete(SYSTEM, [{"role": "user", "content": "Hello"}]))
    assert r.text == "EN: Hi!\nDE: Hallo!" and r.stop_reason == "end_turn"
    assert (r.input_tokens, r.output_tokens, r.cache_read_tokens) == (120, 9, 100)
    req = gesendet[0]
    assert str(req.url) == "http://modell.test/v1/chat/completions"
    assert req.headers["authorization"] == "Bearer sk-test"
    body = json.loads(req.content)
    # The system blocks become one system message; the cache markers are Claude-only.
    assert body["messages"][0] == {"role": "system", "content": "Regeln\n\nLernstand"}
    assert body["messages"][1] == {"role": "user", "content": "Hello"}
    assert body["model"] == "standard-modell" and body["max_completion_tokens"] > s.max_tokens
    assert "cache_control" not in req.content.decode()


def test_ollama_needs_no_key_and_hides_reasoning(env):
    _, _, app = env
    llm, gesendet = client_mit(app.state.kontext.settings, "ollama",
                               [antwort("<think>Das Kind ist neu …</think>\nEN: Hi!", "length")],
                               wahl=lambda: "qwen3:8b")
    r = asyncio.run(llm.complete(SYSTEM, [{"role": "user", "content": "Hello"}]))
    assert r.text == "EN: Hi!" and r.stop_reason == "max_tokens"
    assert "authorization" not in gesendet[0].headers
    body = json.loads(gesendet[0].content)
    assert body["model"] == "qwen3:8b" and "max_tokens" in body and "max_completion_tokens" not in body


def test_openai_refusal_is_a_refusal(env):
    _, _, app = env
    weigert = antwort("")
    weigert["choices"][0]["message"] = {"role": "assistant", "content": None, "refusal": "I can't help."}
    llm, _ = client_mit(app.state.kontext.settings, "openai", [weigert])
    r = asyncio.run(llm.complete(SYSTEM, [{"role": "user", "content": "Hello"}]))
    assert r.stop_reason == "refusal" and r.text == ""


def test_errors_carry_no_details(env):
    _, _, app = env
    llm, _ = client_mit(app.state.kontext.settings, "openai", [401])
    with pytest.raises(LLMError):
        asyncio.run(llm.complete(SYSTEM, [{"role": "user", "content": "Hello"}]))
    llm, _ = client_mit(app.state.kontext.settings, "openai", [{"kaputt": True}])
    with pytest.raises(LLMError):
        asyncio.run(llm.complete(SYSTEM, [{"role": "user", "content": "Hello"}]))


def test_structured_answers_use_the_json_schema(env):
    _, _, app = env
    s = app.state.kontext.settings
    llm, gesendet = client_mit(s, "ollama", [antwort('```json\n{"vokabeln": [], "grammatik": []}\n```')])
    assert asyncio.run(llm.baustein_blatt("Baustein 1")) == {"vokabeln": [], "grammatik": []}
    fmt = json.loads(gesendet[0].content)["response_format"]
    assert fmt["type"] == "json_schema" and fmt["json_schema"]["schema"] == llm_mod.BLATT_SCHEMA
    # A cut-off answer is not used
    llm, _ = client_mit(s, "ollama", [antwort('{"vokabeln": [', "length")])
    with pytest.raises(LLMError):
        asyncio.run(llm.baustein_blatt("Baustein 1"))


def test_worksheet_image_goes_as_data_url(env):
    _, _, app = env
    llm, gesendet = client_mit(app.state.kontext.settings, "openai", [antwort('{"vokabeln": []}')])
    assert asyncio.run(llm.analyse_image(b"\x89PNG", "image/png")) == {"vokabeln": []}
    inhalt = json.loads(gesendet[0].content)["messages"][1]["content"]
    assert inhalt[0]["image_url"]["url"].startswith("data:image/png;base64,")


def test_claude_is_the_default_provider(env, monkeypatch):
    _, _, app = env
    k = app.state.kontext
    assert aktiver_anbieter(k) == "claude" and isinstance(make_llm(k), AnthropicLLM)
    k.config.save({"anbieter": "unbekannt"})
    assert aktiver_anbieter(k) == "claude"
    # .env chooses another provider, the parents' choice wins
    k.settings = replace(k.settings, anbieter="ollama")
    assert aktiver_anbieter(k) == "ollama"
    k.config.save({"anbieter": "claude"})
    assert aktiver_anbieter(k) == "claude"


def test_make_llm_per_provider(env, monkeypatch):
    _, _, app = env
    k = app.state.kontext
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    k.config.save({"anbieter": "ollama", "ollama_modell": "gemma3:4b"})
    c = make_llm(k)
    assert isinstance(c, OpenAIKompatibelLLM) and c.anbieter == "ollama" and c.modell() == "gemma3:4b"
    k.config.save({"anbieter": "openai"})
    assert make_llm(k) is None  # no OpenAI key: Emily is not ready, like Claude without a key
    k.openai_key.save("sk-" + "a" * 30)
    c = make_llm(k)
    assert isinstance(c, OpenAIKompatibelLLM) and c.modell() == k.settings.openai_model


def test_parents_choose_provider_and_models(env):
    client, _, app = env
    eltern(client)
    r = client.post("/api/eltern/einstellungen",
                    json={**EINST, "anbieter": "ollama", "ollama_modell": "gemma3:12b", "openai_modell": None})
    assert r.status_code == 200
    e = client.get("/api/eltern/uebersicht").json()["einstellungen"]
    assert e["anbieter"] == "ollama" and e["ollama_modell"] == "gemma3:12b" and e["anbieter_standard"] == "claude"
    assert e["openai_modell_standard"] == app.state.kontext.settings.openai_model and e["ollama_url"]
    assert client.post("/api/eltern/einstellungen", json={**EINST, "anbieter": "gemini"}).status_code == 422
    assert client.post("/api/eltern/einstellungen",
                       json={**EINST, "ollama_modell": "rm -rf /; x"}).status_code == 422
    client.post("/api/eltern/einstellungen", json={**EINST, "anbieter": None})
    assert app.state.kontext.config.get()["anbieter"] is None
    # An injected test client is never replaced by a provider switch
    assert app.state.kontext.llm is not None and not isinstance(app.state.kontext.llm, OpenAIKompatibelLLM)


def test_openai_key_is_checked_stored_and_never_shown(env, monkeypatch):
    client, _, app = env
    eltern(client)
    key = "sk-proj-" + "b" * 40
    assert client.post("/api/eltern/openaikey", json={"key": "kein-schluessel"}).status_code == 422

    async def abgelehnt(k, url):
        return "abgelehnt"

    async def ok(k, url):
        return "ok"

    monkeypatch.setattr(llm_mod, "check_openai_key", abgelehnt)
    assert client.post("/api/eltern/openaikey", json={"key": key}).status_code == 422
    assert app.state.kontext.openai_key.get() == ""
    monkeypatch.setattr(llm_mod, "check_openai_key", ok)
    r = client.post("/api/eltern/openaikey", json={"key": key})
    assert r.status_code == 200 and app.state.kontext.openai_key.get() == key
    status = client.get("/api/eltern/apikey")
    assert status.json()["openai"] == {"quelle": "elternbereich", "ende": "bbbb"} and key not in status.text
    client.post("/api/eltern/openaikey/loeschen", json={})
    assert app.state.kontext.openai_key.get() == ""
    # Never in the backup
    client.post("/api/eltern/openaikey", json={"key": key})
    assert key not in client.get("/api/eltern/sicherung").text


def test_backup_keeps_the_provider(env):
    client, _, app = env
    eltern(client)
    client.post("/api/eltern/einstellungen", json={**EINST, "anbieter": "openai", "openai_modell": "gpt-5-mini"})
    data = client.get("/api/eltern/sicherung").json()
    assert data["einstellungen"]["anbieter"] == "openai"
    app.state.kontext.config.save({"anbieter": None, "openai_modell": None})
    r = client.post("/api/eltern/sicherung", content=json.dumps(data), headers={"Content-Type": "application/json"})
    assert r.status_code == 200
    assert app.state.kontext.config.get()["anbieter"] == "openai"
    # Older backups have no provider: Claude stays
    del data["einstellungen"]["anbieter"]
    client.post("/api/eltern/sicherung", content=json.dumps(data), headers={"Content-Type": "application/json"})
    assert app.state.kontext.config.get()["anbieter"] is None
