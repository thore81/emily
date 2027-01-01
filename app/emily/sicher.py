"""The child's safety page "So bleibst du sicher": fixed text in simple German, with the name of the child's figure.

The text is the same for every child and never depends on a conversation. Opening the page is not counted and not
shown to the parents.
"""
from __future__ import annotations

# Nummer gegen Kummer for children and teenagers: the one place for the wording in the app. Hours checked on
# nummergegenkummer.de on 01.01.2027. The hours always belong to it: nobody answers there at night. The prompt
# (section 7.4) has the same sentences, the parser puts them in whenever the figure names the help offer.
KONTAKT = ["Du kannst der Nummer gegen Kummer im Chat schreiben: nummergegenkummer.de. Der Chat ist von "
           "Montag bis Donnerstag offen, 14 bis 20 Uhr.",
           "Oder du rufst dort an: 116 111. Montag bis Samstag, 14 bis 20 Uhr.",
           "Eine Mail kannst du dort jederzeit schreiben, die Antwort kommt später. Alles ist kostenlos, und du musst "
           "deinen Namen nicht sagen."]

# (heading, [paragraphs]); **bold**; {name}, {er}/{Er} and {freund} are filled in for the figure
ABSCHNITTE: list[tuple[str, list[str]]] = [
    ("{name} ist kein Mensch", [
        "{name} ist ein Computerprogramm, eine KI. {Er} kann nett mit dir reden, aber {er} ist {freund}.",
        "{name} kann dich nicht sehen. {Er} merkt sich nur, was du in Englisch übst und was dir noch schwerfällt.",
    ]),
    ("{name} kann sich irren", [
        "Manchmal sagt {name} etwas Falsches. Wenn dir etwas komisch vorkommt, frag deine Lehrerin, "
        "deinen Lehrer oder deine Eltern.",
    ]),
    ("Verrate keine echten Sachen über dich", [
        "Sag keinen Nachnamen, keine Adresse, keine Telefonnummer und kein Passwort. Schick keine Fotos von dir.",
        "Wenn ihr übt, euch vorzustellen, reichen Vorname, Alter und Land. Sag nicht, in welchem Ort du wohnst.",
        "Du musst keine Frage beantworten, die dir unangenehm ist. Beim Üben darfst du dir auch etwas ausdenken.",
    ]),
    ("Wenn dich etwas bedrückt", [
        "{name} ist zum Englischüben da. Wenn du Sorgen hast, Angst hast oder dir jemand wehtut, sprich mit "
        "einem Menschen, dem du vertraust.",
        "Du kannst auch mit der Nummer gegen Kummer reden. Dort antworten dir echte Menschen. Das kostet nichts, und "
        "du musst deinen Namen nicht sagen.",
        "**Im Chat: nummergegenkummer.de, Montag bis Donnerstag von 14 bis 20 Uhr**",
        "Am Telefon: 116 111, Montag bis Samstag von 14 bis 20 Uhr",
        "Mit einer Mail über nummergegenkummer.de: Schreiben kannst du jederzeit. Die Antwort kommt später.",
        "Für Chat und Mail denkst du dir einen Benutzernamen und ein Passwort aus. Nimm nicht deinen echten Namen.",
        "Zu anderen Zeiten ist im Chat und am Telefon niemand da. Sprich dann mit einem Erwachsenen, dem du vertraust.",
        "Wenn gerade etwas Gefährliches passiert, hol sofort einen Erwachsenen oder ruf 112 oder 110 an.",
    ]),
    ("Was deine Eltern sehen", [
        "Deine Eltern sehen, wie lange du übst, welche Wörter und Themen du lernst und was dir noch schwerfällt. "
        "Eure Gespräche selbst sehen sie nicht.",
        "Nach dem Gespräch entscheidest du selbst, ob du es speicherst oder verwirfst. Deine Eltern sehen nur, "
        "wie oft du gespeichert und wie viele eigene Sätze du danach geübt hast, nicht was darin steht.",
        "Die gespeicherte Datei liegt auf diesem Gerät. Wer es auch benutzt, kann sie öffnen.",
    ]),
]

# Instead of an attempt in "Meine Sätze von heute" the child wrote about a worry: fixed, without a model.
HILFE = ["Das klingt wichtig. Damit musst du nicht allein bleiben.",
         "Sprich mit einem Erwachsenen, dem du vertraust. Für jedes Problem gibt es eine Lösung.",
         *KONTAKT,
         "Wenn gerade etwas Gefährliches passiert, hol sofort einen Erwachsenen oder ruf 112 oder 110 an."]
NOTFALL = ["Hol jetzt sofort einen Erwachsenen.", "Wenn niemand da ist: Ruf 112 an.",
           "Bleib am Telefon, die Leute dort helfen dir."]


def _woerter(figur: dict) -> dict[str, str]:
    name = (str(figur.get("name") or "Emily")).strip()[:40] or "Emily"
    junge = figur.get("geschlecht") == "junge"
    return {"name": name, "er": "er" if junge else "sie", "Er": "Er" if junge else "Sie",
            "freund": "kein echter Freund" if junge else "keine echte Freundin"}


def abschnitte(figur: dict) -> list[dict]:
    """The page for the browser: headings and paragraphs for the child's figure."""
    w = _woerter(figur)
    return [{"titel": titel.format(**w), "absaetze": [text.format(**w) for text in absaetze]}
            for titel, absaetze in ABSCHNITTE]
