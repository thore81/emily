# Offene Ideen

## Mehrere Kinderprofile

Geschwister sollen EMILY getrennt nutzen können.

- Jedes Kind hat ein eigenes Profil: Name (nur Vorname oder Spitzname), Lernstand, Lernweg (Lehrplan mit Schulform, Klasse und Fortschritt), Wortliste, Schulstoff, Zeitlimit und Zähler.
- Auf der Kinderseite wählt das Kind sein Profil. Ein Profil-PIN ist nicht nötig, der Eltern-PIN bleibt der einzige Schutz.
- Im Elternbereich gibt es eine Profilauswahl. Übersicht, Bericht, Lernstand-Export und Zurücksetzen gelten jeweils für ein Profil.
- Die Daten im Volume werden je Profil in einen eigenen Unterordner gelegt. Bestehende Daten werden beim ersten Start als erstes Profil übernommen.
- Die Figur (Charakter) bleibt gemeinsam; pro Profil wählbar wäre eine spätere Erweiterung.

## Reisekarte: noch offen

Karte, Etappen, Etappen-Check, Extratour, frühere Etappen, Vokabelbuch und Sprechen auf der Karte sind fertig (Zweig `dev-reisekarte`).

- Kartenbild: eine gezeichnete Landkarte je Etappe statt der schlichten Stationenliste. Erst probeweise Klasse 5 (Leiningerland):
  - Hauptorte wie Grünstadt, Dirmstein und Bad Dürkheim; ein Weg entlang von Eckbach oder Eisbach mit den Orten am Bach; der Haartrand mit Carlsberg, Altleiningen und Battenberg im Pfälzerwald.
  - Jede Station bekommt einen Ort. Ort, Lage auf dem Bild und ein, zwei geprüfte Sätze Heimatwissen stehen in `reise.json`.
  - Ein selbst gezeichnetes, vereinfachtes SVG (keine kopierte Landkarte), offline und in allen drei Betriebsarten gleich.
  - Die Stationenliste bleibt darunter für Bildschirmleser und kleine Bildschirme.
  - Ortsnamen und Bachverläufe vorher prüfen. Der Wohnort der Familie wird nicht hervorgehoben.
- Lernsimulation mit Kind- und Eltern-Agent über mehrere Wochen: Etappen-Check, Vorsprung und Extratour prüfen.
- Ergebnisse von Verhaltenstest und Modellvergleich in der README auf den neuen Stand bringen.

## Ohne Leistungsdruck: Zähler und Reihen umbauen

Die Regeln „8 richtig hintereinander“ (Etappen-Check) und „5 mal richtig“ (Vokabelbuch) bauen Druck auf. Das Kind sieht die Zähler, und ein Fehler setzt sichtbar auf null. Eine sichtbare Reihe ist im Grunde eine Serie, und Serien schließt CLAUDE.md aus. Die Bedingung vor dem Weiterreisen bleibt hoch (95 % statt 100 %), nur der Weg dorthin wird druckfrei.

- Keine Zahlen für das Kind: Karte und Vokabelbuch zeigen keine Zähler („3 von 8“, „2 von 5 richtig“). Es gibt nur Zustände in Worten, etwa „übe ich noch“ und „sitzt“. Die genauen Zahlen sieht nur der Elternbereich.
- Fehler setzen nichts zurück: Statt einer Reihe zählt jedes Wort und jede Grammatikstruktur einzeln. Was falsch war, kommt später einfach noch einmal. Verloren geht nichts.
- Etappen-Check als Rückblick: Er heißt nicht „Check“, sondern „Reiserückblick“. Bestanden ist er, wenn mindestens 95 % der Inhalte der Etappe beim letzten Abfragen richtig waren (pro Inhalt statt in Folge). Er darf über beliebig viele Sitzungen gehen, ohne Ende und ohne „durchgefallen“.
- Vokabelbuch-Wort „sitzt“: Es muss an verschiedenen Tagen richtig gewesen sein, z. B. an 3 Tagen, und die letzte Antwort war richtig. Ein Fehler bringt eine Wiederholung mehr, setzt aber nicht auf null. Das passt besser zum verteilten Wiederholen.
- Emily zählt nie laut mit und sagt nie „noch 2, dann hast du es“. Nach einem Fehler gilt wie bisher „Mut vor Perfektion“.
- Fortschritt zeigen, ohne zu bewerten: Die Karte füllt sich, Wörter wandern von „übe ich noch“ nach „sitzt“, ohne Prozent, Balken oder Countdown.
- Danach Didaktik-Seite, Elternbereich-Text, Tests und Verhaltenstest (Fall `lp-check`) anpassen.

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
