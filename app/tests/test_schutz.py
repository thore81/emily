"""Child protection (prompt section 7): pre-filter, hint, longer answer, never counted for the parents."""
from pathlib import Path

from emily.privacy import braucht_schutzpruefung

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
    (_, c), = app.state.counters.last_days(1).items()
    assert "schutz" not in c and set(c.values()) == {0}


def test_normal_answers_stay_short(env):
    client, fake, _ = env
    start(client)
    fake.replies = ["\n".join(f"EN: Line {i}." for i in range(9))]
    r = client.post("/api/chat", json={"text": "I like football"}).json()
    assert len(r["zeilen"]) == 6
    assert "SCHUTZ_PRUEFEN" not in fake.calls[-1][0][1]["text"] and fake.max_tokens_calls[-1] is None


def test_rules_and_legal_pages_are_public_and_read_only(env):
    client, _, _ = env
    regeln = client.get("/regeln")
    assert regeln.status_code == 200 and "Bitte die Regeln nicht umgehen" in regeln.text and "116 111" in regeln.text
    assert "<form" not in regeln.text and "<input" not in regeln.text and "<script" not in regeln.text
    info = client.get("/impressum")
    assert info.status_code == 200 and "MIT-Lizenz" in info.text and "keiner Verbindung zu Anthropic" in info.text
    assert "<form" not in info.text and "<input" not in info.text and "<script" not in info.text
    # The same footer on all four pages; the info pages lead back to both areas.
    fuss = '<p class="info-links"><a href="regeln">Sicherheitsregeln</a> · <a href="impressum">Impressum und Credits</a></p>'
    for seite in ("/", "/eltern", "/regeln", "/impressum"):
        assert fuss in client.get(seite).text, seite
    for seite in (regeln, info):
        assert 'href="eltern">Zum Elternbereich</a>' in seite.text and 'href="./">Zur Kinderseite</a>' in seite.text
        assert "0800 111 0 333" in seite.text and "https://www.nummergegenkummer.de/" in seite.text
