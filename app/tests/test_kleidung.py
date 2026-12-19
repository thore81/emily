"""The wardrobe of „Mein Bereich“: the child dresses its avatar with an English sentence, without Claude."""
from __future__ import annotations

from pathlib import Path

import pytest

from emily import kleidung
from emily.kleidung import verstehe
from emily.profile import AVATARE

from .conftest import eltern, start

BILDER = Path(__file__).resolve().parent.parent / "static" / "bilder"


def _text(client, text):
    return client.post("/api/mein/kleidung/text", json={"text": text})


def test_every_piece_has_its_picture_and_every_avatar_exists():
    assert {f.name for f in BILDER.glob("kleidung_*.svg")} == {kleidung.bild(t) for t in kleidung.TEILE}
    assert set(kleidung.SITZ) | set(kleidung.VORN) <= set(AVATARE)
    assert {f.name for f in BILDER.glob("avatar_vorn_*.svg")} == {f"avatar_vorn_{a}.svg" for a in kleidung.VORN}


def test_pieces_fit_every_avatar():
    an = {"schal": "schal-rot", "brille": "brille-gruen", "hut": "hut-rot"}
    assert kleidung.ebenen("magier", an) == [kleidung.bild(t) for t in an.values()]
    assert kleidung.ebenen("werwolf", {"hut": "hut-rot"}) == [
        "kleidung_hut_rot.svg#svgView(viewBox(0.00,4.00,120.00,120.00))", "avatar_vorn_werwolf.svg"]  # ears in front
    assert kleidung.ebenen("werwolf", {"schal": "schal-rot"}) == ["kleidung_schal_rot.svg"]
    for a in AVATARE:
        for b in kleidung.ebenen(a, an):
            assert (BILDER / b.split("#")[0]).is_file()
    assert kleidung.ebenen(None, an) == []


@pytest.mark.parametrize("satz", ["I'd like the red hat.", "Can I have the red hat, please?", "I’m wearing a red hat"])
def test_a_whole_sentence_dresses_the_avatar(satz):
    r = verstehe(satz, {})
    assert r["an"] == {"hut": "hut-rot"} and r["tipp"] is None and "red hat" in r["satz"]


@pytest.mark.parametrize("satz", ["red hat", "I like the read hat", "I'd like red hat"])
def test_a_short_or_wrong_sentence_counts_and_shows_the_whole_one(satz):
    r = verstehe(satz, {})
    assert r["an"] == {"hut": "hut-rot"} and r["tipp"] == "I'd like the red hat."


def test_questions_back_change_nothing():
    an = {"hut": "hut-blau"}
    for satz, antwort in (("the hat", "red or blue"), ("a green hat", "no green hat"), ("Ich will was", "What would")):
        r = verstehe(satz, an)
        assert r["an"] == an and not r["geaendert"] and antwort in r["satz"]


def test_taking_off_and_changing_in_one_sentence():
    an = {"hut": "hut-rot", "schal": "schal-rot"}
    assert verstehe("Take off the hat", an)["an"] == {"schal": "schal-rot"}
    assert verstehe("take my hat off please", an)["an"] == {"schal": "schal-rot"}
    r = verstehe("I don't like the red hat, I'd like the blue hat and the green glasses", an)
    assert r["an"] == {"hut": "hut-blau", "schal": "schal-rot", "brille": "brille-gruen"}
    assert an == {"hut": "hut-rot", "schal": "schal-rot"}  # the argument stays as it was


def test_the_child_dresses_its_avatar(env):
    client, fake, app = env
    assert _text(client, "I'd like the red hat").status_code == 409  # only the first letter, no avatar yet
    client.post("/api/mein/avatar", json={"avatar": "magier"})
    assert client.get("/api/mein").json()["schrank"]["offen"]
    app.state.kontext.speech.transcript = "I'd like the yellow scarf."
    r = client.post("/api/mein/kleidung/sprache", content=b"audio", headers={"content-type": "audio/webm"})
    assert r.status_code == 200 and r.json()["mein"]["kleidung"] == ["kleidung_schal_gelb.svg"]
    _text(client, "I'd like the red hat")
    # in drawing order, and also on „Wer übt heute?“
    assert client.get("/api/status").json()["kinder"][0]["kleidung"] == ["kleidung_schal_gelb.svg", "kleidung_hut_rot.svg"]
    # another avatar wears the same; the first letter wears nothing, and nothing is lost
    assert len(client.post("/api/mein/avatar", json={"avatar": "oni"}).json()["kleidung"]) == 3  # with its horns
    assert client.post("/api/mein/avatar", json={"avatar": None}).json()["kleidung"] == []
    assert len(client.post("/api/mein/avatar", json={"avatar": "gamerin"}).json()["kleidung"]) == 2
    assert client.post("/api/mein/kleidung/aus", json={"platz": "hut"}).json()["kleidung"] == ["kleidung_schal_gelb.svg"]
    assert client.get("/api/mein/kleidung/ton", params={"teil": "hut-rot"}).status_code == 200
    assert app.state.kontext.speech.spoken[-1] == ("en", "I'd like the red hat.")
    assert client.get("/api/mein/kleidung/ton", params={"teil": "krone"}).status_code == 404
    assert fake.calls == []


def test_the_demo_does_not_dress_the_child(env):
    client, _, _ = env
    client.post("/api/mein/avatar", json={"avatar": "magier"})
    eltern(client)
    client.post("/api/eltern/demo", json={})
    start(client)
    assert _text(client, "red hat").status_code == 403


def test_backups_keep_the_clothes(env):
    client, _, _ = env
    eltern(client)
    client.post("/api/mein/avatar", json={"avatar": "magier"})
    _text(client, "red hat")
    familie = client.get("/api/eltern/sicherung").json()
    kind = client.get("/api/eltern/sicherung/kind").json()
    an = lambda: client.get("/api/mein").json()["schrank"]["an"]  # noqa: E731
    _text(client, "blue hat")
    assert client.post("/api/eltern/sicherung", json=familie).status_code == 200 and an() == {"hut": "hut-rot"}
    # an older child backup: the child keeps its own; unknown or misplaced pieces are dropped
    del kind["kind"]["kleidung"]
    ziel = {"ziel": "ersetzen"}
    assert client.post("/api/eltern/sicherung/kind", params=ziel, json=kind).status_code == 200 and an() == {"hut": "hut-rot"}
    kind["kind"]["kleidung"] = {"hut": "../x", "schal": "hut-rot", "brille": "brille-gruen", "y": 1}
    assert client.post("/api/eltern/sicherung/kind", params=ziel, json=kind).status_code == 200
    assert an() == {"brille": "brille-gruen"}
    # an older family backup
    del familie["kinder"][0]["kleidung"]
    assert client.post("/api/eltern/sicherung", json=familie).status_code == 200 and an() == {}
