"""Built-in course Klasse 5: worked through piece by piece, shown in the prompt, set by the parents."""
import time

from emily.lehrplan import ANLAESSE_PRO_SITZUNG, BAUSTEINE, KLASSEN, SCHULFORMEN, LehrplanStore, format_lehrplan

from .conftest import eltern, start


def test_course_content_is_complete():
    assert len(BAUSTEINE) >= 12
    assert sorted(KLASSEN) == list(range(5, 14))
    for klasse, liste in KLASSEN.items():
        assert len(liste) >= 4, klasse
        for b in liste:
            assert b["titel"] and len(b["anlaesse"]) >= 3 and len(b["wortschatz"]) >= 8
            assert b["grammatik"] and b["redemittel"]
    assert SCHULFORMEN["gymnasium"]["klassen"] == list(range(5, 14))
    assert SCHULFORMEN["igs"]["klassen"] == list(range(5, 14))
    assert max(SCHULFORMEN["realschule"]["klassen"]) == 10 and max(SCHULFORMEN["hauptschule"]["klassen"]) == 10


def test_store_moves_on_and_wraps(tmp_path):
    store = LehrplanStore(tmp_path)
    assert store.get() == {"aktiv": True, "schulform": "gymnasium", "klasse": 5, "baustein": 0, "schritt": 0}
    n = len(BAUSTEINE[0]["anlaesse"])
    for _ in range(-(-n // ANLAESSE_PRO_SITZUNG)):
        pos = store.weiter()
    assert pos["baustein"] == 1 and pos["schritt"] == 0
    # Last block of a grade: back to the start of the same grade, never into the next grade.
    letzter = len(KLASSEN[8]) - 1
    store.save({"aktiv": True, "schulform": "realschule", "klasse": 8, "baustein": letzter, "schritt": 2})
    pos = store.weiter()
    assert pos["klasse"] == 8 and pos["baustein"] in (0, letzter)
    store.save({"aktiv": False, "schulform": "gymnasium", "klasse": 5, "baustein": 3, "schritt": 0})
    assert store.weiter()["baustein"] == 3  # off: no progress


def test_store_ignores_broken_file(tmp_path):
    (tmp_path / "lehrplan.json").write_text('{"aktiv": "ja", "schulform": "uni", "klasse": 12, "baustein": 99, "schritt": -1}',
                                            encoding="utf-8")
    assert LehrplanStore(tmp_path).get() == {"aktiv": True, "schulform": "gymnasium", "klasse": 12, "baustein": 0, "schritt": 0}
    # Klasse 12 does not exist at a Realschule plus.
    (tmp_path / "lehrplan.json").write_text('{"schulform": "realschule", "klasse": 12}', encoding="utf-8")
    assert LehrplanStore(tmp_path).get()["klasse"] == 5


def test_prompt_text():
    assert format_lehrplan({"aktiv": False, "baustein": 0, "schritt": 0}) == "(aus)"
    text = format_lehrplan({"aktiv": True, "schulform": "gymnasium", "klasse": 5, "baustein": 2, "schritt": 2})
    b = BAUSTEINE[2]
    assert "Schulform: Gymnasium, Klasse 5." in text
    assert f"Baustein 3 von {len(BAUSTEINE)}: {b['titel']}" in text
    assert b["anlaesse"][2] in text.split("Heute dran: ")[1].split("\n")[0]
    assert b["anlaesse"][0] in text.split("Schon besprochen: ")[1]
    assert BAUSTEINE[0]["titel"] in text  # earlier blocks for repetition
    text = format_lehrplan({"aktiv": True, "schulform": "hauptschule", "klasse": 7, "baustein": 0, "schritt": 0})
    assert "Hauptschule, Klasse 7" in text and KLASSEN[7][0]["titel"] in text and "ruhiges Tempo" in text


def test_course_goes_into_the_cached_prompt(env):
    client, fake, app = env
    start(client)
    stable = fake.calls[-1][0][0]["text"]
    assert "{LEHRPLAN}" not in stable
    assert f"Baustein 1 von {len(BAUSTEINE)}: {BAUSTEINE[0]['titel']}" in stable
    assert "Abwechslung" in stable


def test_finished_session_moves_the_course_on(env):
    client, fake, app = env
    fake.replies = ["EN: Hi!", "EN: Cool!", "EN: Nice!"]
    start(client)
    client.post("/api/chat", json={"text": "hi"})
    client.post("/api/chat", json={"text": "I like cats"})
    for sess in app.state.sessions._s.values():
        sess.last_active -= 3600
    client.get("/api/status")  # cleanup of idle sessions runs on the next request
    for _ in range(50):
        if app.state.lehrplan.get()["schritt"]:
            break
        time.sleep(0.02)
    assert app.state.lehrplan.get()["schritt"] == ANLAESSE_PRO_SITZUNG


def test_exercises_with_course_but_without_school_material(env):
    client, fake, app = env
    start(client)
    hints = []
    for _ in range(3):
        client.post("/api/chat", json={"text": "hi"})
        hints.append("UEBUNG_FAELLIG" in fake.calls[-1][0][1]["text"])
    assert hints == [False, False, True]


def test_parents_set_course(env):
    client, fake, app = env
    assert client.get("/api/eltern/lehrplan").status_code == 401
    eltern(client)
    r = client.get("/api/eltern/lehrplan").json()
    assert r["aktiv"] is True and len(r["klassen"]["5"]) == len(BAUSTEINE)
    assert set(r["schulformen"]) == {"gymnasium", "igs", "realschule", "hauptschule"}
    assert client.post("/api/eltern/lehrplan", json={"aktiv": True, "baustein": 99}).status_code == 422
    assert client.post("/api/eltern/lehrplan", json={"aktiv": True, "schulform": "realschule", "klasse": 11,
                                                     "baustein": 0}).status_code == 422
    assert client.post("/api/eltern/lehrplan", json={"aktiv": True, "schulform": "igs", "klasse": 10,
                                                     "baustein": len(KLASSEN[10])}).status_code == 422
    r = client.post("/api/eltern/lehrplan", json={"aktiv": True, "schulform": "igs", "klasse": 9, "baustein": 2})
    assert r.status_code == 200 and r.json()["klasse"] == 9 and r.json()["baustein"] == 2 and r.json()["schritt"] == 0
    start(client)
    assert "IGS (Integrierte Gesamtschule), Klasse 9" in fake.calls[-1][0][0]["text"]
    assert KLASSEN[9][2]["titel"] in fake.calls[-1][0][0]["text"]
    client.post("/api/eltern/lehrplan", json={"aktiv": False, "baustein": 5})
    app.state.sessions.drop_all()  # the next conversation starts fresh
    start(client)
    assert "LEHRPLAN:\n(aus)" in fake.calls[-1][0][0]["text"]


def test_backup_keeps_course_position(env):
    client, fake, app = env
    eltern(client)
    client.post("/api/eltern/lehrplan", json={"aktiv": True, "schulform": "realschule", "klasse": 6, "baustein": 4})
    data = client.get("/api/eltern/sicherung").json()
    assert data["lehrplan"]["baustein"] == 4 and data["lehrplan"]["klasse"] == 6
    app.state.lehrplan.save({"aktiv": False, "baustein": 0, "schritt": 0})
    import json
    r = client.post("/api/eltern/sicherung", content=json.dumps(data).encode(),
                    headers={"Content-Type": "application/json"})
    assert r.status_code == 200
    assert app.state.lehrplan.get() == {"aktiv": True, "schulform": "realschule", "klasse": 6, "baustein": 4, "schritt": 0}
    # Older backups without a course position are still accepted.
    del data["lehrplan"]
    assert client.post("/api/eltern/sicherung", content=json.dumps(data).encode(),
                       headers={"Content-Type": "application/json"}).status_code == 200
