"""German meanings never end up in EN lines: they would be read with the English voice (prompt section 5a)."""
from pathlib import Path

from emily.parser import parse_reply

PROMPT = Path(__file__).resolve().parent.parent / "prompt" / "systemprompt.txt"


def _lines(roh):
    return [(ln.lang, ln.text) for ln in parse_reply(roh).lines]


def test_german_meaning_in_en_line_is_split_off():
    roh = ('EN: Let\'s learn a new word: "to visit" means besuchen. For example: I visit my grandma on Sunday.\n'
           "WORT: to visit = besuchen")
    assert _lines(roh) == [
        ("en", "Let's learn a new word."),
        ("de", "«to visit» heißt besuchen."),
        ("en", "For example: I visit my grandma on Sunday."),
    ]


def test_pronoun_takes_the_word_from_the_wort_line():
    roh = "EN: A name. It means Name.\nWORT: name = Name"
    assert ("de", "«name» heißt Name.") in _lines(roh)


def test_umlaut_marks_german_without_wort_line():
    assert ("de", "«Happy» heißt glücklich.") in _lines("EN: Happy means glücklich.")


def test_known_word_pair_marks_german_meaning():
    """The app knows the pair (word list, vocabulary book, exercise word): no WORT line or umlaut needed."""
    roh = 'EN: Yes, "yesterday" means gestern. Great job remembering it! Now try a whole sentence: Yesterday I ...'
    zeilen = [(ln.lang, ln.text) for ln in parse_reply(roh, paare=(("yesterday", "gestern"),)).lines]
    assert zeilen == [
        ("en", "Yes."),
        ("de", "«yesterday» heißt gestern."),
        ("en", "Great job remembering it! Now try a whole sentence: Yesterday I ..."),
    ]
    assert _lines(roh) == [("en", roh[4:])]  # unknown pair without umlaut: left alone


def test_english_paraphrase_stays_english():
    assert _lines("EN: To chase? It means run after.") == [("en", "To chase? It means run after.")]


def test_correct_de_line_stays_unchanged():
    assert _lines("DE: «To visit» heißt besuchen.") == [("de", "«To visit» heißt besuchen.")]


def test_prompt_says_where_the_german_meaning_goes():
    text = PROMPT.read_text(encoding="utf-8")
    assert "deutsches Wort in einer EN Zeile" in text
