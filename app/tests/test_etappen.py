"""The journey: stage check (8 right in a row, as often as needed), next stage at most one school year ahead,
Extratour at the limit, blocks done early at 100 %, earlier stages played again."""
import json
from datetime import date

from emily.lehrplan import CHECK_SERIE, EINGEBAUT, Katalog, LehrplanStore, format_lehrplan, heute_dran, pruefe_katalog
from emily.reise import karte

from .conftest import eltern, start

KAT = Katalog(pruefe_katalog(json.loads(EINGEBAUT.read_text(encoding="utf-8"))), "eingebaut")
HEUTE = date(2026, 12, 6)
R = ("vokabel", "richtig")
F = ("vokabel", "falsch")


def _am_ende(store: LehrplanStore, klasse: int = 5, schulklasse: int = 5, vorsprung: bool = True) -> None:
    """The last block of the stage, last starters, enough right answers: the next session ends the stage."""
    store.setze(True, "gymnasium", klasse, len(KAT.klassen[klasse]) - 1, schulklasse, vorsprung)
    pos = store.get()
    b = KAT.klassen[klasse][-1]
    pos["schritt"] = len(b["anlaesse"]) - 2
    store.save(pos)
    store.uebung([R, R, R])


def _check_bestehen(store: LehrplanStore) -> None:
    store.uebung([R] * CHECK_SERIE, HEUTE)
    store.weiter(HEUTE)


def test_after_the_last_block_comes_the_stage_check(tmp_path):
    store = LehrplanStore(tmp_path, KAT)
    _am_ende(store)
    pos = store.weiter(HEUTE)
    assert pos["check"] == {"serie": 0, "fehler": 0, "sitzungen": 0, "bestanden": None}
    k = karte(pos, KAT)
    check = k["stationen"][-1]
    assert check["check"] and check["status"] == "aktuell" and check["waehlbar"]
    assert all(s["status"] == "erledigt" for s in k["stationen"][:-1])
    assert "ETAPPEN-CHECK" in format_lehrplan(pos, KAT) and heute_dran(pos, KAT)["check"]


def test_check_needs_a_full_row_and_may_be_tried_again_and_again(tmp_path):
    store = LehrplanStore(tmp_path, KAT)
    _am_ende(store)
    store.weiter(HEUTE)
    store.uebung([R] * (CHECK_SERIE - 1) + [F], HEUTE)  # 7 right, then one wrong: the row starts again
    pos = store.get()
    assert pos["check"]["serie"] == 0 and pos["check"]["fehler"] == 1 and not pos["check"]["bestanden"]
    store.weiter(HEUTE)  # another session, still at the check
    assert store.get()["klasse"] == 5
    store.uebung([("grammatik", "teilweise")], HEUTE)  # partly right is not 100 %
    assert store.get()["check"]["serie"] == 0
    _check_bestehen(store)
    pos = store.get()
    assert pos["klasse"] == 6 and pos["baustein"] == 0 and pos["check"] is None  # one year ahead: allowed
    assert pos["angekommen"] == 5 and pos["geschafft"] == {"5": HEUTE.isoformat()}
    assert karte(pos, KAT)["angekommen"] == {"von": "Leiningerland", "nach": "London"}
    assert karte(pos, KAT)["vorsprung"] == 1


def test_at_most_one_year_ahead_then_extratour(tmp_path):
    store = LehrplanStore(tmp_path, KAT)
    _am_ende(store, klasse=6, schulklasse=5)
    store.weiter(HEUTE)
    _check_bestehen(store)
    pos = store.get()
    assert pos["klasse"] == 6 and pos["extratour"] and pos["baustein"] == 0 and pos["check"] is None
    assert "EXTRATOUR" in format_lehrplan(pos, KAT)
    assert not any(s.get("check") for s in karte(pos, KAT)["stationen"])  # no second check in the Extratour
    # a new school year: the stage already passed opens the next one
    pos = store.setze(True, "gymnasium", 6, 0, schulklasse=6)
    assert pos["klasse"] == 7 and not pos["extratour"] and pos["angekommen"] == 6


def test_lead_switched_off(tmp_path):
    store = LehrplanStore(tmp_path, KAT)
    _am_ende(store, vorsprung=False)
    store.weiter(HEUTE)
    _check_bestehen(store)
    pos = store.get()
    assert pos["klasse"] == 5 and pos["extratour"]


def test_a_block_with_only_right_answers_is_done_early(tmp_path):
    store = LehrplanStore(tmp_path, KAT)
    store.setze(True, "gymnasium", 5, 0)
    store.uebung([R] * 8)
    pos = store.weiter(HEUTE)  # first session of the block: the rest of its starters is not needed
    assert pos["baustein"] == 1 and pos["schritt"] == 0
    store.uebung([R] * 7 + [F])  # one wrong: the block runs its normal course
    pos = store.weiter(HEUTE)
    assert pos["baustein"] == 1 and pos["schritt"] == 2


def test_older_course_files_get_school_grade_and_lead(tmp_path):
    (tmp_path / "lehrplan.json").write_text(json.dumps(
        {"aktiv": True, "schulform": "gymnasium", "klasse": 7, "baustein": 2, "schritt": 0,
         "wiederholung": {"baustein": 0, "schritt": 0}}), encoding="utf-8")
    pos = LehrplanStore(tmp_path, KAT).get()
    assert pos["schulklasse"] == 7 and pos["vorsprung"] and pos["check"] is None and not pos["extratour"]
    assert pos["wiederholung"] == {"klasse": 7, "baustein": 0, "schritt": 0}


def test_earlier_stage_on_the_map_starts_one_repetition(env):
    client, fake, app = env
    app.state.lehrplan.setze(True, "gymnasium", 7, 3)
    k = client.get("/api/karte").json()
    assert [e["klasse"] for e in k["frueher"]] == [6, 5]
    assert client.post("/api/start", json={"station": 99, "etappe": 5}).status_code == 422
    assert client.post("/api/start", json={"station": 1, "etappe": 5}).status_code == 200
    system = fake.calls[-1][0][0]["text"]
    assert "WIEDERHOLUNG aus einer früheren Etappe (Klasse 5)" in system and KAT.klassen[5][1]["titel"] in system
    store = app.state.lehrplan
    for _ in range(4):
        store.weiter(HEUTE)
    pos = store.get()
    assert pos["klasse"] == 7 and pos["baustein"] == 3 and pos["wiederholung"] is None
    assert pos["fortschritt"]["5"][KAT.klassen[5][1]["titel"]]["wiederholt"] == 1


def test_stage_check_exercises_recall_the_whole_stage(env):
    client, fake, app = env
    store = app.state.lehrplan
    _am_ende(store)
    store.weiter(HEUTE)
    start(client)
    for t in ["hi", "I like football"]:
        client.post("/api/chat", json={"text": t})
    hinweis = fake.calls[-1][0][1]["text"]
    assert "UEBUNG_FAELLIG" in hinweis and "WIEDERHOLUNG" in hinweis and "NEUES Wort" not in hinweis
    fake.replies = ["EN: Yes, well done!\nMETA: UEBUNG VOKABEL RICHTIG"]
    client.post("/api/chat", json={"text": "cat"})
    assert store.get()["check"]["serie"] == 1


def test_arrival_is_shown_once_and_the_parents_see_the_journey(env):
    client, fake, app = env
    store = app.state.lehrplan
    _am_ende(store)
    store.weiter(HEUTE)
    _check_bestehen(store)
    k = client.get("/api/karte").json()
    assert k["satz"] == "angekommen" and k["angekommen"]["nach"] == "London"
    start(client)
    assert client.get("/api/karte").json()["angekommen"] is None
    eltern(client)
    d = client.get("/api/eltern/lehrplan").json()
    assert d["klasse"] == 6 and d["schulklasse"] == 5 and d["geschafft"] == {"5": HEUTE.isoformat()}
    r = client.post("/api/eltern/lehrplan", json={"aktiv": True, "schulform": "gymnasium", "klasse": 6,
                                                  "baustein": 0, "schulklasse": 5, "vorsprung": False})
    assert r.status_code == 200 and r.json()["vorsprung"] is False and r.json()["klasse"] == 6
    sicherung = client.get("/api/eltern/sicherung").json()
    assert client.post("/api/eltern/sicherung", json=sicherung).status_code == 200
    assert client.get("/api/eltern/lehrplan").json()["geschafft"] == {"5": HEUTE.isoformat()}
