"""Worksheet download as a PDF."""
import random
from datetime import date

from emily.blatt import breite, uebungsblatt, umbrechen

from .conftest import start

WOERTER = [{"en": "chase", "de": "jagen"}, {"en": "whiskers", "de": "Schnurrhaare"},
           {"en": "ice cream", "de": "Eis"}, {"en": "café", "de": "Café (Straße)"}]


def test_pdf_is_valid_and_contains_words():
    pdf = uebungsblatt(WOERTER, "Emily", date(2026, 12, 5), random.Random(1))
    assert pdf.startswith(b"%PDF-1.4") and pdf.rstrip().endswith(b"%%EOF")
    # xref offsets point at the objects
    start_xref = int(pdf[pdf.rindex(b"startxref") + 9:].split()[0])
    assert pdf[start_xref:start_xref + 4] == b"xref"
    n = int(pdf[start_xref:].split()[2])
    for i, line in enumerate(pdf[start_xref:].split(b"\n")[3:3 + n - 1], 1):
        off = int(line[:10])
        assert pdf[off:].startswith(b"%d 0 obj" % i)
    text = pdf.decode("latin-1")
    for s in ["chase", "jagen", "Schnurrhaare", "Meine neuen W\xf6rter", "05.12.2026", "Stra\xdfe", "caf\xe9",
              "Buchstabensalat", "L\xf6sungen"]:
        assert s in text, s
    assert "/Count 2" in text  # solutions on their own page


def test_one_word_and_special_characters():
    pdf = uebungsblatt([{"en": "go (away)", "de": "geh \\ weg ✓"}], "Aaron", date(2026, 1, 2))
    text = pdf.decode("latin-1")
    assert r"go \(away\)" in text and r"geh \\ weg ?" in text
    assert "Verbinde" not in text


def test_many_words_break_pages():
    viele = [{"en": f"word{i}", "de": f"Wort {i}"} for i in range(40)]
    pdf = uebungsblatt(viele, "Emily", date(2026, 12, 5))
    count = int(pdf.decode("latin-1").split("/Count ")[1].split()[0])
    assert count >= 4


def test_wrapping():
    lang = "ein sehr langer deutscher Satz " * 10
    zeilen = umbrechen(lang, 200, 12)
    assert len(zeilen) > 3 and all(breite(z, 12) <= 200 for z in zeilen)


def test_endpoint(env):
    client, fake, _ = env
    assert client.get("/api/uebungsblatt").status_code == 404  # no session yet
    fake.replies = ["EN: Hi!", "DE: «Chase» heißt jagen.\nMETA: WORT chase = jagen"]
    start(client)
    assert client.get("/api/uebungsblatt").status_code == 404  # no words yet
    client.post("/api/chat", json={"text": "What is chase?"})
    r = client.get("/api/uebungsblatt")
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/pdf"
    assert 'filename="woerter-' in r.headers["content-disposition"] and ".pdf" in r.headers["content-disposition"]
    assert r.content.startswith(b"%PDF") and b"chase" in r.content
