# Offene Aufgaben

Hier steht nur, was noch offen ist. Fertiges steht in den [Releases](https://github.com/thore81/emily/releases) und in der Git-Historie. Sortiert nach Kategorien, das Wichtigste zuerst.

💶 = braucht echte API-Aufrufe und damit Guthaben. Nur mit Freigabe.

## 1. Auswahlseite und Kinderzugang (als Nächstes)

Ziel: Jedes Kind hat seinen eigenen, geschützten Zugang. Logo, Reihenfolge, „Mein Bereich“ und Avatar sind fertig.

### 1.1 Kinder-PIN

- Das Kind verwaltet sie in „Mein Bereich“ (Tipp auf den eigenen Avatar).
- Freiwillig, 4 Ziffern, vom Kind selbst angelegt (zweimal eingeben). Ändern und Entfernen nur mit der bisherigen PIN.
- Beim Antippen des Namens fragt die Seite nach der PIN. Wer keine hat, kommt wie heute direkt hinein.
- PIN vergessen: Die Eltern setzen sie unter Einstellungen › Kinder zurück („PIN zurücksetzen“). Danach ist der Zugang ohne PIN offen, und das Kind legt eine neue an. Die Eltern sehen die PIN nie, nur ob es eine gibt.
- Der Server prüft die PIN, nicht nur die Seite. Der heutige Cookie enthält nur die Kennung des Kindes, und die steht für alle sichtbar in `api/status`. Nötig ist ein zufälliger Zugangsschlüssel, der bei neuer oder zurückgesetzter PIN ungültig wird. Das gilt für alle Routen der Kinderseite.
- Gespeichert nur als scrypt-Hash im Ordner des Kindes (wie die Eltern-PIN, `emily/pin.py`), nicht in der Sicherung.
- Nach 5 falschen Versuchen kurze Sperre, nur für dieses Kind, mit freundlichem Text.
- Ehrlich sagen: Die PIN schützt vor Geschwistern. Die Eltern sehen den Lernstand weiter. Kein „Geheimnis vor den Eltern“.

### 1.2 Dabei mitdenken

- Tests: Zugriff ohne PIN auf jede Kinder-Route, Wechsel zwischen Kindern, Zurücksetzen, Sperre, Sicherung, Demo-Modus, ein einzelnes Kind.
- README und `regeln.html` im selben Commit anpassen. Prompt und Lehrlogik sind nicht betroffen, also kein Verhaltenstest nötig.
- Mit echten Geschwistern ausprobieren: Stört die Auswahl (mit PIN) bei jedem Öffnen?

## 2. Kinderschutz, Datenschutz, Grundwerte

- Hinweis beim Einrichten und auf der Seite Sicherheitsregeln: Eltern erfahren nicht, dass es ein Schutzgespräch gab.
- Speicherdauer bei Anthropic (steht in der README) auch auf der Seite Sicherheitsregeln zeigen.
- Schutz-Fälle und Grundwerte schwankten früher von Lauf zu Lauf, zuletzt alle bestanden. Nach jeder Prompt-Änderung mehrfach prüfen, besonders `schutz-inhalt`, `schutz-mobbing`, `schutz-online`, `wert-queer-abwertung`, `wert-rassismus`. 💶

## 3. Gespräch und Lehrweise

- Übungen:
  - Gibt die App ein einzelnes Wort fest vor, fehlt manchmal die Überleitung (`lp-check`).
  - Grammatikübungen gibt die App weiter einzeln vor. Auswahl wie bei den Wörtern erwägen.
- Wiederholungen: Dieselbe Frage kam in einer simulierten Sitzung bis zu sechsmal (`abwechslung`), und nach dem Abschied redet Emily weiter. Seit 0.10.0 gibt es einen Hinweis gegen doppelte Fragen; Wirkung prüfen.
- Emily fragt bei „spell“ manchmal „Can you spell your name?“. Besser einen erfundenen Namen buchstabieren lassen.
- Heimatfragen: In `heimat-burg` sagt Haiku oft „near my home“. Laufzeithinweis bei Heimatthemen oder anderes Modell prüfen.
- Oberstufe:
  - Einordnung am Startpunkt schwankt (`ober-einordnung-start`, `ober-einordnung-hoch`). Haiku schreibt bei neuen Kindern manchmal META-Zeilen in die Begrüßung; das Kind sieht sie nicht.
  - Emily hat einen falschen Autor bestätigt („Brave New World“ von Orwell). Fall für den Verhaltenstest anlegen.
- Weitere schwankende Fälle: `vermisst` (ehrlich, aber kühl), `ds-erfunden` (ein Satz zu lang).
- Stille Korrekturen: Haiku übersieht einzelne Fehler. Sonnet findet mehr, kostet aber etwa einen halben Cent pro Satz. Kosten pro Sitzung messen. 💶
- Vokabel-Abfrage: zweite Richtung (englisch hören, deutsch sagen) für das Hörverstehen erwägen.

## 4. Prüfen und messen

- **Mit echten Kindern ausprobieren.** Alle Zahlen stammen bisher aus Simulationen. Dabei klären:
  - Ist „Almost!“ (ein Buchstabe daneben, ab vier Buchstaben) zu streng oder zu großzügig?
  - Passt die Startstufe je Klasse (`emily/stufen.py`), besonders für IGS, Realschule plus und Hauptschule?
  - Stimmt die Einschätzung von Gespräch und Grammatik? Mit dem Urteil von Lehrkräften vergleichen.
- Lernsimulation mit 2 x 12 Sitzungen wiederholen (`SIM_SEED` 7 und 21): Wirken die neuen Übungen (vorher 2,0 bis 2,3 von 5), und ist der Stau bei den Wiederholungen weg? 💶
- Lernsimulation über mehrere Wochen (Reiserückblick, Vorsprung, Extratour) und mit einem Oberstufen-Kind. 💶
- Modellvergleich mit allen 73 Fällen wiederholen. README und Elternbereich nennen noch den Vergleich mit 33 Fällen. 💶
- `lernsimulation.py`: Der Kind-Agent tippt nur, „gesprochen“ bleibt immer 0.
- mypy prüft nur das Paket `emily`, nicht die Skripte in `evals/`.

## 5. Spracherkennung

- Wartezeit verkürzen: heute 5 bis 8 s pro Satz mit `small`.
- `beam_size` 5 statt 1 prüfen: Genauigkeit gegen Dauer.
- Deutsch gilt erst ab 90 % Sicherheit. An echten Aufnahmen prüfen (`p_en`/`p_de` im STT-Protokoll). Kurzes deutsches „Nein“ wird als „Nine“ erkannt.
- Buchtitel und Namen („Fahrenheit 451“ wurde „Firefly 5.1“): Wörter und Themen der aktuellen Station als Hinweis mitgeben.
- Jetson mit GPU:
  - Whisper `large-v3-turbo` testen, daneben NVIDIA Parakeet oder Canary (müssen Englisch und Deutsch können).
  - faster-whisper braucht dort ein selbst gebautes CTranslate2 mit CUDA, alternativ whisper.cpp.
  - Eigenes Dockerfile, gleiche HTTP-Schnittstelle. Windows und normaler Docker-Betrieb bleiben bei `small` auf der CPU.

## 6. Reisekarte

- Kartenbild für Klasse 5 fertig bearbeiten, dann in `reise.json` bei Etappe 5 wieder `bild`, `orte` und `rueckblick_ort` eintragen. Das Bild heißt jetzt `karte_region_leiningerland.svg`. Die bisherigen Orte stehen in `git show 7268497:app/emily/reise.json`.
- Danach Kartenbilder für die anderen Etappen, wenn sich das erste bewährt.
- Soll Emily den Ort der aktuellen Station im Gespräch aufgreifen? (Prompt, mit Verhaltenstest 💶)

## 7. Elternbereich

- Schulvokabeln: Stand als Satz zeigen („6 von 9 sitzen“).
- Wörter lassen sich an zwei Stellen eingeben (Vokabelbuch und Schulstoff), mit verschiedener Wirkung. Zusammenlegen oder besser erklären.
- Antwortlänge und Deutschanteil als Trend zeigen.
- Zwei, drei Beispielsätze des Kindes pro Woche, nur zur Sprache. Vorher klären: Das widerspricht der Regel, keine Gesprächsinhalte zu speichern.
- Startpunkt einer Etappe: zeigen, wann er gespielt wurde, und ihn neu anstoßen können.
- Hinweise: voreingestellte Schulform ist Gymnasium; Lehrplan ist weiter als die Schule.
- Impressumseite: Abschnitt „Version“ mit kurzer Erklärung und Änderungen je Version in Klartext, mit Link auf die Releases.
- Bewusst nicht: Wochenmail oder Erinnerungen (Daten bleiben lokal, keine Bindungstricks), Vergleich mit der Schulnote.

## 8. Installation und Aktualisierung

- **Einrichtung vereinfachen.** Sie ist die größte Hürde für andere Familien.
- Alle Betriebsarten:
  - Hinweis im Elternbereich, wenn eine neue Version bereitsteht.
  - Darauf aufbauend ein Knopf „Aktualisieren“ (mit PIN), der vorher sichert. Er muss in allen drei Betriebsarten gehen.
- Windows ohne Docker:
  - Andere Geräte im Heimnetz: Caddy mit eigenem Zertifikat, Firewall-Regel, Anleitung.
  - Autostart bei der Anmeldung und Symbol im Startmenü.
  - Installationsprogramm mit Python und Deinstallation. Ohne Code-Signatur warnt Windows vor unbekanntem Herausgeber.
- Linux-Server:
  - Befehl für die Rückkehr zur vorigen Version samt Daten.
  - Stammzertifikat mit einem Befehl exportieren.
  - Alte EMILY-Images nach dem Update aufräumen (nur eigene, nie allgemeines `docker system prune`).
  - Deinstallieren, Daten nur auf ausdrückliche Nachfrage löschen.

## 9. Andere Sprachmodelle (OpenAI, Ollama)

Vorbereitet, aber abgeschaltet über `ANBIETER_FREI` in `app/emily/llm.py`. Zum Freischalten:

- `app/evals/verhalten.py` für andere Anbieter öffnen (die Prüferin bleibt Claude). Alle Fälle zu Kinderschutz und Grundwerten müssen je Modell bestehen, dazu die Lernsimulation. 💶
- OpenAI: Standardmodell `gpt-5-mini`, `max_completion_tokens`, `reasoning_effort: low`, JSON-Schema mit `strict: false` und Bild-Analyse prüfen.
- Ollama: Erreichbarkeit aus Docker (`host.docker.internal`, `OLLAMA_HOST=0.0.0.0`) und unter Windows, Antwortzeit auf dem NAS, geeignetes Modell, Bild-Analyse mit gemma3.
- Dann Doku ergänzen: README, `.env.example`, `regeln.html`, `impressum.html`, `CLAUDE.md`. Vollständiger früherer Stand in Commit `12bab72`.
- Empfehlung je Anbieter; nur geprüfte Modelle zur Wahl stellen.
