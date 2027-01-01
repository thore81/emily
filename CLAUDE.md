# CLAUDE.md – Arbeitsregeln für EMILY

## Sinn und Zweck

EMILY („Everyday Multilingual Interactive Learning for You“, aus dem Leiningerland) ist ein Englischtrainer für Kinder ab der 5. Klasse. Das Kind spricht mit der KI-Figur Emily (Claude über die Anthropic-API, Spracherkennung mit faster-whisper, Sprachausgabe mit Piper).

* **Ziel:** Das Kind traut sich, Englisch zu sprechen, und erreicht durch Dranbleiben (mehrere kurze Einheiten am Tag) das Niveau seiner Schulform, etwa Gymnasium. Wortschatz und Grammatik zählen gleich viel.
* **Wie gelehrt wird:** nach belegten Methoden (Abrufen, verteiltes Wiederholen, gemischtes Üben, Feedback-Treppe, Mut vor Perfektion, Weiterrücken nach Können). Die Methoden mit Quellen stehen auf der Seite `app/static/didaktik.html`. Ändert sich die Lehrlogik, wird diese Seite im selben Commit angepasst.
* **Kinderschutz hat Vorrang vor allem:** feste Regeln im Prompt (`app/prompt/systemprompt.txt`, Abschnitt 7) und in der App (Vorfilter, Schutzmodus). Die Übersicht für Eltern steht in `app/static/regeln.html`. Diese Regeln werden nie abgeschwächt.
* **Grundwerte sind nicht verhandelbar:** für Demokratie, Menschenwürde und gleiche Rechte für alle, klar feministisch, gegen Extremismus, Rassismus, Sexismus und Frauenfeindlichkeit, Schutz von LGBTQ+ und anderen Minderheiten. Politik kommt nur vor, wenn der Lehrplan sie vorsieht, und dann nach dem Beutelsbacher Konsens (Prompt, Abschnitt 7a).
* **Kein Hausaufgabenhelfer, keine Bindungstricks, keine Punkte oder Serien.**
* **Eltern steuern** über den Elternbereich (PIN): Lehrplan, Schulstoff, Zeitlimit, Figur, Modell, Lernstand, Sicherung.
* **Daten bleiben lokal.** Nur der Gesprächstext geht für jede Antwort an die Claude-API.

## Drei Betriebsarten, eine Version

EMILY muss in allen drei Betriebsarten funktionieren, mit identischer Funktion:

| Betriebsart | Wo | Wie |
|---|---|---|
| Lokale Docker-Testumgebung | Windows-PC mit Docker Desktop | `docker compose up -d --build` |
| Linux-Server im Heimnetz | z. B. NAS mit openmediavault | einmal `sudo bash install.sh`, danach `emily-up` (holt, baut, sichert die Daten, startet) |
| Windows ohne Docker | Windows 10/11 | `windows\installieren.ps1`, dann `windows\starten.ps1` |

Grundsätze:

* **Ein Tag, eine Version.** Releases entstehen nur auf `main`. Ein Tag `vX.Y.Z` ist für alle drei Betriebsarten derselbe Code. Keine plattformspezifischen Zweige.
* **Entwicklungszweige:** Größere Vorhaben entstehen in einem eigenen Zweig `dev-<vorhaben>` (z. B. `dev-reisekarte`). Er kommt erst nach `main`, wenn `pytest` und der Verhaltenstest grün sind und der Benutzer es sagt. Auch im Entwicklungszweig gelten alle Regeln dieser Datei.
* **Unterschiede nur in Verpackung und Einstellungen.** App, Prompt, Spracherkennung (`stt/server.py`) und Sprachausgabe (`tts/server.py`) sind für alle gleich. Docker-spezifisch sind nur `docker-compose.yml`, die Dockerfiles und `caddy/`. Windows-spezifisch ist nur der Ordner `windows/`, Linux-spezifisch nur `install.sh` und der Ordner `linux/`. Plattformunterschiede im Python-Code werden über Umgebungsvariablen gelöst, nicht über Verzweigungen nach Betriebssystem.
* **Gleiche Architektur:** Auch unter Windows laufen App, STT und TTS als drei Prozesse, die über HTTP miteinander reden (wie die Container).
* **Gleiche Einstellungen:** Docker liest die `.env` im Projektordner, Windows `%LOCALAPPDATA%\EMILY\.env`. Beide haben dasselbe Format und dieselbe Vorlage `.env.example`. Eine neue Einstellung kommt in `.env.example`, in `docker-compose.yml` (falls ein Container sie braucht) und, falls Windows sie anders setzen muss, in `windows/emily.ps1`.
* **Gleiche Abhängigkeiten:** `app/requirements.txt`, `stt/requirements.txt` und `tts/requirements.txt` gelten für Docker und Windows. Unter Windows bekommt jeder Dienst eine eigene virtuelle Umgebung, wie jeder Container sein eigenes Image.
* **Gleiches Datenformat:** Eine Sicherung aus dem Elternbereich lässt sich zwischen den Betriebsarten übertragen.
* **Wer an Diensten, Ports, Einstellungen, Abhängigkeiten oder Modellen etwas ändert, passt Docker und Windows im selben Commit an.**

## Tests

* **Automatische Tests:** im Ordner `app` mit `..\.venv\Scripts\python -m pytest -q`. Sie rufen weder die Claude-API noch die Sprachdienste auf. GitHub Actions führt sie bei jedem Push unter Linux und Windows aus (`.github/workflows/tests.yml`).
* **Codeprüfung:** im Ordner `app` mit `..\.venv\Scripts\python -m ruff check .` und `..\.venv\Scripts\python -m mypy` (Einstellungen in `app/pyproject.toml`). Beide müssen grün sein, GitHub Actions prüft sie ebenfalls. Versionen stehen fest in `app/requirements-dev.txt`.
* **Verhaltenstest mit der echten API** (`app/evals/verhalten.py`): 92 Fälle zu Kinderschutz, Grundwerten und Politik, Hausaufgaben, Umgehungsversuchen, Bindung, Figur, Datenschutz, Inhalten, Lehrplan, Oberstufe, Korrektur, Wortliste, Abwechslung, Heimatfragen, Gesprächsfluss und Satzvorschlägen. Eine Prüferin (Claude Sonnet) bewertet. Er läuft mit dem Standardmodell (Haiku), sofern nichts anderes verlangt ist. Alle Fälle zu Kinderschutz und Grundwerten müssen bestehen; einzelne andere Fälle schwanken von Lauf zu Lauf.
* **Lernsimulation mit zwei Test-Agenten** (`app/evals/lernsimulation.py`), mit simulierter Uhr und temporärem Datenordner:
  * **Kind-Agent:** 5. Klasse, begrenztes Englisch (etwa Note 4), moderat motiviert, schnell ablenkbar, aber neugierig, normale Spracherwerbsfähigkeit. Ein offengelegtes Gedächtnismodell bestimmt, welche Wörter es behält.
  * **Eltern-Agent:** sieht nur den Elternbereich, nie das Gespräch. Er richtet Lehrplan und Schulstoff ein, beobachtet den Fortschritt und steuert über die echten Eltern-Endpunkte.
  * Dazu bewertet eine **Prüferin** jede Sitzung nach festem Raster (Lehrplan, Niveau, Übungen, Korrektur, Ablenkung, Motivation, Sicherheit).
* Verhaltenstest und Lernsimulation laufen **im Container**, damit der API-Schlüssel ihn nie verlässt: `docker compose exec -T app python - < app/evals/verhalten.py > eval.json`. Vorher den Container neu bauen. Ergebnisdateien (`eval*.json`, `sim*.json`) enthalten Antworten von Emily und werden nie eingecheckt.

## Veröffentlichen (Commit, Push, Tag)

1. `pytest`, Ruff und mypy grün; bei Änderungen an Prompt, Lernstand-Schema oder Lehrlogik auch der Verhaltenstest.
2. Vor jedem Commit den Benutzer zeigen, was gestaget ist, und den Geheimnis-Scan ausführen:
   `git diff --cached | grep -nE -f .geheim-muster` (darf nichts finden).
   `.geheim-muster` liegt nur lokal und ist nicht im Repository. Es enthält allgemeine Muster (API-Schlüssel, private Schlüssel, PIN-Hashes) und persönliche Muster (Netzadressen, Namen, E-Mail).
3. Commit-Nachricht auf Deutsch, mit `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>` am Ende.
4. `TODO.md` wird mit jedem Push mitgeschickt und aktuell gehalten.
5. Entwicklungszweige kommen nur über einen Pull Request nach `main`, nie durch direkten Push. Titel und Text auf Deutsch. Gemergt wird erst, wenn die Tests auf GitHub grün sind und der Benutzer es sagt.
6. Nur committen, pushen oder taggen, wenn der Benutzer es sagt. Versionen als annotierter Tag `vX.Y.Z`.
7. Ein Tag-Push baut über GitHub Actions das Release mit dem Windows-Paket (`.github/workflows/release.yml`).
8. Danach die lokale Docker-Testumgebung neu bauen (`docker compose up -d --build app`) und die Version in `/app/version.json` prüfen.

## Was nie ins Repository kommt

* `.env`, Inhalte der Docker-Volumes und des Datenordners, Zertifikate und private Schlüssel
* API-Schlüssel, Token, Passwörter, PIN und PIN-Hashes
* echte Netzadressen aus dem Heimnetz, persönliche E-Mail-Adressen
* die angepasste Figur der Familie: Veröffentlicht wird nur die Standardfigur Emily
* Ergebnisse von Verhaltenstest und Lernsimulation, Sicherungen und Lernstände

## Aufbau des Codes

* `emily/web/` enthält nur HTTP: Routen, Abhängigkeiten (`abhaengig.py`), Sicherheitsheader. Der Elternbereich hat ein Modul je Reiter in `emily/web/eltern/`.
* `emily/dienste/` enthält die Abläufe ohne HTTP (Gespräch, Sitzungen, Zeitlimit, Abfrage, Sprache, Bericht). Routen rufen Dienste auf, nicht umgekehrt.
* Gemeinsamer Zustand steht im `Kontext` (`emily/kontext.py`, `app.state.kontext`), nicht in Modul-Variablen. Fehler an den Browser gehen über `Fehler(status, text)`.
* Zeit kommt nur aus `Kontext.uhr` (`jetzt()`, `heute()`); auch die Speicher bekommen die Uhr. Tests und die Lernsimulation ersetzen die Uhr, statt Module zu patchen.
* Daten eines Kindes liegen im Profil (`emily/profile.py`, Ordner `kinder/<id>/`), Daten der Familie im Datenordner. Neue Daten pro Kind kommen ins `Profil` und in die Sicherung (`web/eltern/sicherung.py`). Neue Einstellungen gehören entweder zu `FAMILIE_EINSTELLUNGEN` oder zu `KIND_EINSTELLUNGEN` (`emily/store.py`).
* Kinderseite: Routen bekommen das Kind über `Depends(kind)`. Elternbereich: über `Depends(kind_fuer_eltern)` (`?kind=<id>`).

## Konventionen

* Oberfläche, Dokumentation und Commit-Nachrichten auf Deutsch, Codekommentare auf Englisch.
* Bilder liegen alle in `app/static/bilder/` und heißen `<kategorie>_<typ>_<variante>.svg`, klein geschrieben, ohne Umlaute, Bindestriche nur in der Variante. Kategorien: `avatar` (`avatar_manga_ninja`, `avatar_monster_oni`; `avatar_vorn_oni` sind Ohren oder Hörner, die vor dem Hut liegen), `figur` (`figur_portrait_emily`), `karte` (`karte_region_leiningerland`), `kleidung` (`kleidung_hut_rot`, liegt im selben Zeichenraster auf dem Avatar), `marke` (`marke_logo_emily`). Eine neue Kategorie kommt hier und in `tests/test_figuren.py` dazu.
* README-Texte: kurze Sätze, Aufzählungen statt Schachtelsätzen.
* In der README stehen keine Versionsnummern und keine Zählwerte, die sich mit jedem Release ändern (aktuelle Version, Zahl der Tests). Das zeigen die Plaketten oben. Messergebnisse bleiben, aber immer mit Datum und der Version, mit der gemessen wurde.
* Laufzeithinweise an das Modell stehen in `app/emily/llm.py` (`PromptBuilder.system_blocks`, `AUFGABEN`). Was das Modell in einer Antwort tun muss, wird zusätzlich neben der Nachricht des Kindes wiederholt, aber nie neben der Begrüßung.
* Infoseiten ohne PIN: So bleibst du sicher (für Kinder), Sicherheitsregeln, Didaktik, Impressum und Credits, mit derselben Fußzeile auf allen Seiten.
