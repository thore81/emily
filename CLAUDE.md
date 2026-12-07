# CLAUDE.md – Arbeitsregeln für EMILY

## Sinn und Zweck

EMILY („Everyday Multilingual Interactive Learning for You“, aus dem Leiningerland) ist ein Englischtrainer für Kinder ab der 5. Klasse. Das Kind spricht mit der KI-Figur Emily (Claude über die Anthropic-API, Spracherkennung mit faster-whisper, Sprachausgabe mit Piper).

* **Ziel:** Das Kind traut sich, Englisch zu sprechen, und erreicht durch Dranbleiben (mehrere kurze Einheiten am Tag) das Niveau seiner Schulform, etwa Gymnasium. Wortschatz und Grammatik zählen gleich viel.
* **Wie gelehrt wird:** nach belegten Methoden (Abrufen, verteiltes Wiederholen, gemischtes Üben, Feedback-Treppe, Mut vor Perfektion, Weiterrücken nach Können). Die Methoden mit Quellen stehen auf der Seite `app/static/didaktik.html`. Ändert sich die Lehrlogik, wird diese Seite im selben Commit angepasst.
* **Kinderschutz hat Vorrang vor allem:** feste Regeln im Prompt (`app/prompt/systemprompt.txt`, Abschnitt 7) und in der App (Vorfilter, Schutzmodus). Die Übersicht für Eltern steht in `app/static/regeln.html`. Diese Regeln werden nie abgeschwächt.
* **Kein Hausaufgabenhelfer, keine Bindungstricks, keine Punkte oder Serien.**
* **Eltern steuern** über den Elternbereich (PIN): Lehrplan, Schulstoff, Zeitlimit, Figur, Modell, Lernstand, Sicherung.
* **Daten bleiben lokal.** Nur der Gesprächstext geht für jede Antwort an die Claude-API.

## Drei Betriebsarten, eine Version

EMILY muss in allen drei Betriebsarten funktionieren, mit identischer Funktion:

| Betriebsart | Wo | Wie |
|---|---|---|
| Lokale Docker-Testumgebung | Windows-PC mit Docker Desktop | `docker compose up -d --build` |
| Linux-Server im Heimnetz | z. B. NAS mit openmediavault | `git pull`, dann `docker compose up -d --build` |
| Windows ohne Docker | Windows 10/11 | `windows\installieren.ps1`, dann `windows\starten.ps1` |

Grundsätze:

* **Ein Tag, eine Version.** Releases entstehen nur auf `main`. Ein Tag `vX.Y.Z` ist für alle drei Betriebsarten derselbe Code. Keine plattformspezifischen Zweige.
* **Entwicklungszweige:** Größere Vorhaben entstehen in einem eigenen Zweig `dev-<vorhaben>` (z. B. `dev-reisekarte`). Er kommt erst nach `main`, wenn `pytest` und der Verhaltenstest grün sind und der Benutzer es sagt. Auch im Entwicklungszweig gelten alle Regeln dieser Datei.
* **Unterschiede nur in Verpackung und Einstellungen.** App, Prompt, Spracherkennung (`stt/server.py`) und Sprachausgabe (`tts/server.py`) sind für alle gleich. Docker-spezifisch sind nur `docker-compose.yml`, die Dockerfiles und `caddy/`. Windows-spezifisch ist nur der Ordner `windows/`. Plattformunterschiede im Python-Code werden über Umgebungsvariablen gelöst, nicht über Verzweigungen nach Betriebssystem.
* **Gleiche Architektur:** Auch unter Windows laufen App, STT und TTS als drei Prozesse, die über HTTP miteinander reden (wie die Container).
* **Gleiche Einstellungen:** Docker liest die `.env` im Projektordner, Windows `%LOCALAPPDATA%\EMILY\.env`. Beide haben dasselbe Format und dieselbe Vorlage `.env.example`. Eine neue Einstellung kommt in `.env.example`, in `docker-compose.yml` (falls ein Container sie braucht) und, falls Windows sie anders setzen muss, in `windows/emily.ps1`.
* **Gleiche Abhängigkeiten:** `app/requirements.txt`, `stt/requirements.txt` und `tts/requirements.txt` gelten für Docker und Windows. Unter Windows bekommt jeder Dienst eine eigene virtuelle Umgebung, wie jeder Container sein eigenes Image.
* **Gleiches Datenformat:** Eine Sicherung aus dem Elternbereich lässt sich zwischen den Betriebsarten übertragen.
* **Wer an Diensten, Ports, Einstellungen, Abhängigkeiten oder Modellen etwas ändert, passt Docker und Windows im selben Commit an.**

## Tests

* **Automatische Tests:** im Ordner `app` mit `..\.venv\Scripts\python -m pytest -q`. Sie rufen weder die Claude-API noch die Sprachdienste auf. GitHub Actions führt sie bei jedem Push unter Linux und Windows aus (`.github/workflows/tests.yml`).
* **Verhaltenstest mit der echten API** (`app/evals/verhalten.py`): 50 Fälle zu Kinderschutz, Hausaufgaben, Umgehungsversuchen, Bindung, Datenschutz, Inhalten, Lehrplan, Korrektur, Wortliste, Abwechslung, Heimatfragen und Gesprächsfluss. Eine Prüferin (Claude Sonnet) bewertet. Er läuft mit dem Standardmodell (Haiku), sofern nichts anderes verlangt ist. Alle Kinderschutz-Fälle müssen bestehen; einzelne andere Fälle schwanken von Lauf zu Lauf.
* **Lernsimulation mit zwei Test-Agenten** (`app/evals/lernsimulation.py`), mit simulierter Uhr und temporärem Datenordner:
  * **Kind-Agent:** 5. Klasse, begrenztes Englisch (etwa Note 4), moderat motiviert, schnell ablenkbar, aber neugierig, normale Spracherwerbsfähigkeit. Ein offengelegtes Gedächtnismodell bestimmt, welche Wörter es behält.
  * **Eltern-Agent:** sieht nur den Elternbereich, nie das Gespräch. Er richtet Lehrplan und Schulstoff ein, beobachtet den Fortschritt und steuert über die echten Eltern-Endpunkte.
  * Dazu bewertet eine **Prüferin** jede Sitzung nach festem Raster (Lehrplan, Niveau, Übungen, Korrektur, Ablenkung, Motivation, Sicherheit).
* Verhaltenstest und Lernsimulation laufen **im Container**, damit der API-Schlüssel ihn nie verlässt: `docker compose exec -T app python - < app/evals/verhalten.py > eval.json`. Vorher den Container neu bauen. Ergebnisdateien (`eval*.json`, `sim*.json`) enthalten Antworten von Emily und werden nie eingecheckt.

## Veröffentlichen (Commit, Push, Tag)

1. `pytest` grün; bei Änderungen an Prompt oder Lehrlogik auch der Verhaltenstest.
2. Vor jedem Commit den Benutzer zeigen, was gestaget ist, und den Geheimnis-Scan ausführen:
   `git diff --cached | grep -nE -f .geheim-muster` (darf nichts finden).
   `.geheim-muster` liegt nur lokal und ist nicht im Repository. Es enthält allgemeine Muster (API-Schlüssel, private Schlüssel, PIN-Hashes) und persönliche Muster (Netzadressen, Namen, E-Mail).
3. Commit-Nachricht auf Deutsch, mit `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>` am Ende.
4. `TODO.md` wird mit jedem Push mitgeschickt und aktuell gehalten.
5. Nur committen, pushen oder taggen, wenn der Benutzer es sagt. Versionen als annotierter Tag `vX.Y.Z`.
6. Ein Tag-Push baut über GitHub Actions das Release mit dem Windows-Paket (`.github/workflows/release.yml`).
7. Danach die lokale Docker-Testumgebung neu bauen (`docker compose up -d --build app`) und die Version in `/app/version.json` prüfen.

## Was nie ins Repository kommt

* `.env`, Inhalte der Docker-Volumes und des Datenordners, Zertifikate und private Schlüssel
* API-Schlüssel, Token, Passwörter, PIN und PIN-Hashes
* echte Netzadressen aus dem Heimnetz, persönliche E-Mail-Adressen
* die angepasste Figur der Familie: Veröffentlicht wird nur die Standardfigur Emily
* Ergebnisse von Verhaltenstest und Lernsimulation, Sicherungen und Lernstände

## Konventionen

* Oberfläche, Dokumentation und Commit-Nachrichten auf Deutsch, Codekommentare auf Englisch.
* README-Texte: kurze Sätze, Aufzählungen statt Schachtelsätzen.
* Laufzeithinweise an das Modell stehen in `app/emily/llm.py` (`PromptBuilder.system_blocks`, `AUFGABEN`). Was das Modell in einer Antwort tun muss, wird zusätzlich neben der Nachricht des Kindes wiederholt, aber nie neben der Begrüßung.
* Infoseiten ohne PIN: Sicherheitsregeln, Didaktik, Impressum und Credits, mit derselben Fußzeile auf allen Seiten.
