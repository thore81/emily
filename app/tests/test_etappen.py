"""The journey: look back on the stage (each item on its own, 95 % right at the last try, mistakes reset nothing),
next stage at most one school year ahead, Extratour at the limit, blocks done early at 100 %, earlier stages."""
import json
from datetime import date

from emily.lehrplan import (
    EINGEBAUT,
    Katalog,
    LehrplanStore,
    format_lehrplan,
    heute_dran,
    pruefe_katalog,
    rueckblick_stand,
)
from emily.reise import karte

from .conftest import eltern, start

KAT = Katalog(pruefe_katalog(json.loads(EINGEBAUT.read_text(encoding="utf-8"))), "eingebaut")
HEUTE = date(2026, 12, 6)
R = ("vokabel", "richtig")
F = ("vokabel", "falsch")


def _am_ende(store: LehrplanStore, klasse: int = 5, schulklasse: int = 5, vorsprung: bool = True) -> None:
    """The last block of the stage, last starters, enough right answers: the next session ends the stage."""
    store.setze(True, "gymnasium", klasse, len(KAT.klassen[klasse]) - 1, schulklasse, vorsprung)
    store.eingeordnet_am(HEUTE)  # station 0 of the stage was played
    pos = store.get()
    b = KAT.klassen[klasse][-1]
    pos["schritt"] = len(b["anlaesse"]) - 2
    store.save(pos)
    store.uebung([R, R, R], HEUTE, _wort(store))


def _wort(store: LehrplanStore) -> dict:
    """A word of the block practised right now: only its own exercises count for it."""
    pos = store.get()
    return {"art": "vokabel", "inhalt": KAT.klassen[pos["klasse"]][pos["baustein"]]["wortschatz"][0]}


def _antworte(store: LehrplanStore, ergebnis: str, n: int | None = None) -> None:
    """Answer the open items of the look back (n of them, or all), each with the same result."""
    offen = sorted((i for i in store.get()["check"]["inhalte"] if i["stand"] != "richtig"),
                   key=lambda i: i["stand"] is not None)  # never asked first, as on the map
    for i in offen[:n]:
        store.uebung([(i["art"], ergebnis)], HEUTE, {"art": i["art"], "inhalt": i["inhalt"]})


def _check_bestehen(store: LehrplanStore) -> None:
    _antworte(store, "richtig")
    store.weiter(HEUTE)


def test_after_the_last_block_comes_the_stage_check(tmp_path):
    store = LehrplanStore(tmp_path, KAT)
    _am_ende(store)
    pos = store.weiter(HEUTE)
    c = pos["check"]
    assert rueckblick_stand(c) == {"gesamt": 20, "richtig": 0, "gefragt": 0} and not c["bestanden"]
    assert {i["art"] for i in c["inhalte"]} == {"vokabel", "grammatik"}
    k = karte(pos, KAT)
    check = k["stationen"][-1]
    assert check["check"] and check["status"] == "aktuell" and check["waehlbar"] and check["titel"] == "Reiserückblick"
    assert "serie" not in check and "ziel" not in check  # no numbers for the child
    assert all(s["status"] == "erledigt" for s in k["stationen"][:-1])  # station 0 included
    text = format_lehrplan(pos, KAT)
    assert "REISERÜCKBLICK" in text and "zähle nie mit" in text and heute_dran(pos, KAT)["check"]


def test_look_back_counts_each_item_and_mistakes_reset_nothing(tmp_path):
    store = LehrplanStore(tmp_path, KAT)
    _am_ende(store)
    store.weiter(HEUTE)
    _antworte(store, "richtig", 17)
    _antworte(store, "falsch", 2)
    _antworte(store, "teilweise", 1)  # partly right is not right
    c = store.get()["check"]
    assert rueckblick_stand(c) == {"gesamt": 20, "richtig": 17, "gefragt": 20} and not c["bestanden"]
    offen = heute_dran(store.get(), KAT)
    assert len(offen["woerter"]) + len(offen["grammatik"]) == 3  # only what is still open comes again
    store.weiter(HEUTE)  # another session, still looking back
    assert store.get()["klasse"] == 5
    store.uebung([R], HEUTE)  # a result without an item of the look back counts for nothing
    assert rueckblick_stand(store.get()["check"])["richtig"] == 17
    _antworte(store, "richtig", 2)  # 19 of 20: 95 %
    assert store.get()["check"]["bestanden"]
    store.weiter(HEUTE)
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
    store.uebung([R] * 8, HEUTE, _wort(store))
    pos = store.weiter(HEUTE)  # first session of the block: the rest of its starters is not needed
    assert pos["baustein"] == 1 and pos["schritt"] == 0
    store.uebung([R] * 7 + [F], HEUTE, _wort(store))  # one wrong: the block runs its normal course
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
    app.state.kontext.kinder.standard().lehrplan.setze(True, "gymnasium", 7, 3)
    k = client.get("/api/karte").json()
    assert [e["klasse"] for e in k["frueher"]] == [6, 5]
    assert client.post("/api/start", json={"station": 99, "etappe": 5}).status_code == 422
    assert client.post("/api/start", json={"station": 1, "etappe": 5}).status_code == 200
    system = fake.calls[-1][0][0]["text"]
    assert "WIEDERHOLUNG aus einer früheren Etappe (Klasse 5)" in system and KAT.klassen[5][1]["titel"] in system
    store = app.state.kontext.kinder.standard().lehrplan
    for _ in range(4):
        store.weiter(HEUTE)
    pos = store.get()
    assert pos["klasse"] == 7 and pos["baustein"] == 3 and pos["wiederholung"] is None
    assert pos["fortschritt"]["5"][KAT.klassen[5][1]["titel"]]["wiederholt"] == 1


def test_stage_check_exercises_recall_the_whole_stage(env):
    client, fake, app = env
    store = app.state.kontext.kinder.standard().lehrplan
    _am_ende(store)
    store.weiter(HEUTE)
    start(client)
    fake.replies = ["EN: Cool!", "EN: Nice!\nDE: Hm … wie heißt das noch mal auf Englisch?\nMETA: WAHL 1"]
    for t in ["hi", "I like football"]:
        client.post("/api/chat", json={"text": t})
    hinweis = fake.calls[-1][0][1]["text"]
    assert "UEBUNG_FAELLIG" in hinweis and "WIEDERHOLUNG" in hinweis and "NEUES Wort" not in hinweis
    assert "nie mitzählen" in hinweis
    fake.replies = ["EN: Yes, well done!\nMETA: UEBUNG VOKABEL RICHTIG"]
    client.post("/api/chat", json={"text": "cat"})
    assert rueckblick_stand(store.get()["check"])["richtig"] == 1


def test_arrival_is_shown_once_and_the_parents_see_the_journey(env):
    client, fake, app = env
    store = app.state.kontext.kinder.standard().lehrplan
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


def _mit_karte(stationen: int) -> dict:
    """reise.json with a drawn map for stage 5 (paused for now; the map code stays and is tested with this)."""
    from emily.reise import DATEI

    daten = json.loads(DATEI.read_text(encoding="utf-8"))

    def ort(i: int) -> dict:
        return {"name": f"Ort {i}", "x": 10 + i * 20, "y": 20 + i * 10, "schrift": "r", "text": f"Satz {i}."}

    daten["etappen"]["5"].update(bild={"datei": "karte_region_leiningerland.svg", "breite": 480, "hoehe": 540},
                                 orte=[ort(i) for i in range(stationen)], rueckblick_ort=ort(stationen))
    return daten


def test_no_stage_has_a_drawn_map_for_now(tmp_path):
    """The Leiningerland map is paused: stage 5 shows the plain list like all other stages."""
    from emily.reise import lade_reise

    assert all("bild" not in e for e in lade_reise()["etappen"].values())
    store = LehrplanStore(tmp_path, KAT)
    store.setze(True, "gymnasium", 5, 0, 5, True)
    k = karte(store.get(), KAT)
    assert k["bild"] is None and all(s["ort"] is None for s in k["stationen"])


def test_a_drawn_map_has_one_place_per_station(tmp_path):
    """With a picture every station and the look back have a place on it; the picture file exists."""
    from pathlib import Path

    from emily.reise import pruefe_reise

    store = LehrplanStore(tmp_path, KAT)
    store.setze(True, "gymnasium", 5, 0, 5, True)
    n = len(KAT.bausteine(5))
    reise = pruefe_reise(_mit_karte(n))
    assert isinstance(reise, dict)
    k = karte(store.get(), KAT, reise=reise)
    assert k["bild"]["datei"] == "karte_region_leiningerland.svg"
    assert (Path(__file__).resolve().parents[1] / "static" / "bilder" / k["bild"]["datei"]).is_file()
    assert k["stationen"][0]["einordnung"] and k["stationen"][0]["ort"] is None  # station 0 has no place
    orte = [s["ort"] for s in k["stationen"][1:]]
    assert all(orte) and orte[-1]["name"] == f"Ort {n}" and orte[0]["name"] == "Ort 0"
    # stages without places keep the plain list
    store.setze(True, "gymnasium", 6, 0, 6, True)
    k6 = karte(store.get(), KAT, reise=reise)
    assert k6["bild"] is None and all(s["ort"] is None for s in k6["stationen"][:-1])


def test_invalid_places_are_rejected():
    from emily.reise import pruefe_reise

    daten = _mit_karte(3)
    assert isinstance(pruefe_reise(daten), dict)
    for kaputt in ({"x": 9999}, {"name": ""}, {"schrift": "mitte"}, {"text": "x" * 301}):
        d = json.loads(json.dumps(daten))
        d["etappen"]["5"]["orte"][0].update(kaputt)
        assert isinstance(pruefe_reise(d), str), kaputt
    d = json.loads(json.dumps(daten))
    d["etappen"]["5"]["bild"]["datei"] = "../geheim.svg"
    assert isinstance(pruefe_reise(d), str)


def test_look_back_counts_the_words_of_the_vocabulary_book(env):
    """'Wörter in deiner Sammlung' on the map is the same number the child sees in its Vokabelbuch."""
    client, _, app = env
    app.state.kontext.kinder.standard().wiederholung.buch_aufnehmen("yesterday", "gestern")
    app.state.kontext.kinder.standard().wiederholung.buch_aufnehmen("grandma", "Oma")
    assert client.get("/api/karte").json()["rueckblick"]["woerter"] == 2


def test_parents_choose_one_class_only(env):
    """The parents' page has a single class: choosing it sets the stage and the base for moving on by itself."""
    client, _, app = env
    eltern(client)
    wahl = {"aktiv": True, "schulform": "gymnasium", "klasse": 6, "baustein": 0, "vorsprung": True}
    d = client.post("/api/eltern/lehrplan", json=wahl).json()
    assert d["klasse"] == 6 and d["schulklasse"] == 6
    pos = app.state.kontext.kinder.standard().lehrplan.get()
    pos.update(klasse=7, angekommen=6)  # moved on by itself after the look back
    app.state.kontext.kinder.standard().lehrplan.save(pos)
    d = client.post("/api/eltern/lehrplan", json={**wahl, "klasse": 7}).json()
    assert d["klasse"] == 7 and d["schulklasse"] == 6  # saving the same class keeps the base: no second step
    d = client.post("/api/eltern/lehrplan", json={**wahl, "klasse": 8}).json()
    assert d["klasse"] == 8 and d["schulklasse"] == 8  # the parents trust the child with more
