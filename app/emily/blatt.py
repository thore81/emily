"""Worksheet ("Übungsblatt") with the new words of a session as a PDF.

A small PDF writer without extra libraries: standard fonts (Helvetica, Courier) in WinAnsi
encoding, A4, page breaks. Characters outside Windows-1252 become "?".
"""
from __future__ import annotations

import random
from datetime import date

A4_W, A4_H = 595.28, 841.89
RAND = 56.0
BLAU = (0.247, 0.478, 0.620)
GRAU = (0.4, 0.4, 0.4)
SCHWARZ = (0.13, 0.13, 0.13)
LINIE = (0.8, 0.8, 0.8)

# Helvetica widths (1/1000 em) for ASCII 32..126, from the standard AFM.
_HW = [278, 278, 355, 556, 556, 889, 667, 191, 333, 333, 389, 584, 278, 333, 278, 278,
       556, 556, 556, 556, 556, 556, 556, 556, 556, 556, 278, 278, 584, 584, 584, 556,
       1015, 667, 667, 722, 722, 667, 611, 778, 722, 278, 500, 667, 556, 833, 722, 778,
       667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 278, 278, 278, 469, 556,
       333, 556, 556, 500, 556, 556, 278, 556, 556, 222, 222, 500, 222, 833, 556, 556,
       556, 556, 333, 500, 278, 556, 500, 722, 500, 500, 500, 334, 260, 334, 584]
_BASIS = str.maketrans("äöüÄÖÜéèêáàâóòôúùûíìîçñ«»–", "aouAOUeeeaaaooouuuiiicn\"\"-")
FONTS = {"F1": "Helvetica", "F2": "Helvetica-Bold", "F3": "Courier"}


def breite(text: str, groesse: float, font: str = "F1") -> float:
    if font == "F3":
        return len(text) * 0.6 * groesse
    w = 0
    for ch in text.translate(_BASIS):
        o = ord(ch)
        w += _HW[o - 32] if 32 <= o <= 126 else (611 if ch == "ß" else 556)
    return w / 1000 * groesse * (1.07 if font == "F2" else 1.0)


def umbrechen(text: str, max_breite: float, groesse: float, font: str = "F1") -> list[str]:
    zeilen, aktuell = [], ""
    for wort in text.split():
        probe = f"{aktuell} {wort}" if aktuell else wort
        if aktuell and breite(probe, groesse, font) > max_breite:
            zeilen.append(aktuell)
            aktuell = wort
        else:
            aktuell = probe
    return zeilen + [aktuell] if aktuell else zeilen or [""]


def _pdf_text(text: str) -> str:
    raw = text.encode("cp1252", errors="replace").decode("latin-1")
    return raw.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


class Seiten:
    """Collects drawing commands per page; y runs top-down from the top margin."""

    def __init__(self):
        self.seiten: list[list[str]] = []
        self.neue_seite()

    def neue_seite(self) -> None:
        self.ops: list[str] = []
        self.seiten.append(self.ops)
        self.y = RAND

    def platz(self, hoehe: float) -> None:
        if self.y + hoehe > A4_H - RAND:
            self.neue_seite()

    def text(self, x: float, text: str, groesse: float, font: str = "F1", farbe=SCHWARZ) -> None:
        r, g, b = farbe
        self.ops.append(f"BT {r:.3f} {g:.3f} {b:.3f} rg /{font} {groesse:.1f} Tf "
                        f"{x:.2f} {A4_H - self.y - groesse:.2f} Td ({_pdf_text(text)}) Tj ET")

    def linie(self, x1: float, x2: float, y: float, farbe=LINIE, dicke: float = 0.6) -> None:
        r, g, b = farbe
        yy = A4_H - y
        self.ops.append(f"{r:.3f} {g:.3f} {b:.3f} RG {dicke:.2f} w {x1:.2f} {yy:.2f} m {x2:.2f} {yy:.2f} l S")

    def absatz(self, text: str, groesse: float = 11, font: str = "F1", farbe=SCHWARZ, x: float = RAND) -> None:
        for z in umbrechen(text, A4_W - RAND - x, groesse, font):
            self.platz(groesse * 1.45)
            self.text(x, z, groesse, font, farbe)
            self.y += groesse * 1.45

    def ueberschrift(self, text: str) -> None:
        self.platz(70)  # keep a heading together with the first rows
        self.y += 16
        self.text(RAND, text, 14, "F2")
        self.y += 20
        self.linie(RAND, A4_W - RAND, self.y, BLAU, 1.5)
        self.y += 10

    def zeile(self, zellen: list[tuple[float, float, str, str, float]], abstand: float = 8,
              trennlinie: bool = False, schreiblinie: tuple[float, float] | None = None, farbe=SCHWARZ) -> None:
        """One table row. zellen: (x, breite, text, font, groesse); texts wrap within their width."""
        umbr = [umbrechen(t, w, g, f) for x, w, t, f, g in zellen]
        hoehe = max(len(u) * g * 1.4 for u, (_, _, _, _, g) in zip(umbr, zellen, strict=True)) + abstand
        self.platz(hoehe)
        for u, (x, _, _, f, g) in zip(umbr, zellen, strict=True):
            for z in u:
                self.text(x, z, g, f, farbe)
                self.y += g * 1.4
            self.y -= len(u) * g * 1.4
        if schreiblinie:
            self.linie(schreiblinie[0], schreiblinie[1], self.y + zellen[0][4] * 1.25, GRAU, 0.8)
        self.y += hoehe
        if trennlinie:
            self.linie(RAND, A4_W - RAND, self.y - abstand / 2)

    def als_pdf(self, titel: str) -> bytes:
        objs: list[bytes] = []

        def add(body: bytes) -> int:
            objs.append(body)
            return len(objs)

        font_ids = {k: add(f"<< /Type /Font /Subtype /Type1 /BaseFont /{v} /Encoding /WinAnsiEncoding >>".encode())
                    for k, v in FONTS.items()}
        fonts = " ".join(f"/{k} {i} 0 R" for k, i in font_ids.items())
        pages_id = len(objs) + 1
        objs.append(b"")  # placeholder for /Pages
        kids = []
        for ops in self.seiten:
            stream = "\n".join(ops).encode("latin-1")
            cid = add(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream")
            kids.append(add(f"<< /Type /Page /Parent {pages_id} 0 R /MediaBox [0 0 {A4_W} {A4_H}] "
                            f"/Resources << /Font << {fonts} >> >> /Contents {cid} 0 R >>".encode()))
        objs[pages_id - 1] = (f"<< /Type /Pages /Kids [{' '.join(f'{k} 0 R' for k in kids)}] "
                              f"/Count {len(kids)} >>").encode()
        info = add(f"<< /Title ({_pdf_text(titel)}) /Producer (EMILY) >>".encode("latin-1"))
        catalog = add(f"<< /Type /Catalog /Pages {pages_id} 0 R >>".encode())

        out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        offsets = []
        for i, body in enumerate(objs, 1):
            offsets.append(len(out))
            out += b"%d 0 obj\n" % i + body + b"\nendobj\n"
        xref = len(out)
        out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
        out += b"".join(b"%010d 00000 n \n" % o for o in offsets)
        out += (f"trailer\n<< /Size {len(objs) + 1} /Root {catalog} 0 R /Info {info} 0 R >>\n"
                f"startxref\n{xref}\n%%EOF\n").encode()
        return bytes(out)


def _salat(wort: str, rnd: random.Random) -> str:
    b = list(wort.lower())
    for _ in range(10):
        rnd.shuffle(b)
        if "".join(b) != wort.lower():
            return " ".join(b)
    return " ".join(reversed(wort.lower()))


def uebungsblatt(woerter: list[dict], name: str, tag: date, rnd: random.Random | None = None) -> bytes:
    """Child page: new words of a session. woerter: [{"en", "de"}] (already filtered). Returns the PDF bytes."""
    datum = tag.strftime("%d.%m.%Y")
    return _blatt("Meine neuen Wörter", f"Aus dem Gespräch mit {name} am {datum}", woerter, [],
                  f"Meine neuen Wörter – {datum}", rnd)


def _ohne_symbole(text: str) -> str:
    """Emojis and other signs the standard fonts do not have: left out instead of "?"."""
    return " ".join(text.encode("cp1252", errors="ignore").decode("cp1252").split())


def mitschrift_blatt(eintraege: list[dict], name: str, tag: date) -> bytes:
    """Child page: the conversation with the quiet corrections under the child's sentences, then the corrections
    again to try without looking. eintraege: Session.display, already without protective parts."""
    datum = tag.strftime("%d.%m.%Y")
    x, w = RAND + 80, A4_W - 2 * RAND - 80
    p = Seiten()
    p.text(RAND, "Mein Gespräch", 22, "F2")
    p.y += 30
    p.absatz(f"Mit {name} am {datum}", 10, farbe=GRAU)
    p.y += 10

    korrekturen: list[dict] = []
    for e in eintraege:
        if e["wer"] == "kind":
            fehler = e.get("korrektur") or []
            p.zeile([(RAND, 74, "Ich", "F2", 11), (x, w, _ohne_symbole(e["text"]), "F1", 11)],
                    abstand=2 if fehler else 8)
            for i, f in enumerate(fehler):
                text = f"Besser: {_ohne_symbole(f['besser'])}"
                if f.get("beispiel"):
                    text += f"   (Genauso: {_ohne_symbole(f['beispiel'])})"
                p.zeile([(x, w, text, "F2", 10)], abstand=8 if i == len(fehler) - 1 else 2, farbe=BLAU)
            korrekturen += fehler
        else:
            text = _ohne_symbole(" ".join(z["text"] for z in e.get("zeilen", [])))
            p.zeile([(RAND, 74, _ohne_symbole(name), "F1", 11), (x, w, text, "F1", 11)], farbe=GRAU)

    if korrekturen:
        p.ueberschrift("Kannst du es jetzt besser?")
        p.absatz("Schreib den Teil richtig auf, ohne oben nachzusehen. Die Lösungen stehen auf der letzten Seite.",
                 10, farbe=GRAU)
        p.y += 6
        for i, f in enumerate(korrekturen, 1):
            p.zeile([(RAND, A4_W - 2 * RAND, f"{i}. {_ohne_symbole(f['gesagt'])}", "F1", 12)], abstand=4)
            p.zeile([(RAND, 60, "Besser:", "F1", 11)], abstand=14, schreiblinie=(RAND + 50, A4_W - RAND))
    p.y += 10
    p.absatz("Hier stehen nur die wichtigsten Verbesserungen, nicht jeder Fehler. Manchmal hat die App dich falsch "
             "verstanden oder irrt sich. Frag dann nach.", 10, farbe=GRAU)
    p.absatz("Schau dir das gern mit jemandem zusammen an.", 10, farbe=GRAU)

    if korrekturen:
        p.neue_seite()
        p.text(RAND, "Lösungen", 16, "F2")
        p.y += 26
        for i, f in enumerate(korrekturen, 1):
            p.absatz(f"{i}. {_ohne_symbole(f['besser'])}", 11)
    return p.als_pdf(f"Mein Gespräch – {datum}")


def baustein_blatt(titel: str, untertitel: str, woerter: list[dict], grammatik: list[dict], tag: date,
                   rnd: random.Random | None = None) -> bytes:
    """Parents' area: worksheet for one building block of the course, with vocabulary and grammar.
    grammatik: [{"thema", "anleitung", "saetze": [{"satz" (with ___), "loesung"}]}]."""
    return _blatt(titel, f"{untertitel} · {tag.strftime('%d.%m.%Y')}", woerter, grammatik, titel, rnd)


def _blatt(titel: str, untertitel: str, woerter: list[dict], grammatik: list[dict], pdf_titel: str,
           rnd: random.Random | None) -> bytes:
    rnd = rnd or random.Random()
    w = [x for x in woerter if x.get("en") and x.get("de")]
    buchst = "abcdefghijklmnopqrstuvwxyz"
    sp1, sp2 = RAND, 300.0
    p = Seiten()

    for z in umbrechen(titel, A4_W - 2 * RAND, 22, "F2"):
        p.text(RAND, z, 22, "F2")
        p.y += 30
    p.absatz(untertitel, 10, farbe=GRAU)
    p.y += 2
    p.absatz("Name: ______________________", 11)

    nr = 0
    if w:
        nr += 1
        p.ueberschrift(f"{nr}. Wortliste")
        p.zeile([(sp1, 230, "English", "F1", 9), (sp2, 240, "Deutsch", "F1", 9)], abstand=4, trennlinie=True,
               farbe=GRAU)
        for x in w:
            p.zeile([(sp1, 230, x["en"], "F2", 12), (sp2, 240, x["de"], "F1", 12)], trennlinie=True)
        p.y += 4
        p.absatz("Tipp: Decke eine Spalte mit einem Blatt ab und sag die Wörter laut.", 10, farbe=GRAU)

    verb = w[:]
    if len(verb) > 12:
        verb = rnd.sample(verb, 12)
    rechts = list(range(len(verb)))
    rnd.shuffle(rechts)
    if len(verb) >= 2:
        nr += 1
        p.ueberschrift(f"{nr}. Verbinde: Was passt zusammen?")
        for i, x in enumerate(verb):
            p.zeile([(sp1, 230, f"{i + 1}. {x['en']}", "F2", 12),
                     (sp2, 240, f"{buchst[i % 26]})  {verb[rechts[i]]['de']}", "F1", 12)])
        p.y += 6
        p.absatz("   ".join(f"{i + 1} – ___" for i in range(len(verb))), 12)

    if w:
        nr += 1
        p.ueberschrift(f"{nr}. Wie heißt das auf Englisch?")
        reihe = w[:]
        rnd.shuffle(reihe)
        for x in reihe:
            p.zeile([(sp1, 230, x["de"], "F1", 12)], abstand=12, schreiblinie=(sp2, A4_W - RAND))

    salat = [x for x in w if x["en"].isascii() and x["en"].isalpha() and len(x["en"]) >= 3][:8]
    if salat:
        nr += 1
        p.ueberschrift(f"{nr}. Buchstabensalat")
        p.absatz("Die Buchstaben sind durcheinander. Schreib das Wort richtig.", 10, farbe=GRAU)
        p.y += 4
        for x in salat:
            p.zeile([(sp1, 150, _salat(x["en"], rnd), "F3", 12), (215, 140, f"({x['de']})", "F1", 11)],
                    abstand=12, schreiblinie=(370, A4_W - RAND))

    for g in grammatik:
        nr += 1
        p.ueberschrift(f"{nr}. Grammatik: {g['thema']}")
        if g.get("anleitung"):
            p.absatz(g["anleitung"], 10, farbe=GRAU)
            p.y += 4
        for i, z in enumerate(g["saetze"], 1):
            p.zeile([(sp1, A4_W - 2 * RAND, f"{i}. " + z["satz"].replace("___", "__________"), "F1", 12)], abstand=10)

    p.neue_seite()
    p.text(RAND, "Lösungen", 16, "F2")
    p.y += 26
    if len(verb) >= 2:
        pos = {orig: i for i, orig in enumerate(rechts)}
        loes = ", ".join(f"{i + 1} – {buchst[pos[i] % 26]}" for i in range(len(verb)))
        p.absatz(f"Verbinde: {loes}", 11)
        p.y += 6
    if w:
        p.absatz("Englisch: " + "; ".join(f"{x['de']} = {x['en']}" for x in w), 11)
        p.y += 6
    for g in grammatik:
        p.absatz(f"{g['thema']}: " + "; ".join(f"{i}. {z['loesung']}" for i, z in enumerate(g["saetze"], 1)), 11)
        p.y += 6
    return p.als_pdf(pdf_titel)
