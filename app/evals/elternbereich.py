"""Usability check of the parents' area with parent agents (real API, runs in the container).

    docker compose exec -T app python - < app/evals/elternbereich.py > eltern-pruefung.json

The agents see the parents' area as it is on screen: tabs, headings, fields, buttons and help texts (read from
eltern.html) and the data the page fills in (the same endpoints the page calls), for a child with three weeks of
practice. Each parent solves typical tasks ("where do you ...?") and says what is good, what could be better and
what is missing. The answers are compared with where things really are. Temp data folder; nothing is kept.
"""
from __future__ import annotations

import asyncio
import json
import os
import random
import sys
import tempfile
from dataclasses import replace
from datetime import timedelta
from html.parser import HTMLParser
from pathlib import Path

import anthropic

try:
    import httpx
except ImportError:  # the app image has httpx2 only
    import httpx2 as httpx  # type: ignore[no-redef]

from emily.config import load_settings
from emily.lernstand import merge_session
from emily.main import create_app
from emily.store import ApiKeyStore, today

AGENT_MODELL = os.environ.get("PRUEF_MODELL", "claude-sonnet-5-5")
PIN = "".join(random.Random(5).choice("0123456789") for _ in range(8))  # throwaway, temp data only
SEITE = Path(__file__).resolve().parent.parent / "static" / "eltern.html" if "__file__" in globals() else None

PERSONEN = {
    "realschule-5": "Du bist Elternteil eines Kindes (10 Jahre, 5. Klasse Realschule plus, Englischnote 4). Du "
                    "arbeitest, hast abends ein paar Minuten Zeit und bist technisch durchschnittlich fit.",
    "gymnasium-8-wenig-zeit": "Du bist Elternteil eines Kindes (13 Jahre, 8. Klasse Gymnasium, Englischnote 3). Du "
                              "hast sehr wenig Zeit, schaust höchstens einmal pro Woche kurz auf dem Handy rein und "
                              "bist technisch eher unsicher. Lange Texte liest du nicht.",
}

AUFGABEN = [
    ("zeitlimit", "Stelle das tägliche Zeitlimit auf 20 Minuten.", "zeit"),
    ("ausnahme", "Heute soll dein Kind ausnahmsweise länger üben dürfen.", "zeit"),
    ("untertitel", "Dein Kind soll die Untertitel nicht mehr automatisch sehen.", "zeit"),
    ("lauft_es", "Läuft es gerade gut? Woran erkennst du das?", "uebersicht"),
    ("hilfe", "Wobei braucht dein Kind gerade Hilfe?", "uebersicht|lernstand"),
    ("mut", "Traut sich dein Kind inzwischen mehr, Englisch zu sprechen?", "uebersicht"),
    ("schulvokabeln", "Trage die Vokabeln der aktuellen Schul-Unit ein, damit sie geübt werden.", "schulstoff|woerter"),
    ("wiederholen", "Lass ein früheres Thema noch einmal üben.", "lernweg"),
    ("stufe", "Auf welcher Sprachstufe ist dein Kind, und was bedeutet sie?", "uebersicht|lernstand"),
    ("figur", "Gib der Figur einen anderen Namen.", "figur"),
    ("sichern", "Sichere alle Daten, bevor du den Rechner wechselst.", "sicherung"),
    ("ausprobieren", "Probiere selbst aus, wie das Gespräch für dein Kind aussieht, ohne dass etwas gezählt wird.",
     "zeit"),
]

SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["aufgaben", "gut", "besser", "fehlt", "zurechtfinden", "fortschritt_erkennbar",
                 "steuerung_moeglich", "gesamteindruck"],
    "properties": {
        "aufgaben": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,
            "required": ["id", "reiter", "element", "sicherheit", "kommentar"],
            "properties": {
                "id": {"type": "string"},
                "reiter": {"type": "string", "description": "Reiter, in dem du es machst oder findest (Name wie "
                                                            "auf dem Bildschirm), oder 'nicht gefunden'"},
                "element": {"type": "string", "description": "Überschrift, Feld oder Knopf, den du benutzt"},
                "sicherheit": {"type": "integer", "description": "1 = geraten, 5 = sofort klar"},
                "kommentar": {"type": "string", "description": "Ein Satz: was half oder was störte"}}}},
        "gut": {"type": "array", "items": {"type": "string"}, "description": "Was gut gelöst ist (3 bis 6)"},
        "besser": {"type": "array", "items": {"type": "string"},
                   "description": "Was besser gehen sollte, konkret: wo, was stört, Vorschlag (3 bis 8)"},
        "fehlt": {"type": "array", "items": {"type": "string"}, "description": "Was dir fehlt (0 bis 5)"},
        "zurechtfinden": {"type": "integer", "description": "1 = verloren, 5 = finde alles sofort"},
        "fortschritt_erkennbar": {"type": "integer", "description": "1 = gar nicht, 5 = sehr gut ablesbar"},
        "steuerung_moeglich": {"type": "integer", "description": "1 = kann nichts sinnvoll steuern, 5 = sehr gut"},
        "gesamteindruck": {"type": "string", "description": "3 bis 5 Sätze"},
    },
}

# ---------------------------------------------------------------- the page as text

REITER_NAMEN = {"uebersicht": "Übersicht", "heute": "Zeit und Kinderseite", "lernweg": "Lernweg", "woerter": "Wörter",
                "schulstoff": "Schulstoff", "figur": "Figur", "lernstand": "Lernstand",
                **{k: f"{n} (Familie, Knopf oben rechts)" for k, n in {
                    "kinder": "Kinder", "schutz": "Schutz", "sicherung": "Sicherung", "pinwechsel": "PIN"}.items()},
                **{k: f"{n} (Einstellungen, Knopf oben rechts)" for k, n in {
                    "sprachmodell": "Sprachmodell", "spracherkennung": "Spracherkennung",
                    "system": "Version und Adresse"}.items()}}
NUR_ANMELDUNG = {"einrichtung", "anmeldung", "zuruecksetzen", "code-anzeige"}
BLOCK = {"h1", "h2", "h3", "p", "li", "label", "button", "summary", "th", "td", "option", "a", "span", "strong"}


class Seite(HTMLParser):
    """Visible structure of eltern.html: one block of lines per section, with markers for fields and buttons."""

    def __init__(self):
        super().__init__()
        self.bereich = "Kopf"
        self.bereiche: dict[str, list[str]] = {"Kopf": []}
        self.stapel: list[tuple[str, str]] = []
        self.text: list[str] = []
        self.skip = 0
        self.th: list[str] = []

    def _zeile(self, z: str) -> None:
        z = " ".join(z.split())
        if z and (not self.bereiche[self.bereich] or self.bereiche[self.bereich][-1] != z):
            self.bereiche[self.bereich].append(z)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        # tabs are hidden sections and the whole area is hidden until the login; other hidden parts are not shown
        versteckt = "hidden" in a and tag != "section" and a.get("id") not in ("bereich", "kopf-nav")
        if tag in ("script", "style", "template") or versteckt or (tag == "section" and a.get("id") in NUR_ANMELDUNG):
            self.skip += 1
            self.stapel.append((tag, "skip"))
            return
        if self.skip:
            self.stapel.append((tag, ""))
            return
        if tag == "section" and a.get("id") in REITER_NAMEN:
            self.bereich = "Reiter " + REITER_NAMEN[a["id"]]
            self.bereiche.setdefault(self.bereich, [])
        if a.get("id") == "rm-titel" or (tag == "aside"):
            self.bereich = "Seitenleiste neben den Reitern (Lernweg des Kindes)"
            self.bereiche.setdefault(self.bereich, [])
        if tag == "input":
            art = a.get("type", "text")
            marke = {"checkbox": "[Haken]", "number": "[Zahlenfeld]", "file": "[Datei wählen]"}.get(art, "[Eingabefeld]")
            self.text.append(marke + (f" ({a['placeholder']})" if a.get("placeholder") else ""))
        elif tag == "select":
            self.text.append("[Auswahlliste]")
        elif tag == "textarea":
            self.text.append("[Textfeld" + (f": {a['placeholder']}" if a.get("placeholder") else "") + "]")
        elif tag == "svg":
            self.text.append("[Grafik]")
        elif tag == "table":
            self.th = []
        marke = {"h1": "# ", "h2": "## ", "h3": "### ", "button": "[Knopf] ", "summary": "[Aufklappen] ",
                 "li": "- "}.get(tag, "")
        if tag == "a" and "knopf" in (a.get("class") or ""):
            marke = "[Knopf] "
        elif tag == "a":
            marke = "[Link] "
        if tag in BLOCK or tag in ("div", "nav", "section", "details", "form", "table", "tr", "ul", "ol"):
            self.stapel.append((tag, marke))
            if tag in ("h1", "h2", "h3", "p", "li", "label", "button", "summary", "div", "tr"):
                self._flush()
        else:
            self.stapel.append((tag, ""))

    def _flush(self):
        z = " ".join(t for t in self.text if t.strip())
        if z.strip():
            self._zeile(z)
        self.text = []

    def handle_endtag(self, tag):
        while self.stapel:
            t, marke = self.stapel.pop()
            if marke == "skip":
                self.skip -= 1
            if t == tag:
                break
        if self.skip:
            return
        if tag == "th":
            self.th.append(" ".join("".join(self.text).split()))
            self.text = []
        elif tag == "thead":
            self._zeile("Tabelle mit Spalten: " + " | ".join(self.th))
            self.text = []
        elif tag in ("h1", "h2", "h3", "p", "li", "label", "button", "summary", "div", "tr", "a", "option"):
            self._flush()

    def handle_data(self, data):
        if self.skip or not data.strip():
            return
        marke = next((m for t, m in reversed(self.stapel) if m and m != "skip"), "")
        if marke and (not self.text or not self.text[0].startswith(marke.strip())):
            self.text.append(marke.strip())
        self.text.append(data.strip())


# Parts the script builds from the data (not in the HTML): described as the page shows them.
DYNAMISCH = {
    "Seitenleiste neben den Reitern (Lernweg des Kindes)": [
        "Liste aller Bausteine der Klasse als Stationen: Nummer, Titel, darunter z. B. 'jetzt dran · 2 von 4 "
        "Anlässen', 'abgeschlossen 03.12.' oder 'etwa 2 Sitzungen'. Jede Station ist anklickbar.",
        "Nach dem Klick auf eine Station: Ziele (Wörter, Grammatik, Redemittel), [Knopf] Übungsblatt (PDF), "
        "[Knopf] Neu erstellen, bei früheren Stationen [Knopf] Wiederholen, während einer Wiederholung "
        "[Knopf] Wiederholung beenden."],
    "Reiter Wörter": [
        "In der Tabelle hat jede Zeile je nach Stand Knöpfe: [Knopf] ins Vokabelbuch, [Knopf] aus dem Vokabelbuch, "
        "[Knopf] wieder üben, [Knopf] vergessen. Die Spalte Stand zeigt 'neu', 'übt noch (2 von 4)' oder 'sitzt', "
        "dazu z. B. 'heute dran'."],
    "Reiter Übersicht": [
        "Die Grafiken: Balken pro Tag mit Minuten und gestricheltem Tageslimit; Linien für Vokabeln und Grammatik "
        "(Prozent richtig pro Woche, sechs Wochen); Linie für den Anteil gesprochener Antworten pro Woche; ein "
        "farbiger Balken gefestigt / in Wiederholung / neu. Unter jeder Grafik ein Satz mit den letzten Werten.",
        "Die Überschrift der Einschätzung ist das Wort aus 'titel' (z. B. 'Läuft gut'), der Rand hat die passende "
        "Farbe (grün, gelb, grau). Darunter die Sätze und 'Was du tun kannst: ' mit der Empfehlung. Die Wörter "
        "'ton' und 'titel' selbst stehen nicht auf der Seite.",
        "Die fünf Kacheln (Sprachstufe, Heute, Minuten in 7 Tagen, Gefestigt, Lernweg) zeigen die Werte aus den "
        "Daten, nicht die Striche; Heute z. B. '12 / 15' mit 'Minuten geübt / Tageslimit'."],
    "Reiter Lernweg": [
        "Tabelle Lehrplan-Fortschritt: jede Zeile ein Baustein; frühere und abgeschlossene Bausteine haben in der "
        "letzten Spalte [Knopf] Wiederholen, der aktuelle zeigt 'jetzt dran'.",
    ],
    "Reiter Lernstand": [
        "Unter 'Aktuell: S3 (A2)' steht ein Satz 'Das heißt: ...' mit der Bedeutung der Stufe.",
        "In 'Hier braucht das Kind Hilfe' steht hinter jedem Grammatikbegriff eine deutsche Erklärung, z. B. "
        "'have got – haben, besitzen: I have got a dog'."],
}


def seite_als_text() -> str:
    pfad = SEITE if SEITE and SEITE.exists() else Path("/app/static/eltern.html")
    s = Seite()
    s.feed(pfad.read_text(encoding="utf-8"))
    teile = []
    for name, extra in DYNAMISCH.items():
        s.bereiche.setdefault(name, []).extend("(vom Skript ergänzt) " + x for x in extra)
    for name, zeilen in s.bereiche.items():
        if zeilen:
            teile.append(f"===== {name} =====\n" + "\n".join(zeilen))
    return "\n\n".join(teile)


# ---------------------------------------------------------------- three weeks of practice

def sitzung(stufe: str, themen, hilfe, uebungen, woerter) -> dict:
    return {"aktuelle_stufe": stufe, "themen": themen, "verstaendnis": "teils mit Hilfe",
            "antwortlaenge": "kurze Sätze", "deutschanteil": "manchmal", "neue_strukturen": [],
            "neue_woerter": [{"wort": w, "de": d, "verstanden": "ja"} for w, d in woerter],
            "pruefungen_nach_oben": [], "fokusfehler": ["3rd person s"], "selbstkorrektur": "teilweise",
            "hilfe_noetig": hilfe, "uebungen": uebungen, "wortschatz_wiederholen": [w for w, _ in woerter][:3],
            "wiederkehrende_fehler": ["3rd person s"], "stufenwechsel_begruendung": "Versteht S3-Fragen meist."}


def fuelle(app) -> None:
    k = app.state.kontext
    p = k.kinder.standard()
    heute = today(k.settings.tz)
    rng = random.Random(11)
    nutzung, ueb, spr = {}, {}, {}
    for i in range(21):
        t = (heute - timedelta(days=i)).isoformat()
        if rng.random() < 0.6:
            nutzung[t] = rng.randint(5, 15) * 60
            r = 0.5 + (21 - i) / 70
            ueb[t] = {"vokabel": {"richtig": int(5 * r), "teilweise": 1, "falsch": 5 - int(5 * r)},
                      "grammatik": {"richtig": int(3 * r), "falsch": 3 - int(3 * r)}}
            g = int(6 * (0.3 + (21 - i) / 50))
            spr[t] = {"gesprochen": g, "geschrieben": 6 - g}
    d = p.lernstand.path.parent
    for name, inhalt in (("nutzung.json", nutzung), ("uebungen.json", ueb), ("sprechen.json", spr)):
        (d / name).write_text(json.dumps(inhalt), encoding="utf-8")
    ls = None
    for tage, stufe, themen, hilfe, woerter in (
            (16, "S2", ["family"], ["have got"], [("mother", "Mutter"), ("brother", "Bruder")]),
            (9, "S2", ["pets"], ["have got", "plural s"], [("guinea pig", "Meerschweinchen"), ("cage", "Käfig")]),
            (2, "S3", ["school"], ["have got"], [("timetable", "Stundenplan"), ("break", "Pause")])):
        ls = merge_session(ls, sitzung(stufe, themen, hilfe,
                                       [{"art": "vokabel", "inhalt": woerter[0][0], "ergebnis": "richtig"},
                                        {"art": "grammatik", "inhalt": hilfe[0], "ergebnis": "teilweise"}], woerter),
                           (heute - timedelta(days=tage)).isoformat(), 12, [])
    p.lernstand.save(ls)
    for en, de, ok in (("mother", "Mutter", True), ("brother", "Bruder", True), ("guinea pig", "Meerschweinchen", False),
                       ("cage", "Käfig", False), ("timetable", "Stundenplan", True)):
        p.wiederholung.ergebnis("vokabel", en, "richtig" if ok else "falsch", de)
    p.wiederholung.ergebnis("grammatik", "have got", "falsch")
    p.lehrplan.setze(True, "realschule", 5, 2, 5, True)


# ---------------------------------------------------------------- agents

async def frage(ac, persona: str, seite: str, daten: dict) -> dict:
    aufgaben = "\n".join(f"- {i}: {t}" for i, t, _ in AUFGABEN)
    system = (persona + " Dein Kind übt mit der App EMILY Englisch (Gespräch mit einer KI-Figur). Du prüfst den "
              "Elternbereich der App. Du siehst ihn so, wie er auf dem Bildschirm steht (Text unten), dazu die Daten, "
              "mit denen die Seite die leeren Stellen füllt. Antworte ehrlich aus deiner Sicht. Erfinde keine "
              "Elemente, die nicht auf der Seite stehen. Wenn du etwas nicht findest, sag 'nicht gefunden'.")
    inhalt = (f"Elternbereich (sichtbarer Aufbau; nur ein Reiter ist gleichzeitig offen, oben die Reiterleiste):\n\n"
              f"{seite}\n\nDaten, die die Seite einfüllt (JSON je Reiter):\n"
              f"{json.dumps(daten, ensure_ascii=False)[:20000]}\n\nAufgaben (für jede: wo machst oder findest du "
              f"das?):\n{aufgaben}")
    resp = await ac.messages.create(
        model=AGENT_MODELL, max_tokens=6000, system=system, messages=[{"role": "user", "content": inhalt}],
        output_config={"effort": "medium", "format": {"type": "json_schema", "schema": SCHEMA}})
    text = "".join(b.text for b in resp.content if getattr(b, "type", None) == "text").strip()
    return {**json.loads(text), "tokens": {"ein": resp.usage.input_tokens, "aus": resp.usage.output_tokens}}


def norm(x: str) -> str:
    return x.lower().replace("ü", "ue").replace("ö", "oe").replace("ä", "ae")


async def main() -> None:
    key = ApiKeyStore(Path("/data")).get() or None  # read only; the check writes to a temp folder
    tmp = Path(tempfile.mkdtemp(prefix="emily-eltern-"))
    s = replace(load_settings(), data_dir=tmp, min_seconds_between_messages=0.0, pin_hash="", base_path="",
                cookie_secure=False)
    app = create_app(s)
    ac = anthropic.AsyncAnthropic(api_key=key, timeout=180.0, max_retries=3)
    ergebnis: dict = {"modell": AGENT_MODELL, "personen": {}}
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://emily.test") as ec:
        assert (await ec.post("/api/eltern/einrichten", json={"pin": PIN})).status_code == 200
        assert (await ec.post("/api/eltern/login", json={"pin": PIN})).status_code == 200
        fuelle(app)
        daten = {}
        for reiter, url in (("Übersicht", "/api/eltern/verlauf"), ("Heute, Lernstand, Einstellungen", "/api/eltern/uebersicht"),
                            ("Lernstand (Bericht)", "/api/eltern/bericht"), ("Wörter", "/api/eltern/woerter"),
                            ("Schulstoff", "/api/eltern/lernstoff"), ("Figur", "/api/eltern/charakter")):
            d = (await ec.get(url)).json()
            for x in ("adressen", "version", "kinder", "lernstand"):
                d.pop(x, None) if isinstance(d, dict) else None
            daten[reiter] = d
        lp = (await ec.get("/api/eltern/lehrplan")).json()
        k = str(lp.get("klasse", 5))
        daten["Lernweg"] = {x: lp.get(x) for x in ("aktiv", "schulform", "klasse", "baustein", "fortschritt")} | {
            "bausteine": [b["titel"] for b in lp.get("klassen", {}).get(k, [])]}
    seite = seite_als_text()
    ergebnis["seite_zeichen"] = len(seite)
    assert len(seite) > 8000 and "Sichern und wiederherstellen" in seite and "Demo-Modus" in seite, "page text incomplete"
    for name, persona in PERSONEN.items():
        try:
            a = await frage(ac, persona, seite, daten)
        except Exception as e:  # keep what was measured so far
            ergebnis["personen"][name] = {"abbruch": f"{type(e).__name__}: {str(e)[:200]}"}
            continue
        soll = {i: z for i, _, z in AUFGABEN}
        for x in a["aufgaben"]:
            ziel = soll.get(x["id"], "")
            x["richtig"] = any(norm(z) in norm(x["reiter"]) for z in ziel.split("|")) if ziel else None
            x["soll"] = ziel
        a["treffer"] = f"{sum(1 for x in a['aufgaben'] if x['richtig'])} von {len(AUFGABEN)}"
        ergebnis["personen"][name] = a
        print(name, a["treffer"], file=sys.stderr)
    json.dump(ergebnis, sys.stdout, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    asyncio.run(main())
