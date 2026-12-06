"""Built-in courses for Englisch (first foreign language) by school type and grade, Klasse 5 to 13.

Oriented on the RLP Lehrplan Englisch Sekundarstufe I (one plan for all school types, with levels) and the
usual order of topics and grammar; Klasse 6 to 13 are in lehrplan_daten.py. Not the official wording. Emily works through it piece by
piece: each session gets the next two conversation starters ("anlaesse") of the current building block
(Baustein), with its vocabulary and grammar. After a finished session the position moves on.
"""
from __future__ import annotations

from pathlib import Path

from .store import _lock, _read, _write

ANLAESSE_PRO_SITZUNG = 2

KLASSE_5: list[dict] = [
    {
        "titel": "Hello! Das bin ich",
        "anlaesse": ["Sich vorstellen: Name, Alter, Wohnort (nur Ort aus der Ortsliste)",
                     "Buchstabieren: den eigenen Namen oder Lieblingswörter buchstabieren lassen",
                     "Zahlen bis 100: Alter, Hausnummern-Spiel mit erfundenen Zahlen, Telefon-Ratespiel ohne echte Nummern",
                     "Lieblingssachen: favourite colour, food, animal, number"],
        "wortschatz": ["name", "age", "favourite", "colour", "number", "spell", "live", "years old",
                       "nice to meet you", "goodbye"],
        "grammatik": ["to be: I am, you are, he/she/it is", "Fragewörter what, how old, where"],
        "redemittel": ["My name is ...", "I'm ... years old.", "How do you spell ...?"],
    },
    {
        "titel": "Familie und Freunde (allgemein)",
        "anlaesse": ["Eine erfundene Familie beschreiben (z. B. die Familie einer Figur)",
                     "Freunde: was macht einen guten Freund aus?",
                     "Emilys Familie (Persona) erraten lassen: Wer ist wer?",
                     "Steckbrief einer Lieblingsfigur aus Buch oder Film"],
        "wortschatz": ["mother", "father", "sister", "brother", "grandma", "grandpa", "aunt", "uncle",
                       "cousin", "friend", "best friend", "baby"],
        "grammatik": ["have got / has got", "Possessivbegleiter my, your, his, her, our, their",
                      "s-Genitiv: Emily's dog"],
        "redemittel": ["I've got a ...", "Have you got a ...?", "His name is ..."],
    },
    {
        "titel": "Meine Schule",
        "anlaesse": ["Schulfächer: Lieblingsfach und warum",
                     "Im Klassenzimmer: Dinge benennen und raten (I spy with my little eye)",
                     "Der Stundenplan: Was hast du am Montag?",
                     "Uhrzeit: Wann beginnt die Schule, wann ist Pause?",
                     "Schule in England: Schuluniform ja oder nein?"],
        "wortschatz": ["subject", "maths", "German", "English", "PE", "art", "music", "timetable",
                       "break", "pencil case", "ruler", "rubber", "board", "uniform"],
        "grammatik": ["there is / there are", "Plural mit -s (und child/children)",
                      "Imperativ: Open your book!", "Uhrzeit: o'clock, half past, quarter to/past"],
        "redemittel": ["What's your favourite subject?", "What time is it?", "There's a ... on my desk."],
    },
    {
        "titel": "Mein Tag",
        "anlaesse": ["Morgenroutine: Was machst du zuerst am Morgen?",
                     "Wochentage: Was ist dein Lieblingstag und warum?",
                     "Ein normaler Nachmittag nach der Schule",
                     "Wer macht was wie oft? Ratespiel mit always, sometimes, never"],
        "wortschatz": ["get up", "have breakfast", "go to school", "come home", "do homework", "go to bed",
                       "Monday", "weekend", "morning", "afternoon", "evening"],
        "grammatik": ["simple present (I, you, we, they)", "Häufigkeitsadverbien always, usually, often, sometimes, never"],
        "redemittel": ["I usually ...", "On Mondays I ...", "What do you do after school?"],
    },
    {
        "titel": "Hobbys und Freizeit",
        "anlaesse": ["Lieblingshobbys und was man dafür braucht",
                     "Was kannst du gut, was nicht? (can / can't)",
                     "Sport: Mannschaftssport oder allein?",
                     "Was macht deine Lieblingsfigur in ihrer Freizeit? (he/she + -s)",
                     "Fragen-Spiel: Do you like ...? Does Emily like ...?"],
        "wortschatz": ["hobby", "play football", "swim", "ride a bike", "read", "draw", "dance",
                       "play the guitar", "club", "team", "practise"],
        "grammatik": ["simple present 3. Person: he/she/it + -s",
                      "Fragen und Verneinung mit do/does, don't/doesn't", "can / can't"],
        "redemittel": ["Can you ...?", "She likes ...", "I don't like ..."],
    },
    {
        "titel": "Tiere und Haustiere",
        "anlaesse": ["Tier-Ratespiel: It's big. It's grey. What is it?",
                     "Das perfekte Haustier: Was braucht es?",
                     "Tiere im Zoo oder auf dem Bauernhof",
                     "Was fressen Tiere? Was können sie?"],
        "wortschatz": ["pet", "dog", "cat", "rabbit", "guinea pig", "horse", "budgie", "tail", "fur",
                       "feed", "cage", "vet"],
        "grammatik": ["Adjektive vor dem Nomen: a small brown dog", "this/that, these/those"],
        "redemittel": ["What does it eat?", "It's got four legs.", "Is it big or small?"],
    },
    {
        "titel": "Mein Zuhause",
        "anlaesse": ["Mein Traumzimmer beschreiben",
                     "Wo ist die Katze? Versteckspiel mit Präpositionen",
                     "Räume im Haus und was man dort macht",
                     "Ein Haus in England: Wie sieht es aus?"],
        "wortschatz": ["house", "flat", "room", "kitchen", "bathroom", "bedroom", "living room", "garden",
                       "bed", "desk", "cupboard", "shelf", "window"],
        "grammatik": ["Präpositionen des Ortes: in, on, under, next to, behind, in front of",
                      "there is / there are (Wiederholung)"],
        "redemittel": ["Where is ...?", "It's under the bed.", "In my room there's ..."],
    },
    {
        "titel": "Essen und Trinken",
        "anlaesse": ["Lieblingsessen und was du gar nicht magst",
                     "Frühstück in England und in Deutschland",
                     "Rollenspiel im Café: bestellen",
                     "Ein Picknick planen: Was nehmen wir mit?"],
        "wortschatz": ["breakfast", "lunch", "dinner", "sandwich", "apple", "chips", "pizza", "water",
                       "juice", "hungry", "thirsty", "delicious"],
        "grammatik": ["some / any", "I'd like ... / Would you like ...?",
                      "zählbar und nicht zählbar (a banana, some bread)"],
        "redemittel": ["I'd like a ..., please.", "How much is it?", "Can I have ...?"],
    },
    {
        "titel": "Kleidung und Einkaufen",
        "anlaesse": ["Was trägst du heute? Was trägt Emily?",
                     "Rollenspiel im Laden: Kleidung kaufen",
                     "Preise und Geld: pounds and pence",
                     "Kleidung für jedes Wetter"],
        "wortschatz": ["T-shirt", "jeans", "jumper", "shoes", "jacket", "cap", "dress", "size",
                       "price", "cheap", "expensive", "shop"],
        "grammatik": ["present progressive: I'm wearing ..., What are you doing?",
                      "Zahlen und Preise"],
        "redemittel": ["Can I help you?", "I'm looking for ...", "It's too big."],
    },
    {
        "titel": "Geburtstage und Feste",
        "anlaesse": ["Monate und Geburtstage: When is your birthday?",
                     "Die perfekte Geburtstagsparty planen",
                     "Feste in Großbritannien: Halloween, Bonfire Night, Christmas",
                     "Geschenke: Was wünschst du dir?"],
        "wortschatz": ["birthday", "party", "present", "cake", "invitation", "January", "December",
                       "first", "second", "third", "celebrate"],
        "grammatik": ["Ordnungszahlen und Datum: on the 5th of May",
                      "Zeitpräpositionen in, on, at"],
        "redemittel": ["When is your birthday?", "My birthday is in ...", "Happy birthday!"],
    },
    {
        "titel": "Wetter und Jahreszeiten",
        "anlaesse": ["Wie ist das Wetter heute?",
                     "Lieblingsjahreszeit und was man dann macht",
                     "Wetter in England: Regnet es dort wirklich immer?",
                     "Was machst du, wenn es regnet?"],
        "wortschatz": ["weather", "sunny", "rainy", "windy", "cloudy", "snow", "cold", "warm",
                       "spring", "summer", "autumn", "winter"],
        "grammatik": ["present progressive gegen simple present: It's raining now. / It often rains."],
        "redemittel": ["What's the weather like?", "It's sunny.", "In winter I ..."],
    },
    {
        "titel": "In der Stadt",
        "anlaesse": ["Orte in der Stadt: Was gibt es bei dir (nur Ortsliste)?",
                     "Wegbeschreibung spielen: turn left, go straight on",
                     "Ein Tag in London: Was möchtest du sehen?",
                     "Verkehrsmittel: Wie kommst du zur Schule?"],
        "wortschatz": ["town", "street", "station", "library", "park", "supermarket", "museum",
                       "bus", "train", "left", "right", "straight on"],
        "grammatik": ["Imperativ (Wiederholung) bei Wegbeschreibungen",
                      "Objektpronomen me, you, him, her, it, us, them"],
        "redemittel": ["Excuse me, where is ...?", "Turn left.", "It's next to the ..."],
    },
    {
        "titel": "Wochenende und Ferien",
        "anlaesse": ["Was hast du am Wochenende gemacht?",
                     "Die schönsten Ferien: Wo warst du?",
                     "Eine Geschichte gemeinsam erzählen: Yesterday ...",
                     "Gestern bei Emily: Was hat sie erlebt?"],
        "wortschatz": ["yesterday", "last weekend", "holiday", "beach", "trip", "visit", "went", "saw",
                       "had", "was", "were", "fun"],
        "grammatik": ["simple past von be: was / were",
                      "simple past regelmäßiger Verben mit -ed",
                      "häufige unregelmäßige Formen: went, had, saw, did"],
        "redemittel": ["What did you do?", "I went to ...", "It was great!"],
    },
    {
        "titel": "Ausblick: Pläne und Reisen",
        "anlaesse": ["Pläne für die Sommerferien",
                     "Eine Klassenfahrt nach England planen",
                     "Was wirst du morgen machen?",
                     "Rückblick: Was war dein Lieblingsthema dieses Jahr?"],
        "wortschatz": ["plan", "tomorrow", "next week", "travel", "suitcase", "ticket", "ferry",
                       "plane", "hotel", "souvenir"],
        "grammatik": ["going to-Futur (Ausblick, nur wenn das Kind sicher ist)",
                      "Wiederholung simple present und simple past"],
        "redemittel": ["I'm going to ...", "What are you going to do?", "Next week ..."],
    },
]


from .lehrplan_daten import (KLASSE_6, KLASSE_7, KLASSE_8, KLASSE_9, KLASSE_10,  # noqa: E402
                             OBERSTUFE_11, OBERSTUFE_12, OBERSTUFE_13)

KLASSEN: dict[int, list[dict]] = {5: KLASSE_5, 6: KLASSE_6, 7: KLASSE_7, 8: KLASSE_8, 9: KLASSE_9,
                                  10: KLASSE_10, 11: OBERSTUFE_11, 12: OBERSTUFE_12, 13: OBERSTUFE_13}

# Rheinland-Pfalz: Gymnasium and IGS lead to the Abitur after Klasse 13; Realschule plus ends with Klasse 10.
# The Hauptschule no longer exists as a separate school in RLP, it is offered for families from other states.
SCHULFORMEN: dict[str, dict] = {
    "gymnasium": {"name": "Gymnasium", "klassen": list(range(5, 14)),
                  "niveau": "Gymnasium: zügiges Tempo, Grammatik in allen Formen."},
    "igs": {"name": "IGS (Integrierte Gesamtschule)", "klassen": list(range(5, 14)),
            "niveau": "IGS: ab Klasse 7 Kurse auf zwei Niveaus (G und E); richte Tempo und Tiefe nach dem Kind."},
    "realschule": {"name": "Realschule plus", "klassen": list(range(5, 11)),
                   "niveau": "Realschule plus: mittleres Tempo, mehr Wiederholung, Grammatik vor allem in häufigen Formen."},
    "hauptschule": {"name": "Hauptschule", "klassen": list(range(5, 11)),
                    "niveau": "Hauptschule: ruhiges Tempo, viel Wiederholung, Grammatik nur in einfachen, häufigen Formen."},
}

BAUSTEINE = KLASSE_5  # kept for older imports


def sitzungen_fuer(baustein: dict) -> int:
    return -(-len(baustein["anlaesse"]) // ANLAESSE_PRO_SITZUNG)


def bausteine(klasse: int) -> list[dict]:
    return KLASSEN.get(klasse, KLASSE_5)


class LehrplanStore:
    """Position: {"aktiv", "schulform", "klasse", "baustein", "schritt"} (schritt = next conversation starter)."""

    DEFAULT = {"aktiv": True, "schulform": "gymnasium", "klasse": 5, "baustein": 0, "schritt": 0}

    def __init__(self, data_dir: Path):
        self.path = data_dir / "lehrplan.json"

    def get(self) -> dict:
        data = _read(self.path, {})
        out = dict(self.DEFAULT)
        if not isinstance(data, dict):
            return out
        if isinstance(data.get("aktiv"), bool):
            out["aktiv"] = data["aktiv"]
        if data.get("schulform") in SCHULFORMEN:
            out["schulform"] = data["schulform"]
        if isinstance(data.get("klasse"), int) and data["klasse"] in SCHULFORMEN[out["schulform"]]["klassen"]:
            out["klasse"] = data["klasse"]
        liste = bausteine(out["klasse"])
        if isinstance(data.get("baustein"), int) and 0 <= data["baustein"] < len(liste):
            out["baustein"] = data["baustein"]
        anz = len(liste[out["baustein"]]["anlaesse"])
        if isinstance(data.get("schritt"), int) and 0 <= data["schritt"] < anz:
            out["schritt"] = data["schritt"]
        return out

    def save(self, values: dict) -> None:
        with _lock:
            _write(self.path, {k: values.get(k, self.DEFAULT[k]) for k in self.DEFAULT})

    def weiter(self) -> dict:
        """After a finished session: next conversation starters, then the next building block.
        After the last block of the grade it starts again from the beginning (repetition); the grade
        itself only changes when the parents change it."""
        pos = self.get()
        if not pos["aktiv"]:
            return pos
        liste = bausteine(pos["klasse"])
        pos["schritt"] += ANLAESSE_PRO_SITZUNG
        if pos["schritt"] >= len(liste[pos["baustein"]]["anlaesse"]):
            pos["baustein"] = (pos["baustein"] + 1) % len(liste)
            pos["schritt"] = 0
        self.save(pos)
        return pos


def format_lehrplan(pos: dict | None) -> str:
    """Text for the prompt (section 14)."""
    if not pos or not pos.get("aktiv"):
        return "(aus)"
    form = SCHULFORMEN.get(pos.get("schulform"), SCHULFORMEN["gymnasium"])
    liste = bausteine(pos.get("klasse", 5))
    b = liste[pos["baustein"]]
    heute = b["anlaesse"][pos["schritt"]:pos["schritt"] + ANLAESSE_PRO_SITZUNG]
    frueher = [x["titel"] for x in liste[:pos["baustein"]]]
    teile = [
        f"Schulform: {form['name']}, Klasse {pos.get('klasse', 5)}. {form['niveau']}",
        f"Baustein {pos['baustein'] + 1} von {len(liste)}: {b['titel']}",
        "Heute dran: " + " | ".join(heute),
        "Wortschatz: " + ", ".join(b["wortschatz"]),
        "Grammatik: " + "; ".join(b["grammatik"]),
        "Redemittel: " + " / ".join(b["redemittel"]),
    ]
    if pos["schritt"] > 0:
        teile.append("Schon besprochen: " + " | ".join(b["anlaesse"][:pos["schritt"]]))
    if frueher:
        teile.append("Frühere Bausteine (zum Wiederholen): " + ", ".join(frueher[-3:]))
    return "\n".join(teile)
