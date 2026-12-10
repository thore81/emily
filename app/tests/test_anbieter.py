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


@pytest.fixture(autouse=True)
def alle_anbieter_frei(monkeypatch):
    """These tests cover the prepared providers: switch them on (main has only Claude, llm.ANBIETER_FREI)."""
    monkeypatch.setattr(llm_mod, "ANBIETER_FREI", llm_mod.ANBIETER)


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
    assert e["openai_modell_standard"] == app.state.kontext.settings.openai_model and e["ollama_url_standard"]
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


def _modelle_transport(status: int, ids: list[str], gesehen: list | None = None) -> httpx2.MockTransport:
    def handler(request: httpx2.Request) -> httpx2.Response:
        if gesehen is not None:
            gesehen.append(request)
        return httpx2.Response(status, json={"object": "list", "data": [{"id": i} for i in ids]})
    return httpx2.MockTransport(handler)


def test_model_lists_of_the_providers():
    ids = ["gpt-5-mini", "gpt-5", "o4-mini", "gpt-4o-audio-preview", "text-embedding-3-small", "dall-e-3",
           "gpt-realtime", "whisper-1", "gpt-image-1"]
    gesehen: list = []
    openai = asyncio.run(llm_mod.liste_modelle("openai", "https://api.test/v1", "sk-x",
                                               transport=_modelle_transport(200, ids, gesehen)))
    assert openai == ["gpt-5", "gpt-5-mini", "o4-mini"]  # only chat models
    assert str(gesehen[0].url) == "https://api.test/v1/models" and gesehen[0].headers["authorization"] == "Bearer sk-x"
    ollama = asyncio.run(llm_mod.liste_modelle("ollama", "http://nas:11434/v1",
                                               transport=_modelle_transport(200, ["gemma3:12b", "llama3.2:3b", "x y"])))
    assert ollama == ["gemma3:12b", "llama3.2:3b"]  # names that are no valid model name are dropped
    assert asyncio.run(llm_mod.liste_modelle("openai", "https://api.test/v1", "sk-x",
                                             transport=_modelle_transport(401, []))) is None


def test_ollama_address():
    assert llm_mod.ollama_basis("http://nas:11434") == "http://nas:11434/v1"
    assert llm_mod.ollama_basis(" http://nas:11434/v1/ ") == "http://nas:11434/v1"
    import re
    for gut in ("http://host.docker.internal:11434", "http://192.168.0.5:11434/v1", "https://[::1]:11434"):
        assert re.match(llm_mod.OLLAMA_URL_RE, gut), gut
    for schlecht in ("ftp://nas", "http://nas:11434/?x=1", "javascript:alert(1)", "http://a b"):
        assert not re.match(llm_mod.OLLAMA_URL_RE, schlecht), schlecht


def test_parents_set_the_ollama_address_and_get_the_model_list(env, monkeypatch):
    client, _, app = env
    eltern(client)
    k = app.state.kontext
    r = client.post("/api/eltern/einstellungen", json={**EINST, "anbieter": "ollama", "ollama_url": "http://nas:11434"})
    assert r.status_code == 200 and k.config.get()["ollama_url"] == "http://nas:11434/v1"
    assert client.get("/api/eltern/uebersicht").json()["einstellungen"]["ollama_url"] == "http://nas:11434/v1"
    c = make_llm(k)
    assert isinstance(c, OpenAIKompatibelLLM) and c.url == "http://nas:11434/v1/chat/completions"
    assert client.post("/api/eltern/einstellungen", json={**EINST, "ollama_url": "file:///etc/passwd"}).status_code == 422

    abgefragt: list = []

    async def liste(anbieter, url, key=""):
        abgefragt.append((anbieter, url, key))
        return None if "aus" in url else ["gemma3:12b"]

    monkeypatch.setattr(llm_mod, "liste_modelle", liste)
    r = client.get("/api/eltern/sprachmodelle?anbieter=ollama").json()
    assert r == {"modelle": ["gemma3:12b"], "hinweis": None} and abgefragt[-1][1] == "http://nas:11434/v1"
    # a typed but not yet saved address is checked as it is; errors are real errors
    r = client.get("/api/eltern/sprachmodelle", params={"anbieter": "ollama", "url": "http://aus:11434"})
    assert r.status_code == 502 and "nicht erreichbar" in r.json()["fehler"]
    assert client.get("/api/eltern/sprachmodelle", params={"anbieter": "ollama", "url": "gopher://x"}).status_code == 422
    assert client.get("/api/eltern/sprachmodelle?anbieter=gemini").status_code == 422
    # OpenAI needs a key first, and the key never goes into the answer
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    r = client.get("/api/eltern/sprachmodelle?anbieter=openai")
    assert r.status_code == 409 and "Schlüssel" in r.json()["fehler"]
    k.openai_key.save("sk-" + "c" * 30)
    r = client.get("/api/eltern/sprachmodelle?anbieter=openai")
    assert r.status_code == 200 and abgefragt[-1] == ("openai", k.settings.openai_url, "sk-" + "c" * 30)
    assert "c" * 30 not in r.text
    # without the PIN there is no list
    client.cookies.clear()
    assert client.get("/api/eltern/sprachmodelle?anbieter=ollama").status_code == 401



def test_model_lists_are_limited_per_minute(env, monkeypatch):
    """Any address can be asked: at most MAX_MODELLABFRAGEN requests a minute (no scanning of the home network)."""
    from emily.web.eltern.einstellungen import MAX_MODELLABFRAGEN

    client, _, app = env
    eltern(client)

    async def liste(anbieter, url, key=""):
        return ["gemma3:12b"]

    monkeypatch.setattr(llm_mod, "liste_modelle", liste)
    for _ in range(MAX_MODELLABFRAGEN):
        assert client.get("/api/eltern/sprachmodelle?anbieter=ollama").status_code == 200
    assert client.get("/api/eltern/sprachmodelle?anbieter=ollama").status_code == 429
    app.state.kontext.eltern.modellabfragen = [t - 61 for t in app.state.kontext.eltern.modellabfragen]
    assert client.get("/api/eltern/sprachmodelle?anbieter=ollama").status_code == 200


def test_ollama_status_does_not_claim_ready(env):
    client, _, app = env
    eltern(client)
    assert client.get("/api/eltern/apikey").json()["geprueft"] is True  # Claude: checked through its key
    client.post("/api/eltern/einstellungen", json={**EINST, "anbieter": "ollama"})
    assert client.get("/api/eltern/apikey").json()["geprueft"] is False


def test_the_ollama_address_stays_with_the_installation(env):
    """Docker and Windows reach Ollama differently: the address is not in the backup and survives an import."""
    client, _, app = env
    eltern(client)
    client.post("/api/eltern/einstellungen", json={**EINST, "anbieter": "ollama", "ollama_url": "http://nas:11434"})
    sicherung = client.get("/api/eltern/sicherung").json()
    assert "ollama_url" not in sicherung["einstellungen"] and sicherung["einstellungen"]["anbieter"] == "ollama"
    app.state.kontext.config.save({"ollama_url": "http://localhost:11434/v1"})
    sicherung["einstellungen"]["ollama_url"] = "http://host.docker.internal:11434/v1"  # e.g. from a Docker install
    assert client.post("/api/eltern/sicherung", json=sicherung).status_code == 200
    assert app.state.kontext.config.get()["ollama_url"] == "http://localhost:11434/v1"


def test_openai_reasoning_models_think_little_and_others_get_no_setting(env):
    _, _, app = env
    s = app.state.kontext.settings
    llm, gesendet = client_mit(s, "openai", [antwort("EN: Hi!"), antwort("EN: Hi!")], wahl=lambda: "gpt-4o")
    asyncio.run(llm.complete(SYSTEM, [{"role": "user", "content": "Hello"}]))
    assert "reasoning_effort" not in json.loads(gesendet[0].content)
    llm.wahl = lambda: "gpt-5-mini"
    asyncio.run(llm.complete(SYSTEM, [{"role": "user", "content": "Hello"}]))
    assert json.loads(gesendet[1].content)["reasoning_effort"] == "low"
    # a model that rejects the setting: once more without it
    llm, gesendet = client_mit(s, "openai", [400, antwort("EN: Hi!")], wahl=lambda: "o9-neu")
    r = asyncio.run(llm.complete(SYSTEM, [{"role": "user", "content": "Hello"}]))
    assert r.text == "EN: Hi!" and "reasoning_effort" not in json.loads(gesendet[1].content)
    # Ollama never gets it
    llm, gesendet = client_mit(s, "ollama", [antwort("EN: Hi!")], wahl=lambda: "gpt-5-oss")
    asyncio.run(llm.complete(SYSTEM, [{"role": "user", "content": "Hello"}]))
    assert "reasoning_effort" not in json.loads(gesendet[0].content)


def test_the_old_client_is_closed_after_a_switch(env, monkeypatch):
    from emily.web.eltern import einstellungen as einst_mod

    _, _, app = env
    k = app.state.kontext
    geschlossen: list = []

    class Alt:
        async def aclose(self):
            geschlossen.append(True)

    monkeypatch.setattr(einst_mod, "SCHLIESSEN_NACH_S", 0)

    async def wechsel():
        k.llm, k.llm_managed = Alt(), True
        k.config.save({"anbieter": "ollama"})
        einst_mod.llm_neu(k)
        assert isinstance(k.llm, OpenAIKompatibelLLM)
        await asyncio.gather(*k.background)

    asyncio.run(wechsel())
    assert geschlossen == [True]
