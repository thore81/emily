"""„Mein Bereich“: the child chooses its own avatar."""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from fastapi.testclient import TestClient

from emily.config import load_settings
from emily.main import create_app
from emily.profile import AVATARE, avatar_bild

from .conftest import PIN_HASH, FakeLLM, FakeSpeech, eltern, start

BILDER = Path(__file__).resolve().parent.parent / "static" / "bilder"


def _app(tmp_path):
    s = replace(load_settings(), data_dir=tmp_path, min_seconds_between_messages=0.0, pin_hash=PIN_HASH)
    return create_app(s, llm=FakeLLM(), speech=FakeSpeech())


def _waehle(client, avatar):
    return client.post("/api/mein/avatar", json={"avatar": avatar})


def _avatare(client):
    return {x["name"]: x["avatar"] for x in client.get("/api/status").json()["kinder"]}


def test_every_avatar_has_its_picture():
    assert avatar_bild("ninja") == "avatar_manga_ninja.svg" and avatar_bild(None) is avatar_bild("hase") is None
    assert {f.name for f in BILDER.glob("avatar_*.svg") if "_vorn_" not in f.name} == {avatar_bild(a) for a in AVATARE}


def test_a_child_chooses_its_own_avatar(tmp_path):
    app = _app(tmp_path)
    k = app.state.kontext
    with TestClient(app) as client:
        lena = k.kinder.standard()
        assert client.get("/api/mein").json()["avatar"] is None  # nothing chosen: the first letter
        assert _waehle(client, "cyborg").json()["avatar"] == "cyborg"
        ben = k.kinder.anlegen("Ben")
        client.cookies.clear()
        assert client.get("/api/mein").status_code == 409  # nobody is chosen yet
        client.post("/api/kind", json={"id": ben.id})
        assert client.get("/api/mein").json()["name"] == "Ben"
        assert _waehle(client, "kitsune").status_code == 200
        assert _avatare(client) == {"Kind 1": "cyborg", "Ben": "kitsune"}
        for falsch in ("../emily", "einhorn", ""):
            assert _waehle(client, falsch).status_code == 422
        assert _avatare(client)["Ben"] == "kitsune"
        assert _waehle(client, None).json()["avatar"] is None  # back to the letter
        # the parents' form leaves the choice of the child alone
        eltern(client)
        r = client.post("/api/eltern/einstellungen", params={"kind": lena.id}, json={"tageslimit_min": 7})
        assert r.status_code == 200 and _avatare(client)["Kind 1"] == "cyborg"


def test_the_demo_does_not_change_the_child(tmp_path):
    app = _app(tmp_path)
    with TestClient(app) as client:
        eltern(client)
        assert client.post("/api/eltern/demo", json={}).status_code == 200
        start(client)
        assert client.get("/api/mein").status_code == 403
        assert _waehle(client, "cyborg").status_code == 403
        assert _avatare(client) == {"Kind 1": None}


def test_backups_keep_the_avatar(tmp_path):
    app = _app(tmp_path)
    with TestClient(app) as client:
        eltern(client)
        _waehle(client, "oni")
        familie = client.get("/api/eltern/sicherung").json()
        kind = client.get("/api/eltern/sicherung/kind").json()
        _waehle(client, "ninja")
        assert client.post("/api/eltern/sicherung", json=familie).status_code == 200
        assert _avatare(client) == {"Kind 1": "oni"}
        _waehle(client, "ninja")
        ziel = {"ziel": "ersetzen"}
        assert client.post("/api/eltern/sicherung/kind", params=ziel, json=kind).status_code == 200
        assert _avatare(client) == {"Kind 1": "oni"}
        # an older backup has no avatar (the child keeps its own), a newer one may know another picture
        del kind["kind"]["avatar"]
        assert client.post("/api/eltern/sicherung/kind", params=ziel, json=kind).status_code == 200
        assert _avatare(client) == {"Kind 1": "oni"}
        familie["kinder"][0]["avatar"] = "einhorn"
        assert client.post("/api/eltern/sicherung", json=familie).status_code == 200
        assert _avatare(client) == {"Kind 1": None}
