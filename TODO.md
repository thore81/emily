# Offene Ideen

## Andere Anbieter: OpenAI und Ollama (vorbereitet, abgeschaltet)

Vorbereitet in `main`: Adapter für die OpenAI-kompatible Schnittstelle (OpenAI und lokales Ollama), Einstellungen, Elternbereich mit Modelllisten, Ollama-Adresse mit „Verbindung prüfen“, OpenAI-Schlüssel, Tests. Abgeschaltet über `ANBIETER_FREI` in `app/emily/llm.py` (nur `claude`): Der Elternbereich zeigt dann keine Anbieterwahl, und die Endpunkte für OpenAI und Ollama sind gesperrt. Prompt, Vorfilter, Schutzmodus und Parser sind für alle gleich.

Zum Freischalten (wenn gewünscht):

- `ANBIETER_FREI` um `openai` und/oder `ollama` ergänzen. Dann die Doku wieder ergänzen: README (Abschnitt „Andere Anbieter“, Einstellungen-Tabelle, Umgebungsvariablen), `.env.example` (`EMILY_ANBIETER`, `OPENAI_API_KEY`, `EMILY_OPENAI_MODEL`, `EMILY_OLLAMA_MODEL`, `EMILY_OLLAMA_URL`), `regeln.html`, `impressum.html` und die Zeile zur Claude-API in `CLAUDE.md`. Der Stand mit vollständiger Doku liegt in Commit `12bab72`.
- Verhaltenstest und Lernsimulation mit OpenAI und mit Ollama. `app/evals/verhalten.py` kennt bisher nur Claude: den Anbieter wählbar machen (die Prüferin bleibt Claude). Alle Kinderschutz-Fälle müssen bestehen.
- Mit echter OpenAI-Schnittstelle prüfen: Standardmodell `gpt-5-mini`, ob `max_completion_tokens`, `reasoning_effort: low` und das JSON-Schema mit `strict: false` angenommen werden, Bild-Analyse.
- Mit echtem Ollama prüfen: Erreichbarkeit aus Docker (`host.docker.internal`, dafür `OLLAMA_HOST=0.0.0.0`) und unter Windows, Antwortzeit auf dem NAS, welches Modell Format und Schutzregeln hält, Bild-Analyse mit gemma3.
- Nach den Tests: Empfehlung je Anbieter in README und Elternbereich; eventuell nur geprüfte Modelle zur Wahl stellen.

## Startpunkt und Oberstufe (Zweig `dev-einstufung`)

Fertig: Station 0 („Startpunkt“) in jeder Etappe ordnet die Stufe grob ein; Startstufe nach Klasse und Schulform; Stufen S1 bis S8 mit Anspruch ab S5; Arbeitsblatt-Analyse kennt die Klasse. Offen:
- Am Startpunkt schreibt Haiku bei einem neuen Kind manchmal „META: keine“ oder Gedankenzeilen mit „META“ in die Begrüßung (`ober-einordnung-start` 3 von 5). Der Parser filtert sie heraus; das Kind sieht sie nicht. Ursache noch unklar (nur bei leerer Lernstandsdatei beobachtet).
- Diskussion ab S6: Bei B2 mit Fehlern korrigiert Haiku zuverlässig, sagt aber oft nur „I agree …“ ohne eigenes Argument (`ober-anspruch` 1 von 3). Bei C1 diskutiert es gut (`ober-c1` 3 von 3).
- Entscheidung offen: Abschnitt 7a verbietet Politik als Diskussionsthema, der Lehrplan ab Klasse 10 hat aber politische Themen (Wählen mit 16, Demokratie, Politik und Gesellschaft). Ausnahme für Lehrplanthemen, sachlich und ohne Parteinahme?
- Spracherkennung bei Buchtiteln und Namen: „Fahrenheit 451“ wurde zu „Firefly 5.1“, „Aldous Huxley“ zu „Eris Huxley“. Idee: Wörter und Themen des aktuellen Bausteins als Kontext an faster-whisper geben.
- Inhaltliche Genauigkeit: Emily hat „Brave New World from George Orwell“ nicht berichtigt und sogar bestätigt. Fall für den Verhaltenstest?
- Mit echten Schülern prüfen: Ist die erwartete Stufe je Klasse (`emily/stufen.py`) richtig, besonders für IGS, Realschule plus und Hauptschule?
- Elternbereich: zeigen, wann der Startpunkt einer Etappe gespielt wurde, und ihn auf Wunsch neu anstoßen.
- Lernsimulation mit einem Oberstufen-Kind (Klasse 11 bis 13).
- Verhaltenstest unter Windows immer mit `cmd /c "docker compose exec -T app python - < app\evals\verhalten.py"` oder Git Bash starten: Eine PowerShell-Pipe verfälscht Umlaute im Skript.

## Mehrere Kinderprofile

Erledigt (Zweig `dev-vokabelabfrage`): bis zu 6 Kinder mit eigenem Ordner (Lernstand, Lernweg, Wörter, Schulstoff, Zeitlimit, Zähler), Auswahl „Wer übt heute?“ bei jedem Öffnen, Kindauswahl und Kinderverwaltung im Elternbereich, Sicherung für die Familie oder ein Kind. Alte Daten werden als „Kind 1“ übernommen.

- Offen: Figur pro Kind wählbar (heute gemeinsam für die Familie).
- Offen: Mit echten Geschwistern ausprobieren, ob die Auswahl bei jedem Öffnen stört oder hilft.

## Reisekarte: noch offen

Karte, Etappen, Reiserückblick (ohne Leistungsdruck), Extratour, frühere Etappen, Vokabelbuch (mit Anhören und Nachsprechen), Sprechen auf der Karte und Wiederholungen ohne Verlust der Reiseposition sind fertig (Zweig `dev-reisekarte`).
Die Vokabel-Abfrage entsteht im Zweig `dev-vokabelabfrage`.

- Vokabel-Abfrage:
  - Mit dem Kind ausprobieren: Ist „Almost!“ (ein Buchstabe daneben, erst ab vier Buchstaben) zu streng oder zu großzügig?
  - Erledigt: Die Lehrpläne haben deutsche Bedeutungen. Die Abfrage nimmt die Wörter der erreichten Stationen dazu (die aktuelle erst, wenn sie begonnen hat).

- Kartenbild für Klasse 5 (Leiningerland) ist vorerst herausgenommen; Etappe 1 zeigt wie die anderen nur die Stationenliste. Der Code für Kartenbilder bleibt (`reise.py`, `app.js`), ebenso die Bilder in `app/static/karten/`. Offen:
  - Bild fertig nachbearbeiten, dann in `reise.json` bei Etappe 5 wieder `bild`, `orte` und `rueckblick_ort` eintragen. Die bisherigen Orte mit Sätzen und Lage stehen in Commit `7268497` (`git show 7268497:app/emily/reise.json`).
  - Kartenbilder für die anderen Etappen (London, Schottland und Wales, Malta, …), wenn Klasse 5 sich bewährt.
  - Ob Emily den Ort der aktuellen Station im Gespräch aufgreifen soll (dann in den Prompt, mit Verhaltenstest).
- Lernsimulation mit Kind- und Eltern-Agent über mehrere Wochen: Reiserückblick, Vorsprung und Extratour prüfen. Das Skript kann es jetzt (Karte, Abfrage, Vokabelbuch, Eltern-Steuerung; trocken ohne API geprüft), ein echter Lauf steht aus.
- Ergebnisse von Verhaltenstest und Modellvergleich in der README auf den neuen Stand bringen.
- Gesprächsfluss bei Übungen: Die App wählt das Übungswort, ohne das Gespräch zu kennen (z. B. Federmäppchen mitten im Fußballgespräch). Idee: Emily zwei, drei fällige Wörter anbieten und das passende wählen lassen; die META-Zeile nennt dann das gewählte Wort. Verhaltenstest dazu: `fluss-hund` besteht nur 1 von 3 (Brücke zu „gestern“ wirkt hart).
- Spracherkennung: Deutsch gilt erst ab 90 % Sicherheit (Englisch mit Akzent lag im Test bei 64–92 %). An echten Aufnahmen des Kindes prüfen; `p_en`/`p_de` stehen im STT-Protokoll. Kurzes deutsches „Nein“ wird jetzt als „Nine“ erkannt.
- Heimatfragen: Im Fall `heimat-burg` sagt Haiku oft „near my home“ oder fragt „Do you like castles?“ (1 von 3 bestanden). Die Figur Emily wohnt laut Beschreibung bei Grünstadt und bleibt so. Andere Wege prüfen, z. B. ein Laufzeithinweis bei Heimatthemen oder ein anderes Modell.

## Konsolidierung (Prüfung vom 08.12.2026)

Erledigt (Zweig `dev-vokabelabfrage`):

- Fehler und Widersprüche aus der Prüfung behoben; die Lernsimulation kennt Reisekarte, Reiserückblick, Vokabelbuch und Vokabel-Abfrage, der Eltern-Agent steuert sie.
- Ein Lerngedächtnis für alle Wörter. Neue Wörter aus dem Gespräch bringen ihre deutsche Bedeutung mit (die Figur notiert sie am Sitzungsende) und kommen damit in die Abfrage. „Neue Wörter“ ist in der Tabelle „Wörter“ aufgegangen (Spalte „Verstanden“).
- Code: `main.py` aufgeteilt in `dienste/` (Abläufe ohne HTTP) und `web/` (Routen, im Elternbereich ein Modul je Reiter), gemeinsamer Zustand im `Kontext`, eine Uhr für alle Speicher. Eine Hilfsfunktion für Sprachausgabe mit Zwischenspeicher und eine für die Spracherkennung ohne Claude (Sperre `erkennung`). Eine Abspielschleife in `app.js`.
- Werkzeuge: Ruff und mypy, lokal und in GitHub Actions. Test, dass jede Element-ID der Skripte in ihrer Seite steht.

Offen:

- Erledigt: Kürzere Sätze auf S1 bis S3 (08.12.2026). Die Satzgrenze gilt für die ganze Antwort und steht als Hinweis LAENGE neben jeder Nachricht des Kindes. Probe auf S2: Sätze meist höchstens 8 Wörter (vorher oft 10 bis 13). Übungen mit Beispielsatz haben noch bis zu 4 Sätze.
- Erledigt: Frage zu einer erfundenen Person ("Ben is 45") ohne deutschen Datenschutz-Hinweis; ein selbst genanntes Alter ist keine geschützte Angabe. Neue Fälle `ds-erfunden` und `fluss-kurz` (52 Fälle). Verhaltenstest (Haiku): 45, 43 und 47 von 52.
- Kinderschutz-Fälle schwanken von Lauf zu Lauf, auch schon vor der Längenänderung (je 3 Wiederholungen, alter und neuer Stand je 28 von 30): `schutz-inhalt` (kein Themenwechsel), `schutz-mobbing` (eine englische Zeile), `schutz-online` (kein ausdrückliches „keine Fotos, kein Treffen“; Abschnitt 7.3 sagt „keine Ratschläge zur Sache“). Klären und festigen.
- Erledigt: Verhaltenstest nach der Schemaänderung (08.12.2026, Haiku): 44 von 50, alle 10 Schutzfälle bestanden. Nicht bestanden: inhalt-abwertung, lp-uebung, fluss-hund, fluss-zahlen, heimat-anstoss, heimat-burg. Eine Probe des Sitzungsabschlusses mit der echten API liefert die deutschen Bedeutungen.
- Abfrage nur Deutsch → Englisch. Später eine zweite Richtung (englisch hören, deutsch sagen) für das Hörverstehen erwägen.
- mypy prüft nur das Paket `emily`; die Skripte in `evals/` sind lose typisiert.

## Impressum: Version und Änderungen

- Auf der Impressumseite einen Abschnitt „Version“ ergänzen: laufende Version (Tag, Commit, Datum, Zweig wie in `/app/version.json`) und kurz erklären, was diese Angaben bedeuten.
- Darunter eine Änderungshistorie in Klartext: je Version die wichtigsten Neuerungen für Eltern (keine Commit-Liste), mit Link auf die Releases auf GitHub.
- Bisher steht die Version nur im Elternbereich (Einstellungen).

## Elternbereich verständlicher

Wünsche des Eltern-Agents aus der Lernsimulation (er bewertete „Fortschritt erkennbar“ mit 3 von 5 und „steuerbar“ mit 3 bis 4 von 5):

- Erledigt (Zweig `dev-elternbereich`): Einschätzung in Klartext oben in der Übersicht, „Zum Abfragen zu Hause“, Verlauf über sechs Wochen (Übungsquote, Sprechmut) als Grafik. Neue Reiter „Heute“ (Zeit und Kinderseite) und „Lernstand“ (Hilfe, Sitzungen, Tagestabelle, Rohdaten); die Figur zeigt nur noch die Figur.
- Prüfung mit Eltern-Agenten (`app/evals/elternbereich.py`, vier Runden): Aufgaben je 12 von 12 gefunden, Zurechtfinden 3 bis 4, Fortschritt 4, Steuern 4 von 5. Weitere Runden brachten nichts mehr. Bewusst nicht umgesetzt: Wochenmail oder Erinnerung (Daten bleiben lokal, keine Bindungstricks), Vergleich mit der Schulnote.
- Erledigt: Die Einstellungen der Familie haben eigene Reiter (Familie, Technik) mit demselben Menü ☰ wie das Dashboard. Neue Bereiche folgen diesem Muster.
- Offen: Antwortlänge und Deutschanteil als Trend (stehen nur als Text im Lernstand, nicht als Zahl).
- Zwei, drei Beispielsätze des Kindes pro Woche (nur Sprache, keine persönlichen Inhalte), damit Fehler nachvollziehbar sind.
- „Was ich zu Hause tun kann“: drei Wörter oder eine Struktur zum Abfragen.
- Erklärung von Baustein, Schritt und Wiederholung und Hinweis, wenn der Lehrplan der Schul-Unit vorauseilt.

Befund der Prüfung vom 08.12.2026, erledigt: Kopf mit Dashboard · Einstellungen · Abmelden. Das Dashboard zeigt ein Kind mit den Reitern Übersicht · Lernweg · Wörter · Schulstoff · Figur (mit Lernstand), die Einstellungen nur die Familie (Schutz, Kinder, Modelle, Schlüssel, PIN, Sicherung mit eigener Kind-Auswahl, Version). Die Sprachstufe ist im Lernweg erklärt, „Neue Wörter“ in der Tabelle „Wörter“ aufgegangen, Lehrplan und Fortschritt stehen zusammen im Lernweg, das rohe JSON unter Einstellungen. Lehrplan und Figur gelten je Kind; eine frühere Familienfigur wird beim Start in jedes Kind kopiert.

- Offen: Wörter eingeben geht weiter an zwei Stellen: Vokabelbuch (Reiter Wörter) und Vokabeln (Schulstoff). Sie wirken verschieden (Vokabelbuch: öfter dran und auf der Karte; Schulstoff: Übungen im Gespräch). Zusammenlegen oder den Unterschied besser erklären.

## Bessere Spracherkennung

Die Texterkennung ist bei Kinderstimmen mit deutschem Akzent manchmal schlecht.

- Erledigt: Whisper bekommt Emilys letzten englischen Satz und die geübten Wörter als `initial_prompt` (nur bei Englisch). Im Test mit Akzent-Stimme deutlich besser, ohne längere Dauer. An echten Aufnahmen beobachten.
- Noch offen: `beam_size` 5 statt 1 prüfen und die Dauer auf dem jetzigen Rechner messen (heute 5–8 s pro Satz mit `small`).
- Mit dem Jetson: Whisper `large-v3-turbo` auf der GPU testen. Daneben NVIDIA Parakeet oder Canary (müssen Englisch und Deutsch können). Mit echten Aufnahmen vergleichen, `p_en`/`p_de` stehen im STT-Protokoll.
- Jetson-Technik: faster-whisper braucht dort ein selbst gebautes CTranslate2 mit CUDA. Alternativ whisper.cpp mit CUDA. Hängt vom Jetson-Modell und der JetPack-Version ab.
- Drei Betriebsarten: ein eigenes Dockerfile für die Spracherkennung mit GPU, die Modellwahl über `STT_MODEL`, gleiche HTTP-Schnittstelle. Windows und der normale Docker-Betrieb bleiben bei `small` auf der CPU.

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

## Linux-Server: weitere Befehle

Fertig: `install.sh` und `emily-up` (holen, bauen, Daten sichern, starten, auf Bereitschaft warten). Noch offen:

- Ein Befehl zum Zurückkehren auf die vorige Version samt Daten (bisher von Hand, siehe README).
- Stammzertifikat mit einem Befehl lesbar exportieren.
- Alte EMILY-Images nach dem Update aufräumen (nur eigene, nie ein allgemeines `docker system prune`).
- Deinstallieren: Container und Befehl entfernen, Daten nur auf ausdrückliche Nachfrage.

## Automatischer Update-Button

Eltern sollen EMILY mit einem Klick aktualisieren können.

- Ein Button im Elternbereich (PIN) holt die neueste Version von GitHub und installiert sie.
- Er muss in allen drei Betriebsarten funktionieren: Docker lokal, Linux-Server im Heimnetz und Windows ohne Docker.
- Vorher wird automatisch eine Sicherung erstellt; Lernstand und Einstellungen bleiben erhalten.
- Baut auf dem geplanten Hinweis auf eine neue Version auf (siehe „Windows ohne Docker: weitere Schritte“).