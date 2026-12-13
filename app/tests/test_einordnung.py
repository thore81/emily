"""Station 0 of every stage (Startpunkt: a rough placement of the level), the start level by grade and school
type, and what the higher levels ask of the child (prompt sections 5 and 14)."""
import json
import time
from datetime import date

from emily.lehrplan import EINGEBAUT, Katalog, LehrplanStore, format_einordnung, pruefe_katalog
from emily.llm import ANSPRUCH, PromptBuilder, analyse_system, anspruch, laenge_hinweis
from emily.reise import karte, karte_wahl
from emily.stufen import erwartete_stufe, naechste, stufe_aus

KAT = Katalog(pruefe_katalog(json.loads(EINGEBAUT.read_text(encoding="utf-8"))), "eingebaut")
HEUTE = date(2026, 12, 10)


def _ende(client, fake):
    client.post("/api/sitzung/ende", json={})
    for _ in range(100):
        if fake.finished:
            return
        time.sleep(0.02)


def test_expected_level_by_grade_and_school_type():
    assert erwartete_stufe(5) == "S2" and erwartete_stufe(10) == "S5" and erwartete_stufe(13) == "S7"
    assert erwartete_stufe(13, "realschule") == "S6" and erwartete_stufe(6, "realschule") == "S3"
    assert erwartete_stufe(5, "hauptschule") == "S2"  # never below S2
    assert stufe_aus(None) == "S2" and stufe_aus({"aktiv": False, "klasse": 13}) == "S2"
    assert stufe_aus({"aktiv": True, "klasse": 13, "schulform": "gymnasium"}) == "S7"
    assert naechste("S8", 1) == "S8" and naechste("S2", -3) == "S1"


def test_every_stage_starts_with_station_zero(tmp_path):
    store = LehrplanStore(tmp_path, KAT)
    store.setze(True, "gymnasium", 13, 0, 13, True)
    k = karte(store.get(), KAT)
    null, erste = k["stationen"][0], k["stationen"][1]
    assert null["einordnung"] and null["nr"] == -1 and null["titel"] == "Startpunkt"
    assert null["status"] == "aktuell" and null["waehlbar"]
    assert erste["status"] == "kommt" and erste["nach_start"] and not erste["waehlbar"]
    assert [s for s in k["stationen"] if s["status"] == "aktuell"] == [null]  # "weiter" goes to station 0
    assert karte_wahl("weiter", k) == ("los", {"station": -1})
    store.eingeordnet_am(HEUTE)
    k = karte(store.get(), KAT)
    assert k["stationen"][0]["status"] == "erledigt" and k["stationen"][0]["waehlbar"]  # can be played again
    assert k["stationen"][1]["status"] == "aktuell" and not k["stationen"][1]["nach_start"]
    # a new stage starts with its own station 0; the old date stays
    store.setze(True, "gymnasium", 12, 0, 12, True)
    assert karte(store.get(), KAT)["stationen"][0]["status"] == "aktuell"
    assert store.get()["eingeordnet"] == {"13": HEUTE.isoformat()}


def test_placement_text_names_the_expected_level_and_the_end_rule():
    pos = {"aktiv": True, "schulform": "gymnasium", "klasse": 13, "baustein": 0, "schritt": 0}
    text = format_einordnung(pos, KAT, "S3")
    assert "EINORDNUNG" in text and "S7 (B2)" in text and "Beginne auf Stufe S6 (B1+)" in text
    assert "mehrere Stufen" in text and "aktuelle_stufe" in text and "Sag nie Test" in text
    # a child already above the expected level starts where it is
    assert "Beginne auf Stufe S8 (C1)" in format_einordnung(pos, KAT, "S8")


def test_station_zero_places_the_level_and_leaves_the_course(env):
    client, fake, app = env
    p = app.state.kontext.kinder.standard()
    p.lehrplan.setze(True, "gymnasium", 13, 1, 13, True)
    assert client.post("/api/start", json={"station": 1}).status_code == 422  # first station 0
    assert client.post("/api/start", json={"station": -1}).status_code == 200
    stable, volatile = fake.calls[-1][0][0]["text"], fake.calls[-1][0][1]["text"]
    assert "EINORDNUNG (Station 0" in stable and "Heute dran: " not in stable
    assert "EINORDNUNG:" not in volatile and "ANSPRUCH" not in volatile  # the greeting only gets the topic
    assert f"EINSTIEG: Nach KI Hinweis und Begrüßung führt deine erste Frage direkt zum heutigen Anlass: " \
           f"\"{KAT.bausteine(13)[0]['anlaesse'][0]}\"" in volatile
    for t in ["I like science", "Research needs clear rules because it can hurt people",
              "I think so", "Yes", "Maybe later", "ok"]:
        client.post("/api/chat", json={"text": t})
    assert "EINORDNUNG:" in fake.calls[-1][0][1]["text"] and "ANSPRUCH" not in fake.calls[-1][0][1]["text"]
    assert all("UEBUNG_FAELLIG" not in c[0][1]["text"] and "LEHRPLAN_ZURUECK" not in c[0][1]["text"]
               for c in fake.calls)
    fake.lernstand_result = {"aktuelle_stufe": "S6", "stufenwechsel_begruendung": "Begründet sicher, wenig Fehler."}
    _ende(client, fake)
    assert "EINORDNUNG" in fake.finished[-1][0][0]["text"]  # the end rule is in the Lernstand call too
    pos = p.lehrplan.get()
    assert pos["eingeordnet"] == {"13": app.state.kontext.uhr.heute().isoformat()}
    assert (pos["baustein"], pos["schritt"]) == (1, 0)  # the course did not move on
    for _ in range(100):
        if p.lernstand.get():
            break
        time.sleep(0.02)
    assert p.lernstand.get()["aktuelle_stufe"] == "S6"


def test_a_short_placement_does_not_count(env):
    client, fake, app = env
    p = app.state.kontext.kinder.standard()
    p.lehrplan.setze(True, "gymnasium", 7, 0, 7, True)
    client.post("/api/start", json={"station": -1})
    client.post("/api/chat", json={"text": "hi"})
    client.post("/api/chat", json={"text": "I am fine"})
    _ende(client, fake)
    assert p.lehrplan.get()["eingeordnet"] == {}


def test_new_child_starts_on_the_level_of_its_grade(env):
    client, fake, app = env
    p = app.state.kontext.kinder.standard()
    p.lehrplan.setze(True, "gymnasium", 13, 0, 13, True)
    p.lehrplan.eingeordnet_am(HEUTE)
    client.post("/api/start", json={})
    client.post("/api/chat", json={"text": "I would like to talk about ethics in research"})
    stable, volatile = fake.calls[-1][0][0]["text"], fake.calls[-1][0][1]["text"]
    assert "(leer: erste Sitzung; Startstufe S7)" in stable
    assert "ANSPRUCH: " + anspruch("S7") in volatile and "LAENGE" not in volatile


def test_higher_levels_ask_more_and_lower_ones_keep_their_length():
    assert laenge_hinweis({"aktuelle_stufe": "S2"}).startswith("\nLAENGE:")
    assert laenge_hinweis({"aktuelle_stufe": "S4"}) == ""
    assert "Einwand" in laenge_hinweis({"aktuelle_stufe": "S7"})
    assert "Register" in laenge_hinweis({"aktuelle_stufe": "S8"})
    assert "ANSPRUCH" in laenge_hinweis(None, "S6")
    for text in ANSPRUCH.values():  # the level is never named in a hint (the model wrote it into answers)
        assert "Stufe" not in text and "B2" not in text


def test_prompt_describes_all_eight_levels_and_station_zero():
    text = PromptBuilder(EINGEBAUT.parent.parent / "prompt" / "systemprompt.txt").template
    for s in ("S6 B1+", "S7 B2", "S8 C1", "/stufe S1 bis S8", "Startpunkt (EINORDNUNG", "third conditional"):
        assert s in text


def test_worksheet_prompt_names_the_grade(env):
    assert "Kindes der 13. Klasse" in analyse_system(13) and "{KLASSE}" not in analyse_system(5)
    client, fake, app = env
    from .conftest import eltern

    eltern(client)
    app.state.kontext.kinder.standard().lehrplan.setze(True, "gymnasium", 9, 0, 9, True)
    png = b"\x89PNG\r\n\x1a\n" + b"0" * 100
    seen = {}

    async def analyse(image, media_type, klasse=5):
        seen["klasse"] = klasse
        return {}

    fake.analyse_image = analyse
    client.post("/api/eltern/arbeitsblatt", content=png, headers={"Content-Type": "image/png"})
    assert seen["klasse"] == 9


def test_higher_levels_get_room_for_a_discussion(env):
    from emily.stufen import kapazitaet

    assert kapazitaet("S2", 200, 6) == (200, 6) and kapazitaet("S8", 200, 6) == (650, 10)
    assert kapazitaet("S7", 1024, 6) == (1024, 10)  # a larger setting stays
    client, fake, app = env
    p = app.state.kontext.kinder.standard()
    p.lehrplan.setze(True, "gymnasium", 13, 0, 13, True)
    p.lehrplan.eingeordnet_am(HEUTE)
    p.lernstand.save({**__import__("emily.lernstand", fromlist=["empty_file"]).empty_file("S7")})
    client.post("/api/start", json={})
    fake.replies = ["\n".join(f"EN: Sentence {i}." for i in range(12))]
    r = client.post("/api/chat", json={"text": "I think research needs limits"}).json()
    assert len(r["zeilen"]) == 10 and fake.max_tokens_calls[-1] == 550


def test_an_old_low_level_does_not_hold_back_before_station_zero(env):
    """A pupil of grade 13 with S2 from sessions before the placement: until station 0 is played, the working
    level is the start of station 0 (also in a repetition); afterwards the placed level counts."""
    from emily.lehrplan import arbeitsstufe
    from emily.lernstand import empty_file

    pos = {"aktiv": True, "schulform": "gymnasium", "klasse": 13, "eingeordnet": {}}
    assert arbeitsstufe(pos, "S2") == "S6" and arbeitsstufe(pos, "S8") == "S8" and arbeitsstufe(pos, None) == "S7"
    assert arbeitsstufe({**pos, "eingeordnet": {"13": "2026-12-10"}}, "S2") == "S2"
    assert arbeitsstufe({**pos, "aktiv": False}, "S2") == "S2"
    client, fake, app = env
    p = app.state.kontext.kinder.standard()
    p.lehrplan.setze(True, "gymnasium", 13, 2, 13, True)
    p.lernstand.save(empty_file("S2"))
    assert client.post("/api/start", json={"station": 0}).status_code == 200  # a done station: repetition
    client.post("/api/chat", json={"text": "I have read Brave New World"})
    stable, volatile = fake.calls[-1][0][0]["text"], fake.calls[-1][0][1]["text"]
    assert '"aktuelle_stufe": "S6"' in stable and "ANSPRUCH: " + anspruch("S6") in volatile
    assert "LAENGE" not in volatile and fake.max_tokens_calls[-1] == 400
    assert p.lernstand.get()["aktuelle_stufe"] == "S2"  # the stored file is not changed
