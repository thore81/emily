"""Two built-in characters: Emily (default, girl, female voice) and Aaron (boy, male voice)."""
import re
from pathlib import Path

from emily.store import VORLAGEN

from .conftest import eltern, start

STATIC = Path(__file__).resolve().parent.parent / "static"
BILDER = STATIC / "bilder"
LOGO = "static/bilder/marke_logo_emily.svg"


def test_emily_is_default_with_female_voice(env):
    client, fake, app = env
    st = client.get("/api/status").json()
    assert st["name"] == "Emily" and st["geschlecht"] == "maedchen"
    fake.replies = ["EN: Hi!"]
    r = start(client).json()
    assert client.get(f"/api/ton/{r['ton']}/0").status_code == 200
    assert app.state.kontext.speech.stimme == "w"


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
    blocks = app.state.kontext.prompt.system_blocks(modus="NORMAL", ortsliste=[], lernstand=None, restminuten=10,
                                            charakter=app.state.kontext.kinder.standard().charakter.get())
    text = " ".join(b["text"] for b in blocks)
    assert "kein echter Junge" in text and "Aaron" in text
    # Male voice.
    fake.replies = ["EN: Hi, I'm Aaron!"]
    r = start(client).json()
    assert client.get(f"/api/ton/{r['ton']}/0").status_code == 200
    assert app.state.kontext.speech.stimme == "m"

    assert client.post("/api/eltern/charakter/standard", json={"vorlage": "emily"}).json()["name"] == "Emily"
    assert not (app.state.kontext.kinder.standard().ordner / "charakter.json").exists()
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
    assert (BILDER / "figur_portrait_emily.svg").exists() and (BILDER / "figur_portrait_aaron.svg").exists()


def test_all_pictures_lie_in_one_folder_with_speaking_names():
    """<Kategorie>_<Typ>_<Variante>.svg (CLAUDE.md, Konventionen)."""
    for bild in STATIC.rglob("*.svg"):
        assert bild.parent == BILDER, bild
        assert re.fullmatch(r"(avatar|figur|karte|kleidung|marke)_[a-z]+_[a-z0-9-]+\.svg", bild.name), bild.name


def test_every_page_carries_the_logo_and_the_child_page_starts_neutral():
    assert (BILDER / "marke_logo_emily.svg").exists()
    for seite in ("index", "eltern", "regeln", "didaktik", "impressum"):
        html = (STATIC / f"{seite}.html").read_text(encoding="utf-8")
        assert f'<link rel="icon" href="{LOGO}"' in html and f'src="{LOGO}"' in html
    kopf = (STATIC / "index.html").read_text(encoding="utf-8").split("</header>")[0]
    assert "figur_portrait" not in kopf and "EMILY ist eine KI" in kopf  # no figure before a child is chosen


def test_reset_to_start_with_and_without_history(env):
    client, _, app = env
    eltern(client)
    client.post("/api/eltern/charakter/standard", json={"vorlage": "aaron"})
    app.state.kontext.kinder.standard().lernstand.save({"version": 4, "aktuelle_stufe": "S3", "sitzungen": [], "wortschatz_wiederholen": ["goal"],
                              "wiederkehrende_fehler": [], "stufenwechsel": []})
    # Figure only: the history stays.
    r = client.post("/api/eltern/figur/zuruecksetzen", json={"vorlage": "emily", "lernstand": False}).json()
    assert r["name"] == "Emily" and not r["lernstand_geloescht"]
    assert app.state.kontext.kinder.standard().lernstand.get()["aktuelle_stufe"] == "S3"
    # Export, reset with history, import again.
    export = client.get("/api/eltern/lernstand/export").content
    r = client.post("/api/eltern/figur/zuruecksetzen", json={"vorlage": "aaron", "lernstand": True}).json()
    assert r["name"] == "Aaron" and app.state.kontext.kinder.standard().lernstand.get() is None
    r = client.post("/api/eltern/lernstand/import", content=export, headers={"content-type": "application/json"})
    assert r.status_code == 200 and r.json()["stufe"] == "S3"
    assert app.state.kontext.kinder.standard().lernstand.get()["wortschatz_wiederholen"] == ["goal"]


def test_lernstand_import_rejects_bad_files(env):
    client, _, app = env
    eltern(client)
    for body in (b"kein json", b"[1, 2]", b'{"aktuelle_stufe": "S9", "sitzungen": "x"}'):
        r = client.post("/api/eltern/lernstand/import", content=body, headers={"content-type": "application/json"})
        assert r.status_code == 422, body
    assert app.state.kontext.kinder.standard().lernstand.get() is None
    assert client.post("/api/eltern/figur/zuruecksetzen", json={"vorlage": "pirat"}).status_code == 422


def test_reset_and_import_need_the_pin(env):
    client, _, _ = env
    assert client.post("/api/eltern/figur/zuruecksetzen", json={"vorlage": "emily"}).status_code == 401
    assert client.post("/api/eltern/lernstand/import", content=b"{}", headers={"content-type": "application/json"}).status_code == 401
