"""The optional PIN of a child: set by the child, checked on every route, reset by the parents."""
from __future__ import annotations

from dataclasses import replace

import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from emily.config import load_settings
from emily.dienste.kinderzugang import GUELTIG_SEKUNDEN, MAX_FEHLER, SPERRE_SEKUNDEN
from emily.kontext import Uhr
from emily.main import create_app
from emily.web import router
from emily.web.sicherheit import AUDIO_PATHS

from .conftest import PIN_HASH, FakeLLM, FakeSpeech, eltern, start

# Child routes that work before a child is chosen. A new route belongs here only if it shows nothing of a child.
OFFEN = {"/api/status", "/api/kind", "/api/kind/abmelden", "/api/demo/ende", "/api/sitzung/ende",
         # the safety page for children: fixed text, open to everyone (without the PIN in the default figure's name)
         "/api/sicher"}


class TestUhr(Uhr):
    __test__ = False
    vor = 0.0

    def jetzt(self) -> float:
        return super().jetzt() + self.vor


@pytest.fixture
def fam(tmp_path):
    """Lena and Ben; Lena has the PIN 2580. The browser has nobody chosen."""
    s = replace(load_settings(), data_dir=tmp_path, min_seconds_between_messages=0.0, pin_hash=PIN_HASH)
    uhr = TestUhr(s)
    app = create_app(s, llm=FakeLLM(), speech=FakeSpeech(), uhr=uhr)
    k = app.state.kontext
    with TestClient(app) as client:
        lena = k.kinder.standard()
        k.kinder.umbenennen(lena.id, "Lena")
        ben = k.kinder.anlegen("Ben")
        waehle(client, lena.id)
        assert pin(client, None, "2580").status_code == 200
        client.cookies.clear()
        yield client, k, lena.id, ben.id, uhr


def waehle(client, pid, p=None):
    return client.post("/api/kind", json={"id": pid, "pin": p} if p else {"id": pid})


def pin(client, alt, neu):
    return client.post("/api/mein/pin", json={"alt": alt, "neu": neu})


def drin(client) -> bool:
    return client.get("/api/mein").status_code == 200


def _kinderrouten():
    def alle(r):
        for x in r.routes:
            if isinstance(x, APIRoute):
                yield x
            elif hasattr(x, "original_router"):
                yield from alle(x.original_router)
    return [(m, r.path) for r in alle(router) for m in r.methods
            if r.path.startswith("/api/") and not r.path.startswith("/api/eltern") and r.path not in OFFEN]


def test_without_the_pin_every_route_of_the_child_stays_closed(fam):
    client, _, lena, _, _ = fam
    client.cookies.set("emily_kind", lena)  # the id is no secret: /api/status shows it
    routen = _kinderrouten()
    assert len(routen) > 15
    for methode, pfad in routen:
        url = pfad.replace("{n}", "0").replace("{reply_id}", "1").replace("{satz}", "begruessung")
        audio = pfad in AUDIO_PATHS
        kopf = {"content-type": "audio/webm" if audio else "application/json"}
        r = client.request(methode, url, params={"en": "cat"}, headers=kopf, content=b"{}")
        assert r.status_code == 409 and r.json()["profilwahl"], (methode, pfad, r.status_code)
    st = client.get("/api/status").json()
    assert st["kind"] is None and st["verlauf"] == [] and st["woerter"] == []
    assert {x["name"]: x["pin"] for x in st["kinder"]} == {"Lena": True, "Ben": False}
    # The safety page for children stays open, but shows only the default figure, nothing of Lena's own
    sicher = client.get("/api/sicher")
    assert sicher.status_code == 200 and sicher.json()["name"] == "Emily"


def test_the_right_pin_opens_only_this_child(fam):
    client, _, lena, ben, _ = fam
    r = waehle(client, lena)
    assert r.status_code == 403 and r.json()["pin"] and not drin(client)
    assert waehle(client, lena, "0000").status_code == 403 and not drin(client)
    assert waehle(client, lena, "2580").status_code == 200
    assert client.get("/api/mein").json()["name"] == "Lena"
    assert waehle(client, ben).status_code == 200  # no PIN: as before
    assert client.get("/api/mein").json()["name"] == "Ben"
    assert waehle(client, lena).status_code == 403  # going back needs the PIN again
    assert client.get("/api/mein").json()["name"] == "Ben"


def test_leaving_the_area_asks_again_but_keeps_the_conversation(fam):
    client, _, lena, _, uhr = fam
    waehle(client, lena, "2580")
    start(client)
    assert client.post("/api/kind/abmelden", json={}).status_code == 200
    assert not drin(client) and client.get("/api/status").json()["verlauf"] == []
    waehle(client, lena, "2580")
    assert client.get("/api/status").json()["verlauf"]
    uhr.vor = GUELTIG_SEKUNDEN + 1  # a forgotten browser closes by itself
    assert not drin(client)


def test_changing_and_removing_needs_the_old_pin(fam):
    client, k, lena, _, _ = fam
    waehle(client, lena, "2580")
    for falsch in ("123", "12345", "abcd", "١٢٣٤", ""):
        assert pin(client, "2580", falsch).status_code == 422
    assert pin(client, None, "1111").status_code == 403
    assert pin(client, "9999", None).status_code == 403
    alt = dict(client.cookies)
    assert pin(client, "2580", "1357").status_code == 200 and drin(client)
    with TestClient(client.app) as anderes:  # another device that was open with the old PIN
        for name, wert in alt.items():
            anderes.cookies.set(name, wert)
        assert not drin(anderes)
    assert pin(client, "1357", None).json()["pin"] is False and drin(client)
    assert k.profil(lena).pin.hash() == "" and waehle(client, lena).status_code == 200


def test_five_wrong_tries_lock_only_this_child_for_a_while(fam):
    client, _, lena, ben, uhr = fam
    for i in range(MAX_FEHLER):
        assert waehle(client, lena, "0000").status_code == (429 if i == MAX_FEHLER - 1 else 403)
    assert waehle(client, lena, "2580").status_code == 429
    assert waehle(client, ben).status_code == 200
    uhr.vor = SPERRE_SEKUNDEN + 1
    assert waehle(client, lena, "2580").status_code == 200


def test_the_parents_reset_the_pin_and_never_see_it(fam):
    client, k, lena, _, _ = fam
    url = f"/api/eltern/kinder/{lena}/pin-zuruecksetzen"
    assert client.post(url, json={}).status_code == 401
    eltern(client)
    r = client.get("/api/eltern/kinder")
    assert r.json()["kinder"][0] == {"id": lena, "name": "Lena", "pin": True}
    for _ in range(MAX_FEHLER):
        waehle(client, lena, "0000")
    assert client.post(url, json={}).json()["kinder"][0]["pin"] is False
    assert waehle(client, lena).status_code == 200 and drin(client)  # the lock is gone, too
    assert client.post("/api/eltern/kinder/00000000/pin-zuruecksetzen", json={}).status_code == 404


def test_the_pin_is_stored_as_hash_only_and_not_in_backups(fam):
    client, k, lena, _, _ = fam
    text = (k.profil(lena).ordner / "pin.json").read_text(encoding="utf-8")
    assert "scrypt" in text and "2580" not in text.split(":")
    eltern(client)
    einzeln = client.get("/api/eltern/sicherung/kind", params={"kind": lena})
    familie = client.get("/api/eltern/sicherung")
    assert "scrypt" not in einzeln.text + familie.text
    # one child restored into its profile: the PIN stays. The whole family: new profiles without PIN.
    r = client.post("/api/eltern/sicherung/kind", params={"ziel": "ersetzen", "kind": lena}, json=einzeln.json())
    assert r.json()["kinder"][0]["pin"] is True and waehle(client, lena, "2580").status_code == 200
    r = client.post("/api/eltern/sicherung", json=familie.json())
    assert [x["pin"] for x in r.json()["kinder"]] == [False, False]


def test_the_demo_works_without_the_pin_and_leaves_nothing_open(fam):
    client, _, lena, _, _ = fam
    eltern(client)
    client.post("/api/eltern/demo", params={"kind": lena}, json={})
    start(client)
    assert pin(client, "2580", None).status_code == 403
    client.post("/api/demo/ende", json={})
    assert client.get("/api/status").json()["kind"] is None and not drin(client)


def test_an_only_child_can_have_a_pin(tmp_path):
    s = replace(load_settings(), data_dir=tmp_path, pin_hash=PIN_HASH)
    with TestClient(create_app(s, llm=FakeLLM(), speech=FakeSpeech())) as client:
        assert drin(client)
        assert pin(client, None, "2580").status_code == 200 and drin(client)
        client.cookies.clear()
        st = client.get("/api/status").json()
        assert st["kind"] is None and not drin(client)
        assert waehle(client, st["kinder"][0]["id"], "2580").status_code == 200 and drin(client)
