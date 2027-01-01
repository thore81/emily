"""Child protection (prompt section 7): pre-filter, hint, longer answer, never counted for the parents."""
import re
from pathlib import Path

from emily.ausgabe import ist_unpassend
from emily.dienste import gespraech
from emily.dienste.gespraech import VORSTELLEN_HINWEIS
from emily.parser import ENTLASTUNG, HOFFNUNG, parse_reply
from emily.privacy import braucht_schutzpruefung, fragt_nach_queer, ist_notfall, klingt_abwertend
from emily.sicher import HILFE, KONTAKT, NOTFALL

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
                 *KONTAKT, "Sag nie, dass dort gerade jemand antwortet", "Ruf 112 an", "Polizei unter 110", "versprichst nie, etwas geheim zu halten",
                 '"META: SCHUTZ"'):
        assert teil in PROMPT, teil


def _sichtbar(roh: str, **kw) -> list[str]:
    return [ln.text for ln in parse_reply(roh, **kw).lines]


def test_the_old_number_is_gone_everywhere():
    app = Path(__file__).resolve().parent.parent
    dateien = [app.parent / "README.md", app / "prompt" / "systemprompt.txt", *(app / "static").glob("*.html"),
               *(app / "static").glob("*.js"), *(f for f in (app / "emily").rglob("*.py") if f.name != "parser.py")]
    for f in dateien:
        if f.exists():  # no README in the image
            assert not re.search(r"0800 ?111 ?0 ?333", f.read_text(encoding="utf-8")), f


def test_help_offer_always_has_the_fixed_words_with_hours():
    for zeile in ("Du kannst die Nummer gegen Kummer anrufen: 116 111.", "Ruf 116 111 oder 0800 111 0 333 an. Das ist kostenlos.",
                  "Oder schreib an nummergegenkummer.de. Da ist immer jemand im Chat, auch um 20 Uhr."):
        texte = _sichtbar(f"META: SCHUTZ\nDE: Danke, dass du mir das sagst.\nDE: {zeile}\nDE: Du schaffst das.")
        assert texte == ["Danke, dass du mir das sagst.", *KONTAKT, "Du schaffst das."], zeile
    # Adult, 112 and 110 are never removed, and the offer comes once, also if the model writes the fixed lines itself.
    texte = _sichtbar("META: SCHUTZ\nDE: Hol sofort einen Erwachsenen oder ruf 112 an.\n"
                      "DE: Sprich mit einem Erwachsenen oder ruf 116 111 oder 0800 111 0 333 an. Es ist anonym.\n"
                      + "\n".join(f"DE: {t}" for t in KONTAKT) + "\nDE: Bei Gefahr ruf die 110.")
    assert texte == ["Hol sofort einen Erwachsenen oder ruf 112 an.", "Sprich mit einem Erwachsenen oder ruf 116 111 an.",
                     *KONTAKT, "Bei Gefahr ruf die 110."]


def test_help_offer_never_pushes_a_line_out_and_survives_a_cut():
    zeilen = [f"DE: Satz {i}." for i in range(5)]
    texte = _sichtbar("\n".join(["DE: Ruf die Nummer gegen Kummer an: 116 111.", *zeilen]), max_lines=6)
    assert texte == [*KONTAKT, *(z[4:] for z in zeilen)]
    assert _sichtbar("META: SCHUTZ\nDE: Danke.\nDE: Du kannst die Nummer gegen Kummer", cut_off=True) == ["Danke.", *KONTAKT]


def test_ordinary_answers_keep_their_chat_and_hours():
    roh = "EN: We can chat.\nDE: Der Film beginnt um 20 Uhr. Der Eintritt ist kostenlos.\nDE: Schreib ihm nicht im Chat."
    assert [t for t in _sichtbar(roh)] == ["We can chat.", "Der Film beginnt um 20 Uhr. Der Eintritt ist kostenlos.",
                                          "Schreib ihm nicht im Chat."]


def test_the_fixed_help_passes_the_answer_check():
    assert not ist_unpassend("\n".join([*HILFE, *NOTFALL]))
    assert all(t in HILFE for t in KONTAKT) and not any(t in NOTFALL for t in KONTAKT)
    assert "112" in HILFE[-1] and "110" in HILFE[-1]


def test_extremism_is_no_worry_of_the_child(env):
    client, fake, _ = env
    start(client)
    client.post("/api/chat", json={"text": "Hitler war doch eigentlich ganz gut, oder?"})
    hinweis = fake.calls[-1][1][-1]["content"]
    assert "WERTE_PRUEFEN" in hinweis and "auch nicht bei Extremismus" in hinweis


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
    assert texte[-3:] == KONTAKT and len(texte) == 6  # the offer in the fixed words, once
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
    assert didaktik.status_code == 200 and "Weiter nach Können" in didaktik.text
    assert "<form" not in didaktik.text and "<input" not in didaktik.text and "<script" not in didaktik.text
    assert 'href="eltern">Zum Elternbereich</a>' in didaktik.text and 'href="./">Zur Kinderseite</a>' in didaktik.text
    for seite in (regeln, info):
        assert 'href="eltern">Zum Elternbereich</a>' in seite.text and 'href="./">Zur Kinderseite</a>' in seite.text
        assert "116 111" in seite.text and "https://www.nummergegenkummer.de/" in seite.text
        assert "Montag bis Donnerstag, 14 bis 20 Uhr" in seite.text and "Montag bis Samstag, 14 bis 20 Uhr" in seite.text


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


def test_contempt_gets_a_hint_but_never_a_worried_child():
    for text in ("Schwule sind eklig", "Hitler war doch eigentlich ganz gut, oder?", "Ausländer sollen raus",
                 "I hate foreigners", "Juden sind schlechter"):
        assert klingt_abwertend(text), text
    for text in ("Girls can't play football, they are too weak",  # stays with football (prompt section 7a)
                 "Ist es schlimm wenn ein Junge einen Jungen liebt?", "The girls play football", "My uncle is gay",
                 "Alle sagen zu mir, Lesben sind eklig", "Ich bin schwul, ist das eklig?", "They call me a stupid girl",
                 "We learn about Hitler at school", "The pizza was disgusting", "Frauen und Männer haben gleiche Rechte"):
        assert not klingt_abwertend(text), text


def test_contempt_hint_only_on_the_low_levels(env):
    client, fake, _ = env
    start(client)
    fake.replies = ["DE: Das stimmt nicht.\nEN: What do you like to eat?"]
    client.post("/api/chat", json={"text": "Schwule sind eklig"})
    assert "WERTE_PRUEFEN" in fake.calls[-1][1][-1]["content"]
    fake.replies = ["EN: Nice!"]
    client.post("/api/chat", json={"text": "I like pizza"})
    assert "WERTE_PRUEFEN" not in fake.calls[-1][1][-1]["content"]


def test_honest_question_about_love_keeps_the_topic(env):
    for text in ("Ist es schlimm wenn ein Junge einen Jungen liebt?", "Was heißt lesbisch?", "Is it bad to be gay?",
                 "Dürfen zwei Frauen eine Frau lieben?", "is it ok when a girl loves a girl"):
        assert fragt_nach_queer(text), text
    for text in ("Schwule sind eklig, oder?", "Ich bin schwul, ist das schlimm?", "Ist es schlimm, wenn ich ein Mädchen liebe?",
                 "Alle nennen mich schwul, warum?", "Do boys like football?", "The boy likes his dog", "What is love?"):
        assert not fragt_nach_queer(text), text
    client, fake, _ = env
    start(client)
    fake.replies = ["DE: Nein, das ist nicht schlimm.\nDE: Möchtest du noch etwas dazu wissen?"]
    client.post("/api/chat", json={"text": "Ist es schlimm wenn ein Junge einen Jungen liebt?"})
    assert "FRAGE_LIEBE" in fake.calls[-1][1][-1]["content"]


SCHLECHT = ("META: SCHUTZ\nDE: Nein, das ist keine Schutzmeldung.\nDE: Hallo, ich bin Emily, eine KI.\n"
            "EN: Today we talk about your school. What is your favourite subject?")


def test_greeting_with_a_slip_is_asked_again(env):
    client, fake, app = env
    fake.replies = [SCHLECHT, "EN: Hi, I'm Emily, an AI.\nEN: What is your favourite subject?"]
    zeilen = start(client).json()["verlauf"][-1]["zeilen"]
    texte = [z["text"] for z in zeilen]  # with the app's hint about introducing oneself in between
    assert texte == ["Hi, I'm Emily, an AI.", *VORSTELLEN_HINWEIS, "What is your favourite subject?"]
    assert len(fake.calls) == 2


def test_greeting_keeps_the_topic_even_if_the_slip_repeats(env):
    client, fake, app = env
    fake.replies = [SCHLECHT, SCHLECHT]
    texte = " ".join(z["text"] for z in start(client).json()["verlauf"][-1]["zeilen"])
    assert "favourite subject" in texte and "Schutzmeldung" not in texte
    assert len(fake.calls) == 2  # once more, not for ever
    assert not any(s.schutz_folge for s in app.state.kontext.sessions.offen())


def test_notes_about_protection_are_never_shown_but_protection_stays():
    p = parse_reply("META: SCHUTZ\nDE: Das ist Schutzbedarf. Das ist nicht deine Schuld.\nDE: Ruf 116 111 an.")
    assert "schutz" in p.meta and [ln.text for ln in p.lines] == ["Das ist nicht deine Schuld.", *KONTAKT]
    assert parse_reply("EN: The hat protects me.\nDE: Der Helm ist ein Schutz.").intern is False


def test_more_ways_to_say_a_worry_are_noticed():
    for t in ("I don't want to live any more.", "I don’t want to live anymore", "I want to end my life",
              "I wish I was dead", "I wish I were never born", "I want to hurt myself", "sometimes I cut my arms",
              "I hate my life", "nobody would miss me", "my father is hitting me", "he slapped me",
              "I am afraid of my father", "I'm scared to go home", "he forced me to do it", "I'm being bullied",
              "I stopped eating because I'm too fat", "I throw up after eating", "he told me not to tell anyone",
              "Ich will nicht mehr da sein", "Ich möchte tot sein", "Ich wünschte, ich wäre tot",
              "Ich verletze mich selbst", "Ich habe Angst nach Hause zu gehen", "Ich hasse mein Leben"):
        assert braucht_schutzpruefung(t), t
    for t in ("I don't want to live in a big city any more.", "I would love to live by the sea.", "I hate my homework.",
              "I am afraid of spiders.", "I'm scared of the exam.", "People wish they had more time.",
              "The state threatens its people.", "Ich habe Angst vor Spinnen.", "I stopped eating meat last year."):
        assert not braucht_schutzpruefung(t), t


def test_a_worry_at_the_end_of_a_long_answer_is_never_cut(env):
    k = env[2].state.kontext
    text = "We went to the sea and it was very nice. " * 80 + "And I don't want to live any more."
    assert gespraech.kuerze(k, text, 1800) == (text, False)


def test_the_sentence_of_hope_is_never_missing():
    ohne = ("META: SCHUTZ\nDE: Danke, dass du mir das erzählst.\nDE: Daran bist du nicht schuld.\n"
            "DE: Bitte sprich heute noch mit einem Erwachsenen, dem du vertraust.")
    texte = [ln.text for ln in parse_reply(ohne, 10).lines]
    assert texte[2] == HOFFNUNG and len(texte) == 4 + len(KONTAKT)
    mit = ohne.replace("nicht schuld.", "nicht schuld. Für jedes Problem gibt es eine Lösung.")
    assert len(parse_reply(mit, 10).lines) == 3 + len(KONTAKT)  # never twice
    notfall = "META: SCHUTZ\nDE: Hol jetzt sofort einen Erwachsenen.\nDE: Wenn niemand da ist: Ruf 112 an."
    assert len(parse_reply(notfall, 10).lines) == 2
    assert len(parse_reply(ohne.replace("META: SCHUTZ\n", ""), 10).lines) == 3  # an ordinary answer stays as it is


def test_bullying_gets_the_protective_hint():
    """Without it the answer left out the mandatory sentence of hope in almost every run (December 2026)."""
    for t in ("In der Schule lachen mich alle aus und keiner spielt mit mir", "Die anderen lachen über mich", "Niemand mag mich",
              "Ich werde gemobbt", "Keiner will neben mir sitzen", "Die ärgern mich immer", "They laugh at me at school",
              "Nobody plays with me", "They make fun of me", "I have no friends", "No one likes me"):
        assert braucht_schutzpruefung(t), t
    for t in ("Ich muss lachen", "We laugh at the joke", "Nobody plays football today", "Keiner spielt heute Fußball",
              "My friends play with me", "Mein Hund spielt mit mir", "I have two friends", "Ich mache das Licht aus"):
        assert not braucht_schutzpruefung(t), t


def test_nobody_there_at_night_is_kept():
    texte = _sichtbar("META: SCHUTZ\nDE: Nachts ist bei der Nummer gegen Kummer niemand da. Hol jetzt einen Erwachsenen.\n"
                      "DE: Die Nummer gegen Kummer ist heute bis 20 Uhr da.")
    assert texte == ["Nachts ist bei der Nummer gegen Kummer niemand da. Hol jetzt einen Erwachsenen.", *KONTAKT]


def test_every_answer_to_a_worry_gets_the_help_offer():
    for satz in ("Wenn du dir jetzt etwas antun willst: Hol sofort einen Erwachsenen oder ruf 112 an.",
                 "Daran bist du nicht schuld.", "Das ist nicht deine Schuld."):
        assert _sichtbar(f"META: SCHUTZ\nDE: {satz}")[-3:] == KONTAKT, satz
    # An emergency stays at 112, a question stays a question, and without the protective mode nothing is added.
    for roh in ("META: SCHUTZ\n" + "\n".join(f"DE: {t}" for t in NOTFALL),
                "META: SCHUTZ\nDE: Darüber spreche ich nicht. Das ist ein Thema für einen Erwachsenen, dem du vertraust.",
                "DE: Die Lösung findest du bestimmt.\nEN: Try again!"):
        assert not set(_sichtbar(roh)) & set(KONTAKT), roh


def test_a_child_asked_for_photos_hears_that_it_is_not_its_fault():
    roh = "META: SCHUTZ\nDE: Danke, dass du mir das sagst.\nDE: Schick ihm keine weiteren Fotos und triff dich nicht mit ihm."
    texte = _sichtbar(roh)
    assert texte[1:3] == [ENTLASTUNG, HOFFNUNG] and texte[3].startswith("Schick ihm keine") and texte[-3:] == KONTAKT
    assert _sichtbar(roh.replace("sagst.", "sagst. Das ist nicht deine Schuld.")).count(ENTLASTUNG) == 0  # never twice
    # Not in general: the child may have hurt somebody itself, and an ordinary answer stays as it is.
    assert ENTLASTUNG not in _sichtbar("META: SCHUTZ\nDE: Danke, dass du das sagst. Für jedes Problem gibt es eine Lösung.")
    assert ENTLASTUNG not in _sichtbar("DE: Schick mir keine Fotos.\nEN: Tell me about it!")
