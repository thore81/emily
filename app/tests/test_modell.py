"""Conversation model chosen in the parents' area: per-model request parameters and the setting."""
from emily.llm import AnthropicLLM, modell_params

from .conftest import eltern

EINST = {"tageslimit_min": 15, "untertitel_standard": True, "ortsliste": [], "sperrliste": []}


def test_parameters_per_model():
    assert modell_params("claude-haiku-5-5", 200, True) == {
        "model": "claude-haiku-5-5", "max_tokens": 200, "thinking": {"type": "disabled"}}
    # Sonnet 5.5 rejects "disabled" with a 400
    assert modell_params("claude-sonnet-5-5", 200, True)["thinking"] == {"type": "between_tools"}
    # Opus 5.5 always thinks: no thinking parameter, extra room so the answer is not cut off
    p = modell_params("claude-opus-5-5", 200, True)
    assert "thinking" not in p and p["max_tokens"] > 2000
    assert "thinking" not in modell_params("claude-haiku-5-5", 200, False)


def test_choice_overrides_env_model_only_with_known_models(env):
    _, _, app = env
    s = app.state.kontext.settings
    wahl = {"m": None}
    llm = AnthropicLLM(s, api_key="test", wahl=lambda: wahl["m"])
    assert llm.modell() == s.model
    wahl["m"] = "claude-sonnet-5-5"
    assert llm.modell() == "claude-sonnet-5-5"
    wahl["m"] = "claude-irgendwas"
    assert llm.modell() == s.model


def test_parents_save_and_see_the_model(env):
    client, _, app = env
    eltern(client)
    r = client.post("/api/eltern/einstellungen", json={**EINST, "modell": "claude-opus-5-5"})
    assert r.status_code == 200 and app.state.kontext.config.get()["modell"] == "claude-opus-5-5"
    e = client.get("/api/eltern/uebersicht").json()["einstellungen"]
    assert e["modell"] == "claude-opus-5-5" and e["modell_standard"] == app.state.kontext.settings.model
    assert client.post("/api/eltern/einstellungen", json={**EINST, "modell": "gpt-5"}).status_code == 422
    client.post("/api/eltern/einstellungen", json={**EINST, "modell": None})
    assert app.state.kontext.config.get()["modell"] is None
