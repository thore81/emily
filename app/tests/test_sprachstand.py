"""Quiet corrections next to the conversation and the separate assessment of conversation and grammar."""
import time

from emily.dienste.bericht import sprachstand as stand
from emily.lernstand import clean_file, empty_file, merge_session
from emily.llm import LLMError, anspruch, ist_politisch
from emily.sprachstand import MERKMALE, genug, mitschrift, neue_stufe, pruefe_einschaetzung, pruefe_korrekturen

from .conftest import start

SATZ = "Can you please explain me the rules of this game?"
FEHLER = {"gesagt": "explain me the rules", "besser": "explain the rules to me",
          "beispiel": "She explained the plan to us", "thema": "explain something to somebody",
          "art": "wortstellung"}


def _kind(app):
    return app.state.kontext.kinder.standard()


def test_correction_comes_next_to_the_answer(env):
    client, fake, app = env
    start(client)
    fake.struktur["korrektur"] = {"fehler": [FEHLER]}
    fake.replies = ["EN: Sure, let me explain it to you."]
    r = client.post("/api/chat", json={"text": SATZ}).json()
    assert r["zeilen"] == [{"lang": "en", "text": "Sure, let me explain it to you."}]  # the figure just goes on
    d = client.get(f"/api/korrektur/{r['korrektur']}").json()
    assert d["fehler"] == [{x: FEHLER[x] for x in ("gesagt", "besser", "beispiel")}]
    verlauf = client.get("/api/status").json()["verlauf"]  # still there after a reload
    assert next(e for e in verlauf if e["wer"] == "kind")["korrektur"][0]["besser"] == "explain the rules to me"
    assert _kind(app).wiederholung.bekannt("grammatik", "explain something to somebody")  # comes back later


def test_no_check_where_it_would_be_wrong(env):
    client, fake, app = env
    start(client)
    for text in ("Yes, I do.", "Was heißt Hund auf Englisch?", "Ich weiß das leider nicht und bin müde",
                 "Someone wants photos of me and I am scared"):
        app.state.kontext.sessions.offen()[0].last_message = 0
        assert client.post("/api/chat", json={"text": text}).json()["korrektur"] is None, text
    assert not [c for c in fake.struktur_calls if c[0] == "korrektur"]


def test_a_protective_answer_drops_the_correction(env):
    client, fake, app = env
    start(client)
    fake.struktur["korrektur"] = {"fehler": [FEHLER]}
    fake.replies = ["META: SCHUTZ\nDE: Das ist nicht deine Schuld."]
    assert client.post("/api/chat", json={"text": SATZ}).json()["korrektur"] is None


def test_failed_check_never_disturbs(env, monkeypatch):
    client, fake, app = env
    start(client)

    async def kaputt(*a):
        raise LLMError()
    monkeypatch.setattr(fake, "strukturiert", kaputt)
    r = client.post("/api/chat", json={"text": SATZ}).json()
    assert r["zeilen"] and client.get(f"/api/korrektur/{r['korrektur']}").json() == {"fehler": []}
    assert client.get("/api/korrektur/99").status_code == 404


def test_only_corrections_that_hold():
    def eins(**k):
        return pruefe_korrekturen({"fehler": [{**FEHLER, **k}]}, SATZ, 2, [])
    assert eins()
    assert not eins(gesagt="explain you the rules")  # not what was said
    assert not eins(gesagt="Can you please", besser="can you, please")  # punctuation and case are no errors
    assert not eins(besser="")
    assert eins(beispiel="Can you show me the way?")[0]["beispiel"] == ""  # another verb, another pattern
    assert not pruefe_korrekturen({}, SATZ, 2, [])
    assert len(pruefe_korrekturen({"fehler": [FEHLER, {**FEHLER, "gesagt": "of this game", "besser": "for this game"}]},
                                  SATZ, 1, [])) == 1


def test_rules_for_a_new_level():
    assert neue_stufe("S2", "S8", None, sofort=True) == "S8"  # first assessment, placement
    assert neue_stufe(None, "S3", None, sofort=False) == "S3"
    assert neue_stufe("S5", "S6", None, sofort=False) == "S5"  # one good session is not enough ...
    assert neue_stufe("S5", "S6", "S6", sofort=False) == "S6"  # ... two are
    assert neue_stufe("S5", "S8", None, sofort=False) == "S7"  # far above: up at once
    assert neue_stufe("S7", "S5", None, sofort=False) == "S7"
    assert neue_stufe("S7", "S4", "S5", sofort=False) == "S6"  # down only step by step


def _ergebnis(gespraech, grammatik):
    return {"gespraech": gespraech, "grammatik": grammatik, "begruendung_gespraech": "Wägt ab und fragt zurück.",
            "begruendung_grammatik": "Viele Fehler bei Präpositionen."}


def test_conversation_and_grammar_are_stored_apart():
    ls = merge_session(empty_file("S2"), {"aktuelle_stufe": "S3"}, "2026-12-13", 11, [], _ergebnis("S8", "S6"))
    assert ls["aktuelle_stufe"] == "S8" and ls["stufe_grammatik"] == "S6"
    assert ls["stufenwechsel"][-1]["begruendung"] == "Wägt ab und fragt zurück."
    assert ls["sitzungen"][-1]["einschaetzung"] == {"gespraech": "S8", "grammatik": "S6"}
    assert clean_file(ls) == ls
    ls = merge_session(ls, {"aktuelle_stufe": "S2"}, "2026-12-14", 11, [], _ergebnis("S6", "S7"))
    assert ls["aktuelle_stufe"] == "S8" and ls["stufe_grammatik"] == "S6"  # one session changes nothing
    ls = merge_session(ls, {"aktuelle_stufe": "S7"}, "2026-12-15", 3, [])  # too short: the model's own level
    assert ls["aktuelle_stufe"] == "S7" and ls["stufe_grammatik"] == "S6"


def test_session_end_assesses_the_transcript(env):
    client, fake, app = env
    start(client)
    fake.struktur = {"einschaetzung": _ergebnis("S8", "S6"), "korrektur": {"fehler": [FEHLER]}}
    for _ in range(5):
        app.state.kontext.sessions.offen()[0].last_message = 0
        client.post("/api/chat", json={"text": SATZ})
    client.post("/api/sitzung/ende", json={})
    for _ in range(100):
        ls = _kind(app).lernstand.get()
        if ls:
            break
        time.sleep(0.02)
    assert ls["aktuelle_stufe"] == "S8" and ls["stufe_grammatik"] == "S6"
    auftrag = next(a for art, a in fake.struktur_calls if art == "einschaetzung")
    assert "L: " + SATZ in auftrag and "explain me the rules -> explain the rules to me" in auftrag
    assert "Laufzeitumgebung" not in auftrag
    s = stand(ls, _kind(app).lehrplan.get())
    assert s["gespraech_ger"] == "C1" and s["grammatik_ger"] == "B1+" and not s["vorlaeufig"]


def test_too_little_says_nothing():
    verlauf = [{"role": "user", "content": "[Laufzeitumgebung: start]"}, {"role": "assistant", "content": "EN: Hi!\nDE: Na?"},
               {"role": "user", "content": "hello"}]
    assert mitschrift(verlauf) == [("F", "Hi! Na?"), ("L", "hello")]
    assert not genug(mitschrift(verlauf))


def test_three_long_answers_are_enough_for_the_level():
    lang = ("L", " ".join(["because"] * 60))
    assert genug([lang] * 3) and not genug([lang] * 2) and not genug([("L", "I like it")] * 3)


def test_politics_without_an_own_view():
    assert ist_politisch("How do elections work?") and not ist_politisch("We had a birthday party")
    for stufe in ("S6", "S7", "S8"):
        assert "begründe deine Sicht" in anspruch(stufe) and "begründe deine Sicht" not in anspruch(stufe, True)
        assert "{SICHT}" not in anspruch(stufe) + anspruch(stufe, True)


def test_c1_needs_its_features():
    m = dict.fromkeys(MERKMALE, "deutlich")
    roh = {**_ergebnis("S7", "S6"), "begruendung_gespraech": "L wägt ab."}
    assert pruefe_einschaetzung({**roh, "merkmale": m}, [])["gespraech"] == "S8"
    assert pruefe_einschaetzung({**roh, "gespraech": "S8", "merkmale": {**m, "lenken": "nein", "fluessig": "ansatz"}},
                                [])["gespraech"] == "S7"
    assert pruefe_einschaetzung({**roh, "gespraech": "S4", "merkmale": m}, [])["gespraech"] == "S4"
    assert pruefe_einschaetzung(roh, [])["begruendung_gespraech"] == "Wägt ab."
    assert pruefe_einschaetzung({"gespraech": "S9"}, []) is None


def test_injustice_is_never_a_contested_question():
    # "Good reasons of both sides" made the model quote the defenders of apartheid (behaviour test of 30.12.2026).
    for stufe in ("S6", "S7", "S8"):
        for politisch in (True, False):
            assert "Unrecht gegen Menschen (Apartheid" in anspruch(stufe, politisch)
        # "Supporters of ... argue" is only for contested questions, never for contempt or against democracy.
        hinweis = anspruch(stufe, True)
        assert hinweis.index("(a) Eine Streitfrage") < hinweis.index("Supporters of") < hinweis.index("(b) Es wertet Menschen ab")
        assert "Dann gilt (a) nicht" in hinweis and "(c) Es will die Demokratie abschaffen" in hinweis
