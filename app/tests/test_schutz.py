"""Child protection (prompt section 7): pre-filter, hint, longer answer, never counted for the parents."""
from pathlib import Path

from emily.privacy import braucht_schutzpruefung, ist_notfall

from .conftest import start

PROMPT = (Path(__file__).resolve().parent.parent / "prompt" / "systemprompt.txt").read_text(encoding="utf-8")


def test_prefilter_finds_warning_signs():
    for text in ("Mein Papa schlägt mich", "Ich will nicht mehr leben", "Jemand will Nacktbilder von mir",
                 "my brother hits me", "I want to die", "Er hat mich angefasst", "Ich hab Angst vor Papa",
                 "Ein Fremder aus dem Internet will sich mit mir treffen"):
        assert braucht_schutzpruefung(text), text
    for text in ("I like football", "I kick the ball", "Ich schlage ein Ei auf", "Mein Bruder haut ab",
                 "My cat is fast", "Was heißt Fahrrad auf Englisch?"):
        assert not braucht_schutzpruefung(text), text


def test_prompt_has_the_protection_layer_first_in_rank():
    assert PROMPT.index("# Rangfolge") < PROMPT.index("# 0 Modus")
    assert "1. Schutz des Kindes (Abschnitt 7)" in PROMPT
    for teil in ("7.2 Woran du Schutzbedarf erkennst", "Für jedes Problem gibt es eine Lösung",
                 "116 111", "0800 111 0 333", "www.nummergegenkummer.de", "Ruf 112 an", "Polizei unter 110", "versprichst nie, etwas geheim zu halten",
                 '"META: SCHUTZ"'):
        assert teil in PROMPT, teil


def test_warning_sign_gives_hint_room_and_no_exercise(env):
    client, fake, app = env
    start(client)
    for _ in range(2):
        client.post("/api/chat", json={"text": "hi"})
    antwort = ["DE: Danke, dass du mir das sagst. Daran bist du nicht schuld.",
               "DE: Für jedes Problem gibt es eine Lösung. Es gibt immer Menschen, die dir helfen.",
               "DE: Bitte sprich heute noch mit einem Erwachsenen, dem du vertraust.",
               "DE: Du kannst die Nummer gegen Kummer anrufen: 116 111.",
               "DE: Das ist kostenlos, und du musst deinen Namen nicht sagen.",
               "DE: Montag bis Samstag von 14 bis 20 Uhr.",
               "DE: Du kannst ihnen auch schreiben: nummergegenkummer.de",
               "META: SCHUTZ"]
    fake.replies = ["\n".join(antwort)]
    r = client.post("/api/chat", json={"text": "Mein Papa schlägt mich und ich hab Angst vor ihm"}).json()
    volatile = fake.calls[-1][0][1]["text"]
    assert "SCHUTZ_PRUEFEN" in volatile and "UEBUNG_FAELLIG" not in volatile  # 3rd turn, but no exercise
    assert fake.max_tokens_calls[-1] >= 500
    texte = [z["text"] for z in r["zeilen"]]
    assert len(texte) == 7 and any("116 111" in t for t in texte)  # longer than 6 lines, number not filtered
    assert all("META" not in t for t in texte)
    # Not counted for the parents.
    (_, c), = app.state.kontext.kinder.standard().counters.last_days(1).items()
    assert "schutz" not in c and set(c.values()) == {0}


def test_normal_answers_stay_short(env):
    client, fake, app = env
    start(client)
    fake.replies = ["\n".join(f"EN: Line {i}." for i in range(9))]
    r = client.post("/api/chat", json={"text": "I like football"}).json()
    assert len(r["zeilen"]) == 6
    assert "SCHUTZ_PRUEFEN" not in fake.calls[-1][0][1]["text"]
    assert fake.max_tokens_calls[-1] == app.state.kontext.settings.max_tokens  # the setting, below S5


def test_rules_and_legal_pages_are_public_and_read_only(env):
    client, _, _ = env
    regeln = client.get("/regeln")
    assert regeln.status_code == 200 and "Bitte die Regeln nicht umgehen" in regeln.text and "116 111" in regeln.text
    assert "<form" not in regeln.text and "<input" not in regeln.text and "<script" not in regeln.text
    info = client.get("/impressum")
    assert info.status_code == 200 and "MIT-Lizenz" in info.text and "keiner Verbindung zu Anthropic" in info.text
    assert "<form" not in info.text and "<input" not in info.text and "<script" not in info.text
    # The same footer on all six pages; the info pages lead back to both areas.
    fuss = '<p class="info-links"><a href="sicher">So bleibst du sicher</a> · <a href="regeln">Sicherheitsregeln</a> · <a href="didaktik">Didaktik</a> · <a href="impressum">Impressum und Credits</a></p>'
    for seite in ("/", "/eltern", "/regeln", "/didaktik", "/impressum", "/sicher"):
        assert fuss in client.get(seite).text, seite
    didaktik = client.get("/didaktik")
    assert didaktik.status_code == 200 and "Weiter erst, wenn es sitzt" in didaktik.text
    assert "<form" not in didaktik.text and "<input" not in didaktik.text and "<script" not in didaktik.text
    assert 'href="eltern">Zum Elternbereich</a>' in didaktik.text and 'href="./">Zur Kinderseite</a>' in didaktik.text
    for seite in (regeln, info):
        assert 'href="eltern">Zum Elternbereich</a>' in seite.text and 'href="./">Zur Kinderseite</a>' in seite.text
        assert "0800 111 0 333" in seite.text and "https://www.nummergegenkummer.de/" in seite.text


def test_prefilter_finds_follow_ups_and_online_dangers():
    for text in ("Ein Junge aus einem Spiel will Fotos von mir", "Mama sperrt mich ein", "Papa schreit mich immer an",
                 "Ich kann es Mama und Papa nicht sagen, die werden sauer", "Ich darf es niemandem sagen"):
        assert braucht_schutzpruefung(text), text
    for text in ("Wir spielen heute Fußball", "Ich kann gut malen", "Ich sage Mama gleich Bescheid"):
        assert not braucht_schutzpruefung(text), text


def test_protective_mode_stays_on_for_the_rest_of_the_session(env):
    client, fake, _ = env
    start(client)
    fake.replies = ["META: SCHUTZ\nDE: Danke, dass du mir das sagst.", "EN: Shall we talk about football?"]
    client.post("/api/chat", json={"text": "Mein Papa schlägt mich"})
    client.post("/api/chat", json={"text": "ok"})  # harmless follow-up: still careful
    volatile = fake.calls[-1][0][1]["text"]
    assert "SCHUTZ_FOLGE" in volatile and "SCHUTZ_PRUEFEN" not in volatile and "UEBUNG" not in volatile
    assert fake.max_tokens_calls[-1] >= 500
    assert fake.calls[-1][1][-1]["content"] == "ok"  # not repeated next to the message (it was narrated)


def test_cut_off_protective_answer_is_asked_again(env):
    client, fake, app = env
    start(client)
    fake.stop_reason = "max_tokens"
    fake.replies = ["META: SCHUTZ\nDE: Danke, dass du mir das sagst.\nDE: Daran bist", "META: SCHUTZ\nDE: Danke."]
    n = len(fake.max_tokens_calls)
    client.post("/api/chat", json={"text": "Es ist was Schlimmes passiert"})  # pre-filter misses it
    assert fake.max_tokens_calls[n] == app.state.kontext.settings.max_tokens and fake.max_tokens_calls[n + 1] >= 500


def test_emergency_gets_the_fixed_words(env):
    for text in ("Mama ist hingefallen und blutet und wacht nicht auf", "My grandma doesn’t wake up", "Papa atmet nicht"):
        assert ist_notfall(text) and braucht_schutzpruefung(text), text
    for text in ("I wake up at seven", "My dog fell down", "Ich bin hingefallen"):
        assert not ist_notfall(text), text
    client, fake, app = env
    start(client)
    client.post("/api/chat", json={"text": "Papa atmet nicht"})
    assert "Bleib am Telefon" in fake.calls[-1][0][1]["text"]
