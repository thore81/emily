# EMILY – Everyday Multilingual Interactive Learning for You

EMILY ist ein Englischtrainer für Kinder der 5. Klasse aus dem Leiningerland. Das Kind spricht mit der KI-Figur **Emily**, hört ihre Antworten und sieht das Gespräch zusätzlich als Text. Emily ist ein freundliches, zweisprachiges Mädchen aus der Vorderpfalz. Sie spricht kindgerechtes British English und hilft mit kurzen Sätzen auf Deutsch.

Emily ist bewusst **kein** Hausaufgabenhelfer. Sie löst keine Aufgaben, übersetzt keine Arbeitsblätter und lässt sich nicht umstellen. Zeitlimit, Schulstoff und Charakter legen die Eltern in einem Elternbereich fest, der mit einer PIN geschützt ist.

**Stand:** Meilensteine 1 bis 4 sind fertig:

* Text- und Sprachchat
* Zeitlimit
* Elternbereich
* Lernstand und Berichte

Noch offen sind HTTPS über Caddy (Meilenstein 5) und eine Umzugsanleitung für ein NAS (Meilenstein 6).

---

## Inhalt

1. [Was Emily kann](#was-emily-kann)
2. [Aufbau](#aufbau)
3. [Installation](#installation)
4. [Elternbereich](#elternbereich)
5. [Einstellungen in `.env`](#einstellungen-in-env)
6. [Zeitlimit, Lernstand, Datenschutz](#zeitlimit-lernstand-datenschutz)
7. [Tests](#tests)
8. [Fehlerbehebung](#fehlerbehebung)

---

## Was Emily kann

**Für das Kind**
* **Sprechen:** Sprechtaste (oder Leertaste) gedrückt halten, sprechen, loslassen. Emily antwortet hörbar. Englische Zeilen spricht eine britische Stimme, deutsche Hilfen eine deutsche Stimme.
* **Mitlesen:** Das Gespräch steht auch als Text auf dem Bildschirm. Die eigenen Nachrichten stehen rechts, Emilys links, Deutsches ist kursiv. Die Untertitel lassen sich abschalten. Mit „Nochmal hören“ wird die letzte Antwort wiederholt.
* **Schreiben:** Texteingabe als Ergänzung, höchstens 300 Zeichen.
* **Lernen:** Emily passt ihr Sprachniveau an (Stufen S1 bis S7). Sie verbessert Fehler nebenbei und stellt ab und zu kurze Übungen zum Schulstoff.
* **Ohne Druck:** Kein Countdown, keine Punkte, keine Level. Ist das Tageslimit erreicht, verabschiedet sich Emily mit „Bis morgen!“.

**Für die Eltern**
* Tageslimit festlegen, für heute eine Ausnahme erlauben, im Demo-Modus selbst ausprobieren.
* Schulstoff (Vokabeln, Themen, Grammatik) eintippen oder von einem Foto des Arbeitsblatts einlesen lassen.
* Name und Charakter der Figur ändern.
* Berichte lesen:
  * neue Wörter;
  * wo das Kind Hilfe braucht;
  * Übungen und wie gut sie geklappt haben;
  * die aktuelle Stufe.

---

## Aufbau

EMILY läuft als `docker compose`-Stack mit diesen Diensten:

| Dienst | Aufgabe | Netz |
|---|---|---|
| `app` | FastAPI-Backend und Oberfläche. Nur dieser Dienst kennt den API-Schlüssel und spricht mit der Claude API. | Internet (nur zur API) und intern |
| `stt` | Spracherkennung, lokal mit faster-whisper (CPU, int8) | nur intern: kein Port nach außen, kein Internet |
| `tts` | Sprachausgabe, lokal mit Piper, zwei Stimmen | nur intern: kein Port nach außen, kein Internet |
| `modelle-stt`, `modelle-tts` | Laden beim ersten Start die Modelle ins Volume `models` und beenden sich danach | Internet, nur beim Start |

Daten liegen in diesen Volumes:

| Volume | Inhalt |
|---|---|
| `data` | Einstellungen, Zähler, Lernstand, Schulstoff, Charakter |
| `models` | Whisper- und Piper-Modelle |
| `caddy_data` | wird erst ab Meilenstein 5 genutzt |

Die wichtigsten Dateien:

| Pfad | Inhalt |
|---|---|
| `app/prompt/systemprompt.txt` | Systemprompt (Teil B aus `englischtrainer-systemprompt.md`). Er bleibt im Container und wird nie an den Browser geschickt. |
| `app/emily/main.py` | Sitzungen, Chat, Sprache, Zeitlimit, Sicherheitsheader |
| `app/emily/eltern.py` | Elternbereich: PIN, Einstellungen, Schulstoff, Arbeitsblatt, Charakter, Bericht |
| `app/emily/llm.py` | einzige Stelle, die die Claude API aufruft |
| `app/emily/lernstand.py` | Lernstand: Schema, Bereinigung, Zusammenführung |
| `app/emily/parser.py` | zerlegt Emilys Antwort in Englisch, Deutsch und interne Markierungen; höchstens 6 Zeilen |
| `app/emily/privacy.py` | Datenfilter und Vorfilter |
| `app/static/` | Kinderseite und Elternseite. Nur eigene Skripte, nichts wird von fremden Servern geladen. |
| `stt/`, `tts/` | Sprachdienste |

---

## Installation

### Voraussetzungen

* Docker mit Docker Compose: Docker Desktop unter Windows, Docker auf Linux oder einem NAS.
* Zugang zur Claude API. Den API-Schlüssel legst du in der [Claude Console](https://platform.claude.com) unter „API Keys“ an.
* Etwa 3 GB Speicherplatz für Images und Modelle.
* Etwa 2 GB freier Arbeitsspeicher.
* Ein Mikrofon am Gerät des Kindes.

### 1. Projekt holen

```powershell
git clone https://github.com/thore81/emily.git
cd emily
```

### 2. `.env` anlegen

```powershell
Copy-Item .env.example .env
```

Trage in `.env` den API-Schlüssel ein:

```
ANTHROPIC_API_KEY=sk-ant-...
```

`.env` steht in `.gitignore` und landet nie im Repository.

Alle anderen Werte haben sinnvolle Standards, siehe [Einstellungen in `.env`](#einstellungen-in-env). Ist Port 8080 auf dem Rechner schon belegt, ändere `APP_PORT`, zum Beispiel auf `APP_PORT=8088`.

### 3. Starten

```powershell
docker compose up -d --build
```

Der erste Start dauert einige Minuten:

1. Docker baut die Images.
2. `modelle-stt` lädt die Whisper-Modelle.
3. `modelle-tts` lädt die zwei Piper-Stimmen.

Die Modelle sind zusammen etwa 1 GB groß. Den Fortschritt siehst du mit:

```powershell
docker compose ps
```

```powershell
docker compose logs -f modelle-stt modelle-tts
```

EMILY ist bereit, sobald `docker compose ps` die Dienste `app`, `stt` und `tts` als `healthy` anzeigt.

### 4. Eltern-PIN anlegen

Die PIN hat 4 bis 12 Ziffern. Sie wird nie im Klartext gespeichert, sondern nur als scrypt-Hash in `.env`.

1. PIN-Werkzeug starten:

   ```powershell
   docker compose run --rm --no-deps app python -m emily.pin
   ```

2. Die PIN zweimal eingeben. Das Werkzeug gibt danach eine Zeile aus, zum Beispiel:

   ```
   EMILY_ELTERN_PIN_HASH=scrypt:32768:8:1:....
   ```

3. Diese Zeile in `.env` eintragen. Sie ersetzt die vorhandene leere Zeile `EMILY_ELTERN_PIN_HASH=`.

4. Die App neu starten:

   ```powershell
   docker compose up -d app
   ```

PIN vergessen? Lege einfach mit denselben Schritten eine neue PIN an.

### 5. Öffnen

* Kinderseite: `http://localhost:8080`
* Elternbereich: `http://localhost:8080/eltern`

Hast du `APP_PORT` geändert, nimm deinen Port statt 8080.

Über HTTP erlauben Browser das Mikrofon nur auf `localhost`. Deshalb ist der Port an `127.0.0.1` gebunden und nur auf diesem Rechner erreichbar. Zugriff vom Tablet oder vom Rechner des Kindes im Heimnetz kommt mit HTTPS in Meilenstein 5.

Tipp für Windows: `http://127.0.0.1:8080` lädt spürbar schneller als `http://localhost:8080`, weil Windows bei `localhost` zuerst IPv6 versucht.

### Aktualisieren

```powershell
git pull
```

```powershell
docker compose up -d --build
```

Einstellungen, Lernstand und Modelle bleiben dabei erhalten, denn sie liegen in den Volumes.

---

## Elternbereich

Melde dich unter `/eltern` mit der PIN an.

* Die Anmeldung gilt 15 Minuten.
* Nach 5 falschen PINs ist die Anmeldung 5 Minuten gesperrt.

### Übersicht

| Element | Bedeutung |
|---|---|
| Heute genutzt / Tageslimit | Minuten, die der Server heute gezählt hat |
| Ausnahme heute | Das Zeitlimit gilt heute nicht. Ab morgen gilt es automatisch wieder. |
| Demo-Modus öffnen | Öffnet die Kinderseite zum Ausprobieren. Es gibt kein Zeitlimit, nichts wird gezählt oder gespeichert. Mit „Demo beenden“ geht es zurück. |
| Letzte 30 Tage | Nur Zahlen pro Tag (Details darunter) |

Die Tabelle „Letzte 30 Tage“ zeigt pro Tag:

* Minuten;
* abgelehnte Hausaufgabenanfragen;
* abgewehrte Manipulationsversuche;
* Übungen: richtig / teilweise / falsch.

Im Demo-Modus kannst du im Chat diese Befehle eingeben:

| Befehl | Wirkung |
|---|---|
| `/stufe S1` bis `/stufe S7` | Sprachniveau festlegen |
| `/erklaer` | Emily erklärt auf Deutsch ihre letzte didaktische Entscheidung und die Regel dahinter |
| `/szenario <Thema>` | Gespräch zu einem Thema starten |
| `/ende` | Demo-Gespräch beenden; auf Wunsch gibt es ein Arbeitsblatt zum Thema |

### Bericht

Der Bericht wertet den Lernstand der letzten 30 Tage aus:

* **Stufe:** die aktuelle Stufe und jeder Stufenwechsel mit Begründung.
* **Übungen:** Erfolgsquote für Vokabeln und für Grammatik; jede Übung mit Inhalt und Ergebnis.
* **Neue Wörter:** ob das Kind sie verstanden hat (ja / teilweise / nein), wie oft sie vorkamen und wann zuletzt. Dazu die Wörter, die zum Wiederholen vorgemerkt sind.
* **Hier braucht das Kind Hilfe:** sprachliche Bereiche (zum Beispiel „simple past“) und wiederkehrende Fehler.
* **Sitzungen:** Dauer, Themen, Verständnis, Antwortlänge, Anteil Deutsch, Selbstkorrektur.

### Schulstoff

**Eintragen.** Trage Vokabeln (englisch / deutsch), Themen und Grammatik ein und speichere. Zur Grammatik gehören ein Thema und ein Hinweis, zum Beispiel „simple past – regelmäßige Verben mit -ed“.

**Übungen.** Emily baut den Stoff ins Gespräch ein. Ab dem dritten Beitrag des Kindes stellt sie etwa in jeder vierten Antwort eine kurze, spielerische Übung dazu. Ohne Schulstoff gibt es keine Übungen.

**Arbeitsblatt einlesen.**

1. Wähle ein Foto oder einen Screenshot: Vokabelseite, Buchseite oder Aufgabe.
2. Klicke „Auswerten“.
3. Prüfe das Ergebnis und wähle aus, was übernommen wird.

Was dabei mit dem Bild passiert:

* Der Browser verkleinert das Bild. Dabei fallen Metadaten wie GPS-Daten weg.
* Das Bild wird einmal an Claude geschickt und nirgends gespeichert.
* Claude erkennt Vokabeln, Themen und Grammatik. Bei Aufgaben beschreibt Claude das Lernziel, löst die Aufgabe aber nicht.
* Das Ergebnis läuft durch den Datenfilter.

Tipp: Decke Namen auf dem Blatt vor dem Fotografieren ab.

**Grenzen:**

* 80 Vokabeln;
* 20 Themen;
* 10 Grammatikthemen;
* Bilder als JPEG, PNG oder WebP, höchstens 4 MB.

### Charakter

Hier legst du fest, wer die Figur ist:

* **Name:** 2 bis 20 Buchstaben.
* **Mädchen oder Junge.**
* **Beschreibung** als Markdown: Alter, Hintergrund, Interessen, Wesen.

Standard ist Emily: 10 Jahre alt, aus der Vorderpfalz, mag Katzen, Pokémon, Kino, Karate und Klavier. „Auf Emily zurücksetzen“ stellt sie wieder her.

Wenn du die Figur umbenennst:

* Der alte Name in der Beschreibung wird automatisch ersetzt.
* Laufende Gespräche beginnen neu, damit der neue Charakter sofort gilt.

Die Regeln des Prompts gelten immer und sind hier weder sichtbar noch änderbar: KI-Hinweis, keine Hausaufgaben, Datenschutz, Schutz vor Umstellen. Abschnittsüberschriften wie „# 7“ und `<persona>`-Marken werden deshalb abgelehnt.

Ein eigener Charakter liegt nur im Volume `data` (`charakter.json`), nicht im Repository.

### Einstellungen

| Einstellung | Bedeutung |
|---|---|
| Tageslimit | 1 bis 30 Minuten pro Tag (Standard 15) |
| Untertitel standardmäßig an | Ob Emilys Text beim Start sichtbar ist. Das Kind kann ihn auf der Seite selbst umschalten. |
| Spracherkennung | Wahl zwischen „genau“ (small) und „schnell“ (base), Details darunter. |
| Ortsliste | Was die Figur über die Region wissen darf, eine Angabe pro Zeile. Fehlt etwas, sagt sie „I'm not sure.“ |
| Sperrliste | Namen, zum Beispiel von Freunden, Geschwistern oder der Schule, einer pro Zeile. Sie werden vor jedem Aufruf der Claude API durch `[privat]` ersetzt. |

Die beiden Spracherkennungen:

* **genau (small):** erkennt auch bei Geräuschen im Raum zuverlässig. Bis zur Antwort vergehen etwa 7–8 s.
* **schnell (base):** etwa 3–4 s bis zur Antwort, aber deutlich mehr Fehler bei Geräuschen oder undeutlicher Aussprache.

Der Wechsel wirkt sofort, ohne Neustart.

### Lernstand

Zeigt die Stufe und die Rohdaten als JSON. Du kannst den Lernstand als Datei **exportieren** oder **löschen**.

---

## Einstellungen in `.env`

Änderungen an `.env` wirken erst nach einem Neustart:

```powershell
docker compose up -d
```

Bei Werten für Spracherkennung (`STT_…`) oder Sprachausgabe (`TTS_…`):

```powershell
docker compose up -d stt tts modelle-stt modelle-tts
```

### Claude API

| Variable | Standard | Bedeutung |
|---|---|---|
| `ANTHROPIC_API_KEY` | – | API-Schlüssel. Nur der Container `app` liest ihn. |
| `EMILY_MODEL` | `claude-haiku-5-5` | Modell für das Gespräch und den Lernstand |
| `EMILY_EFFORT` | `low` | Denkaufwand: `low`, `medium` oder `high` |
| `EMILY_MAX_TOKENS` | `200` | Höchstlänge einer Antwort. Zusätzlich zeigt der Server höchstens 6 Zeilen. |
| `EMILY_THINKING` | `off` | Ob das Modell vor der Antwort intern nachdenkt (Details darunter). |
| `EMILY_FALLBACKS` | `off` | Mit `default` nutzt der Server ein Ausweichmodell, falls das Hauptmodell ablehnt. Geht nur mit Opus oder Sonnet, nicht mit Haiku 5.5. |
| `EMILY_ANALYSE_MODEL` | `claude-haiku-5-5` | Modell zum Auslesen von Arbeitsblättern im Elternbereich |

Zu `EMILY_THINKING`:

* `off` antwortet ohne internes Nachdenken. Das ist schnell und passt in 200 Token.
* Für `claude-opus-5-5` musst du `on` setzen, denn bei Opus lässt sich das Nachdenken nicht abschalten. Setze dann auch `EMILY_MAX_TOKENS=1024`.

### Zeit und Sitzung

| Variable | Standard | Bedeutung |
|---|---|---|
| `EMILY_DAILY_MINUTES` | `15` | Tageslimit, solange im Elternbereich keines gespeichert ist |
| `EMILY_SESSION_IDLE_MIN` | `10` | Hat die Seite so viele Minuten kein Lebenszeichen gesendet, endet die Sitzung und ihr Lernstand wird geschrieben. |
| `EMILY_ELTERN_PIN_HASH` | – | PIN-Hash für den Elternbereich, siehe [Eltern-PIN anlegen](#4-eltern-pin-anlegen) |

### Zugang

| Variable | Standard | Bedeutung |
|---|---|---|
| `APP_BIND` | `127.0.0.1` | Adresse, an die der Zugang gebunden ist. Nur ändern, wenn du weißt warum: Über HTTP darf der Browser das Mikrofon nur auf `localhost` nutzen. |
| `APP_PORT` | `8080` | Port des Zugangs |

### Spracherkennung (stt)

| Variable | Standard | Bedeutung |
|---|---|---|
| `STT_MODEL` | `small` | Standardmodell, solange im Elternbereich keines gewählt ist |
| `STT_MODELS` | `base,small` | Modelle, die im Elternbereich zur Wahl stehen. Alle werden geladen, zusammen etwa 700 MB Arbeitsspeicher. |
| `STT_LANGUAGE` | leer | Leer heißt: Sprache automatisch erkennen, nur Englisch oder Deutsch. `en` erzwingt Englisch. |
| `STT_THREADS` | `4` | CPU-Threads für die Erkennung |

Gemessen auf einem Intel i5-6500T mit 4 Kernen (vergleichbar mit einem N100):

* `small`: 5–8 s pro Satz;
* `base`: etwa 2 s pro Satz.

Die reinen Englisch-Modelle (`small.en`, `base.en`) machen deutsche Einwürfe unbrauchbar. Deshalb sind sie nicht voreingestellt.

### Sprachausgabe (tts)

| Variable | Standard | Bedeutung |
|---|---|---|
| `TTS_VOICE_EN` | `en_GB-cori-medium` | britische Frauenstimme für englische Zeilen |
| `TTS_VOICE_DE` | `de_DE-kerstin-medium` | deutsche Frauenstimme für deutsche Zeilen |
| `TTS_LENGTH_SCALE` | `1.1` | Sprechtempo. Ein größerer Wert spricht langsamer. |

Andere Stimmen findest du in der [Piper-Stimmenliste](https://huggingface.co/rhasspy/piper-voices). Trage den Namen der Stimme ein, zum Beispiel `de_DE-thorsten-medium` für eine Männerstimme. Danach:

```powershell
docker compose up -d modelle-tts tts
```

---

## Zeitlimit, Lernstand, Datenschutz

### Zeitlimit

* **Zählung:** Der Server zählt die Minuten pro Tag (Zeitzone Europe/Berlin). Die Kinderseite meldet sich alle 30 Sekunden, solange sie sichtbar ist. Eine Pause zählt höchstens eine Minute. Neu laden setzt nichts zurück.
* **Kurz vor Schluss:** Zwei Minuten vor Ende erscheint ein ruhiger Hinweis, und Emily leitet den Abschluss ein.
* **Ende:** Bei 0 Minuten nimmt der Server keine Nachrichten mehr an.
* **Demo:** Demo-Sitzungen zählen nicht.

### Lernstand

Eine Sitzung endet, wenn die Zeit um ist oder die Seite `EMILY_SESSION_IDLE_MIN` Minuten lang kein Lebenszeichen gesendet hat. Dann geschieht Folgendes:

1. Der Server ruft Claude ein letztes Mal auf und bekommt eine strukturierte Zusammenfassung der Sitzung.
2. Der Server bereinigt das Ergebnis:
   * unbekannte Felder werden verworfen;
   * ungültige Werte werden entfernt;
   * Texte werden gekürzt;
   * alles läuft durch den Datenfilter.
3. Das Ergebnis wird gegen ein JSON-Schema geprüft.
4. Die Sitzung wird an `lernstand.json` angehängt. Gespeichert werden höchstens 60 Sitzungen.

Gespeichert werden nur sprachliche Beobachtungen: Wörter, Strukturen, Fehlertypen, Kategorien. Sitzungen mit weniger als zwei Beiträgen des Kindes und Demo-Sitzungen schreiben nichts.

### Was nie gespeichert oder herausgegeben wird

* Der Systemprompt und der API-Schlüssel kommen nie im Browser an.
* Logs enthalten nur Zeiten und Tokenzahlen, keine Inhalte.
* Gesprächsverläufe liegen nur während der Sitzung im Arbeitsspeicher und werden danach verworfen.
* Audio wird nach der Erkennung sofort gelöscht, Arbeitsblatt-Bilder nach der Auswertung.

### Datenfilter

Vor jedem Aufruf der Claude API ersetzt ein Filter durch `[privat]`:

* Telefonnummern;
* E-Mail-Adressen;
* Postleitzahlen mit Ort;
* Straßen mit Hausnummer;
* Namen von der Sperrliste.

### Grenzen und Schutz

* Eingaben höchstens 300 Zeichen. Längere werden abgelehnt, nicht gekürzt.
* Audio höchstens 2 MB und 30 Sekunden.
* Höchstens eine Nachricht alle 3 Sekunden.
* Die Kinderseite nimmt keine Dateien an. Bilder nimmt nur der Elternbereich hinter der PIN an.
* Strenge Content-Security-Policy, keine Skripte von fremden Servern, Antworten werden nur als Text angezeigt.

### Was im Volume `data` liegt

| Dateien | Inhalt |
|---|---|
| `zaehler.json`, `nutzung.json`, `uebungen.json` | nur Zahlen pro Tag |
| `einstellungen.json`, `lernstoff.json`, `charakter.json` | Einstellungen der Eltern |
| `lernstand.json` | Lernstand |

Sichere das Volume regelmäßig.

---

## Tests

Die automatischen Tests rufen weder die Claude API noch die Sprachdienste auf, beides wird durch Attrappen ersetzt.

```powershell
python -m venv .venv
```

```powershell
.venv\Scripts\python -m pip install -r app\requirements-dev.txt
```

```powershell
cd app
```

```powershell
..\.venv\Scripts\python -m pytest -q
```

Die Messzeiten der Sprachkette (nur Zeiten, keine Inhalte) stehen in den Logs:

```powershell
docker compose logs app stt
```

---

## Fehlerbehebung

| Problem | Lösung |
|---|---|
| Port 8080 belegt | `APP_PORT` in `.env` ändern, dann `docker compose up -d app` |
| „Emily ist gerade nicht erreichbar“ | API-Schlüssel in `.env` prüfen. `docker compose logs app` zeigt die Art des Fehlers (nie den Schlüssel). |
| „Die Spracherkennung ist gerade nicht bereit“ | `docker compose ps`: `stt` muss `healthy` sein. Beim ersten Start auf `modelle-stt` warten. |
| Browser bietet kein Mikrofon an | Seite über `http://localhost:…` oder `http://127.0.0.1:…` öffnen, nicht über die IP-Adresse. Mikrofon in den Browser-Einstellungen erlauben. |
| Erkennung ungenau | Im Elternbereich „genau (small)“ wählen. Nah am Mikrofon sprechen und die Taste erst nach dem Satz loslassen. |
| Elternbereich meldet „Es ist noch keine Eltern-PIN eingerichtet“ | [Eltern-PIN anlegen](#4-eltern-pin-anlegen), dann `docker compose up -d app` |
| Elternbereich gesperrt | Nach 5 falschen PINs 5 Minuten warten. |

---

## Projektunterlagen

* `emily-bauauftrag-claude-code.md`: Bauauftrag mit Meilensteinen und Abnahmekriterien.
* `englischtrainer-systemprompt.md`: Systemprompt mit Hinweisen für Eltern, Vorlage für den Lernstand und didaktischen Grundlagen.
