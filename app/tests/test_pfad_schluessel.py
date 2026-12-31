"""<host>/emily on every host, and the Claude API key in the parents' area."""
import re
from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from emily import llm as llm_mod
from emily.config import load_settings
from emily.main import create_app, with_prefix

from .conftest import FakeLLM, FakeSpeech, eltern

STATIC = Path(__file__).resolve().parent.parent / "static"
KEY = "sk-ant-api03-" + "A" * 40 + "wxyz"


def _app(tmp_path, base_path="", llm=None):
    s = replace(load_settings(), data_dir=tmp_path, min_seconds_between_messages=0.0, pin_hash="",
                base_path=base_path)
    return create_app(s, llm=llm, speech=FakeSpeech())


# ---------- /emily ----------

def test_pages_use_only_relative_urls():
    for name in ("index.html", "eltern.html", "app.js", "eltern.js"):
        text = (STATIC / name).read_text(encoding="utf-8")
        assert not re.search(r"""["'`(]/(api|static|eltern)\b""", text), name


def test_served_under_emily_with_redirects(tmp_path):
    app = with_prefix(_app(tmp_path, "/emily", llm=FakeLLM()))
    with TestClient(app, follow_redirects=False) as client:
        for path in ("/", "/emily"):
            r = client.get(path)
            assert r.status_code == 302 and r.headers["location"] == "/emily/"
        assert client.get("/emily/").status_code == 200
        assert client.get("/emily/static/app.js").status_code == 200
        assert client.get("/emily/eltern").status_code == 200
        assert client.get("/healthz").status_code == 200
        assert client.get("/api/status").status_code == 404
        assert client.get("/static/app.js").status_code == 404
        # Cookies are scoped to the prefix.
        r = client.post("/emily/api/eltern/einrichten", json={"pin": "2468"})
        assert r.status_code == 200
        assert "Path=/emily/api/eltern" in r.headers["set-cookie"]
        assert client.get("/emily/api/eltern/uebersicht").status_code == 200
        r = client.post("/emily/api/start", json={})
        cookies = r.headers.get_list("set-cookie")
        assert any("Path=/emily/" in c and "Max-Age=0" not in c for c in cookies)
        # The old cookie with path "/" is removed, otherwise the browser sends it along and it wins.
        assert any("Path=/;" in c and "Max-Age=0" in c for c in cookies)


def test_addresses_from_env(tmp_path, monkeypatch):
    from emily.web.eltern.einstellungen import adressen
    monkeypatch.setenv("EMILY_HOST_IP", "192.0.2.5")
    monkeypatch.setenv("EMILY_HOST_NAMES", "emily.lan")
    monkeypatch.setenv("HTTPS_PORT", "443")
    assert adressen("/emily") == ["https://192.0.2.5/emily/", "https://emily.lan/emily/"]
    monkeypatch.setenv("HTTPS_PORT", "8443")
    assert adressen("/emily")[0] == "https://192.0.2.5:8443/emily/"


# ---------- API key ----------

@pytest.fixture
def key_client(tmp_path, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    app = _app(tmp_path)
    client = TestClient(app)
    client.__enter__()
    yield app, client, tmp_path
    client.__exit__(None, None, None)


def test_no_key_means_no_client(key_client):
    app, client, _ = key_client
    assert app.state.kontext.llm is None
    assert client.post("/api/eltern/einrichten", json={"pin": "2468"}).status_code == 200
    assert client.get("/api/eltern/apikey").json() == {"quelle": None, "ende": "", "bereit": False, "anbieter": "claude", "geprueft": True,
                                                    "openai": {"quelle": None, "ende": ""}, "stoerung": None}


def test_key_is_checked_stored_and_never_returned(key_client, monkeypatch):
    app, client, tmp_path = key_client
    assert client.post("/api/eltern/apikey", json={"key": KEY}).status_code == 401
    client.post("/api/eltern/einrichten", json={"pin": "2468"})

    async def abgelehnt(key, model):
        return "abgelehnt"
    monkeypatch.setattr(llm_mod, "check_api_key", abgelehnt)
    assert client.post("/api/eltern/apikey", json={"key": KEY}).status_code == 422
    assert not (tmp_path / "api_key").exists()
    assert client.post("/api/eltern/apikey", json={"key": "kein-schluessel"}).status_code == 422

    async def ok(key, model):
        return "ok"
    monkeypatch.setattr(llm_mod, "check_api_key", ok)
    r = client.post("/api/eltern/apikey", json={"key": KEY})
    assert r.status_code == 200
    assert r.json() == {"ok": True, "quelle": "elternbereich", "ende": "wxyz", "bereit": True, "anbieter": "claude", "geprueft": True,
                        "openai": {"quelle": None, "ende": ""}, "stoerung": None}
    assert KEY not in r.text
    assert (tmp_path / "api_key").read_text(encoding="utf-8") == KEY
    assert isinstance(app.state.kontext.llm, llm_mod.AnthropicLLM)
    # Not in the backup file, not in the overview.
    assert KEY not in client.get("/api/eltern/sicherung").text
    assert KEY not in client.get("/api/eltern/uebersicht").text
    # Remove: without a key in .env there is no client again.
    r = client.post("/api/eltern/apikey/loeschen", json={})
    assert r.json()["quelle"] is None and app.state.kontext.llm is None
    assert not (tmp_path / "api_key").exists()


def test_key_from_parents_area_wins_over_env(tmp_path, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-env-" + "B" * 30)
    (tmp_path / "api_key").write_text(KEY, encoding="utf-8")
    app = _app(tmp_path)
    with TestClient(app) as client:
        client.post("/api/eltern/einrichten", json={"pin": "2468"})
        assert client.get("/api/eltern/apikey").json()["quelle"] == "elternbereich"
        assert app.state.kontext.llm.client.api_key == KEY


def test_test_client_is_never_replaced(tmp_path, monkeypatch):
    fake = FakeLLM()

    async def ok(key, model):
        return "ok"
    monkeypatch.setattr(llm_mod, "check_api_key", ok)
    app = _app(tmp_path, llm=fake)
    with TestClient(app) as client:
        client.post("/api/eltern/einrichten", json={"pin": "2468"})
        assert client.post("/api/eltern/apikey", json={"key": KEY}).status_code == 200
        assert app.state.kontext.llm is fake


def test_only_claude_can_be_chosen_for_now(env, monkeypatch):
    """OpenAI and Ollama are prepared but switched off (llm.ANBIETER_FREI): no choice, no endpoints."""
    from emily.web.eltern.einstellungen import aktiver_anbieter

    client, _, app = env
    eltern(client)
    assert llm_mod.ANBIETER_FREI == ("claude",)
    e = client.get("/api/eltern/uebersicht").json()["einstellungen"]
    assert e["anbieter_frei"] == ["claude"] and e["anbieter_standard"] == "claude"
    einst = {"tageslimit_min": 15, "untertitel_standard": True, "ortsliste": [], "sperrliste": []}
    assert client.post("/api/eltern/einstellungen", json={**einst, "anbieter": "ollama"}).status_code == 422
    assert client.get("/api/eltern/sprachmodelle?anbieter=ollama").status_code == 404
    assert client.post("/api/eltern/openaikey", json={"key": "sk-" + "a" * 30}).status_code == 404
    # a choice from .env or an old backup is ignored: Claude stays
    k = app.state.kontext
    k.config.save({"anbieter": "openai"})
    monkeypatch.setattr(k, "settings", replace(k.settings, anbieter="ollama"))
    assert aktiver_anbieter(k) == "claude"
