"""Milestone 5: HTTPS through Caddy. Cookies get the Secure flag only when the browser talks HTTPS."""
from .conftest import PIN

HTTPS = {"X-Forwarded-Proto": "https"}


def _cookie_headers(r):
    return [v for k, v in r.headers.multi_items() if k.lower() == "set-cookie"]


def test_child_cookie_plain_http_is_not_secure(env):
    client, _, _ = env
    r = client.post("/api/start", json={})
    cookies = _cookie_headers(r)
    assert cookies and all("secure" not in c.lower() for c in cookies)


def test_child_cookie_through_caddy_is_secure(env):
    client, _, _ = env
    r = client.post("/api/start", json={}, headers=HTTPS)
    cookies = _cookie_headers(r)
    assert cookies and all(c.endswith("; Secure") and "httponly" in c.lower() for c in cookies)


def test_parent_cookie_through_caddy_is_secure(env):
    client, _, _ = env
    r = client.post("/api/eltern/login", json={"pin": PIN}, headers=HTTPS)
    assert r.status_code == 200
    cookies = _cookie_headers(r)
    assert cookies and all("; Secure" in c and "samesite=strict" in c.lower() for c in cookies)


def test_security_headers_also_through_caddy(env):
    client, _, _ = env
    r = client.get("/", headers=HTTPS)
    assert "script-src 'self'" in r.headers["content-security-policy"]
    assert r.headers["permissions-policy"].startswith("microphone=(self)")
