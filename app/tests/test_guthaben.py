"""An empty credit balance is recognised and shown to the parents, never to the child."""
import json

import anthropic
import httpx2
import pytest

from emily.llm import AnthropicLLM

from .conftest import eltern, start

LEER = "Your credit balance is too low to access the Anthropic API. Please go to Plans & Billing to upgrade or purchase credits."
GUT = {"id": "msg_1", "type": "message", "role": "assistant", "model": "claude-haiku-5-5", "stop_reason": "end_turn",
       "stop_sequence": None, "content": [{"type": "text", "text": "EN: Hello! What did you do today?"}],
       "usage": {"input_tokens": 1, "output_tokens": 1}}


def fehler(typ, text, code=None):
    return {"type": "error", "error": {"type": typ, "message": text, **({"details": {"error_code": code}} if code else {})}}


def client_mit(app, antworten):
    """The real client with a fake network: nothing reaches the Claude API."""
    def netz(_request):
        status, inhalt = antworten[0] if len(antworten) == 1 else antworten.pop(0)
        return httpx2.Response(status, content=json.dumps(inhalt), headers={"content-type": "application/json"})
    llm = AnthropicLLM(app.state.kontext.settings, api_key="test")
    llm.client = anthropic.AsyncAnthropic(api_key="test", max_retries=0,
                                          http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(netz)))
    app.state.kontext.llm = llm
    return llm


@pytest.mark.parametrize("status, inhalt, erwartet", [
    (400, fehler("invalid_request_error", LEER), "guthaben"),
    (402, fehler("billing_error", "Payment problem"), "guthaben"),
    (429, fehler("rate_limit_error", "You have reached your API usage limits: ...", "enforced_spend_limit_reached"), "limit"),
    (400, fehler("invalid_request_error", "You have reached your specified API usage limits."), "limit"),
    (429, fehler("rate_limit_error", "Too many requests"), None),
    (400, fehler("invalid_request_error", "max_tokens is too large"), None),
    (529, fehler("overloaded_error", "Overloaded"), None),
    (500, "kaputt", None),
])
def test_billing_errors_are_told_apart(env, status, inhalt, erwartet):
    client, _, app = env
    client_mit(app, [(status, inhalt)])
    seite = start(client).text
    assert "Guthaben" not in seite and "credit" not in seite and "Verbindung" in seite  # the child
    eltern(client)
    assert client.get("/api/eltern/apikey").json()["stoerung"] == erwartet


def test_the_note_goes_away_with_the_next_answer(env):
    client, _, app = env
    llm = client_mit(app, [(400, fehler("invalid_request_error", LEER)), (529, fehler("overloaded_error", "x")), (200, GUT)])
    start(client)
    assert llm.stoerung == "guthaben"
    start(client)
    assert llm.stoerung == "guthaben"  # another error says nothing about the balance
    start(client)
    assert llm.stoerung is None


def test_worksheet_names_the_reason(env):
    client, _, app = env
    client_mit(app, [(400, fehler("invalid_request_error", LEER))])
    eltern(client)
    r = client.post("/api/eltern/arbeitsblatt", content=b"\xff\xd8\xff" + b"0" * 50, headers={"content-type": "image/jpeg"})
    assert r.status_code == 502 and "Guthaben ist aufgebraucht" in r.json()["fehler"]
