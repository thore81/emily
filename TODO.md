# Offene Ideen

## Bekannte Fehler

- Deutsche Wörter rutschen wieder in englische Zeilen und werden englisch ausgesprochen, z. B. `EN: Let's learn a new word: "to visit" means besuchen.` Früher war das gelöst (Sprachtrennung, Prompt-Abschnitt 5a). Ursache suchen (Prompt, Parser, Laufzeithinweis zur Übung) und mit einem Fall im Verhaltenstest absichern.

## Mein Vokabelbuch

Wörter, nach denen das Kind fragt (Tippen auf ein Wort, „Was heißt …?“), kommen auf eine eigene Liste.

- Emily streut diese Wörter häufiger ein und fragt sie öfter ab als andere, bis sie sicher sitzen.
- Sicher sitzt ein Wort nach 5 fehlerfreien Abfragen. Danach darf es von der Liste genommen werden.
- Ein Wort darf jederzeit wieder auf die Liste gesetzt werden (vom Kind und von den Eltern).
- Kind (Kinderseite, z. B. von der Reisekarte aus) und Eltern (Elternbereich) können die Liste einsehen.
- Passt zum vorhandenen Wiederholspeicher (Lernkartei mit Boxen) und zur Wortliste der Sitzung; nur Lerninhalte, keine Gesprächsinhalte.

## Mehrere Kinderprofile

Geschwister sollen EMILY getrennt nutzen können.

- Jedes Kind hat ein eigenes Profil: Name (nur Vorname oder Spitzname), Lernstand, Lernweg (Lehrplan mit Schulform, Klasse und Fortschritt), Wortliste, Schulstoff, Zeitlimit und Zähler.
- Auf der Kinderseite wählt das Kind sein Profil. Ein Profil-PIN ist nicht nötig, der Eltern-PIN bleibt der einzige Schutz.
- Im Elternbereich gibt es eine Profilauswahl. Übersicht, Bericht, Lernstand-Export und Zurücksetzen gelten jeweils für ein Profil.
- Die Daten im Volume werden je Profil in einen eigenen Unterordner gelegt. Bestehende Daten werden beim ersten Start als erstes Profil übernommen.
- Die Figur (Charakter) bleibt gemeinsam; pro Profil wählbar wäre eine spätere Erweiterung.

## Fortschrittsverlauf für das Kind

Das Kind sieht, wie weit es schon gekommen ist, ohne Suchtmechanik.

- Der Lernweg wird auf der Kinderseite als Reise dargestellt: erledigte Bausteine, der aktuelle Baustein, die nächsten Bausteine.
- Dazu kommen die Zahl der gelernten Wörter (Wortliste) und ein Rückblick („Letzte Woche hast du über deine Schule gesprochen“).
- Es gibt keine Streaks, keine Punkte für bloße Nutzungszeit, keine Ranglisten und keinen Druck zur Rückkehr (Prompt-Abschnitt 7.1).
- Die Anzeige zeigt nur Lerninhalte, keine Gesprächsinhalte. Schutzantworten erscheinen nie.

## Elternbereich verständlicher

Wünsche des Eltern-Agents aus der Lernsimulation (er bewertete „Fortschritt erkennbar“ mit 3 von 5 und „steuerbar“ mit 3 bis 4 von 5):

- Kurze Gesamteinschätzung in Klartext oben in der Übersicht (z. B. „läuft gut“ / „braucht Hilfe bei have got“) statt nur Rohdaten.
- Verlauf über Wochen: Vokabel- und Grammatikquote, Antwortlänge, Deutschanteil als Trend (passt zum „Fortschrittsverlauf“ oben).
- Zwei, drei Beispielsätze des Kindes pro Woche (nur Sprache, keine persönlichen Inhalte), damit Fehler nachvollziehbar sind.
- „Was ich zu Hause tun kann“: drei Wörter oder eine Struktur zum Abfragen.
- Erklärung von Baustein, Schritt und Wiederholung und Hinweis, wenn der Lehrplan der Schul-Unit vorauseilt.

## Andere Sprachmodelle

Bisher braucht EMILY einen Claude-API-Schlüssel von Anthropic.

- Andere Anbieter ermöglichen, etwa OpenAI oder ein lokales Modell über Ollama.
- Die Sicherheitsregeln, der Schutz-Vorfilter und die Verhaltensprüfung (`app/evals/verhalten.py`) müssen für jedes Modell gelten und geprüft werden, bevor es im Elternbereich wählbar ist.

## Windows ohne Docker: weitere Schritte

Stufe 1 ist fertig (`windows/`: installieren, starten, beenden, Windows-Paket im Release).

- Andere Geräte im Heimnetz: Caddy für Windows mit eigenem Zertifikat, Firewall-Regel, Anleitung zum Stammzertifikat.
- Autostart bei der Anmeldung und ein Symbol im Startmenü.
- Echtes Installationsprogramm mit mitgeliefertem Python und Deinstallation. Ohne Code-Signatur warnt Windows vor einem unbekannten Herausgeber.
- Hinweis im Elternbereich, wenn eine neue Version auf GitHub bereitsteht.
