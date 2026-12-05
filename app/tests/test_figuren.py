"""Two built-in characters: Emily (default, girl, female voice) and Aaron (boy, male voice)."""
from pathlib import Path

from emily.store import VORLAGEN

from .conftest import eltern, start

STATIC = Path(__file__).resolve().parent.parent / "static"


def test_emily_is_default_with_female_voice(env):
    client, fake, app = env
    st = client.get("/api/status").json()
    assert st["name"] == "Emily" and st["geschlecht"] == "maedchen"
    fake.replies = ["EN: Hi!"]
    r = start(client).json()
    assert client.get(f"/api/ton/{r['ton']}/0").status_code == 200
    assert app.state.speech.stimme == "w"


def test_switch_to_aaron_and_back(env):
    client, fake, app = env
    eltern(client)
    data = client.get("/api/eltern/charakter").json()
    assert set(data["vorlagen"]) == {"emily", "aaron"}
    assert data["vorlagen"]["aaron"]["geschlecht"] == "junge"

    r = client.post("/api/eltern/charakter/standard", json={"vorlage": "aaron"})
    assert r.status_code == 200 and r.json()["name"] == "Aaron"
    st = client.get("/api/status").json()
    assert st["name"] == "Aaron" and st["geschlecht"] == "junge"
    # The prompt knows it is a boy.
    blocks = app.state.prompt.system_blocks(modus="NORMAL", ortsliste=[], lernstand=None, restminuten=10,
                                            charakter=app.state.charakter.get())
    text = " ".join(b["text"] for b in blocks)
    assert "kein echter Junge" in text and "Aaron" in text
    # Male voice.
    fake.replies = ["EN: Hi, I'm Aaron!"]
    r = start(client).json()
    assert client.get(f"/api/ton/{r['ton']}/0").status_code == 200
    assert app.state.speech.stimme == "m"

    assert client.post("/api/eltern/charakter/standard", json={"vorlage": "emily"}).json()["name"] == "Emily"
    assert not (app.state.settings.data_dir / "charakter.json").exists()
    assert client.post("/api/eltern/charakter/standard", json={"vorlage": "pirat"}).status_code == 422


def test_renaming_aaron_replaces_his_name_in_the_text(env):
    client, _, _ = env
    eltern(client)
    client.post("/api/eltern/charakter/standard", json={"vorlage": "aaron"})
    a = VORLAGEN["aaron"]
    r = client.post("/api/eltern/charakter", json={"name": "Ben", "geschlecht": "junge", "beschreibung": a["beschreibung"]})
    assert r.status_code == 200
    assert "Aaron" not in r.json()["beschreibung"] and "Ben wohnt" in r.json()["beschreibung"]


def test_pictures_exist():
    assert (STATIC / "emily.svg").exists() and (STATIC / "aaron.svg").exists()
