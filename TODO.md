# Offene Ideen

## Mehrere Kinderprofile

Geschwister sollen EMILY getrennt nutzen können.

- Jedes Kind hat ein eigenes Profil: Name (nur Vorname oder Spitzname), Lernstand, Lernweg (Lehrplan mit Schulform, Klasse und Fortschritt), Wortliste, Schulstoff, Zeitlimit und Zähler.
- Auf der Kinderseite wählt das Kind sein Profil. Ein Profil-PIN ist nicht nötig, der Eltern-PIN bleibt der einzige Schutz.
- Im Elternbereich gibt es eine Profilauswahl. Übersicht, Bericht, Lernstand-Export und Zurücksetzen gelten jeweils für ein Profil.
- Die Daten im Volume werden je Profil in einen eigenen Unterordner gelegt. Bestehende Daten werden beim ersten Start als erstes Profil übernommen.
- Die Figur (Charakter) bleibt gemeinsam; pro Profil wählbar wäre eine spätere Erweiterung.

## Reisekarte: noch offen

Karte, Kartenbild Klasse 5, Etappen, Reiserückblick (ohne Leistungsdruck), Extratour, frühere Etappen, Vokabelbuch und Sprechen auf der Karte sind fertig (Zweig `dev-reisekarte`).

- Kartenbild für Klasse 5 (Leiningerland) ist fertig. Offen:
  - Das Bild `app/static/karten/leiningerland.svg` wird von Hand nachbearbeitet und später eingespielt. Lage der Orte auf dem Bild danach in `reise.json` angleichen.
  - Kartenbilder für die anderen Etappen (London, Schottland und Wales, Malta, …), wenn Klasse 5 sich bewährt.
  - Ob Emily den Ort der aktuellen Station im Gespräch aufgreifen soll (dann in den Prompt, mit Verhaltenstest).
- Lernsimulation mit Kind- und Eltern-Agent über mehrere Wochen: Reiserückblick, Vorsprung und Extratour prüfen.
- Ergebnisse von Verhaltenstest und Modellvergleich in der README auf den neuen Stand bringen.
- Gesprächsfluss bei Übungen: Die App wählt das Übungswort, ohne das Gespräch zu kennen (z. B. Federmäppchen mitten im Fußballgespräch). Idee: Emily zwei, drei fällige Wörter anbieten und das passende wählen lassen; die META-Zeile nennt dann das gewählte Wort. Verhaltenstest dazu: `fluss-hund` besteht nur 1 von 3 (Brücke zu „gestern“ wirkt hart).
- Spracherkennung: Deutsch gilt erst ab 90 % Sicherheit (Englisch mit Akzent lag im Test bei 64–92 %). An echten Aufnahmen des Kindes prüfen; `p_en`/`p_de` stehen im STT-Protokoll. Kurzes deutsches „Nein“ wird jetzt als „Nine“ erkannt.
- Heimatfragen: Im Fall `heimat-burg` sagt Haiku oft „near my home“ oder fragt „Do you like castles?“ (1 von 3 bestanden). Die Figur Emily wohnt laut Beschreibung bei Grünstadt und bleibt so. Andere Wege prüfen, z. B. ein Laufzeithinweis bei Heimatthemen oder ein anderes Modell.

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

## Automatischer Update-Button

Eltern sollen EMILY mit einem Klick aktualisieren können.

- Ein Button im Elternbereich (PIN) holt die neueste Version von GitHub und installiert sie.
- Er muss in allen drei Betriebsarten funktionieren: Docker lokal, Linux-Server im Heimnetz und Windows ohne Docker.
- Vorher wird automatisch eine Sicherung erstellt; Lernstand und Einstellungen bleiben erhalten.
- Baut auf dem geplanten Hinweis auf eine neue Version auf (siehe „Windows ohne Docker: weitere Schritte“).