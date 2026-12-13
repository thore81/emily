"""The child's map (start page): stations of the grade, choosing one, free practice, back to the map."""
import time
from datetime import date
from pathlib import Path

from emily.lehrplan import EINGEBAUT, Katalog, pruefe_katalog
from emily.reise import karte

from .conftest import start

KAT = Katalog(pruefe_katalog(__import__("json").loads(EINGEBAUT.read_text(encoding="utf-8"))), "eingebaut")
STATIC = Path(__file__).resolve().parent.parent / "static"


def _pos(**extra):
    return {"aktiv": True, "schulform": "gymnasium", "klasse": 5, "baustein": 2, "schritt": 0,
            "wiederholung": None, "fortschritt": {}, "eingeordnet": {"5": "2026-12-01"}, **extra}


def _kurs(k):
    """The course stations of a map, without station 0 (placement)."""
    return [s for s in k["stationen"] if not s.get("einordnung")]


def _setze(app, *args):
    """Course position of the child, station 0 of the stage already played."""
    lp = app.state.kontext.kinder.standard().lehrplan
    lp.setze(*args)
    lp.eingeordnet_am(date(2026, 12, 1))


def test_stations_done_current_and_coming():
    k = karte(_pos(fortschritt={"5": {KAT.klassen[5][1]["titel"]: {"zuletzt": "2026-12-05"}}}), KAT, woerter=7)
    assert k["etappe"] == {"klasse": 5, "ziel": "Leiningerland", "titel": "Zu Hause im Leiningerland", "reise": False}
    assert k["stationen"][0]["einordnung"] and k["stationen"][0]["status"] == "erledigt"
    st = _kurs(k)
    assert [s["status"] for s in st[:4]] == ["erledigt", "erledigt", "aktuell", "kommt"]
    assert [s["waehlbar"] for s in st[:4]] == [True, True, True, False]  # nothing ahead, no locks either
    assert k["rueckblick"] == {"zuletzt": KAT.klassen[5][1]["titel"], "woerter": 7}


def test_repetition_keeps_the_journey_position():
    """Going back to an old station only marks it: the current station stays current and clickable."""
    st = _kurs(karte(_pos(wiederholung={"baustein": 0, "schritt": 0}), KAT))
    assert st[0]["status"] == "erledigt" and st[0]["wiederholung"] and st[0]["waehlbar"]
    assert st[1]["status"] == "erledigt" and not st[1]["wiederholung"]
    assert st[2]["status"] == "aktuell" and st[2]["waehlbar"] and not st[2]["wiederholung"]


def test_look_back_stays_clickable_during_a_repetition():
    check = {"inhalte": [], "bestanden": None, "sitzungen": 0}
    st = _kurs(karte(_pos(check=check, wiederholung={"baustein": 0, "schritt": 0}), KAT))
    assert st[-1]["check"] and st[-1]["status"] == "aktuell" and st[-1]["waehlbar"]
    assert all(s["waehlbar"] for s in st)


def test_course_switched_off_shows_only_free_practice():
    k = karte(_pos(aktiv=False, klasse=8), KAT)
    assert k["stationen"] == [] and not k["lehrplan"] and k["etappe"]["ziel"] == "Malta"


def test_map_api_and_choosing_an_old_station_starts_a_repetition(env):
    client, fake, app = env
    _setze(app, True, "gymnasium", 5, 2)
    k = client.get("/api/karte").json()
    assert _kurs(k)[2]["status"] == "aktuell"
    assert client.post("/api/start", json={"station": 4}).status_code == 422  # ahead: not on offer
    assert client.post("/api/start", json={"station": 0}).status_code == 200
    assert app.state.kontext.kinder.standard().lehrplan.get()["wiederholung"]["baustein"] == 0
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
    assert app.state.kontext.kinder.standard().lehrplan.get()["schritt"] == 0  # ... but the course stays where it was


def test_back_to_the_map_ends_the_session(env):
    client, fake, app = env
    start(client)
    assert app.state.kontext.sessions._s
    r = client.post("/api/sitzung/ende", json={})
    assert r.status_code == 200 and not app.state.kontext.sessions._s
    assert client.get("/api/status").json()["verlauf"] == []


def test_choice_only_counts_before_the_greeting(env):
    client, fake, app = env
    start(client)
    n = len(fake.calls)
    client.post("/api/start", json={"frei": True})  # reload of a running conversation
    assert len(fake.calls) == n and not next(iter(app.state.kontext.sessions._s.values())).frei


def test_child_page_has_the_map_without_the_figures_name():
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    assert 'id="karte"' in html and "Freies Training" in html
    assert '"Reisekarte"' in js and "api/karte" in js
    karte_html = html[html.index('id="karte"'):html.index("</section>", html.index('id="karte"'))]
    assert "Emily" not in karte_html
    # no attachment tricks on the end screen
    assert "freut sich" not in html and "Bis morgen" not in html


# ---------- Talking on the map (Phase 2): fixed sentences, speech recognition only ----------

from emily.reise import KARTE_SAETZE, karte_wahl  # noqa: E402


def _k():
    return karte(_pos(fortschritt={"5": {KAT.klassen[5][1]["titel"]: {"zuletzt": "2026-12-05"}}}), KAT)


def test_spoken_choice_on_the_map():
    k = _k()  # stations 1 and 2 done, 3 current, the rest to come
    assert karte_wahl("Weiter!", k) == ("los", {"station": 2})
    assert karte_wahl("Beiter.", k) == ("los", {"station": 2})  # misheard by the recognition
    assert karte_wahl("next please", k) == ("los", {"station": 2})
    assert karte_wahl("Station eins", k) == ("los", {"station": 0})
    assert karte_wahl("Station null", k) == ("los", {"station": -1})  # station 0: the placement
    assert karte_wahl("number two", k) == ("los", {"station": 1})
    assert karte_wahl("3", k) == ("los", {"station": 2})
    assert karte_wahl("Freies Training", k) == ("frei", {"frei": True})
    assert karte_wahl("free practice", k) == ("frei", {"frei": True})
    assert karte_wahl("Station acht", k) == ("kommt_noch", None)  # later stations are not on offer
    titel = KAT.klassen[5][3]["titel"]  # a station to come, named by its title
    assert karte_wahl(titel, k) == ("kommt_noch", None)
    assert karte_wahl(KAT.klassen[5][0]["titel"], k) == ("los", {"station": 0})
    assert karte_wahl("Hello!", k) == ("nicht_verstanden", None)  # a greeting is no choice
    for text in ("Vokabeln", "Vokabelabfrage bitte", "Ich möchte Wörter üben", "practise words", "vocabulary", "wo Kabelabfrage."):
        assert karte_wahl(text, k) == ("vokabeln_los", {"abfrage": True})
    assert karte_wahl("Banane", k) == ("nicht_verstanden", None)


def test_map_sentences_are_plain_and_nameless(env):
    client, fake, app = env
    for zeilen in KARTE_SAETZE.values():
        for lang, text in zeilen:
            assert lang in ("en", "de") and "Emily" not in text and "vermisst" not in text
    k = client.get("/api/karte").json()  # the map brings the sentence it says when it opens
    assert k["satz"] == "begruessung" and k["zeilen"][0]["text"] == KARTE_SAETZE["begruessung"][0][1]


def test_map_speech_api(env):
    client, fake, app = env
    _setze(app, True, "gymnasium", 5, 2)
    app.state.kontext.speech.transcript = "weiter"
    r = client.post("/api/karte/sprache", content=b"\x1a\x45audio", headers={"Content-Type": "audio/webm"})
    assert r.status_code == 200
    d = r.json()
    assert d["satz"] == "los" and d["wahl"] == {"station": 2} and d["gehoert"] == "weiter"
    assert fake.calls == []  # no Claude on the map
    app.state.kontext.speech.transcript = "Banane"
    d = client.post("/api/karte/sprache", content=b"x" * 10, headers={"Content-Type": "audio/webm"}).json()
    assert d["wahl"] is None and d["zeilen"][0]["lang"] == "en"
    # the fixed sentences are spoken in the figure's voice and kept
    assert client.get("/api/karte/ton/begruessung/0").status_code == 200
    assert client.get("/api/karte/ton/begruessung/0").status_code == 200
    assert app.state.kontext.speech.spoken == [("en", KARTE_SAETZE["begruessung"][0][1])]
    assert client.get("/api/karte/ton/gibtsnicht/0").status_code == 404
    assert client.get("/api/karte/ton/los/5").status_code == 404


def test_map_speech_respects_the_daily_limit(env):
    client, fake, app = env
    app.state.kontext.kinder.standard().usage.add(60 * 60)
    r = client.post("/api/karte/sprache", content=b"x" * 10, headers={"Content-Type": "audio/webm"})
    assert r.status_code == 403 and r.json()["ende"]


def test_going_back_and_returning_to_the_current_station(env):
    """After a repetition was chosen, the map still shows the journey, and the current station ends it."""
    client, fake, app = env
    _setze(app, True, "gymnasium", 5, 2)
    assert client.post("/api/start", json={"station": 0}).status_code == 200
    k = client.get("/api/karte").json()
    assert _kurs(k)[2]["status"] == "aktuell" and _kurs(k)[2]["waehlbar"]
    assert _kurs(k)[0]["wiederholung"]
    client.post("/api/sitzung/ende", json={})
    for _ in range(50):
        if fake.finished:
            break
        time.sleep(0.02)
    assert client.post("/api/start", json={"station": 2}).status_code == 200
    pos = app.state.kontext.kinder.standard().lehrplan.get()
    assert pos["wiederholung"] is None and pos["baustein"] == 2
