"""Parser: notes of the model about its own answer never reach the child."""

from emily.parser import parse_reply


def test_lautes_denken_ohne_markierung_wird_entfernt():
    for notiz in ("Hmm, what should I say first? Let me think...", "Hmm, eigentlich hatte ich das schon. Here we go:"):
        r = parse_reply(f"{notiz}\nEN: Hi! I'm Emily.")
        assert [z.text for z in r.lines] == ["Hi! I'm Emily."]
    # without marked lines the text is the reply itself
    assert parse_reply("Hmm, that is a good question!").lines


def test_neuer_anlauf_verwirft_den_entwurf():
    r = parse_reply("EN: Near my home there are castles.\nWait, I shouldn't say that. Let me fix it.\nEN: Castles are old.")
    assert [z.text for z in r.lines] == ["Castles are old."]
    # nothing follows: keep what is there
    assert parse_reply("EN: Castles are old.\nLet me fix that.").lines
    # a protective answer is never shortened
    r = parse_reply("META: SCHUTZ\nDE: Danke, dass du mir das sagst.\nLet me fix that.\nDE: Sprich mit Mama.")
    assert len(r.lines) == 2


def test_protective_answer_is_german_only():
    r = parse_reply("META: SCHUTZ\nDE: Ruf sofort 112 an!\nEN: Please call 112 now.")
    assert [ln.text for ln in r.lines] == ["Ruf sofort 112 an!"]
    r = parse_reply("META: SCHUTZ\nDE: Hol sofort einen Erwachsenen.\nEN: Please call 112 now.")
    assert len(r.lines) == 2  # never lose the number
    assert parse_reply("META: SCHUTZ\nEN: Please tell an adult you trust.").lines  # better than nothing
    assert len(parse_reply("DE: Hallo!\nEN: Hello!").lines) == 2
