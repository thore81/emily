"""Child profiles: siblings practise separately, the parents look at one child at a time."""
import json
from dataclasses import replace

from fastapi.testclient import TestClient

from emily.config import load_settings
from emily.main import create_app
from emily.profile import MAX_PROFILE

from .conftest import PIN_HASH, FakeLLM, FakeSpeech, eltern, start


def _app(tmp_path):
    s = replace(load_settings(), data_dir=tmp_path, min_seconds_between_messages=0.0, pin_hash=PIN_HASH,
                version_file=tmp_path / "version.json")
    return create_app(s, llm=FakeLLM(), speech=FakeSpeech())


def test_data_before_profiles_moves_into_the_first_child(tmp_path):
    (tmp_path / "lernstoff.json").write_text(json.dumps(
        {"vokabeln": [{"en": "owl", "de": "Eule"}], "themen": [], "grammatik": []}), encoding="utf-8")
    (tmp_path / "nutzung.json").write_text(json.dumps({"2026-12-01": 120}), encoding="utf-8")
    (tmp_path / "einstellungen.json").write_text(json.dumps(
        {"tageslimit_min": 25, "wortliste": False, "sperrliste": ["Maxi"], "modell": "claude-sonnet-5-5"}),
        encoding="utf-8")
    (tmp_path / "charakter.json").write_text(json.dumps(
        {"name": "Nora", "geschlecht": "maedchen", "beschreibung": "Nora mag Katzen und wohnt am Wald."}),
        encoding="utf-8")
    app = _app(tmp_path)
    k = app.state.kontext
    [eintrag] = k.kinder.liste()
    p = k.kinder.standard()
    assert eintrag["name"] == "Kind 1" and p.ordner == tmp_path / "kinder" / p.id
    assert p.lernstoff.get()["vokabeln"] == [{"en": "owl", "de": "Eule"}]
    assert p.usage.all() == {"2026-12-01": 120}
    assert p.einstellungen.get()["tageslimit_min"] == 25 and not p.einstellungen.get()["wortliste"]
    assert k.config.get()["sperrliste"] == ["Maxi"] and k.config.get()["modell"] == "claude-sonnet-5-5"
    assert "tageslimit_min" not in json.loads((tmp_path / "einstellungen.json").read_text(encoding="utf-8"))
    assert not (tmp_path / "lernstoff.json").exists() and p.charakter.get()["name"] == "Nora"
    assert not (tmp_path / "charakter.json").exists()  # the figure moved into the child
    # a second start changes nothing
    again = _app(tmp_path).state.kontext
    assert again.kinder.liste() == [eintrag] and again.kinder.standard().usage.all() == {"2026-12-01": 120}


def test_an_interrupted_move_is_finished(tmp_path):
    (tmp_path / "profile.json").write_text(json.dumps(
        {"profile": [{"id": "abcdef12", "name": "Lena"}], "umzug": "abcdef12"}), encoding="utf-8")
    (tmp_path / "kinder" / "abcdef12").mkdir(parents=True)
    (tmp_path / "kinder" / "abcdef12" / "nutzung.json").write_text('{"2026-12-01": 60}', encoding="utf-8")
    (tmp_path / "zaehler.json").write_text('{"2026-12-01": {"hausaufgabe": 1}}', encoding="utf-8")
    p = _app(tmp_path).state.kontext.kinder.standard()
    assert p.name == "Lena" and p.usage.all() == {"2026-12-01": 60}
    assert p.counters.all()["2026-12-01"]["hausaufgabe"] == 1
    assert json.loads((tmp_path / "profile.json").read_text(encoding="utf-8"))["umzug"] is None


def test_parents_add_rename_and_delete_children(tmp_path):
    app = _app(tmp_path)
    with TestClient(app) as client:
        assert client.get("/api/eltern/kinder").status_code == 401
        eltern(client)
        erstes = client.get("/api/eltern/kinder").json()["kinder"][0]["id"]
        r = client.post("/api/eltern/kinder", json={"name": "Ben"})
        assert r.status_code == 200 and [x["name"] for x in r.json()["kinder"]] == ["Kind 1", "Ben"]
        ben = r.json()["neu"]
        assert client.post("/api/eltern/kinder", json={"name": "ben"}).status_code == 422  # same name
        assert client.post("/api/eltern/kinder", json={"name": "../x"}).status_code == 422
        assert client.post(f"/api/eltern/kinder/{erstes}/name", json={"name": "Lena"}).status_code == 200
        assert client.post("/api/eltern/kinder/zzz/name", json={"name": "Mia"}).status_code == 404
        for i in range(MAX_PROFILE - 2):
            assert client.post("/api/eltern/kinder", json={"name": f"Kind {i + 3}"}).status_code == 200
        assert client.post("/api/eltern/kinder", json={"name": "Zu viel"}).status_code == 422
        ordner = app.state.kontext.profil(ben).ordner
        app.state.kontext.profil(ben).usage.add(30)
        assert ordner.exists()
        r = client.post(f"/api/eltern/kinder/{ben}/loeschen", json={})
        assert r.status_code == 200 and ben not in [x["id"] for x in r.json()["kinder"]]
        assert not ordner.exists()
        for x in r.json()["kinder"][1:]:
            client.post(f"/api/eltern/kinder/{x['id']}/loeschen", json={})
        assert client.post(f"/api/eltern/kinder/{erstes}/loeschen", json={}).status_code == 422  # the last one


def test_parents_change_the_order_of_the_children(tmp_path):
    app = _app(tmp_path)
    url = "/api/eltern/kinder/reihenfolge"
    with TestClient(app) as client:
        assert client.post(url, json={"kinder": []}).status_code == 401
        eltern(client)
        a = app.state.kontext.kinder.standard().id
        b = client.post("/api/eltern/kinder", json={"name": "Ben"}).json()["neu"]
        c = client.post("/api/eltern/kinder", json={"name": "Mia"}).json()["neu"]
        r = client.post(url, json={"kinder": [c, a, b]})
        assert r.status_code == 200 and [x["id"] for x in r.json()["kinder"]] == [c, a, b]
        # the child page shows the same order, names and data stay with their child
        assert [x["name"] for x in client.get("/api/status").json()["kinder"]] == ["Mia", "Kind 1", "Ben"]
        assert app.state.kontext.profil(b).name == "Ben"
        # a child missing, twice or unknown: nothing changes
        for falsch in ([c, a], [c, a, a], [c, a, "00000000"], [c, a, b, b]):
            assert client.post(url, json={"kinder": falsch}).status_code == 409
        assert client.post(url, json={"kinder": []}).status_code == 422
        # the family backup keeps the order
        sicherung = client.get("/api/eltern/sicherung").json()
        client.post(url, json={"kinder": [a, b, c]})
        r = client.post("/api/eltern/sicherung", json=sicherung)
        assert [x["name"] for x in r.json()["kinder"]] == ["Mia", "Kind 1", "Ben"]
    # and it survives a restart
    assert [x["name"] for x in _app(tmp_path).state.kontext.kinder.liste()] == ["Mia", "Kind 1", "Ben"]


def test_each_child_has_its_own_data_and_settings(tmp_path):
    app = _app(tmp_path)
    k = app.state.kontext
    with TestClient(app) as client:
        eltern(client)
        lena = k.kinder.standard().id
        ben = client.post("/api/eltern/kinder", json={"name": "Ben"}).json()["neu"]
        client.post("/api/eltern/einstellungen", params={"kind": ben},
                    json={"tageslimit_min": 5, "sperrliste": ["Maxi"]})
        client.post("/api/eltern/lernstoff", params={"kind": ben},
                    json={"vokabeln": [{"en": "owl", "de": "Eule"}], "themen": [], "grammatik": []})
        assert k.profil(ben).einstellungen.get()["tageslimit_min"] == 5
        assert k.profil(lena).einstellungen.get()["tageslimit_min"] is None
        assert k.config.get()["sperrliste"] == ["Maxi"]  # family setting
        assert client.get("/api/eltern/lernstoff").json()["vokabeln"] == []  # without ?kind: the first child
        assert client.get("/api/eltern/lernstoff", params={"kind": ben}).json()["vokabeln"][0]["en"] == "owl"
        u = client.get("/api/eltern/uebersicht", params={"kind": ben}).json()
        assert u["kind"] == {"id": ben, "name": "Ben"} and u["limit_heute"] == 5
        assert client.get("/api/eltern/uebersicht", params={"kind": "00000000"}).status_code == 404
        # the Lernweg (school type, grade, block) is set per child
        assert client.post("/api/eltern/lehrplan", params={"kind": ben}, json={
            "aktiv": True, "schulform": "realschule", "klasse": 6, "baustein": 2}).status_code == 200
        assert client.post("/api/eltern/lehrplan", params={"kind": lena}, json={
            "aktiv": True, "schulform": "gymnasium", "klasse": 5, "baustein": 0}).status_code == 200
        b = client.get("/api/eltern/lehrplan", params={"kind": ben}).json()
        lp = client.get("/api/eltern/lehrplan", params={"kind": lena}).json()
        assert (b["schulform"], b["klasse"], b["baustein"]) == ("realschule", 6, 2)
        assert (lp["schulform"], lp["klasse"], lp["baustein"]) == ("gymnasium", 5, 0)
        assert k.profil(ben).lehrplan.get()["klasse"] == 6 and k.profil(lena).lehrplan.get()["klasse"] == 5


def test_child_page_asks_who_practises(tmp_path):
    app = _app(tmp_path)
    k = app.state.kontext
    with TestClient(app) as client:
        # one child: no choice needed
        assert client.get("/api/status").json()["kind"] == k.kinder.standard().id
        start(client)
        lena = k.kinder.standard()
        ben = k.kinder.anlegen("Ben")
        client.cookies.clear()
        st = client.get("/api/status").json()
        assert st["kind"] is None and [x["name"] for x in st["kinder"]] == ["Kind 1", "Ben"]
        r = client.post("/api/start", json={})
        assert r.status_code == 409 and r.json()["profilwahl"]
        assert client.get("/api/karte").status_code == 409
        assert client.post("/api/kind", json={"id": "00000000"}).status_code == 404
        assert client.post("/api/kind", json={"id": ben.id}).status_code == 200
        assert client.get("/api/status").json()["kind"] == ben.id
        start(client)
        client.post("/api/chat", json={"text": "I like owls."})
        assert sum(ben.sprechen.all().get(x, {}).get("geschrieben", 0) for x in ben.sprechen.all()) == 1
        assert lena.sprechen.all() == {}
        # Lena takes over the same browser: Ben's conversation is not hers
        client.post("/api/kind", json={"id": lena.id})
        assert client.get("/api/status").json()["verlauf"] == []
        assert client.post("/api/chat", json={"text": "Hello"}).status_code == 409


def test_time_limit_counts_per_child(tmp_path):
    app = _app(tmp_path)
    k = app.state.kontext
    with TestClient(app) as client:
        lena, ben = k.kinder.standard(), k.kinder.anlegen("Ben")
        lena.usage.add(60 * 60)
        client.post("/api/kind", json={"id": lena.id})
        assert client.post("/api/start", json={}).status_code == 403
        client.post("/api/kind", json={"id": ben.id})
        assert client.post("/api/start", json={}).status_code == 200


def test_demo_runs_for_the_chosen_child(tmp_path):
    app = _app(tmp_path)
    k = app.state.kontext
    with TestClient(app) as client:
        eltern(client)
        ben = k.kinder.anlegen("Ben")
        ben.lernstoff.save({"vokabeln": [{"en": "owl", "de": "Eule"}], "themen": [], "grammatik": []})
        assert client.post("/api/eltern/demo", params={"kind": ben.id}, json={}).status_code == 200
        st = client.get("/api/status").json()
        assert st["demo"] and st["kind"] == ben.id
        start(client)
        client.post("/api/chat", json={"text": "Hello"})
        assert ben.sprechen.all() == {}  # DEMO writes nothing


def test_deleting_a_child_ends_its_conversation_without_writing(tmp_path):
    app = _app(tmp_path)
    k = app.state.kontext
    with TestClient(app) as client:
        ben = k.kinder.anlegen("Ben")
        client.post("/api/kind", json={"id": ben.id})
        start(client)
        for text in ("Hello", "I like owls", "They are cute"):
            client.post("/api/chat", json={"text": text})
        eltern(client)
        assert client.post(f"/api/eltern/kinder/{ben.id}/loeschen", json={}).status_code == 200
        assert not ben.ordner.exists() and k.llm.finished == []


def test_each_child_has_its_own_figure(tmp_path):
    app = _app(tmp_path)
    k = app.state.kontext
    with TestClient(app) as client:
        eltern(client)
        lena = k.kinder.standard().id
        ben = client.post("/api/eltern/kinder", json={"name": "Ben"}).json()["neu"]
        r = client.post("/api/eltern/charakter/standard", params={"kind": ben}, json={"vorlage": "aaron"})
        assert r.json()["name"] == "Aaron"
        assert client.get("/api/eltern/charakter", params={"kind": lena}).json()["name"] == "Emily"
        assert client.get("/api/eltern/charakter", params={"kind": ben}).json()["name"] == "Aaron"
        # the child page shows the figure of the chosen child; before the choice the default
        assert client.get("/api/status").json()["name"] == "Emily"
        client.post("/api/kind", json={"id": ben})
        st = client.get("/api/status").json()
        assert st["name"] == "Aaron" and st["geschlecht"] == "junge"


def test_the_family_figure_is_copied_to_every_child(tmp_path):
    (tmp_path / "profile.json").write_text(json.dumps(
        {"profile": [{"id": "abcdef12", "name": "Lena"}, {"id": "12345678", "name": "Ben"}], "umzug": None}),
        encoding="utf-8")
    (tmp_path / "charakter.json").write_text(json.dumps(
        {"name": "Nora", "geschlecht": "maedchen", "beschreibung": "Nora mag Katzen."}), encoding="utf-8")
    (tmp_path / "kinder" / "12345678").mkdir(parents=True)  # Ben already has his own (an interrupted copy)
    (tmp_path / "kinder" / "12345678" / "charakter.json").write_text(json.dumps(
        {"name": "Aaron", "geschlecht": "junge", "beschreibung": "Aaron mag Fußball."}), encoding="utf-8")
    k = _app(tmp_path).state.kontext
    assert [p.charakter.get()["name"] for p in k.kinder.alle()] == ["Nora", "Aaron"]
    assert not (tmp_path / "charakter.json").exists()
