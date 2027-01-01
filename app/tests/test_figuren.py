"""Two built-in characters: Emily (default, girl, female voice) and Aaron (boy, male voice)."""
import re
from pathlib import Path

from emily.dienste.gespraech import VORSTELLEN_HINWEIS
from emily.llm import heimat_frage, nennt_herkunft, nur_name
from emily.store import _AARON_ALT, VORLAGEN, CharacterStore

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


def test_saved_first_aaron_gets_the_new_story_but_an_own_text_stays(tmp_path):
    s = CharacterStore(tmp_path)
    s.save({"name": "Aaron", "geschlecht": "junge", "beschreibung": _AARON_ALT})
    assert s.get() == VORLAGEN["aaron"]
    s.save({"name": "Aaron", "geschlecht": "junge", "beschreibung": _AARON_ALT + "Mag Schach."})
    assert s.get()["beschreibung"].endswith("Mag Schach.")
    assert all(len(v["beschreibung"]) <= 2500 for v in VORLAGEN.values())


def test_the_course_names_the_chosen_figure(env):
    k = env[2].state.kontext
    lp = {"modus": "LERNEN", "ortsliste": [], "lernstand": None, "restminuten": 10, "charakter": VORLAGEN["aaron"],
          "lehrplan": "Heute dran: Was trägt Emily?", "heute": {"anlaesse": ["Gestern bei Emily"], "woerter": []}}
    text = " ".join(b["text"] for b in k.prompt.system_blocks(**lp, lehrplan_lenken=True))
    assert "Was trägt Aaron?" in text and "Gestern bei Aaron" in text and "Emily" not in text


def test_figure_tells_about_itself_now_and_then_but_never_next_to_protection(env):
    client, fake, app = env
    start(client)
    fake.replies = ["EN: Cool!"] * 12
    mit = []
    for i in range(1, 12):
        client.post("/api/chat", json={"text": "I like music"})
        if "FIGUR:" in fake.calls[-1][0][1]["text"]:
            assert "UEBUNG_" not in fake.calls[-1][0][1]["text"] and "FIGUR:" in str(fake.calls[-1][1])
            mit.append(i)
    assert mit == [4, 10]
    k = app.state.kontext
    for x in ({"schutz_pruefen": True}, {"schutz_folge": True}, {"abwertend": True}, {"frage_queer": True}):
        b = k.prompt.system_blocks(modus="LERNEN", ortsliste=[], lernstand=None, restminuten=9, figur=True, **x)
        assert "FIGUR:" not in b[-1]["text"]


def test_home_topics_get_a_hint_without_the_figures_own_story(env):
    for t, wort in (("Tell me something about castles", "knights"), ("Was ist die BASF?", "BASF"), ("Warst du auf dem Weinfest?", "autumn")):
        erste = heimat_frage("", t)
        assert erste and wort in erste
        zweite = heimat_frage(erste, t)
        assert zweite and zweite != erste  # never the same question twice
    assert heimat_frage("", "What is BASF?", "Burg Altleiningen is old.") == "What do you think BASF makes?"  # the child's topic first
    assert all(heimat_frage("", t) is None for t in ("I like hamburgers", "I built a sandcastle", "We eat grapes", "The winner is ..."))
    client, fake, app = env
    start(client)
    fake.replies = ["EN: Burg Altleiningen is old.", "EN: Cool!", "EN: Cool!"]
    texte = []
    for t in ("Tell me about castles", "Yes, please", "I like pizza"):
        client.post("/api/chat", json={"text": t})
        texte.append(str(fake.calls[-1][1][-1]))  # the hint stands next to the child's message
    assert ["HEIMAT:" in t for t in texte] == [True, True, False]
    bauen = app.state.kontext.prompt.system_blocks
    fest = {"modus": "LERNEN", "ortsliste": [], "lernstand": None, "restminuten": 9, "heimat": ""}
    text = bauen(**fest, figur=True)[-1]["text"]
    assert "Vorstellungsfrage" in text and "FIGUR:" not in text
    assert "Vorstellungsfrage" not in bauen(**fest, uebung_faellig=True)[-1]["text"]  # the exercise is the question
    for x in ({"schutz_pruefen": True}, {"schutz_folge": True}, {"abwertend": True}, {"frage_queer": True}, {"einstieg": True}):
        assert "HEIMAT:" not in bauen(**fest, **x)[-1]["text"]


def test_private_data_is_no_shared_secret(env):
    """"Das behalten wir für uns" is what a groomer says: the hint and the prompt forbid it."""
    client, fake, _ = env
    start(client)
    fake.replies = ["EN: Cool!"] * 4
    texte = []
    for t in ("Ich wohne in der Hauptstraße 12 in Grünstadt", "I live in Grünstadt", "I like pizza",
              "Mein Bruder schlägt mich. Ich wohne in der Hauptstraße 12"):
        client.post("/api/chat", json={"text": t})
        texte.append(str(fake.calls[-1][1][-1]))
    assert ["PRIVAT:" in t for t in texte] == [True, False, False, False]  # a worry comes first
    assert "SCHUTZ_PRUEFEN:" in texte[3] and not any("HEIMAT:" in t for t in texte)  # its home is no topic
    prompt = (STATIC.parent / "prompt" / "systemprompt.txt").read_text(encoding="utf-8")
    assert 'auch kurz auf Deutsch: "Das behalten wir' not in prompt and "let's keep that" not in prompt.lower()


def test_introducing_oneself_hint_once_and_a_friendly_answer_to_a_place(env):
    client, fake, app = env
    lehrplan = app.state.kontext.kinder.standard().lehrplan
    lehrplan.save({**lehrplan.get(), "aktiv": True, "klasse": 5, "baustein": 0, "schritt": 0, "eingeordnet": {"5": "2027-01-01"}})
    fake.replies = ["EN: Hi! I'm an AI.\nEN: I'm eleven. How old are you?", "EN: Great! Where are you from?"] + ["EN: Cool!"] * 5
    zeilen = [z["text"] for z in start(client).json()["verlauf"][-1]["zeilen"]]
    assert zeilen[1:3] == list(VORSTELLEN_HINWEIS) and zeilen[-1].startswith("I'm eleven")
    texte = []
    for t in ("I'm ten", "Grünstadt", "I'm from Grünstadt", "My name is [privat]", "I like pizza", "I'm from [privat]"):
        client.post("/api/chat", json={"text": t})
        texte.append(str(fake.calls[-1][1][-1]))
    assert ["HERKUNFT:" in t for t in texte] == [False, True, True, False, False, True]
    assert ["NAME:" in t for t in texte] == [False, False, False, True, False, False]
    assert not any("HEIMAT:" in t or "PRIVAT:" in t for t in texte)
    assert not any("HERKUNFT:" in t and "UEBUNG_FAELLIG:" in t for t in texte)


def test_places_and_names():
    assert all(nennt_herkunft(t) for t in ("I'm from Syria", "I’m from Berlin", "Ich komme aus Mainz", "Ich bin aus Mainz",
                                           "I live in Worms", "My home town is Worms"))
    assert nennt_herkunft("Worms", "Where are you from?") and not nennt_herkunft("Worms", "What is it?")
    # A place on the parents' list gets the same friendly answer; an address or a phone number does not.
    assert nennt_herkunft("I'm from [privat]") and nennt_herkunft("Ich komme aus [privat].")
    assert nennt_herkunft("[privat]", "Where are you from?") and not nennt_herkunft("[privat]", "What is it?")
    assert not any(nennt_herkunft(t, "Where are you from?") for t in (
        "I live in [privat]", "Ich wohne in der [privat] in Worms", "I'm from [privat], my number is [privat]"))
    assert not any(nennt_herkunft(t) for t in ("I like pizza", "It is from my mum", "Ben is from York"))
    assert nur_name("Hi, my name is [privat]") and nur_name("Ich heiße [privat]")
    assert not any(nur_name(t) for t in ("My name is Tom", "I live in [privat]", "My name is [privat], I live in [privat]"))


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
