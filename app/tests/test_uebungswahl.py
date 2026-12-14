"""The figure chooses the exercise word that fits the conversation (emily/uebung.py)."""
import pytest

from emily.llm import LLMError
from emily.parser import parse_reply
from emily.uebung import abrufbar, gewaehlt, loesung_verbergen

from .conftest import start

WOERTER = [("pencil case", "Federmäppchen"), ("aunt", "Tante"), ("team", "Mannschaft")]
LISTE = [{"art": "vokabel", "inhalt": en, "de": de, "quelle": "wiederholung"} for en, de in WOERTER]
ANGEBOT = {**LISTE[0], "auswahl": LISTE}


@pytest.fixture
def kind(env):
    client, fake, app = env
    p = app.state.kontext.kinder.standard()
    for en, de in WOERTER:
        p.wiederholung.neu("vokabel", en, sofort=True, de=de)
    start(client)
    sag = lambda text: client.post("/api/chat", json={"text": text}).json()  # noqa: E731
    sess = next(iter(app.state.kontext.sessions._s.values()))
    return sag, fake, p.wiederholung, sess


@pytest.mark.parametrize("antwort,wort", [
    ("EN: Great!\nDE: Hm, Mannschaft … wie heißt das noch mal auf Englisch?\nMETA: WAHL 3", "team"),
    ("EN: Great!\nDE: Hm, Mannschaft … wie heißt das noch mal auf Englisch?", "team"),  # number forgotten
    ("EN: Great!\nDE: Hm, Mannschaft … wie heißt das noch mal auf Englisch?\nMETA: WAHL 1", "team"),  # wrong number
    ("EN: What do we call the people who play together?\nMETA: WAHL 3", "team"),  # from B1 on: no German word
    ("EN: Great! What else do you like?", None),
    ("EN: Great!\nMETA: WAHL 7", None),
])
def test_the_visible_text_tells_which_word_was_taken(antwort, wort):
    p = parse_reply(antwort)
    assert (gewaehlt(ANGEBOT, p) or {}).get("inhalt") == wort
    assert not any("WAHL" in ln.text for ln in p.lines)


def test_the_solution_is_hidden():
    p = parse_reply("EN: Cool! Teams play on Saturday.\nDE: Hm, Mannschaft … wie heißt das noch mal auf Englisch?\n"
                    "WORT: team = Mannschaft")
    assert loesung_verbergen(LISTE[2], p)
    assert [ln.text for ln in p.lines] == ["Cool!", "Hm, Mannschaft … wie heißt das noch mal auf Englisch?"]
    assert p.woerter == []  # the word list stands beside the conversation
    p = parse_reply("EN: Is it a team or a club?")
    assert not loesung_verbergen(LISTE[2], p) and len(p.lines) == 1  # nothing would be left: no recall
    ende = "\nDE: Hm, Mannschaft … wie heißt das noch mal auf Englisch?"
    for en, bleibt in [("EN: Saturday sounds fun, and you're part of a real team!", "Saturday sounds fun."),
                       ("EN: Your team plays well!", "I see."),
                       ("EN: Fun! Before you go, you meet your team.", "Fun!"),
                       ("EN: Nice! Do you win a lot?", "Nice!"),  # one question is enough
                       ("EN: Do you win a lot?", "Do you win a lot?")]:
        p = parse_reply(en + ende)
        assert loesung_verbergen(LISTE[2], p)
        assert [ln.text for ln in p.lines] == [bleibt, "Hm, Mannschaft … wie heißt das noch mal auf Englisch?"]
    p = parse_reply("EN: Nice! You need your team." + ende)
    assert loesung_verbergen({**LISTE[2], "de": ""}, p) and p.lines[0].text == "Nice!"  # German meaning unknown
    neu = {**LISTE[2], "quelle": "neu"}
    assert loesung_verbergen(neu, parse_reply("EN: My team is great."))  # a new word is meant to be shown
    assert not abrufbar("Hamster", "hamster")


def test_result_counts_for_the_chosen_word(kind):
    sag, fake, w, sess = kind
    fake.replies = ["EN: Cool!", "EN: Nice!\nDE: Hm, Mannschaft … wie heißt das noch mal auf Englisch?\nMETA: WAHL 3",
                    "EN: Yes!\nMETA: UEBUNG VOKABEL RICHTIG"]
    sag("hi")
    sag("I play football")
    hinweis = fake.calls[-1][0][1]["text"]
    assert all(de in hinweis for _, de in WOERTER) and "META: WAHL" in hinweis
    sag("team")
    daten = w.all()
    assert daten["vokabel|team"]["richtig"] == 1
    uebergangen = [k for k, v in daten.items() if v["uebergangen"]]
    assert len(uebergangen) == 1 and uebergangen != ["vokabel|team"]  # only the most urgent one
    assert sess.geuebt == {"vokabel|team"}


def test_a_word_passed_over_twice_is_set(kind):
    sag, fake, w, _ = kind
    dran = w.kandidaten("vokabel", set(), 1)[0]["inhalt"]
    w.uebergehen("vokabel", dran)
    w.uebergehen("vokabel", dran)
    sag("hi")
    sag("I play football")
    hinweis = fake.calls[-1][0][1]["text"]
    assert f'WIEDERHOLUNG des Wortes "{dran}"' in hinweis and "META: WAHL" not in hinweis
    w.ergebnis("vokabel", dran, "richtig")
    assert w.all()[f"vokabel|{dran}"]["uebergangen"] == 0


def test_a_word_just_said_is_not_asked(kind):
    sag, fake, _, _ = kind
    sag("hi")
    sag("My aunt is nice")
    hinweis = fake.calls[-1][0][1]["text"]
    assert "Mannschaft" in hinweis and "Tante" not in hinweis


def test_a_question_of_the_child_is_answered_first(kind):
    sag, fake, _, _ = kind
    sag("hi")
    sag("How do you know that I own a dog")  # spoken: no question mark
    assert "UEBUNG_FAELLIG" not in fake.calls[-1][0][1]["text"]
    sag("And do you like dogs?")  # waits only once
    assert "UEBUNG_FAELLIG" in fake.calls[-1][0][1]["text"]


def test_no_result_without_an_exercise(kind, monkeypatch):
    sag, fake, w, sess = kind
    sag("hi")

    async def kaputt(*a, **kw):
        raise LLMError()
    with monkeypatch.context() as m:
        m.setattr(fake, "complete", kaputt)
        sag("I play football")
    assert sess.uebung_ziel is None and sess.exercise_scored
    sag("hello?")
    assert "UEBUNG_AUSWERTEN" not in fake.calls[-1][0][1]["text"]


def test_unclear_choice_counts_for_no_word(kind):
    sag, fake, w, _ = kind
    fake.replies = ["EN: Cool!", "EN: What do you like?", "EN: Yes!\nMETA: UEBUNG VOKABEL RICHTIG"]
    for t in ("hi", "I play football", "pizza"):
        sag(t)
    assert all(v["richtig"] == 0 for v in w.all().values())


def test_passed_over_survives_a_backup(kind):
    _, _, w, _ = kind
    w.uebergehen("vokabel", "aunt")
    w.replace(w.all())
    assert w.all()["vokabel|aunt"]["uebergangen"] == 1
