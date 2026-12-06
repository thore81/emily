"""The child's map (start page): stations of the grade, choosing one, free practice, back to the map."""
import time
from pathlib import Path

from emily.lehrplan import EINGEBAUT, Katalog, pruefe_katalog
from emily.reise import karte

from .conftest import start

KAT = Katalog(pruefe_katalog(__import__("json").loads(EINGEBAUT.read_text(encoding="utf-8"))), "eingebaut")
STATIC = Path(__file__).resolve().parent.parent / "static"


def _pos(**extra):
    return {"aktiv": True, "schulform": "gymnasium", "klasse": 5, "baustein": 2, "schritt": 0,
            "wiederholung": None, "fortschritt": {}, **extra}


def test_stations_done_current_and_coming():
    k = karte(_pos(fortschritt={"5": {KAT.klassen[5][1]["titel"]: {"zuletzt": "2026-12-05"}}}), KAT, woerter=7)
    assert k["etappe"] == {"klasse": 5, "ziel": "Leiningerland", "titel": "Zu Hause im Leiningerland", "reise": False}
    st = k["stationen"]
    assert [s["status"] for s in st[:4]] == ["erledigt", "erledigt", "aktuell", "kommt"]
    assert [s["waehlbar"] for s in st[:4]] == [True, True, True, False]  # nothing ahead, no locks either
    assert k["rueckblick"] == {"zuletzt": KAT.klassen[5][1]["titel"], "woerter": 7}


def test_repetition_set_by_the_parents_is_the_current_station():
    st = karte(_pos(wiederholung={"baustein": 0, "schritt": 0}), KAT)["stationen"]
    assert st[0]["status"] == "aktuell" and st[0]["wiederholung"]


def test_course_switched_off_shows_only_free_practice():
    k = karte(_pos(aktiv=False, klasse=8), KAT)
    assert k["stationen"] == [] and not k["lehrplan"] and k["etappe"]["ziel"] == "Malta"


def test_map_api_and_choosing_an_old_station_starts_a_repetition(env):
    client, fake, app = env
    app.state.lehrplan.setze(True, "gymnasium", 5, 2)
    k = client.get("/api/karte").json()
    assert k["stationen"][2]["status"] == "aktuell"
    assert client.post("/api/start", json={"station": 4}).status_code == 422  # ahead: not on offer
    assert client.post("/api/start", json={"station": 0}).status_code == 200
    assert app.state.lehrplan.get()["wiederholung"]["baustein"] == 0
    assert f"WIEDERHOLUNG von Baustein 1: {KAT.klassen[5][0]['titel']}" in fake.calls[-1][0][0]["text"]


def test_free_practice_has_no_course_and_does_not_move_it(env):
    client, fake, app = env
    r = client.post("/api/start", json={"frei": True})
    assert r.status_code == 200
    system = fake.calls[-1][0][0]["text"]
    assert "FREIES TRAINING" in system and "Heute dran: " not in system
    for t in ["hi", "I like cats", "dog", "ok", "ok"]:
        client.post("/api/chat", json={"text": t})
    assert all("LEHRPLAN_ZURUECK" not in c[0][1]["text"] for c in fake.calls)
    client.post("/api/sitzung/ende", json={})
    for _ in range(50):
        if fake.finished:
            break
        time.sleep(0.02)
    assert fake.finished  # the Lernstand is written ...
    assert app.state.lehrplan.get()["schritt"] == 0  # ... but the course stays where it was


def test_back_to_the_map_ends_the_session(env):
    client, fake, app = env
    start(client)
    assert app.state.sessions._s
    r = client.post("/api/sitzung/ende", json={})
    assert r.status_code == 200 and not app.state.sessions._s
    assert client.get("/api/status").json()["verlauf"] == []


def test_choice_only_counts_before_the_greeting(env):
    client, fake, app = env
    start(client)
    n = len(fake.calls)
    client.post("/api/start", json={"frei": True})  # reload of a running conversation
    assert len(fake.calls) == n and not next(iter(app.state.sessions._s.values())).frei


def test_child_page_has_the_map_without_the_figures_name():
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    assert 'id="karte"' in html and "Freies Training" in html
    assert '"Deine Reisekarte"' in js and "api/karte" in js
    karte_html = html[html.index('id="karte"'):html.index("</section>", html.index('id="karte"'))]
    assert "Emily" not in karte_html
    # no attachment tricks on the end screen
    assert "freut sich" not in html and "Bis morgen" not in html
