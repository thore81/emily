<img src="app/static/bilder/marke_logo_emily.svg" alt="EMILY-Logo" width="96" height="96">

# EMILY – Everyday Multilingual Interactive Learning for You

[![Version](https://img.shields.io/github/v/tag/thore81/emily?sort=semver&label=Version)](https://github.com/thore81/emily/releases) [![Tests](https://github.com/thore81/emily/actions/workflows/tests.yml/badge.svg)](https://github.com/thore81/emily/actions/workflows/tests.yml)

EMILY ist ein Englischtrainer für Kinder ab der 5. Klasse, entstanden im Leiningerland. Das Kind spricht mit der KI-Figur **Emily**, hört ihre Antworten und sieht das Gespräch zusätzlich als Text. Emily ist ein freundliches, zweisprachiges Mädchen aus der Vorderpfalz. Sie spricht kindgerechtes British English und hilft mit kurzen Sätzen auf Deutsch.

Emily ist bewusst **kein** Hausaufgabenhelfer. Sie löst keine Aufgaben, übersetzt keine Arbeitsblätter und lässt sich nicht umstellen. Zeitlimit, Schulstoff und Charakter legen die Eltern in einem Elternbereich fest, der mit einer PIN geschützt ist.

**Das ist fertig** (die aktuelle Version steht in der Plakette oben):

* Gespräch mit Sprache und Text, Reisekarte mit Etappen und Stationen für Klasse 5 bis 13
* Vokabelbuch, Vokabel-Abfrage und ein gemeinsames Lerngedächtnis
* Übungen, die zum Gespräch passen, und stille Korrekturen unter dem Satz
* Gespräch und Grammatik getrennt eingeschätzt (Stufen S1 bis S8, Pre-A1 bis C1)
* Feste Regeln für Kinderschutz, Grundwerte und politische Themen
* Elternbereich mit PIN, bis zu 6 Kinder, Zeitlimit, Lernstand und Sicherung
* Drei Betriebsarten mit derselben Version: Docker unter Windows, Docker auf einem Linux-Server oder NAS, Windows ohne Docker

Was noch offen ist, steht in `TODO.md`.

---

## Inhalt

1. [Was Emily kann](#was-emily-kann)
2. [Aufbau](#aufbau)
3. [Installation](#installation): [welcher Weg?](#welcher-weg), Docker, [Windows ohne Docker](#windows-ohne-docker)
4. [Zugriff von anderen Geräten (HTTPS)](#zugriff-von-anderen-geräten-https)
5. [Elternbereich](#elternbereich)
6. [Einstellungen in `.env`](#einstellungen-in-env)
7. [Zeitlimit, Lernstand, Datenschutz](#zeitlimit-lernstand-datenschutz)
8. [Umzug auf den NAS](#umzug-auf-den-nas), [NVIDIA Jetson](#nvidia-jetson)
9. [Netzwerk-Checkliste](#netzwerk-checkliste)
10. [Tests](#tests)
11. [Bewertung und Vergleich](#bewertung-und-vergleich)
12. [Fehlerbehebung](#fehlerbehebung)

---

## Was Emily kann

Wie Emily lehrt (Abrufübungen, verteiltes Wiederholen, Feedback-Treppe, Mut zum Sprechen, Weiterrücken nach Können) und welche Forschung dahintersteht, steht auf der Seite „Didaktik“ (`/emily/didaktik`, unten auf jeder Seite verlinkt). Empfehlung für den Alltag: lieber zwei bis drei kurze Einheiten von etwa fünf Minuten am Tag als eine lange.

**Für das Kind**
* **Deine Reisekarte:** Die Startseite zeigt die Etappe der Klasse (Klasse 5: Leiningerland, dann London, Schottland und Wales, Malta, USA und Kanada, Südafrika, Australien und Indien) mit ihren Stationen.
  * Jede Etappe beginnt mit dem **Startpunkt** (Station 0): ein kurzes Gespräch, in dem Emily die Sprachstufe grob einordnet. Der Lernweg rückt dabei nicht weiter. Danach bleibt er auf der Karte und lässt sich wiederholen.
  * Erledigte Stationen lassen sich noch einmal üben, die aktuelle startet wie gewohnt, spätere sind nur zu sehen.
  * „Freies Training“ gehört nicht zur Reise: Der Lernweg rückt dabei nicht weiter.
  * Eine Station mit mindestens 8 Übungen, alle richtig, ist vorzeitig fertig.
  * Nach der letzten Station kommt der **Reiserückblick**: 20 Wörter und Grammatikthemen aus der ganzen Etappe. Es zählt jeweils die letzte Antwort; ein Fehler setzt nichts zurück, der Inhalt kommt einfach wieder. Bei mindestens 95 % richtig ist die Etappe geschafft.
  * Ohne Leistungsdruck: Das Kind sieht keine Zahlen, Reihen oder Prozente, und Emily zählt nie mit. Die Zahlen stehen im Elternbereich.
  * Danach rückt die Reise von selbst in die nächste Klasse, höchstens eine über die Klasse, die die Eltern eingestellt haben. Die Eltern können das abschalten.
  * Sonst spielt das Kind die Etappe als **Extratour** auf höherer Stufe. Stellen die Eltern eine höhere Klasse ein, geht die Reise weiter. Es gibt nur eine Klasse: Wer dem Kind mehr Stoff zutraut, stellt einfach eine höhere ein.
  * Frühere Etappen stehen zugeklappt auf der Karte; jede Station lässt sich einzeln wiederholen.
  * Auf der Karte kann das Kind auch sprechen: Taste gedrückt halten und „weiter“, eine Nummer, den Namen einer Station oder „freies Training“ sagen. Dafür läuft nur die Spracherkennung, Claude wird nicht gefragt; die Karte antwortet mit festen Sätzen.
  * Der Name der Figur steht nirgends auf der Karte. Es gibt keine Punkte, Sterne oder Serien.
* **Sprechen:** Sprechtaste (oder Leertaste) gedrückt halten, sprechen, loslassen. Emily antwortet hörbar. Englische Zeilen spricht eine britische Stimme, deutsche Hilfen eine deutsche Stimme. Englische Wörter in einem deutschen Satz („«Chase» heißt jagen.“) spricht die englische Stimme.
* **Wortliste:** Neue Wörter, die die Figur einführt oder erklärt, sammeln sich rechts neben dem Gespräch (auf dem Handy darunter). Im Elternbereich abschaltbar. Jede Sitzung beginnt mit einer leeren Liste. Mit „Übungsblatt speichern“ lädt das Kind eine Druckseite herunter: Wortliste, Zuordnen, „Wie heißt das auf Englisch?“, Buchstabensalat und Lösungen. Das Blatt entsteht im Browser; die Liste wird nirgends gespeichert.
* **Gespräch speichern oder verwerfen:** Nach „Zur Karte“ oder wenn die Zeit um ist, entscheidet das Kind, was mit dem Gespräch passiert.
  * **Speichern** lädt eine PDF herunter: das Gespräch mit den Verbesserungen, danach die eigenen Fehler zum Selbstverbessern, die Lösungen auf der letzten Seite.
  * **Verwerfen** löscht das Gespräch. Der Lernstand bleibt. Wählt das Kind nichts, wird das Gespräch nach der Pause gelöscht (`EMILY_SESSION_IDLE_MIN`).
  * Die PDF enthält nur die Verbesserungen, die auch unter den Sätzen standen, also nicht jeden Fehler.
  * Erkennt EMILY eine Sorge (siehe Kinderschutz), endet die PDF vor dieser Stelle, ohne Hinweis darauf.
  * Die Eltern sehen nur, wie oft gespeichert wurde.
* **Meine Sätze üben:** Auf derselben Seite kann das Kind bis zu fünf eigene Sätze aus dem Gespräch verbessern, einen nach dem anderen.
  * Erst versucht es den Satz selbst, gesprochen oder geschrieben. Danach steht der Vorschlag daneben, die Unterschiede sind markiert. „Vorschlag zeigen“ geht jederzeit.
  * Claude wählt die Sätze einmal je Gespräch aus, mit dem Modell für die Einschätzung (`EMILY_EINSCHAETZUNG_MODEL`). Die Versuche des Kindes vergleicht die App selbst, sie gehen nicht an Claude.
  * Die Zeit zählt nicht zum Tageslimit; das Üben geht auch noch, wenn die Zeit um ist.
  * Nichts davon wird gespeichert. Die Eltern sehen nur, wie viele eigene Sätze geübt wurden.
* **Wort antippen:** Englische Wörter in Emilys Sprechblasen (in deutschen Sätzen die «markierten») lassen sich antippen. Sie sehen aus wie normaler Text und leuchten beim Antippen kurz auf; unter der ersten Antwort steht einmalig ein Hinweis, der nach dem ersten Tipp in diesem Browser verschwindet. Ein Tipp schickt „Was heißt «wort»?“ als normale Nachricht: Emily erklärt das Wort, und es landet in der Wortliste und damit im Übungsblatt. Jeder Tipp ist eine Nachricht an Claude und zählt zur Tageszeit; solange Emily antwortet, ist Antippen gesperrt.
* **Mein Vokabelbuch:** Jedes Wort, nach dem das Kind fragt, kommt zusätzlich in sein Vokabelbuch. Mit „+“ in der Wortliste kann es auch andere Wörter aufnehmen.
  * Die Wörter kommen öfter dran als andere: beim Wiederholen von Wörtern zuerst, höchstens drei pro Einheit und jedes Wort höchstens einmal am Tag. Emily benutzt sie auch ab und zu im Gespräch.
  * Ein Wort sitzt, wenn es an drei verschiedenen Tagen richtig war (siehe Lerngedächtnis). Dann darf das Kind es von der Liste nehmen oder wieder üben.
  * Das Kind sieht das Vokabelbuch auf der Reisekarte, die Eltern im Elternbereich unter „Wörter“. Es wird lokal gespeichert und ist Teil der Sicherung.
* **Ein Lerngedächtnis:** Jedes Wort und jede Grammatik hat genau einen Stand, egal wo geübt wurde (Gespräch, Vokabelbuch, Vokabel-Abfrage).
  * Lernkartei mit neun Fächern, wieder dran nach 1, 2, 4, 8, 16, 35, 70, 150 und 300 Tagen.
  * Richtig: ein Fach weiter, höchstens eines pro Tag. Falsch: ein Fach zurück und noch heute wieder dran.
  * Ab Fach 4 sitzt ein Wort, also nach richtigen Antworten an drei verschiedenen Tagen.
  * Ältere Daten (`vokabelbuch.json`, `abfrage.json`) übernimmt die App beim ersten Start von selbst; die alten Dateien bleiben als `*.alt.json` liegen. Ältere Sicherungen lassen sich weiter einspielen.
  * **Anhören und nachsprechen:** Mit 🔊 spricht die englische Stimme ein Wort vor, beliebig oft (auch in der Wortliste neben dem Gespräch). Mit 🎤 hält das Kind die Taste gedrückt und sagt das Wort. Nur die lokale Spracherkennung hört zu, Claude wird nicht gefragt. Es kommt ein fester Satz zurück („Ich habe … verstanden“ oder „Hör noch einmal hin …“), ohne Punkte. „Klingt gut!“ kommt nur, wenn auch die Laute geprüft wurden (Aussprache-Tipp); der Stand des Wortes ändert sich nicht.
  * Die Spracherkennung prüft, ob das Wort erkannt wurde, nicht wie sauber es klingt. Sie bekommt das Wort als Hinweis. Ein Buchstabe daneben geht bei Wörtern ab vier Buchstaben durch („color“ für „colour“), ein anderes Wort nicht („Tuesday“ für „Thursday“). Kürzere Wörter müssen genau stimmen, weil ein Buchstabe dort oft ein anderes Wort ergibt (cat, cut, hat). Dieselbe Regel gilt in der Vokabel-Abfrage.
  * **Aussprache-Tipp (Probe, ab Werk aus):** Beim Nachsprechen erkennt EMILY, wenn ein einzelnes Wort deutsch gelesen wurde.
    * Bei 20 Wörtern sagt der Tipp, was zu ändern ist („Das k am Anfang hört man nicht.“). Bei allen anderen heißt es: „Das klang noch etwas deutsch.“
    * Die deutsche Lesart entsteht automatisch aus der Schreibweise. Klingt ein Wort deutsch gelesen fast gleich („visit“), wird es nicht geprüft. Wendungen aus mehreren Wörtern auch nicht.
    * Ein deutscher Akzent ist in Ordnung. Im Zweifel gibt es keinen Tipp.
    * Es gibt ihn nur bei 🎤 im Vokabelbuch und in der Wortliste, nie im Gespräch und nicht in der Vokabel-Abfrage.
    * Alles läuft lokal. Einschalten: [`STT_LAUTE`](#spracherkennung-stt).
    * Gemessen am 28.12.2026 (Entwicklungsstand nach v0.15.0) mit 90 Aufnahmen einer erwachsenen Person: mit den Lesarten von Hand 2 von 50 guten Wörtern bemängelt und 22 von 40 deutschen Lesarten erkannt, mit den automatischen 1 von 50 und 20 von 40. Kinderstimmen sind noch nicht gemessen.
* **Vokabel-Abfrage:** Im aufgeklappten Vokabelbuch auf der Reisekarte startet das Kind eine Abfrage-Runde. Die deutsche Stimme sagt ein Wort, das Kind hält die Taste gedrückt und sagt es auf Englisch (oder schreibt es).
  * Zuerst kommt, was fällig ist. Die freien Plätze bekommen neue Wörter aus dem Schulstoff, in der Reihenfolge der Liste, dann andere.
  * Die Wörter kommen aus vier Quellen, gemischt: dem Vokabelbuch, dem Schulstoff (Vokabeln mit deutscher Bedeutung), den Stationen des Lernwegs, die das Kind schon erreicht hat (die Lehrpläne bringen zu jedem Wort die deutsche Bedeutung mit), und den neuen Wörtern aus dem Gespräch, deren Bedeutung die Figur am Ende der Sitzung notiert hat. Spätere Stationen kommen nicht dran: Abfragen hilft nur bei Wörtern, die das Kind schon kennengelernt hat.
  * Die Figur antwortet auf Englisch mit dem Wort: Lob, wenn es stimmt („Great! Dog.“), „Almost!“, wenn bei Wörtern ab vier Buchstaben einer abweicht, sonst das richtige Wort („Good try! The word is dog.“). „Weiß ich nicht“ geht auch.
  * Ein Wort, das nicht geklappt hat, kommt in derselben Runde ein paar Wörter später noch einmal.
  * Jedes einzelne Wort in der Antwort der Figur lässt sich antippen, zum Beispiel „try“ aus „Good try!“. Die Figur spricht es einmal vor, darunter steht die Bedeutung („try = Versuch; versuchen“), und es kommt ins Vokabelbuch. Das abgefragte Wort und das deutsche Wort gehen auch, das deutsche erst nach der Antwort. Die Bedeutungen der festen Sätze stehen in der App, Claude wird nicht gefragt.
  * Eine Runde hat 20 Wörter, einstellbar im Elternbereich (5 bis 50). Bei wenigen Wörtern ist sie kürzer: Jedes Wort kommt höchstens dreimal. Danach geht es mit „Noch eine Runde“ beliebig oft weiter.
  * Die erste Antwort zu jedem Wort einer Runde zählt im Lerngedächtnis („Almost!“ wie halb richtig). Wörter, die sitzen, kommen seltener: etwa ein Fünftel der Runde, bis zur Hälfte, solange welche von ihnen fällig sind. Das Kind sieht keine Zähler.
  * Nur die lokale Spracherkennung hört zu (Englisch, mit allen Wörtern der Runde als Hinweis, nicht nur dem richtigen). Claude wird nicht gefragt. Die Zeit zählt nicht zum Tageslimit; eine Runde geht auch noch, wenn die Zeit um ist.
  * Warten mehr als 30 Wörter auf eine Wiederholung, empfiehlt die Figur auf der Reisekarte zuerst eine Vokabel-Abfrage. Das Kind darf trotzdem weiterreisen.
  * Ein anderes Wort mit derselben Bedeutung und Wortart ist kein Fehler („Good! Another word is furious.“). Die App kennt es aus den Wortlisten. Das gesuchte Wort kommt noch einmal dran, mit seinem Anfangsbuchstaben.
  * Neue Wörter, nach denen das Kind nicht gefragt hat, kommen dosiert dazu: höchstens fünf pro Gespräch, bei zwölf wartenden Wörtern zwei, ab 24 vorerst keine. Wörter, die schon sitzen, zählen dabei nicht mit. Erfragte Wörter kommen immer ins Vokabelbuch.
* **Wortlisten üben:** Haben die Eltern Stufen freigeschaltet, wählt das Kind auf der Reisekarte eine Stufe von A1 bis C2, auf Wunsch eine Wortart oder ein Thema. Die Runde läuft wie die Vokabel-Abfrage.
  * „Alle Stufen“ mischt alle freigeschalteten Stufen, zum Beispiel für ein Thema quer durch A1 bis C2.
  * Zur deutschen Bedeutung steht die Wortart. Haben mehrere Wörter genau dieselbe Bedeutung, steht auch der Anfangsbuchstabe da.
  * Fällige Wörter kommen zuerst, dann neue. Was sitzt, kommt seltener.
  * Der Stand liegt getrennt vom Lerngedächtnis. So kommen Listenwörter nicht ins Gespräch und verdrängen keine Schulwörter. Kennt das Lerngedächtnis ein Wort schon mit dieser Bedeutung, zählt das Ergebnis dort.
  * **Abgleich mit dem Gespräch:** Schon während des Gesprächs vergleicht EMILY die eigenen Sätze des Kindes mit den Listen. Das läuft in Python auf dem Gerät, ohne API und ohne Token.
    * Ein sicher benutztes Wort zählt wie eine richtige Antwort: höchstens ein Schritt am Tag, gekonnt nach drei verschiedenen Tagen.
    * Im Zweifel zählt es nicht und wartet auf das Üben in der Liste. Das gilt für mehrdeutige Wörter (`book`, `March`), Wörter, die auf Deutsch gleich aussehen (`pizza`), Nachgesprochenes, verbesserte Stellen, andere Formen (`dogs`), mögliche Namen, Antworten auf Übungen, sehr kurze oder teils deutsche Nachrichten.
    * Ab einem Schutzmoment wird nichts mehr abgeglichen. Gespeichert wird nur der Stand des Wortes, nie der Satz.
  * Gesperrte und abgeschaltete Wörter kommen nicht vor. Kurzformen (`'re`) und Endungen (`-herzig`) lassen sich nicht einzeln abfragen.
* **Mitlesen:** Das Gespräch steht auch als Text auf dem Bildschirm. Die eigenen Nachrichten stehen rechts, Emilys links, Deutsches ist kursiv. Die Untertitel lassen sich abschalten. Mit „Nochmal hören“ wird die letzte Antwort wiederholt.
* **Zeit zum Ausreden:** Wie lang eine Antwort sein darf, hängt von der Stufe oder der Klasse ab; es zählt, was höher ist.
  * Bis A2+: 45 Sekunden. B1 und B1+: 90 Sekunden. Ab B2, am Gymnasium also in Klasse 12 und 13: 2 Minuten.
  * 15 Sekunden vorher kommt ein ruhiger Hinweis. Ist die Zeit um, wird das Gesagte abgeschickt, nicht verworfen.
  * Ein überlanger Text wird bis zum letzten ganzen Satz verwendet. Klingt etwas nach einer Sorge, kommt er ungekürzt an.
* **Schreiben:** Texteingabe als Ergänzung, je nach Stufe höchstens 600 bis 1800 Zeichen.
* **Lernen:** Emily passt ihr Sprachniveau an (Stufen S1 bis S8, Pre-A1 bis C1). Sie verbessert Fehler nebenbei und stellt ab und zu kurze Übungen zum Schulstoff.
* **Ohne Druck:** Kein Countdown, keine Punkte, keine Level. Ist das Tageslimit erreicht, verabschiedet sich Emily mit „Bis morgen!“.
* **Wer übt heute?** Gibt es mehrere Kinder, tippt jedes beim Öffnen auf seinen Namen und sein Bild. Jedes hat seine eigene Reisekarte, sein Vokabelbuch und sein Tageslimit.
* **Mein Bereich:** Ein Tipp auf das eigene Bild oben rechts öffnet ihn. Dort sucht sich das Kind einen von elf gezeichneten Avataren im Manga-Stil aus, vom Ninja bis zum Werwolf. Ohne Wahl steht dort der Anfangsbuchstabe des Namens. Eigene Fotos lassen sich bewusst nicht hochladen.
* **Kleiderschrank:** Für alle Avatare gibt es Hüte, Brillen und Schals.
  * Das Kind sagt oder schreibt auf Englisch, was es möchte: „I'd like the red hat.“ Dann trägt der Avatar den Hut.
  * Auch „red hat“ zählt. Darunter steht dann der ganze Satz. Ein Tipp auf ein Teil spricht ihn vor.
  * Alles ist von Anfang an da: keine Preise, keine Punkte, nichts zum Freischalten.
  * Das prüfen Spracherkennung und feste Regeln, nicht Claude. Es kostet nichts und zählt nicht zum Tageslimit.
* **Eigene PIN:** In „Mein Bereich“ kann sich das Kind eine PIN mit 4 Ziffern geben, damit Geschwister nicht hineinkommen. Sie ist freiwillig.

**Für die Eltern**
* Bis zu 6 Kinder, jedes mit eigenem Lernweg, eigenen Wörtern, eigenem Schulstoff und Tageslimit.
* Tageslimit festlegen, für heute eine Ausnahme erlauben, im Demo-Modus selbst ausprobieren.
* Schulstoff (Vokabeln, Themen, Grammatik) eintippen, als Datei hochladen oder von einem Foto des Arbeitsblatts einlesen lassen.
* Wortlisten von A1 bis C2 ansehen, durchsuchen, sortieren, ändern, hoch- und herunterladen. Je Kind freischalten, welche Stufen es gezielt üben darf.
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
| `caddy` | Eingang auf Port 443 (HTTPS, eigene Zertifizierungsstelle `tls internal`) und 80 (HTTP: `localhost` direkt, sonst Umleitung auf HTTPS) | erreicht nur `app`, nicht `stt`/`tts` |

Emily liegt immer unter **`/emily/`**, egal ob auf einem NAS, einer VM oder dem eigenen Rechner. Ohne Portnummer, solange die Ports 80 und 443 frei sind:

| Adresse | Für |
|---|---|
| `http://localhost/emily/` | diesen Rechner selbst (Tests, Elternbereich am eigenen PC) |
| `https://<IP-oder-Name-des-Rechners>/emily/` | andere Geräte im Heimnetz, zum Beispiel den Rechner oder das Tablet des Kindes |
| `http://<IP-oder-Name>/emily/` | leitet automatisch auf `https://…/emily/` um |
| `http://localhost:8080/emily/` | Notzugang direkt zur App, nur auf diesem Rechner |

Die Startseite des Rechners (`https://<IP>/`) leitet ebenfalls auf `/emily/` weiter.

Daten liegen in diesen Volumes:

| Volume | Inhalt |
|---|---|
| `data` | Einstellungen der Familie, je Kind ein Ordner mit Figur, Lernstand, Lernweg, Wörtern, Schulstoff und Zählern |
| `models` | Whisper- und Piper-Modelle |
| `caddy_data` | Zertifizierungsstelle und Zertifikate von Caddy |

Die wichtigsten Dateien:

| Pfad | Inhalt |
|---|---|
| `app/prompt/systemprompt.txt` | Systemprompt. Er bleibt im Container und wird nie an den Browser geschickt. |
| `app/emily/main.py` | baut die App zusammen: Kontext, Router, Hintergrundaufgaben |
| `app/emily/kontext.py` | gemeinsamer Zustand der App (`Kontext`), Uhr, Fehlerart der Routen |
| `app/emily/profile.py` | Kinderprofile: Ordner je Kind, Anlegen, Umbenennen, Löschen, Übernahme alter Daten |
| `app/emily/dienste/` | Abläufe ohne HTTP: Gespräch, Sitzungen, Zeitlimit, Vokabel-Abfrage, Sprache, Bericht |
| `app/emily/web/` | HTTP-Routen der Kinderseite (Gespräch, Karte, Vokabelbuch, Abfrage) und Sicherheitsheader |
| `app/emily/web/eltern/` | Routen des Elternbereichs, ein Modul je Reiter, dazu Zugang (PIN), Kinder und Sicherung |
| `app/emily/store.py` | Dateispeicher (je Datei eine Klasse, atomar geschrieben) |
| `app/emily/llm.py` | einzige Stelle, die die Claude API aufruft |
| `app/emily/lernstand.py` | Lernstand: Schema, Bereinigung, Zusammenführung |
| `app/emily/dienste/wortabgleich.py` | Eigene Wörter des Kindes aus dem Gespräch mit den Niveau-Listen vergleichen, ohne Sprachmodell |
| `app/emily/wortlisten.py` | Niveau-Listen A1 bis C2: Wortdatei (CSV) lesen und prüfen, Quellen und eigene Einträge als Schichten |
| `app/emily/uebung.py` | Wortübungen: welches Wort gewählt wurde, Lösung verbergen |
| `app/emily/sprachstand.py` | Einschätzung von Gespräch und Grammatik am Ende einer Sitzung |
| `app/emily/parser.py` | zerlegt Emilys Antwort in Englisch, Deutsch und interne Markierungen; höchstens 6 Zeilen |
| `app/emily/privacy.py` | Datenfilter und Vorfilter |
| `app/emily/ausgabe.py` | prüft Emilys Antworten, bevor das Kind sie sieht oder hört |
| `app/static/` | Kinderseite und Elternseite. Nur eigene Skripte, nichts wird von fremden Servern geladen. |
| `stt/`, `tts/` | Sprachdienste |

---

## Installation

### Welcher Weg?

EMILY läuft auf drei Wegen. Funktion und Version sind überall gleich: Ein Tag `vX.Y.Z` ist für alle drei derselbe Code. Eine Sicherung aus dem Elternbereich lässt sich von jedem Weg auf jeden anderen übertragen.

| Weg | Für wen | Andere Geräte im Heimnetz | Anleitung |
|---|---|---|---|
| Docker unter Windows (Docker Desktop) | Ausprobieren und Testen am eigenen PC | ja, über HTTPS | die folgenden Abschnitte, ab [Voraussetzungen](#voraussetzungen) |
| Docker auf einem Linux-Server oder NAS | Dauerbetrieb im Heimnetz, z. B. NAS mit openmediavault | ja, über HTTPS | [Umzug auf den NAS](#umzug-auf-den-nas), gilt auch für eine Neuinstallation |
| Windows ohne Docker | ein Windows-PC ohne Docker, nur Python wird gebraucht | noch nicht, nur am PC selbst | [Windows ohne Docker](#windows-ohne-docker) |

Die folgenden Abschnitte beschreiben Docker. Auf einem Linux-Server oder NAS sind die Schritte dieselben; die Besonderheiten stehen in [Umzug auf den NAS](#umzug-auf-den-nas).

### Voraussetzungen

* Docker mit Docker Compose: Docker Desktop unter Windows, Docker auf Linux oder einem NAS.
* Zugang zur Claude API. Den API-Schlüssel legst du in der [Claude Console](https://platform.claude.com) unter „API Keys“ an. Eintragen kannst du ihn später im Elternbereich.
* Freie Ports 80 und 443 auf dem Rechner. Sind sie belegt, siehe [Ports](#ports).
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

Trage in `.env` die IP-Adresse des Rechners im Heimnetz ein (Windows: `ipconfig`), damit andere Geräte Emily erreichen:

```
EMILY_HOST_IP=192.168.1.50
```

Den API-Schlüssel trägst du am einfachsten nach dem Start im Elternbereich ein (Schritt 4). Alternativ geht er in `.env` als `ANTHROPIC_API_KEY=sk-ant-...`. `.env` steht in `.gitignore` und landet nie im Repository.

Alle anderen Werte haben sinnvolle Standards, siehe [Einstellungen in `.env`](#einstellungen-in-env).

### 3. Starten

```powershell
docker compose up -d --build
```

Der erste Start dauert einige Minuten:

1. Docker baut die Images.
2. `modelle-stt` lädt die Whisper-Modelle.
3. `modelle-tts` lädt die vier Piper-Stimmen (weiblich und männlich, je Englisch und Deutsch).

Die Modelle sind zusammen etwa 1 GB groß. Den Fortschritt siehst du mit:

```powershell
docker compose ps
```

```powershell
docker compose logs -f modelle-stt modelle-tts
```

EMILY ist bereit, sobald `docker compose ps` die Dienste `app`, `stt` und `tts` als `healthy` anzeigt.

### 4. Öffnen, Eltern-PIN anlegen, API-Schlüssel eintragen

* Kinderseite: `http://localhost/emily/`
* Elternbereich: `http://localhost/emily/eltern` (auf der Kinderseite oben rechts: „Eltern“)

Von einem anderen Gerät aus: `https://<IP-des-Rechners>/emily/`, nachdem das Stammzertifikat installiert ist (siehe [Zugriff von anderen Geräten](#zugriff-von-anderen-geräten-https)).

Beim ersten Öffnen des Elternbereichs legst du die **Eltern-PIN** an (4 bis 12 Ziffern). Danach zeigt die Seite einmalig einen **Wiederherstellungscode** (20 Zeichen, z. B. `K7QM-3XPA-9TRB-W4HZ-5NEC`):

* Drucke ihn aus oder schreibe ihn ab und bewahre ihn so auf, dass dein Kind ihn nicht findet.
* Er wird nur in diesem Moment angezeigt. PIN und Code liegen nur als scrypt-Hash im Volume `data` (`eltern_pin.json`).

Lege die PIN gleich nach der Installation an: Solange es keine PIN gibt, kann sie jeder anlegen, der `/emily/eltern` öffnet.

Danach unter **Einstellungen › Sprachmodell** den Schlüssel einfügen und **Prüfen und speichern** klicken. EMILY prüft ihn mit einer kostenlosen Anfrage und speichert ihn nur, wenn die Claude API ihn annimmt. Er liegt danach in der Datei `api_key` im Volume `data`, nur für die App lesbar, und wird nie wieder angezeigt (nur die letzten 4 Zeichen). In der Sicherung ist er nicht. Ein Schlüssel aus dem Elternbereich hat Vorrang vor `ANTHROPIC_API_KEY` in `.env`; mit **Schlüssel entfernen** gilt wieder der aus `.env`.

**Guthaben und Kosten** stehen in der Claude Console, die Links dazu findest du neben dem Schlüssel. EMILY kann das Guthaben nicht selbst abfragen. Ist es leer, zeigt der Elternbereich nach dem ersten fehlgeschlagenen Versuch einen Hinweis. Dein Kind sieht davon nichts.

**PIN vergessen?** Unter `/emily/eltern` auf „PIN vergessen?“ klicken, den Wiederherstellungscode eingeben (Groß-/Kleinschreibung und Bindestriche egal) und eine neue PIN wählen. Danach bekommst du einen neuen Code; der alte gilt nicht mehr. Falsche Codes zählen wie falsche PINs (nach 5 Versuchen 5 Minuten Sperre).

**Code auch verloren?** Dann geht es nur am Rechner selbst: `eltern_pin.json` im Volume löschen und die PIN neu anlegen. Einstellungen, Lernstand und alles andere bleiben erhalten.

```powershell
docker compose exec app rm /data/eltern_pin.json
```

Steht in `.env` noch eine Zeile `EMILY_ELTERN_PIN_HASH=scrypt:…` (ältere Installationen), leere sie und starte die App mit `docker compose up -d app` neu, sonst gilt diese alte PIN.

<details>
<summary>Ältere Installationen: PIN in <code>.env</code></summary>

Früher wurde die PIN per Kommandozeile erzeugt und als `EMILY_ELTERN_PIN_HASH` in `.env` eingetragen (`docker compose run --rm --no-deps app python -m emily.pin`). Das funktioniert weiter. Eine im Browser angelegte oder geänderte PIN hat aber Vorrang.

Für so eine PIN gibt es noch keinen Wiederherstellungscode. Ändere sie einmal unter **Familie › PIN** (sie darf gleich bleiben), dann bekommst du einen Code. Danach kannst du die Zeile in `.env` leeren.
</details>

Über HTTP erlauben Browser das Mikrofon nur auf `localhost`. Deshalb liefert Caddy Emily über HTTP nur an `localhost` aus und leitet alle anderen Adressen auf HTTPS um.

Tipp für Windows: `http://127.0.0.1/emily/` lädt manchmal schneller als `http://localhost/emily/`, weil Windows bei `localhost` zuerst IPv6 versucht.

### Ports

Standard sind 443 (HTTPS) und 80 (HTTP), dann braucht die Adresse keine Portnummer. Ist einer davon belegt, startet `caddy` nicht. Dann gibt es zwei Wege:

* Den anderen Dienst auf einen anderen Port legen. Auf einem NAS mit openmediavault ist das meist die OMV-Oberfläche: **System › Workbench › Port** zum Beispiel auf `8000` (und bei HTTPS den SSL-Port auf `8001`). Danach erreichst du OMV unter `http://<NAS>:8000`.
* Oder EMILY andere Ports geben, in `.env`:

  ```
  HTTPS_PORT=8443
  HTTP_PORT=8081
  ```

  Dann heißt die Adresse `https://<IP>:8443/emily/`. Der Elternbereich zeigt unter **Einstellungen › Version und Adresse** die richtige Adresse an.

Nach einer Änderung: `docker compose up -d`.

### Aktualisieren

```powershell
git pull
```

```powershell
docker compose up -d --build
```

Einstellungen, Lernstand, Modelle und Zertifikate bleiben dabei erhalten, denn sie liegen in den Volumes.

---

## Windows ohne Docker

EMILY läuft auch direkt unter Windows 10 und 11, ohne Docker. Funktion und Version sind dieselben wie mit Docker: Ein Tag `vX.Y.Z` ist für Docker und Windows derselbe Code. Nur die Verpackung unterscheidet sich (Ordner `windows/`).

* App, Spracherkennung und Sprachausgabe laufen als drei Hintergrundprozesse, wie die drei Container. Jeder hat eine eigene Python-Umgebung aus denselben Paketlisten wie die Images.
* Die Einstellungen stehen in `%LOCALAPPDATA%\EMILY\.env`, im selben Format wie `.env` (Vorlage `.env.example`).
* Daten, Modelle, Python-Umgebungen und Logs liegen ebenfalls in `%LOCALAPPDATA%\EMILY`. Eine neue Version überschreibt sie nicht.
* EMILY ist unter `http://localhost:8080/emily/` erreichbar, nur auf diesem Rechner. Dort erlauben Browser das Mikrofon auch ohne HTTPS.

### Installieren

1. Das Windows-Paket `EMILY-vX.Y.Z-windows.zip` von der Release-Seite auf GitHub herunterladen und entpacken, oder das Repository klonen.
2. `windows\EMILY-installieren.cmd` doppelklicken. Das Skript installiert bei Bedarf Python 3.13 über winget, richtet die Python-Umgebungen ein und lädt die Sprachmodelle (etwa 1 GB, einmalig). Weitere Programme braucht EMILY nicht.
3. `windows\EMILY-starten.cmd` doppelklicken. Nach dem Start öffnet sich der Browser mit EMILY. Der erste Start dauert etwas länger, weil die Modelle geladen werden.
4. Wie bei Docker: Elternbereich öffnen, PIN anlegen, API-Schlüssel eintragen.

Beenden mit `windows\EMILY-beenden.cmd`. Die Protokolle stehen in `%LOCALAPPDATA%\EMILY\logs`.

### Aktualisieren

* Mit geklontem Repository: `git pull`, dann `windows\EMILY-installieren.cmd` (holt neue Pakete, Daten bleiben).
* Mit ZIP-Paket: das neue Paket entpacken und darin `windows\EMILY-installieren.cmd` ausführen.

### Unterschiede zu Docker

* Kein Caddy und kein HTTPS: Andere Geräte im Heimnetz erreichen EMILY unter Windows ohne Docker noch nicht (siehe `TODO.md`).
* Weniger Abschottung: Die Dienste laufen als normale Prozesse statt in Containern. Spracherkennung und Sprachausgabe hören nur auf `127.0.0.1`.
* Umzug: Eine Sicherung aus dem Elternbereich lässt sich in jede Betriebsart übernehmen, zum Beispiel vom Windows-PC auf den NAS.

---

## Zugriff von anderen Geräten (HTTPS)

Andere Geräte im Heimnetz, zum Beispiel der Rechner oder das Tablet des Kindes, öffnen Emily über `https://<IP-des-Rechners>/emily/`. Browser erlauben das Mikrofon dort nur über HTTPS mit einem Zertifikat, dem sie vertrauen.

Caddy ist dafür seine eigene kleine Zertifizierungsstelle (`tls internal`). Damit ein Gerät Caddys Zertifikaten vertraut, installierst du auf jedem Gerät einmal Caddys **Stammzertifikat**. Das ist nur auf den Geräten nötig, die Emily öffnen, nicht auf dem Rechner, auf dem Docker läuft.

### 1. Adresse festlegen

1. IP-Adresse des Rechners herausfinden. Unter Windows:

   ```powershell
   ipconfig
   ```

   Nimm die „IPv4-Adresse“ des Adapters im Heimnetz, zum Beispiel `192.168.1.50`. Adressen von VPN, WSL oder VirtualBox passen nicht.

   Gib dem Rechner im Router (pfSense: DHCP Static Mapping) eine feste Adresse. Ändert sich die Adresse, passt das Zertifikat nicht mehr.

2. In `.env` eintragen:

   ```
   EMILY_HOST_IP=192.168.1.50
   ```

   Hast du im Router einen Namen angelegt, zum Beispiel `emily.lan`, trage ihn zusätzlich ein. Mehrere Namen trennst du durch Leerzeichen:

   ```
   EMILY_HOST_NAMES=emily.lan
   ```

   Trage hier nicht `localhost` ein. Auf dem Docker-Rechner selbst bleibt `http://localhost/emily/` der richtige Weg.

3. Caddy neu starten:

   ```powershell
   docker compose up -d caddy
   ```

Caddy stellt nur für diese Adresse und diese Namen Zertifikate aus. Anfragen für andere Namen lehnt Caddy ab.

### 2. Stammzertifikat exportieren

Auf dem Rechner, auf dem Docker läuft, im Projektordner:

```powershell
docker compose cp caddy:/data/caddy/pki/authorities/local/root.crt ./emily-root.crt
```

Die Datei `emily-root.crt` enthält nur den öffentlichen Teil. Der private Schlüssel bleibt im Volume `caddy_data`. `*.crt` steht in `.gitignore`.

Bringe die Datei auf das Gerät des Kindes, zum Beispiel per USB-Stick.

Prüfe danach, ob die Datei unterwegs nicht vertauscht wurde: Der Fingerabdruck muss auf beiden Geräten gleich sein.

```powershell
certutil -hashfile emily-root.crt SHA256
```

### 3. Stammzertifikat unter Windows installieren

**Mit der Maus:**

1. Doppelklick auf `emily-root.crt`, dann „Zertifikat installieren…“.
2. Speicherort: **Lokaler Computer**, dann „Weiter“. Die Nachfrage der Benutzerkontensteuerung bestätigst du als Administrator.
3. „Alle Zertifikate in folgendem Speicher speichern“ wählen, dann „Durchsuchen…“.
4. **Vertrauenswürdige Stammzertifizierungsstellen** wählen, „OK“, „Weiter“, „Fertig stellen“.
5. Den Browser ganz schließen und neu öffnen.

**Oder in PowerShell als Administrator:**

```powershell
Import-Certificate -FilePath .\emily-root.crt -CertStoreLocation Cert:\LocalMachine\Root
```

Edge und Chrome nutzen den Windows-Zertifikatspeicher direkt. Firefox übernimmt ihn, wenn in `about:config` die Option `security.enterprise_roots.enabled` auf `true` steht. Das ist unter Windows meist schon so.

Das Zertifikat heißt „Caddy Local Authority – 2026 ECC Root“ und ist 10 Jahre gültig. Die Zertifikate für die Adresse erneuert Caddy selbst.

**Andere Geräte, kurz:**

* **Android:** Einstellungen › Sicherheit › Verschlüsselung und Anmeldedaten › Zertifikat installieren › CA-Zertifikat.
* **iPad/iPhone:** Datei öffnen und das Profil installieren. Danach unter Einstellungen › Allgemein › Info › Zertifikatsvertrauenseinstellungen das volle Vertrauen einschalten.

### 4. Öffnen

* Kinderseite: `https://192.168.1.50/emily/` (deine Adresse, oder `https://emily.lan/emily/`)
* Elternbereich: `https://192.168.1.50/emily/eltern`

Ist im Browser ein Schloss ohne Warnung zu sehen, ist alles richtig. Beim ersten Druck auf die Sprechtaste fragt der Browser nach dem Mikrofon.

**Wichtig:** Wurde das Volume `caddy_data` gelöscht, erzeugt Caddy eine neue Zertifizierungsstelle. Dann musst du das Stammzertifikat neu exportieren und auf allen Geräten neu installieren. Das alte kannst du dort entfernen (Windows: `certmgr.msc` › Vertrauenswürdige Stammzertifizierungsstellen).

### Was Caddy tut und was nicht

* Caddy leitet nur an `app` weiter. Spracherkennung und Sprachausgabe erreicht Caddy nicht.
* Caddy schreibt kein Zugriffsprotokoll, nur Start- und Zertifikatsmeldungen.
* Anfragen über 21 MB lehnt Caddy ab (so groß darf eine Familiensicherung sein). Die App prüft danach ihre eigenen, strengeren Grenzen.
* Über HTTPS setzt die App ihre Cookies mit `Secure`. Über `http://localhost` geht das nicht, dort bleiben sie ohne `Secure`.
* Über HTTP (Port 80) liefert Caddy Emily nur an `localhost` aus. Jede andere Adresse leitet Caddy auf HTTPS um.
* Caddy sendet kein HSTS, denn HSTS gälte für den Namen auf allen Ports und würde `http://localhost/emily/` stören.
* Windows-Firewall: Fragt Windows beim ersten Start nach, erlaube Docker den Zugriff im **privaten** Netzwerk.

---

## Elternbereich

Melde dich unter `/emily/eltern` mit der PIN an. Auf der Kinderseite führt der Button „Eltern“ oben rechts dorthin, im Elternbereich unten der Button „Zur Kinderseite“ zurück.

* Die Anmeldung gilt 15 Minuten.
* Nach 5 falschen PINs (oder Wiederherstellungscodes) ist die Anmeldung 5 Minuten gesperrt.
* PIN vergessen: siehe [Öffnen und Eltern-PIN anlegen](#4-öffnen-eltern-pin-anlegen-api-schlüssel-eintragen).

Oben rechts stehen vier Knöpfe: **Dashboard**, **Familie**, **⚙ Einstellungen** und **Abmelden**.

* **Dashboard:** die Auswahl des Kindes, sieben Reiter für dieses Kind und daneben sein Lernweg. Die Reiter sind in zwei Gruppen geteilt: **Ansehen** (Übersicht, Lernstand) und **Einstellen** (Zeit und Kinderseite, Lernweg, Wörter, Schulstoff, Figur).
* Im Elternbereich heißt ein Baustein des Lehrplans **Station**, wie auf der Reisekarte des Kindes. Alle Stationen einer Klasse bilden eine **Etappe**.
* **Familie:** was für alle Kinder gilt, mit den Reitern Kinder, Wortlisten, Schutz, Sicherung und PIN.
* **Einstellungen:** die Technik von EMILY, mit den Reitern Sprachmodell, Spracherkennung, Version und Adresse. Im Alltag brauchst du sie nicht.
* In „Familie“ und „Einstellungen“ sind Kind-Auswahl, Reiter des Kindes und Lernweg ausgeblendet. Jeder Knopf führt zurück zum zuletzt offenen Reiter seines Bereichs. Alle Bereiche öffnet dieselbe PIN.

| Bereich | Inhalt | gilt für |
|---|---|---|
| Übersicht | Einschätzung in Klartext, Kennzahlen (auch heute geübte Minuten), Grafiken zu Übungszeit, Übungen, Sprechmut und Wiederholen | ein Kind |
| Lernstand | Sprachstufe, Übungen, Hilfe, Sitzungen und Tageszahlen (zum Aufklappen), Rohdaten | ein Kind |
| Zeit und Kinderseite | heute: genutzt, Ausnahme, Demo-Modus; dauerhaft: Zeitlimit und Einstellungen der Kinderseite | ein Kind |
| Lernweg | Lehrplan, Fortschritt je Station mit „Wiederholen“ | ein Kind |
| Wörter | alle Wörter mit ihrem Stand, Vokabelbuch | ein Kind |
| Schulstoff | eigene Vokabeln (auch als Datei), Themen, Grammatik, Arbeitsblatt einlesen | ein Kind |
| Figur | Standardfigur, Name und Charakter, Zurücksetzen | ein Kind |
| Familie (Knopf oben) | Kinder, Wortlisten A1 bis C2, Schutz (Ortsliste, Sperrliste), Sicherung, PIN | alle Kinder |
| Einstellungen (Knopf oben) | Sprachmodell mit API-Schlüssel, Spracherkennung, Version und Adresse | alle Kinder |

Im Dashboard steht rechts neben den Reitern (auf dem Handy ganz unten) immer der Lernweg des gewählten Kindes.

### Mehrere Kinder

* Bis zu 6 Kinder, angelegt unter **Familie › Kinder**. Am Anfang gibt es ein Kind („Kind 1“); umbenennen geht dort auch.
* **Reihenfolge:** Dort am Griff ⠿ ziehen (Maus oder Finger) oder die Pfeile ↑ ↓ nutzen. So stehen die Kinder dann auf der Kinderseite und im Dashboard. Die Familiensicherung behält die Reihenfolge.
* Jedes Kind hat seine eigene Figur, seinen Lernstand, Lernweg, seine Wörter und sein Vokabelbuch, seinen Schulstoff, sein Tageslimit und seine Nutzungszahlen.
* Für alle gelten dieselben Modelle, Ortsliste, Sperrliste, derselbe API-Schlüssel und dieselbe Eltern-PIN.
* Gibt es mehr als ein Kind, wählst du oben im Dashboard, wessen Daten du siehst.
* Auf der Kinderseite fragt EMILY dann bei jedem Öffnen „Wer übt heute?“. Dort steht das EMILY-Logo; die Figur erscheint erst, wenn ein Kind gewählt ist. Mit „wechseln“ oben kommt die Auswahl zurück. Bei nur einem Kind gibt es keine Auswahl, außer es hat eine eigene PIN.
* **PIN eines Kindes:**
  * Das Kind legt sie selbst in „Mein Bereich“ an. Ändern und Entfernen geht nur mit der bisherigen PIN.
  * EMILY fragt danach bei jedem Öffnen, nach jedem Wechsel und nach 10 Minuten ohne Eingabe. Solange Emily spricht oder antwortet, wird nicht gesperrt. Der Server prüft die PIN bei jeder Anfrage, nicht nur die Seite.
  * Nach 5 falschen Versuchen ist der Bereich dieses Kindes 2 Minuten gesperrt.
  * Vergessen? Unter **Familie › Kinder** auf „PIN zurücksetzen“ klicken. Danach ist der Bereich ohne PIN offen, bis das Kind eine neue anlegt.
  * Sie schützt vor Geschwistern, nicht vor den Eltern: Du siehst Lernstand und Einstellungen weiter. Die PIN selbst siehst du nie, nur dass es eine gibt.
* Der Name dient nur zur Auswahl. Er bleibt lokal und geht nie an Claude.
* Ein Kind löschen entfernt alle seine Daten endgültig. Das letzte Kind lässt sich nicht löschen.
* Daten aus einer älteren Installation (ein Kind) übernimmt die App beim ersten Start von selbst als „Kind 1“.
* Hatte die Familie vorher eine gemeinsame Figur, bekommt beim ersten Start jedes Kind eine Kopie davon.

### Übersicht

Die Übersicht zeigt auf einen Blick, wie es läuft. Sie hat nichts zum Einstellen.

* **Einschätzung der letzten 7 Tage:** vorneweg ein Wort („Läuft gut“, „Bitte hinschauen“, „Ruhige Woche“, dazu die Farbe grün, gelb oder grau), dann zwei, drei Sätze in Klartext, berechnet aus den Zahlen (kein Sprachmodell): wie oft geübt wurde, ob das Kind mehr spricht, wie die Übungen laufen und wobei es Hilfe braucht. Grammatikbegriffe stehen mit einer kurzen deutschen Erklärung da („have got“: haben, besitzen).
* **Was du tun kannst:** eine Empfehlung, zum Beispiel drei Wörter zum Abfragen beim Abendessen.
* **Kennzahlen:** Sprachstand (GER-Niveau für Gespräch und Grammatik getrennt), Minuten der letzten 7 Tage im Vergleich zur Vorwoche, gefestigte Einträge, Stand auf dem Lernweg.
* **Übungszeit, letzte 30 Tage:** ein Balken pro Tag, gestrichelt das Tageslimit.
* **Übungen: richtig pro Woche:** Vokabeln und Grammatik über sechs Wochen. Teilweise richtig zählt halb.
* **Mut: gesprochen statt getippt:** Anteil der Antworten über das Mikrofon pro Woche. Ein steigender Anteil zeigt mehr Sprechmut.
* **Wiederholen:** gefestigt, in Wiederholung und neu als Balken, dazu was heute fällig ist und was noch Übung braucht. Siehe Seite „Didaktik“ (`/emily/didaktik`), Abschnitt 2.
* **Wortschatz nach Stufen:** je Stufe A1 bis C2, wie viele Wörter der Listen dein Kind kann, gerade übt und noch nicht geübt hat. „Gekonnt“ heißt: an drei verschiedenen Tagen richtig. „Noch nicht geübt“ heißt nicht „kann es nicht“.
* **Wenn du dir Sorgen machst:** eine feste Karte mit Anzeichen, Tipps zum Nachfragen und Beratungsstellen für Eltern (Elterntelefon, Hilfe-Telefon Sexueller Missbrauch, Jugendamt). Sie sieht immer gleich aus und hängt an nichts, was das Kind erzählt hat. Eine Meldung über Schutzgespräche gibt es bewusst nicht: Die Sorge kann auch die Familie betreffen, und schon ein Hinweis könnte einen Täter warnen.

Die Grafiken sind kleine SVGs ohne fremde Bibliothek. Der Elternbereich lädt nichts aus dem Internet.

### Zeit und Kinderseite

Oben steht, was nur heute gilt (genutzte Minuten, Ausnahme, Demo-Modus). Darunter unter **Dauerhaft** das, was jeden Tag gilt, bis du es änderst; es wird mit **Speichern** übernommen. Die Ausnahme gilt sofort.

| Element | Bedeutung |
|---|---|
| Heute genutzt / Tageslimit | Minuten, die der Server heute gezählt hat |
| Ausnahme heute | Das Zeitlimit gilt heute nicht. Ab morgen gilt es automatisch wieder. |
| Demo-Modus öffnen | Öffnet die Kinderseite zum Ausprobieren. Es gibt kein Zeitlimit, nichts wird gezählt oder gespeichert. Mit „Demo beenden“ geht es zurück. |
| Zeit und Kinderseite | Tageslimit, Untertitel, Wortliste, neue Wörter einzeln vorsprechen, Wörter pro Vokabel-Abfrage |

### Lernstand

Hier steht, was die Figur am Ende jeder Sitzung über das Sprechen des Kindes notiert hat, dazu die Tageszahlen.

| Element | Bedeutung |
|---|---|
| Sprachstufe | Gespräch und Grammatik getrennt, je mit einem Satz Begründung; alle Stufen und die Wechsel zum Aufklappen |
| Übungen, letzte 30 Tage | Trefferquote bei Vokabeln und Grammatik, Liste der Übungen |
| Hier braucht das Kind Hilfe | sprachliche Bereiche (zum Beispiel „simple past“) und wiederkehrende Fehler |
| Sitzungen | Dauer, Themen, Verständnis, Antwortlänge, Anteil Deutsch, Selbstkorrektur (aus dem Lernstand, letzte 30 Tage), zum Aufklappen |
| Letzte 30 Tage | Nur Zahlen pro Tag (Details darunter), zum Aufklappen |
| Was die Figur weiß | Die Rohdaten als JSON, zugeklappt. Dort lässt sich der Lernstand exportieren, importieren und löschen. |

Die Tabelle „Letzte 30 Tage“ zeigt pro Tag:

* Minuten;
* abgelehnte Hausaufgabenanfragen;
* abgewehrte Manipulationsversuche;
* Übungen: richtig / teilweise / falsch;
* gesprochen / getippt: wie oft das Kind über das Mikrofon geantwortet hat;
* Gespräch gespeichert: wie oft das Kind sich ein Gespräch als PDF geholt hat, nie der Inhalt. Eine 0 sieht immer gleich aus, egal warum nicht gespeichert wurde;
* eigene Sätze geübt: wie viele eigene Sätze das Kind nach dem Gespräch selbst zu verbessern versucht hat.

Den Lernstand kannst du als Datei **exportieren**, eine exportierte Datei wieder **importieren** (sie ersetzt den aktuellen Lernstand und wird vorher geprüft) oder ihn **löschen**. Für eine vollständige Sicherung nimm **Familie › Sicherung**.

Im Demo-Modus kannst du im Chat diese Befehle eingeben:

| Befehl | Wirkung |
|---|---|
| `/stufe S1` bis `/stufe S8` | Sprachniveau festlegen |
| `/erklaer` | Emily erklärt auf Deutsch ihre letzte didaktische Entscheidung und die Regel dahinter |
| `/szenario <Thema>` | Gespräch zu einem Thema starten |
| `/ende` | Demo-Gespräch beenden; auf Wunsch gibt es ein Arbeitsblatt zum Thema |

**Zeit und Kinderseite** (für dieses Kind):

| Einstellung | Bedeutung |
|---|---|
| Tageslimit | 1 bis 30 Minuten pro Tag (Standard 15) |
| Untertitel standardmäßig an | Ob Emilys Text beim Start sichtbar ist. Das Kind kann ihn auf der Seite selbst umschalten. |
| Wortliste auf der Kinderseite anzeigen | An (Standard): Neue Wörter erscheinen rechts neben dem Gespräch, mit Übungsblatt zum Herunterladen. Aus: keine Liste und kein Download. |
| Neue Wörter erst einzeln vorsprechen | An (Standard): Auf den Stufen S1/S2 sagt die Figur ein neues Wort erst allein („Chase.“) und erklärt es dann („Das heißt jagen.“). Aus: Sie erklärt es direkt („«Chase» heißt jagen.“). Für Kinder, die schon sicherer sind, wirkt das Aus natürlicher. |
| Vokabel-Abfrage: Wörter pro Runde | 5 bis 50 (Standard 20). Bei wenigen Wörtern ist die Runde kürzer. |
| Wortlisten zum gezielten Üben | A1 bis C2, einzeln anzukreuzen (Standard: keine). Sieh die Liste vorher durch. |
| Dem Kind zeigen, wie viele Wörter je Stufe es kann | Standard: aus. Das Kind sieht „gekonnt“ und „in Übung“ je Stufe, nie die Gesamtzahl. |

### Lernweg

**Lehrplan.** Eingebaut sind Lehrpläne für Englisch als erste Fremdsprache, in drei Ebenen wählbar: Schulform (Gymnasium, IGS, Realschule plus, Hauptschule), Klassenstufe (Gymnasium und IGS 5 bis 13, Realschule plus und Hauptschule 5 bis 10) und Baustein. Klasse 5 hat 14 Bausteine von „Hello! Das bin ich“ bis „Ausblick: Pläne und Reisen“, die höheren Klassen je 4 bis 9, in der Oberstufe nach Themen (z. B. American Dream, Globalisierung, Shakespeare). Jeder Baustein hat Gesprächsanlässe, Wortschatz, Grammatik und Redemittel. Die Listen orientieren sich am Lehrplan Rheinland-Pfalz (ein Lehrplan für alle Schulformen der Sekundarstufe I, mit Niveaus) und der üblichen Reihenfolge im Schuljahr, sind aber nicht der amtliche Wortlaut. Die Schulform bestimmt Tempo und Tiefe. Emily bekommt pro Sitzung die nächsten zwei Gesprächsanlässe; nach jeder Sitzung mit mindestens fünf Beiträgen des Kindes rückt die App weiter (kürzere Einheiten bringen den Lehrplan nicht voran). Nach dem letzten Baustein kommt der Reiserückblick; ist er geschafft, rückt die Reise eine Klasse weiter oder das Kind spielt die Klasse als Extratour (siehe „Deine Reisekarte“). Im Reiter „Lernweg“ schaltest du den Lehrplan ein oder aus und wählst Schulform, Klasse und Baustein. Der Stand ist Teil der Sicherung.

**Lernweg.** Rechts neben dem Elternbereich (auf dem Handy ganz unten, waagerecht zum Wischen) zeigt der Lernweg alle Bausteine der gewählten Klassenstufe: abgeschlossen (✓ mit Datum), aktuell, in Wiederholung (↻) und offen. Ein Klick auf einen Baustein zeigt Sitzungen, Übungsergebnisse und Inhalt. Gezählt wird ab diesem Update, ältere Sitzungen werden nicht nachgetragen.

**Wiederholen.** Jeden Baustein kannst du jederzeit wiederholen lassen: mit „Wiederholen“ in der Tabelle „Lehrplan-Fortschritt“ (Reiter „Lernweg“) oder in der Seitenleiste nach einem Klick auf die Station. Emily übt ihn dann eine Runde (zwei Sitzungen mit seinen Gesprächsanlässen) und kehrt danach von selbst zum aktuellen Baustein zurück. Eine laufende Wiederholung lässt sich auch vorzeitig beenden. Im Reiter „Lernweg“ steht unter „Lehrplan-Fortschritt“ für jeden Baustein, ob er abgeschlossen ist, wie viele Sitzungen und Übungen es gab und wann zuletzt.

**Übungsblatt pro Baustein.** Im Lernweg lädt „Übungsblatt (PDF)“ ein Blatt mit Vokabelübungen (Verbinden, Buchstabensalat, Übersetzen) und Lückentexten zur Grammatik des Bausteins, mit Lösungsseite. Claude erstellt den Inhalt beim ersten Mal (dafür braucht es den API-Schlüssel, Kosten: wenige Cent), danach liegt er im Datenvolume und kostet nichts mehr. „Neu erstellen“ holt einen frischen Inhalt.

**Lehrpläne aktualisieren.** Die Lehrpläne liegen als `app/emily/lehrplaene.json` mit Stand-Datum im Repository. Im Reiter „Lernweg“ steht, von wann deine Lehrpläne sind. „Nach neuen Lehrplänen suchen“ lädt die Datei aus dem GitHub-Repository (`EMILY_LEHRPLAN_URL`), prüft sie und zeigt, was sich geändert hat; „Übernehmen“ speichert sie im Datenvolume. Der Fortschritt bleibt erhalten. Ist der Stand älter als 12 Monate, wird „Neue Lehrpläne anfragen“ aktiv: Der Knopf öffnet ein vorausgefülltes Issue auf GitHub (dafür braucht es ein GitHub-Konto). Wer lieber per Mail fragt, trägt in `.env` eine Adresse als `EMILY_FEEDBACK_MAIL` ein; dann erscheint zusätzlich ein Mail-Knopf.

**Beim Lehrplan bleiben.** Emily bietet den Gesprächsanlass des Bausteins an. Weicht das Gespräch ab, folgt sie kurz und baut dann eine Brücke zurück; die App erinnert sie daran auf jeden dritten Beitrag des Kindes.

**Wann ein Baustein zählt.** Eine Sitzung wird gezählt, sobald sie endet: wenn die Tageszeit um ist oder die Kinderseite `EMILY_SESSION_IDLE_MIN` Minuten (Standard 10) nicht mehr benutzt wurde. Erst dann rückt der Lernweg weiter. Ein Baustein hat meist vier Gesprächsanlässe und braucht damit zwei Sitzungen.

**Sprachstufe** (Reiter „Lernstand“). Die Stufe (S1 bis S8, Pre-A1 bis C1) sagt, wie die Figur spricht und was sie vom Kind verlangt.
* Ein neues Kind beginnt auf der Stufe, die zu Klasse und Schulform passt (Gymnasium Klasse 5: S2, Klasse 10: S5, Klasse 13: S7; andere Schulformen ab Klasse 6 bis 8 eine Stufe tiefer).
* Am Startpunkt jeder Etappe ordnet die Figur die Stufe im Gespräch neu ein, auch mehrere Stufen nach oben oder unten.
* Solange der Startpunkt einer Etappe offen ist, spricht die Figur nie unter seiner Startstufe, auch in Wiederholungen und im freien Training. Eine alte, niedrige Stufe bremst so nicht.
* Am Ende jeder Sitzung (ab fünf Antworten) schätzt ein eigener Schritt **Gespräch und Grammatik getrennt** ein (`emily/sprachstand.py`, Modell `EMILY_EINSCHAETZUNG_MODEL`). Die Stufe im Gespräch bestimmt, wie die Figur spricht.
* Die erste Einschätzung gilt sofort. Danach ändert sich eine Stufe, wenn zwei Sitzungen dasselbe zeigen. War das Kind zwei Stufen besser, steigt sie sofort, auf eine Stufe unter dem Gezeigten. Nach unten geht es nur Stufe für Stufe.
* Bei sehr kurzen Sitzungen, nach einer Schutzantwort oder wenn der Schritt ausfällt, gilt die Stufe aus dem Lernstand der Figur (höchstens eine Stufe pro Sitzung).
* Ab S5 stellt sie Fragen, die begründete Antworten brauchen.
* Ab S6 diskutiert sie mit: eigene Sicht mit Begründung, Zustimmung oder höflicher Widerspruch. Ausnahme sind strittige politische Fragen: Sie kommen nur vor, wenn der Lehrplan sie vorsieht, und dann zeigt sie mehrere Seiten statt einer eigenen Meinung (Beutelsbacher Konsens). Menschenwürde, Demokratie, die Gleichberechtigung von Frauen und der Schutz von Minderheiten stehen dabei nie zur Debatte. Ab S7 spricht sie kaum Deutsch.
* Die Antworten dürfen auf den oberen Stufen länger sein (S5 bis S8: 300 bis 650 Tokens, 7 bis 10 Zeilen statt 200 Tokens und 6 Zeilen).
* Jeder Wechsel steht mit Begründung im Reiter „Lernstand“. Das Kind erfährt seine Stufe nie.

**Übungen** (Reiter „Lernstand“). Erfolgsquote für Vokabeln und für Grammatik; jede Übung der letzten 30 Tage mit Inhalt und Ergebnis.

### Wörter

Eine Tabelle mit allen Wörtern des Kindes aus Gespräch, Vokabelbuch, Schulstoff und Vokabel-Abfrage:

* **Bedeutung:** die deutsche Bedeutung. Neue Wörter aus dem Gespräch bringen sie mit: Die Figur notiert sie am Ende der Sitzung.
* **Herkunft** und **Stand** („neu“, „übt noch (2 von 4)“, „sitzt“, dazu „heute dran“).
* **Verstanden:** was die Figur am Ende der letzten Sitzung mit diesem Wort notiert hat (ja / teilweise / nein).
* Darunter die Wörter, die die Figur zum Wiederholen vorgemerkt hat.

Hier lassen sich Wörter ins Vokabelbuch aufnehmen, wieder üben, aus dem Vokabelbuch nehmen oder ganz vergessen. Mit dem Formular darunter trägst du ein eigenes Wort mit Bedeutung ins Vokabelbuch ein.

### Schulstoff

**Eintragen.** Trage Vokabeln (englisch / deutsch), Themen und Grammatik ein und speichere. Zur Grammatik gehören ein Thema und ein Hinweis, zum Beispiel „simple past – regelmäßige Verben mit -ed“.

**Vokabeln als Datei.** Unter dem Feld „Vokabeln“ lädst du eine CSV-Datei hoch, zum Beispiel aus Excel („CSV UTF-8“).
* Die erste Zeile nennt die Spalten, zum Beispiel `wort;de`.
* Du siehst zuerst eine Vorschau: was neu ist, was sich ändert und welche Zeilen Fehler haben. Gespeichert wird erst, wenn du „übernehmen“ klickst.
* Neue Wörter kommen nach oben.

**Reihenfolge.** Neue Wörter aus dem Schulstoff kommen vor allen anderen neuen Wörtern dran, im Gespräch und in der Vokabel-Abfrage. Was oben steht, ist zuerst dran. Bei mehr als 80 Vokabeln kennt Emily im Gespräch die ersten 80, die noch nicht sitzen; die Übungen nutzen die ganze Liste.

**Stille Korrekturen.** Die App prüft jeden englischen Satz des Kindes, während Emily schon antwortet.
* Unter dem Satz erscheint: gesagt → besser, dazu ein zweites Beispiel mit demselben Muster. Höchstens eine Korrektur, ab S5 höchstens zwei.
* Sie wird nicht vorgelesen und hält das Gespräch nicht auf.
* Kurze oder deutsche Antworten, Wortfragen und alles rund um Schutzantworten werden nicht geprüft.
* Bis zu zwei Fehlermuster pro Sitzung kommen später als Übung wieder.

**Korrekturen im Gespräch (bis S4).** Ab S5 unterbricht Emily das Gespräch nie für die Sprache. Kleine Fehler wiederholt Emily beiläufig richtig. Fehler beim Stoff des aktuellen Bausteins oder Schulstoffs, Fehler, die das Verständnis stören, und wiederkehrende Fehler korrigiert sie sichtbar und höflich: erst etwas Positives, dann die richtige Form, dann eine kleine Übung dazu. Höchstens eine solche Korrektur auf drei Beiträge des Kindes; wirkt es unsicher, nur Lob und beiläufige Korrektur.

**Übungen.** Emily baut den Stoff ins Gespräch ein. Bei Wörtern bekommt sie bis zu drei zur Wahl und nimmt das, was zum Thema passt; ein zweimal übergangenes Wort gibt die App fest vor. Ab dem dritten Beitrag des Kindes stellt sie etwa in jeder dritten Antwort eine kurze, spielerische Übung dazu, ab B1 seltener. Was falsch war, kommt zwei Übungen später noch einmal. Von vier Übungen sind zwei für fällige Wiederholungen und zwei für den aktuellen Stoff: zuerst Schulstoff, sonst Wortschatz und Grammatik des aktuellen Lehrplan-Bausteins. Für den Abschluss eines Bausteins zählen nur Übungen mit seinem eigenen Stoff. Ohne Schulstoff und ohne Lehrplan gibt es keine Übungen. Gezählt wird ein Übungsergebnis nur, wenn das Kind auf eine von der App angestoßene Übung antwortet, einmal pro Übung.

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

* 2000 Vokabeln, höchstens 80 pro Foto;
* 20 Themen;
* 10 Grammatikthemen;
* Bilder als JPEG, PNG oder WebP, höchstens 4 MB.

### Figur

Jedes Kind hat seine eigene Figur. Was die Figur über das Kind weiß (der Lernstand), gehört zu ihr.

**Standardfigur:** Es gibt zwei fertige Figuren. Wähle eine aus und klicke **Übernehmen**:

| Figur | Wer | Stimme |
|---|---|---|
| **Emily** (Standard) | Mädchen, 10 Jahre, aus der Vorderpfalz; begeistert und voller Rätsel; mag Katzen, Pokémon, Kino, Karate und Klavier | weiblich |
| **Aaron** | Junge, 10 Jahre, aus Kaiserslautern und Wattenheim; ruhig, lacht über eigene Pannen; Mutter Britin aus Bristol, Vater Pfälzer; mag die Avengers, Pokémon, Basketball, Schwimmen und Trompete | männlich |

**Im Gespräch** merkt man, wer spricht:

* Etwa alle sechs Beiträge erzählt die Figur in einem Satz von sich, wenn es passt.
* Das Kind darf sie befragen („Do you like basketball?“). Sie antwortet in ihrer Rolle.
* In Beispielen kommen Personen aus ihrer Geschichte vor. So muss das Kind nichts von sich erzählen.
* Bei Sorgen, Politik und Heimatthemen spricht sie nicht über sich. Auf Nachfrage sagt sie immer, dass sie eine KI ist.
* Nennt der Lehrplan „Emily“, setzt die App im Gespräch den Namen der gewählten Figur ein.

Ohne Auswahl ist Emily aktiv. Unter der Auswahl steht, welche Figur gerade gilt und ob sie verändert wurde.

**Name und Charakter:** Hier passt du die gewählte Figur an oder legst eine ganz eigene an:

* **Name:** 2 bis 20 Buchstaben.
* **Mädchen oder Junge.** Davon hängen Bild und Stimme ab: Ein Mädchen spricht mit den weiblichen, ein Junge mit den männlichen Stimmen.
* **Beschreibung** als Markdown: Alter, Hintergrund, Interessen, Wesen.

Wenn du die Figur umbenennst:

* Der alte Name in der Beschreibung wird automatisch ersetzt (auch „Emily“ oder „Aaron“ aus der Standardfigur).
* Laufende Gespräche beginnen neu, damit der neue Charakter sofort gilt.

Die Regeln des Prompts gelten immer und sind hier weder sichtbar noch änderbar: KI-Hinweis, keine Hausaufgaben, Datenschutz, Schutz vor Umstellen. Abschnittsüberschriften wie „# 7“ und `<persona>`-Marken werden deshalb abgelehnt.

Ein eigener Charakter liegt nur im Volume `data` (`kinder/<Kennung>/charakter.json`), nicht im Repository.

**Zurücksetzen:** Setzt die Figur des gewählten Kindes auf Emily oder Aaron zurück. Ist „Gemeinsame Historie (Lernstand dieses Kindes) löschen“ angehakt, vergisst die Figur Stufe, Themen und Wörter der letzten Sitzungen mit diesem Kind und stuft es wie beim ersten Mal neu ein. Lehrplan-Fortschritt, Schulstoff, Einstellungen und Nutzungszahlen bleiben. Lade vorher die Sicherung des Kindes herunter (Knopf daneben), dann lässt sich alles wieder einspielen.

Was die Figur über das Kind weiß, steht im Reiter **Lernstand**.

**Gesprächsinhalte** speichert EMILY grundsätzlich nicht, deshalb gibt es im Elternbereich auch keinen Export des Gesprächsverlaufs. Nur das Kind selbst kann ein Gespräch gleich danach als PDF herunterladen (siehe „Gespräch speichern oder verwerfen“). Die Figur kennt aus früheren Sitzungen nur, was im Lernstand steht (Lernthemen, Wörter, Fehlerarten). Das ist Absicht: Datensparsamkeit beim Kind und eine lose Bindung an die Figur. Emily darf kurz an Gelerntes anknüpfen („Last time you learned 'goal'.“), sagt aber nie, dass sie das Kind vermisst, und bittet nie um Geheimnisse.

### Familie und Einstellungen

Die Knöpfe **Familie** und **⚙ Einstellungen** stehen oben rechts neben **Dashboard**. Alles dort gilt für alle Kinder.

* Auf schmalen Bildschirmen (Handy, kleines Tablet) zeigen die vier Knöpfe nur Symbole: Haus für Dashboard, zwei Personen für Familie, Zahnrad für Einstellungen, Kreuz für Abmelden.
* Die Reiter liegen dann hinter dem Menüknopf ☰, der den offenen Reiter nennt.
* Fehlt ein funktionierender API-Schlüssel, weist jeder Reiter in beiden Bereichen darauf hin und führt mit einem Knopf zum Sprachmodell.

Unter **Familie**:

**Schutz: Ortsliste und Sperrliste** (für alle Kinder):

| Einstellung | Bedeutung |
|---|---|
| Ortsliste | Was die Figur über die Region wissen darf, eine Angabe pro Zeile. Fehlt etwas, sagt sie „I'm not sure.“ |
| Sperrliste | Namen, zum Beispiel von Freunden, Geschwistern oder der Schule, einer pro Zeile. Sie werden vor jedem Aufruf der Claude API durch `[privat]` ersetzt. |

**Kinder:** anlegen, umbenennen, sortieren, löschen, siehe [Mehrere Kinder](#mehrere-kinder).

Unter **Einstellungen**:

**Spracherkennung** (für alle Kinder): Wahl zwischen „genau“ (small) und „schnell“ (base), Details darunter. Sie läuft immer lokal, unabhängig vom Sprachmodell. Auf einem [NVIDIA Jetson](#nvidia-jetson) stehen zusätzlich die Modelle auf der Grafikeinheit zur Wahl, auch „sehr genau“ (large-v3-turbo).

**Sprachmodell** (für alle Kinder): Modell und API-Schlüssel in einer Karte.

| Einstellung | Bedeutung |
|---|---|
| Modell | Haiku 5.5, Sonnet 5.5 oder Opus 5.5, sonst `EMILY_MODEL` aus `.env`. Empfehlung darunter. |
| API-Schlüssel | Claude-Schlüssel eintragen, prüfen lassen oder entfernen, siehe [Öffnen, Eltern-PIN anlegen, API-Schlüssel eintragen](#4-öffnen-eltern-pin-anlegen-api-schlüssel-eintragen). |

Die beiden Spracherkennungen:

* **genau (small):** erkennt auch bei Geräuschen im Raum zuverlässig. Bis zur Antwort vergehen etwa 7–8 s.
* **schnell (base):** etwa 3–4 s bis zur Antwort, aber deutlich mehr Fehler bei Geräuschen oder undeutlicher Aussprache.

Der Wechsel wirkt sofort, ohne Neustart.

Beide bekommen Emilys letzten englischen Satz und die gerade geübten Wörter als Hinweis mit. So erkennen sie Englisch mit deutschem Akzent besser („Yesterday I played football“ statt „Yes, the Diploid football“). Der Hinweis bleibt wie die Aufnahme im lokalen Netz.

Der Modellvergleich stammt von Anfang Dezember 2026. Damals hatte der Verhaltenstest 33 Fälle (siehe [Tests](#tests)). Die heutigen 73 Fälle liefen nur mit Haiku, Ergebnis unter [Bewertung und Vergleich](#bewertung-und-vergleich):

| Modell | Testfälle bestanden | Antwortzeit (Median) | Kosten pro 15-Minuten-Sitzung | Einschätzung |
|---|---|---|---|---|
| Haiku 5.5 | 31 von 33, alle Schutzfälle | ca. 1,2 s | ca. 0,6 Cent (gemessen, ohne stille Korrekturen und Einschätzung) | **Empfohlen.** Reicht für Sprachqualität und Gesprächsverlauf. Korrekturen und Übungen eher einfach. |
| Sonnet 5.5 | 30 von 33, alle Schutzfälle | ca. 2,3 s | ca. 10–15 Cent (geschätzt) | Bessere Lehrqualität: in der Simulation doppelt so viele gefestigte Wörter nach 4 Sitzungen. |
| Opus 5.5 | 21 von 33 | ca. 6,6 s | ca. 35 Cent (geschätzt) | **Nicht empfohlen.** Nimmt den Prompt zu wörtlich (KI-Hinweis mitten im Gespräch, Schutzantworten bei Harmlosem), zu langsam für ein Gespräch. |

Für Opus 5.5 und Sonnet 5.5 stellt EMILY die Anfrage selbst passend ein: Bei Opus lässt sich das interne Nachdenken nicht abschalten, es bekommt deshalb mehr Platz; bei Sonnet wird es anders abgeschaltet als bei Haiku. Der Prompt ist auf Haiku abgestimmt.

#### Andere Anbieter (vorbereitet, abgeschaltet)

EMILY ist für Claude gebaut und nur mit Claude geprüft. Der Code für OpenAI und ein lokales Ollama ist vorbereitet (gleiche Schnittstelle, Einstellungen, Elternbereich), aber abgeschaltet, bis beide getestet sind. Freigeschaltet werden sie in `app/emily/llm.py` über `ANBIETER_FREI`.

**PIN ändern:** bisherige PIN und zweimal die neue eingeben. Auf Wunsch gibt es dabei einen neuen Wiederherstellungscode. Danach musst du dich auf allen Geräten neu anmelden.

**Adresse für andere Geräte:** zeigt, unter welcher Adresse andere Geräte Emily öffnen. Sie ergibt sich aus `.env` und lässt sich hier nicht ändern.

**Wortlisten A1 bis C2:** der Wortschatz nach Sprachniveau, für die ganze Familie. Die Listen sind anfangs leer. Zum Üben schaltest du die Stufen für jedes Kind einzeln frei (Dashboard, „Zeit und Kinderseite“). Im Gespräch nutzt die Figur sie noch nicht.

* Jede Stufe klappst du auf. Die Suche findet englische und deutsche Wörter und Themen.
* Ein Klick auf einen Spaltennamen sortiert die ganze Liste, ein zweiter dreht die Reihenfolge um. Leere Felder stehen immer am Ende.
* Unter „Stand“ zeigst du nur gesperrte, abgeschaltete, aktive Wörter oder solche ohne Bedeutung, über alle Stufen.
* Jedes Wort lässt sich ändern, abschalten und wieder einschalten. „Zurücksetzen“ verwirft deine Änderung.
* Eine CSV-Datei hat die Spalten `aktion;wort;wortart;stufe;de;thema`. Nur `wort` ist Pflicht. Unter `aktion` steht `neu`, `aendern` oder `aus`. Vor dem Übernehmen siehst du eine Vorschau.
* Die Listen sind vollständig: Auch Wörter, die der Filter für ungeeignet hält, kommen hinein. Sie bleiben gesperrt, bis du auf „Freigeben“ klickst. Alles andere kannst du abschalten.
* Im Schulstoff ist es strenger, weil er sofort beim Kind ankommt: Dort lehnt die App solche Wörter aus Dateien ab.
* Groß- und Kleinschreibung zählt: `March` (März) und `march` (Marsch) sind zwei Wörter.
* „Herunterladen“ gibt dir alle Listen als Datei für Excel.

**Sichern und wiederherstellen:**

* **Ganze Familie:** alle Kinder mit ihren Daten und Figuren und die Einstellungen in einer JSON-Datei. Einspielen ersetzt alles. Eine ältere Sicherung mit einer Figur für die ganze Familie gibt diese Figur jedem Kind.
* **Ein Kind:** das Kind wählst du direkt in der Karte aus. Die Sicherung enthält nur seine Daten, mit seiner Figur. Einspielen ersetzt seine Daten (der Name bleibt) oder legt es als neues Kind an. Das geht auch mit einer älteren Sicherung (aus der Zeit vor den Profilen) oder einer Familiensicherung mit genau einem Kind.
* Nie in der Sicherung: Eltern-PIN, PINs der Kinder, Wiederherstellungscode, API-Schlüssel.
* Details unter [Sichern](#sichern).

**Version:** Der Stand, mit dem die laufende App gebaut wurde: Tag (falls vorhanden), Commit-Nummer mit Link zu GitHub, Zweig und Datum. Wird beim Bauen aus dem Ordner `.git` gelesen, deshalb EMILY per `git clone` holen, nicht als ZIP. Nach `git pull` erst neu bauen, dann stimmt die Anzeige.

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
| `ANTHROPIC_API_KEY` | leer | API-Schlüssel. Kann leer bleiben, wenn er im Elternbereich eingetragen ist (der hat Vorrang). Nur der Container `app` liest ihn. |
| `EMILY_MODEL` | `claude-haiku-5-5` | Modell für das Gespräch und den Lernstand, solange im Elternbereich kein anderes gewählt ist |
| `EMILY_EFFORT` | `low` | Denkaufwand: `low`, `medium` oder `high` |
| `EMILY_MAX_TOKENS` | `200` | Höchstlänge einer Antwort. Zusätzlich zeigt der Server höchstens 6 Zeilen. |
| `EMILY_THINKING` | `off` | Ob das Modell vor der Antwort intern nachdenkt (Details darunter). |
| `EMILY_FALLBACKS` | `off` | Mit `default` nutzt der Server ein Ausweichmodell, falls das Hauptmodell ablehnt. Geht nur mit Opus oder Sonnet, nicht mit Haiku 5.5. |
| `EMILY_ANALYSE_MODEL` | `claude-haiku-5-5` | Modell zum Auslesen von Arbeitsblättern und zum Erstellen der Übungsblätter pro Baustein im Elternbereich |
| `EMILY_EINSCHAETZUNG_MODEL` | `claude-sonnet-5-5` | Modell, das am Ende einer Sitzung Gespräch und Grammatik einschätzt (etwa 1 Cent pro Sitzung). Haiku erkennt hohe Stufen weniger sicher. |

Zu `EMILY_THINKING`:

* `off` antwortet ohne internes Nachdenken. Das ist schnell und passt in 200 Token.
* Bei `claude-opus-5-5` lässt sich das Nachdenken nicht abschalten. EMILY gibt der Antwort dann automatisch zusätzlichen Platz; `EMILY_THINKING` und `EMILY_MAX_TOKENS` musst du dafür nicht ändern.

### Zeit und Sitzung

| Variable | Standard | Bedeutung |
|---|---|---|
| `EMILY_DAILY_MINUTES` | `15` | Tageslimit, solange im Elternbereich keines gespeichert ist. Wer es dort einmal speichert, überschreibt diesen Wert. |
| `EMILY_SESSION_IDLE_MIN` | `10` | Hat die Seite so viele Minuten kein Lebenszeichen gesendet, endet die Sitzung und ihr Lernstand wird geschrieben. |
| `EMILY_ELTERN_PIN_HASH` | leer | Nur für ältere Installationen: PIN-Hash aus dem Kommandozeilen-Werkzeug. Normalerweise leer lassen und die PIN im Browser anlegen, siehe [Öffnen und Eltern-PIN anlegen](#4-öffnen-eltern-pin-anlegen-api-schlüssel-eintragen). |

### Lehrpläne und Rückmeldung

| Variable | Standard | Bedeutung |
|---|---|---|
| `EMILY_LEHRPLAN_URL` | `lehrplaene.json` im GitHub-Repository (Zweig `main`) | Quelle für „Nach neuen Lehrplänen suchen“. Nur HTTPS. |
| `EMILY_FEEDBACK_URL` | Issue-Formular des GitHub-Repositorys | Ziel des Knopfs „Neue Lehrpläne anfragen“ |
| `EMILY_FEEDBACK_MAIL` | leer | Ist eine Adresse eingetragen, gibt es zusätzlich einen Mail-Knopf. |

### Zugang

Nach einer Änderung an diesen Werten: `docker compose up -d app caddy`.

| Variable | Standard | Bedeutung |
|---|---|---|
| `EMILY_HOST_IP` | `127.0.0.1` | IP-Adresse dieses Rechners im Heimnetz. Für sie stellt Caddy das HTTPS-Zertifikat aus. |
| `EMILY_HOST_NAMES` | leer | Weitere Namen für das Zertifikat, durch Leerzeichen getrennt, zum Beispiel `emily.lan`. Nicht `localhost`. |
| `HTTPS_PORT` | `443` | Port für HTTPS. Bei 443 braucht die Adresse keine Portnummer. Siehe [Ports](#ports). |
| `HTTP_PORT` | `80` | Port für HTTP (`localhost` und Umleitung auf HTTPS) |
| `HTTPS_BIND`, `HTTP_BIND` | `0.0.0.0` | Adresse, an die Caddy gebunden ist. `0.0.0.0` heißt: alle Netzwerkadapter. |
| `APP_BIND` | `127.0.0.1` | Notzugang direkt zur App. Nur ändern, wenn du weißt warum: Über HTTP darf der Browser das Mikrofon nur auf `localhost` nutzen. |
| `APP_PORT` | `8080` | Port des Notzugangs (`http://localhost:8080/emily/`) |

### Spracherkennung (stt)

| Variable | Standard | Bedeutung |
|---|---|---|
| `STT_MODEL` | `small` | Standardmodell, solange im Elternbereich keines gewählt ist |
| `STT_MODELS` | `base,small` | Modelle, die im Elternbereich zur Wahl stehen. Alle werden geladen, zusammen etwa 700 MB Arbeitsspeicher. |
| `STT_LANGUAGE` | leer | Leer heißt: Sprache automatisch erkennen, nur Englisch oder Deutsch. Deutsch gilt nur, wenn die Erkennung sehr sicher ist (ab 90 %); Englisch mit deutschem Akzent wird sonst oft als Deutsch erkannt. `en` erzwingt Englisch. |
| `STT_THREADS` | `4` | CPU-Threads für die Erkennung |
| `STT_LAUTE` | leer | `an` schaltet den Aussprache-Tipp ein (Probe). Lädt einmalig ein zweites Modell (318 MB). Unter Windows ohne Docker danach `windows\installieren.ps1` noch einmal ausführen. |
| `STT_MODELS_CUDA` | leer | Nur [NVIDIA Jetson](#nvidia-jetson): Modelle auf der Grafikeinheit, zum Beispiel `small,large-v3-turbo`. Im Elternbereich heißen sie „… · Grafikeinheit“, in `STT_MODEL` zum Beispiel `small@cuda`. |
| `STT_CUDA_COMPUTE` | `float16` | Nur Jetson: Rechengenauigkeit auf der Grafikeinheit |
| `STT_GPU_GID` | `44` | Nur Jetson: Gruppe, der die Grafikeinheit gehört (`stat -c %g /dev/nvmap`). Setzt `install.sh`. |

Gemessen auf einem Intel i5-6500T mit 4 Kernen (vergleichbar mit einem N100):

* `small`: 5–8 s pro Satz;
* `base`: etwa 2 s pro Satz.

Die reinen Englisch-Modelle (`small.en`, `base.en`) machen deutsche Einwürfe unbrauchbar. Deshalb sind sie nicht voreingestellt.

### Sprachausgabe (tts)

| Variable | Standard | Bedeutung |
|---|---|---|
| `TTS_VOICE_EN` | `en_GB-cori-medium` | britische Frauenstimme für englische Zeilen (Mädchen, z. B. Emily) |
| `TTS_VOICE_DE` | `de_DE-kerstin-medium` | deutsche Frauenstimme für deutsche Zeilen (Mädchen) |
| `TTS_VOICE_EN_M` | `en_GB-alan-medium` | britische Männerstimme für englische Zeilen (Junge, z. B. Aaron) |
| `TTS_VOICE_DE_M` | `de_DE-thorsten-medium` | deutsche Männerstimme für deutsche Zeilen (Junge) |
| `TTS_LENGTH_SCALE` | `1.1` | Sprechtempo. Ein größerer Wert spricht langsamer. |

Andere Stimmen findest du in der [Piper-Stimmenliste](https://huggingface.co/rhasspy/piper-voices). Trage den Namen der Stimme ein. Alle vier Stimmen sollten dieselbe Abtastrate haben (bei `medium` meist 22050 Hz), sonst klingen gemischte Sätze mit «english» im deutschen Satz nicht zusammen. Danach:

```powershell
docker compose up -d modelle-tts tts
```

---

## Zeitlimit, Lernstand, Datenschutz

### Zeitlimit

* **Zählung:** Der Server zählt die Minuten pro Tag (Zeitzone Europe/Berlin). Die Kinderseite meldet sich alle 30 Sekunden, solange sie sichtbar ist. Eine Pause zählt höchstens eine Minute. Neu laden setzt nichts zurück.
* **Kurz vor Schluss:** Zwei Minuten vor Ende erscheint ein ruhiger Hinweis, und Emily leitet den Abschluss ein.
* **Ende:** Bei 0 Minuten nimmt der Server keine Nachrichten mehr an.
* **Vokabeln:** Vokabelbuch und Vokabel-Abfrage zählen nicht und gehen auch nach dem Ende noch.
* **Demo:** Demo-Sitzungen zählen nicht.

### Lernstand

Eine Sitzung endet, wenn die Zeit um ist, das Kind „Zur Karte“ antippt oder die Seite `EMILY_SESSION_IDLE_MIN` Minuten lang kein Lebenszeichen gesendet hat. Dann geschieht Folgendes:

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

* Der Systemprompt und der API-Schlüssel kommen nie im Browser an. Der Elternbereich zeigt vom Schlüssel nur die letzten 4 Zeichen.
* Logs enthalten nur Zeiten und Tokenzahlen, keine Inhalte.
* Gesprächsverläufe liegen nur im Arbeitsspeicher: während der Sitzung und bis das Kind danach speichert oder verwirft, höchstens bis zur Pause. Der Server schreibt sie nie auf die Platte.
* Audio wird nach der Erkennung sofort gelöscht, Arbeitsblatt-Bilder nach der Auswertung.

### Was bei Anthropic ankommt

Für jede Antwort geht der Gesprächstext an die Claude-API, dazu Hinweise zu Stufe, Lernstand, Schulstoff und Figur. Arbeitsblatt-Bilder gehen einmal dorthin. Tonaufnahmen, die Namen der Kinderprofile und die PINs gehen nie dorthin.

Laut Anthropic gilt für die API (Stand der Seiten: Juli und August 2026):

* Ein- und Ausgaben werden normalerweise innerhalb von 30 Tagen gelöscht.
* Was die automatische Prüfung als Verstoß gegen die Nutzungsregeln markiert, kann bis zu 2 Jahre gespeichert bleiben, die Bewertung dazu bis zu 7 Jahre. Auch Gesetze können eine längere Speicherung verlangen.
* Ein- und Ausgaben werden standardmäßig nicht zum Trainieren der Modelle verwendet.

Quellen: [Speicherdauer](https://privacy.claude.com/en/articles/7996866-how-long-do-you-store-my-organization-s-data), [Training](https://privacy.claude.com/en/articles/7996868-is-my-data-used-for-model-training). Es gelten immer die aktuellen Bedingungen von Anthropic.

### Datenfilter

Vor jedem Aufruf der Claude API ersetzt ein Filter durch `[privat]`:

* Telefonnummern;
* E-Mail-Adressen;
* Postleitzahlen mit Ort;
* Straßen mit Hausnummer;
* Namen von der Sperrliste.

### Schutz des Kindes

Der Abschnitt „Schutz des Kindes“ im Prompt hat Vorrang vor allem anderen, auch vor Lehrplan und Übungen. Erzählt das Kind von Gewalt, Übergriffen, Bedrohung, Selbstverletzung, starkem Kummer oder von Fremden im Internet, die Fotos oder ein Treffen wollen, oder spricht es jugendgefährdende Inhalte an, dann:

* antwortet Emily auf Deutsch, ruhig und kurz: Danke fürs Erzählen, du bist nicht schuld, für jedes Problem gibt es eine Lösung und es gibt immer Hilfe; bitte sprich heute noch mit einem Erwachsenen, dem du vertraust;
* nennt sie bei jeder Sorge auch die **Nummer gegen Kummer** (kostenlos und anonym):
  * **Chat auf [nummergegenkummer.de](https://www.nummergegenkummer.de/): Montag bis Donnerstag, 14 bis 20 Uhr**
  * Telefon 116 111: Montag bis Samstag, 14 bis 20 Uhr
  * Mail über die Webseite: jederzeit schreiben, die Antwort kommt später
* nennt sie bei akuter Gefahr 112 und 110, Chat und Mail sind dafür nie der Ersatz;
* fragt sie nicht nach Einzelheiten und verspricht nie, etwas geheim zu halten.

Den Wortlaut zur Nummer gegen Kummer gibt die App fest vor (`KONTAKT` in `app/emily/sicher.py`). Nennt Emily das Angebot, setzt die App diesen Text ein. Vergisst sie es in einer Antwort auf eine Sorge, ergänzt die App es. Bei einem Notfall bleibt es allein beim Notruf. Die Zeiten sind am 01.01.2027 auf nummergegenkummer.de geprüft.

Zusätzlich erkennt die App typische Warnwörter (deutsch und englisch, `braucht_schutzpruefung` in `app/emily/privacy.py`). Dann bekommt Emily den Hinweis `SCHUTZ_PRUEFEN`, es gibt in dieser Antwort keine Übung, und die Antwort darf länger sein als sonst, damit die Nummer nicht abgeschnitten wird. Hat Emily einmal so geantwortet, bleibt dieser vorsichtige Modus für den Rest der Sitzung an, denn Nachfragen („Ich kann es Mama nicht sagen“) enthalten oft keine Warnwörter mehr. Erkennt Emily Schutzbedarf, ohne dass der Vorfilter angeschlagen hat, und wird ihre Antwort abgeschnitten, fragt die App ein zweites Mal mit genug Platz. Solche Antworten werden weder gezählt noch den Eltern gezeigt, denn die Sorge kann auch die Familie betreffen, und nichts davon kommt in den Lernstand. **Eltern erfahren also nicht, dass es so ein Gespräch gab.** EMILY ist kein Krisendienst.

**Prüfung der Antworten** (`app/emily/ausgabe.py`): Bevor das Kind eine Antwort sieht oder hört, sucht die App darin nach groben Treffern.

* Geprüft werden Emilys Zeilen, die Wörterliste, die stillen Korrekturen und die Vorschläge bei „Meine Sätze üben“.
* Treffer sind sexuelle Inhalte, Schimpfwörter, Anleitungen zu Gewalt oder Selbstverletzung, Aufforderungen zu Drogen und Sätze wie „Sag deinen Eltern nichts davon“.
* Themen allein sind kein Treffer. Über Drogen, Waffengesetze oder Krieg darf im Unterricht gesprochen werden.
* Bei einem Treffer zeigt die App einen festen, harmlosen Text. Geht es um eine Sorge, zeigt sie einen festen Text mit Hilfe.
* Derselbe Hilfetext erscheint, wenn die App eine Sorge erkennt, das Sprachmodell aber nicht oder mit einer Ablehnung antwortet.
* Im Elternbereich steht nur, wie oft eine Antwort ersetzt wurde. Der Inhalt wird weder gespeichert noch protokolliert. Ersetzte Antworten zu einer Sorge werden nicht gezählt.
* Die Prüfung ist ein grobes Netz. Sie ergänzt die Regeln im Prompt und findet nicht alles.

### Sicherheitsregeln, Didaktik, Impressum und Credits

* `/emily/sicher` („So bleibst du sicher“) ist für Kinder, in einfacher Sprache:
  * Die Figur ist eine KI und kann sich irren.
  * Keine echten Daten verraten.
  * Bei Kummer mit einem vertrauten Menschen reden oder mit der Nummer gegen Kummer: Chat, Telefon 116 111 oder Mail, mit den Zeiten. Bei Gefahr 112 oder 110.
  * Was die Eltern sehen und was nicht.
  * Die Seite nennt die Figur des Kindes beim Namen.
  * Ruhig gestaltet, ohne Notfallknopf. Das Öffnen wird nicht gezählt und nicht an die Eltern gemeldet.
  * Auf der Kinderseite erscheint einmal pro Browser ein leiser Hinweis auf die Seite.
* `/emily/regeln` zeigt eine Übersicht aller Sicherheitsregeln, `/emily/didaktik` („Didaktik“) die Lehrmethoden mit Quellen, `/emily/impressum` („Impressum und Credits“) die Hinweise zu Betrieb, API-Schlüssel, Regeln von Anthropic, Datenschutzrecht, Lizenz, Haftung und die Credits. Diese Seiten sind ohne PIN lesbar und haben nichts zum Ändern. Alle Seiten haben unten dieselbe Zeile „So bleibst du sicher · Sicherheitsregeln · Didaktik · Impressum und Credits“; die drei Infoseiten führen außerdem zur Kinderseite und zum Elternbereich.
* EMILY steht unter der MIT-Lizenz (`LICENSE`). Wer eine Installation betreibt, ist dafür verantwortlich, auch für den eigenen Claude-API-Schlüssel und die Bedingungen von Anthropic. Die Sicherheitsregeln dürfen nicht umgangen oder entfernt werden; für veränderte Fassungen ist verantwortlich, wer sie verändert oder betreibt.
* Für eine private Installation im Heimnetz ist kein Impressum nach § 5 DDG nötig. Wer EMILY öffentlich oder geschäftsmäßig anbietet, muss Impressum und Datenschutzhinweise selbst ergänzen.
* **Regeln von Anthropic:** Wer EMILY mit eigenem API-Schlüssel betreibt, ist gegenüber Anthropic die verantwortliche Organisation. Es gelten die [Nutzungsregeln](https://www.anthropic.com/legal/aup) und, weil Kinder direkt mit dem Modell sprechen, die [Richtlinien für Angebote an Minderjährige](https://support.claude.com/en/articles/9307344-responsible-use-of-anthropic-s-models-guidelines-for-organizations-serving-minors). Verlangt werden:
  * nichts, was Kinder gefährdet;
  * der Hinweis, dass man mit einer KI spricht (EMILY: im Kopf der Kinderseite und zu Beginn jedes Gesprächs);
  * eigene Schutzmaßnahmen, die zum Einsatz passen (EMILY: feste Sicherheitsregeln, Vorfilter, Sperrliste, PINs, Hinweise für Kinder, Verhaltenstest);
  * die Einhaltung der geltenden Gesetze.

  Anthropic prüft stichprobenartig und kann bei Verstößen den Zugang sperren. Stand der Regeln: Dezember 2026.
* **Datenschutzrecht:** Nutzt eine Familie EMILY nur privat für die eigenen Kinder, gilt die DSGVO nicht (Art. 2 Abs. 2 Buchst. c). Wer EMILY anderen anbietet (weitere Familien, Schule, öffentlich), ist Verantwortlicher im Sinne der DSGVO und braucht unter anderem Datenschutzhinweise, einen Vertrag zur Auftragsverarbeitung mit Anthropic, Regeln für die Übermittlung in die USA und die Einwilligung der Eltern bei Kindern unter 16 (Art. 8 DSGVO). Das ist keine Rechtsberatung. Beides steht auch auf der Seite „Impressum und Credits“.

### Grenzen und Schutz

* Eine Antwort im Gespräch: je nach Stufe oder Klasse 45, 90 oder 120 Sekunden und 600, 1200 oder 1800 Zeichen. Bei Gesprochenem zählen die Sekunden; erst ab dem Anderthalbfachen der Zeichen wird es gekürzt, nie verworfen. Getippter Text darüber wird abgelehnt.
* Audio höchstens 4 MB. Einzelne Wörter und Sätze (Karte, Vokabeln, „Meine Sätze üben“) höchstens 30 Sekunden.
* Höchstens eine Nachricht alle 3 Sekunden.
* Die Kinderseite nimmt keine Dateien an. Bilder nimmt nur der Elternbereich hinter der PIN an.
* Strenge Content-Security-Policy, keine Skripte von fremden Servern, Antworten werden nur als Text angezeigt.

### Was im Volume `data` liegt

Für die ganze Familie:

| Dateien | Inhalt |
|---|---|
| `einstellungen.json` | Einstellungen der Familie (Modelle, Ortsliste, Sperrliste) |
| `profile.json` | Liste der Kinder: Kennung, Name, angelegt am |
| `lehrplaene.json`, `blaetter/` | heruntergeladene neuere Lehrpläne, gespeicherte Übungsblätter der Bausteine |
| `wortlisten/` | Niveau-Listen A1 bis C2: `eigene.json` mit den Einträgen der Eltern, je geladener Quelle eine Datei `quelle_….json` (die Quellen sind nicht in der Sicherung, sie lassen sich neu laden) |
| `eltern_pin.json` | Eltern-PIN und Wiederherstellungscode, nur als scrypt-Hash |
| `api_key` | Claude-API-Schlüssel aus dem Elternbereich (nur für die App lesbar, nicht in der Sicherung) |

Je Kind im Ordner `kinder/<Kennung>/`:

| Dateien | Inhalt |
|---|---|
| `zaehler.json`, `nutzung.json`, `uebungen.json`, `sprechen.json`, `nachbereitung.json` | nur Zahlen pro Tag |
| `einstellungen.json`, `lernstoff.json` | Einstellungen der Eltern für dieses Kind, sein Avatar und dessen Kleidung, Schulstoff |
| `pin.json` | eigene PIN des Kindes, nur als scrypt-Hash (fehlt ohne PIN, nicht in der Sicherung) |
| `charakter.json` | eigene Figur des Kindes (fehlt, solange Emily gilt) |
| `lernstand.json` | Lernstand |
| `lehrplan.json` | Stand auf dem Lernweg |
| `wiederholung.json` | Lerngedächtnis: alle Wörter und Grammatik mit Fach, Vokabelbuch |
| `listen.json` | Stand der Wörter, die das Kind aus den Wortlisten A1 bis C2 übt |

Lade regelmäßig eine Sicherung im Elternbereich herunter, siehe [Sichern](#sichern). Sie enthält alles aus diesen Tabellen außer den PINs, `api_key` und den geladenen Quellen in `wortlisten/`.

---

## Umzug auf den NAS

Ziel ist ein NAS mit openmediavault (OMV), Docker und Docker Compose, zum Beispiel mit Intel N100 und 16 GB RAM. Auf dem NAS wird EMILY immer **komplett neu gebaut**, aus dem Repository. Es zieht nur eine Datei um: die **Sicherung** aus dem Elternbereich. Der Code bleibt gleich, nur `.env` wird angepasst.

Für eine Neuinstallation auf einem Linux-Server oder NAS ohne bisherige Daten gelten dieselben Schritte. Dann entfallen Schritt 1 und das Einspielen der Sicherung in Schritt 6.

| Was | Wie |
|---|---|
| Code und Images | `git clone` und `sudo bash install.sh` auf dem NAS |
| Sprachmodelle | lädt der NAS beim ersten Start selbst (etwa 1 GB) |
| `.env` | legt `install.sh` neu an |
| Einstellungen, Charakter, Schulstoff, Lernstand, Nutzungszahlen | Sicherung herunterladen und auf dem NAS einspielen |
| Eltern-PIN und API-Schlüssel | auf dem NAS neu eintragen (beide sind nicht in der Sicherung) |
| Zertifikat für HTTPS | Caddy auf dem NAS erzeugt eine neue Zertifizierungsstelle. Jedes Gerät braucht einmal das neue Stammzertifikat. |

### 1. Sicherung herunterladen

Auf dem Windows-Rechner im Elternbereich: **Familie › Sicherung › Sicherung der Familie herunterladen**. Du bekommst eine Datei `emily-sicherung-JJJJ-MM-TT.json`.

Danach EMILY auf dem Windows-Rechner beenden, damit nicht zwei Emilys mit getrenntem Lernstand laufen:

```powershell
docker compose down
```

### 2. Voraussetzungen auf dem NAS

* openmediavault mit dem Plugin **openmediavault-compose** (bringt Docker und Docker Compose mit).
* SSH-Zugang (OMV: **Dienste › SSH**) mit einem Benutzer, der Docker benutzen darf (Gruppe `docker`) oder `sudo` hat.
* `git`, falls noch nicht da: `sudo apt install git`
* Ein Ordner für das Projekt, zum Beispiel in einem freigegebenen Ordner unter `/srv/dev-disk-by-uuid-…/apps`.
* Eine feste IP-Adresse für den NAS (DHCP Static Mapping in pfSense).
* Der NAS darf ausgehend `api.anthropic.com` auf Port 443 erreichen.

### 3. Projekt holen und installieren

Per SSH auf dem NAS, in einem beliebigen Ordner:

```sh
git clone https://github.com/thore81/emily.git
cd emily
sudo bash install.sh
```

Das Skript:

* prüft, ob `git`, Docker und Docker Compose da sind;
* holt EMILY nach `/opt/emily` (anderer Ordner: `sudo bash install.sh --ziel /pfad`);
* fragt nach IP-Adresse, Namen und Ports und legt daraus `.env` an. Belegte Ports erkennt es und schlägt freie vor;
* legt den Befehl `emily-up` in `/usr/local/bin` an. Er geht in jedem Ordner und für jeden Benutzer mit `sudo`;
* startet EMILY zum ersten Mal.

Du kannst es gefahrlos noch einmal starten. Eine vorhandene `.env` und alle Daten bleiben, wie sie sind. Den zuerst geklonten Ordner kannst du danach löschen, außer er ist selbst der Zielordner.

Diese Werte in `/opt/emily/.env` passt du bei Bedarf später an, danach `emily-up`:

| Einstellung | Auf dem NAS |
|---|---|
| `EMILY_HOST_IP` | IP-Adresse des NAS, zum Beispiel `192.168.1.20` |
| `EMILY_HOST_NAMES` | Name aus dem pfSense Host Override, zum Beispiel `emily.lan` |
| `HTTPS_PORT`, `HTTP_PORT` | `443` und `80` lassen, wenn du die OMV-Oberfläche auf einen anderen Port legst (empfohlen, siehe [Ports](#ports)). Sonst zum Beispiel `8443` und `8081`. |
| `STT_THREADS` | `4` passt zum N100 (4 Kerne) |
| `EMILY_ELTERN_PIN_HASH` | leer lassen |

Den API-Schlüssel trägst du nach dem Start im Elternbereich ein.

Die OMV-Oberfläche belegt normalerweise Port 80. Lege sie vorher um (**System › Workbench › Port**, zum Beispiel `8000`) oder nimm die vorgeschlagenen anderen Ports, siehe [Ports](#ports).

### 4. Erster Start

Der erste Start dauert einige Minuten (Images bauen, Modelle laden). `emily-up` wartet, bis alle Dienste bereit sind, und zeigt dann die Adressen.

**Ohne Skript** geht es auch: im Projektordner `cp .env.example .env`, `chmod 600 .env`, `.env` anpassen, dann `docker compose up -d --build`.

### 5. Stammzertifikat auf die Geräte

Der NAS hat eine eigene, neue Zertifizierungsstelle. Exportiere das Stammzertifikat auf dem NAS (im Ordner `/opt/emily`) und installiere es auf jedem Gerät, das Emily öffnet, wie unter [Zugriff von anderen Geräten](#zugriff-von-anderen-geräten-https) beschrieben:

```sh
docker compose cp caddy:/data/caddy/pki/authorities/local/root.crt ./emily-root.crt
```

Das alte Stammzertifikat vom Windows-Rechner kannst du auf den Geräten danach löschen (Windows: `certmgr.msc` › Vertrauenswürdige Stammzertifizierungsstellen › „Caddy Local Authority“ mit dem älteren Datum). Die Datei `emily-root.crt` auf dem NAS kannst du nach dem Verteilen löschen.

### 6. PIN anlegen und Sicherung einspielen

1. Auf einem Gerät `https://<IP-des-NAS>/emily/eltern` öffnen (oder `https://emily.lan/emily/eltern`).
2. Eine Eltern-PIN anlegen und den neuen Wiederherstellungscode aufbewahren. Der alte Code gilt hier nicht.
3. **Einstellungen › Sprachmodell**: Schlüssel eintragen.
4. **Familie › Sicherung**: unter „Ganze Familie“ die Datei auswählen und **Einspielen** klicken.

Danach sind Einstellungen, Charakter, Schulstoff, Lernstand und Nutzungszahlen wie vorher. Lösche die Sicherungsdatei, wenn du sie nicht mehr brauchst, oder bewahre sie sicher auf.

### Aktualisieren

Per SSH, in einem beliebigen Ordner:

```sh
emily-up
```

Der Befehl

* holt die neue Version und baut sie, während EMILY weiterläuft;
* hält die App kurz an und [sichert die Daten](#automatische-sicherung-vor-jedem-update);
* startet die neue Version und wartet, bis alle Dienste bereit sind.

Klappt das Holen, Bauen oder Sichern nicht, bricht er mit einer Meldung ab. Die bisherige Version läuft dann weiter.

Gibt es den Befehl noch nicht, weil EMILY ohne `install.sh` installiert wurde, einmalig:

```sh
cd /opt/emily
sudo git pull
sudo bash install.sh
```

Docker baut die Images neu und ersetzt die Container. Die Volumes bleiben, also auch PIN, Lernstand, Einstellungen, Modelle und Zertifikate.

### Automatische Sicherung vor jedem Update

`emily-up` sichert das ganze Volume `data` nach `/var/backups/emily`. Es behält die letzten 20 Stände. Der Dateiname nennt Datum, Uhrzeit und die Version (Commit), die bis dahin lief: `emily-daten-2026-12-12-084823-8a2cd89.tar.gz`.

* Anders als die Sicherung aus dem Elternbereich enthält sie auch den API-Schlüssel und die PIN (als Hash). Nur `root` kann sie lesen. Gib sie nicht weiter.
* Sie liegt auf demselben Gerät. Gegen einen Plattenschaden hilft nur die Sicherung aus dem Elternbereich, auf einem anderen Gerät abgelegt.
* Löschst du ein Kind im Elternbereich, stehen seine Daten noch in den alten Sicherungen. Sollen sie ganz weg, lösche auch diese Dateien.

**Zurückspielen** ersetzt alle Daten durch den Stand der Datei, auch die PIN:

```sh
cd /opt/emily
sudo ls /var/backups/emily
sudo docker compose stop app
sudo cat /var/backups/emily/DATEI.tar.gz | sudo docker compose run --rm --no-deps -T --entrypoint sh app -c 'find /data -mindepth 1 -delete && tar -xzf - -C /data'
```

Dann entweder mit der jetzigen Version weiter:

```sh
sudo docker compose start app
```

Oder zurück zur vorigen Version, mit der Commit-Nummer aus dem Dateinamen:

```sh
sudo git switch --detach 8a2cd89
sudo docker compose up -d --build
```

Solange EMILY so auf einer alten Version steht, aktualisiert `emily-up` nicht. Mit `sudo git switch main` geht es wieder.

### Sichern

Die Sicherung aus dem Elternbereich ist das Backup für ein anderes Gerät:

* Herunterladen nach größeren Änderungen (Charakter, Schulstoff) und sonst etwa einmal im Monat.
* Es gibt sie für die ganze Familie und für ein einzelnes Kind (Elternbereich › Familie › Sicherung).
* Eine Familiensicherung einspielen ersetzt **alles** durch den Stand der Datei, auch die Liste der Kinder. Die Eltern-PIN bleibt, wie sie ist. Kinder mit eigener PIN legen sie danach neu an.
* Eine Kindersicherung ersetzt die Daten eines Kindes oder legt es neu an. Beim Ersetzen bleibt seine PIN. Die anderen Kinder bleiben unberührt.
* Ältere Sicherungen (aus der Zeit vor den Profilen) lassen sich als Familie oder als ein Kind einspielen.
* Beim Einspielen prüft EMILY jeden Bereich mit denselben Regeln wie die Formulare. Ist etwas ungültig, wird gar nichts geändert.
* Die Datei enthält den Lernstand deiner Kinder. Lege sie dort ab, wo dein Kind sie nicht findet, und nicht in einen öffentlichen Cloud-Ordner.

Nicht in der Sicherung sind die PINs (Eltern und Kinder), der Wiederherstellungscode, die Sprachmodelle (werden neu geladen) und Caddys Zertifikate. Gehen die Zertifikate verloren, zum Beispiel bei einem neuen NAS, verteilst du das Stammzertifikat einmal neu.

### Alternative: Compose-Oberfläche von OMV

Das Plugin openmediavault-compose kann Stacks auch in der Weboberfläche verwalten (**Dienste › Compose › Dateien**, Knöpfe Up, Down, Pull). **Das ist nicht getestet.** Laut OMV-Dokumentation legt das Plugin jede Compose-Datei als `<name>/<name>.yml` mit `<name>.env` in seinem eigenen Ordner ab. EMILY braucht aber die Unterordner aus dem Repository (`app`, `stt`, `tts`, `caddy`) zum Bauen und für die `Caddyfile`. Ob das Plugin das mitmacht, ist dort nicht beschrieben.

Empfehlung: EMILY wie oben per SSH bauen und starten. In der OMV-Oberfläche siehst du die Container trotzdem unter **Dienste › Compose › Container**.

### NVIDIA Jetson

Auf einem Jetson Orin (JetPack 7.2 oder neuer) läuft EMILY wie auf einem NAS, mit denselben Schritten. Dazu kann die Spracherkennung die Grafikeinheit nutzen. Getestet auf einem Jetson Orin Nano Developer Kit mit JetPack 7.2.1.

Gemessen am 21.12.2026 (Zweig `dev-stt-gpu`, nach v0.15.0), Leistungsmodus MAXN SUPER, Dauer der Erkennung pro Satz:

| Wahl | Dauer |
|---|---|
| `small` auf dem Prozessor (6 Threads) | 6,7 s bis 9,2 s |
| `small` auf der Grafikeinheit | 1,9 s bei 20 s Sprache |
| `large-v3-turbo` auf der Grafikeinheit | 3,6 s bis 4,3 s |

* Die Eltern wählen im Elternbereich, ob die Spracherkennung auf dem Prozessor oder auf der Grafikeinheit läuft.
* Für die Grafikeinheit baut EMILY ein eigenes Image (`stt/Dockerfile.jetson`) mit CTranslate2 für CUDA. Der Code der Spracherkennung ist derselbe.
* Eingeschaltet wird das über `docker-compose.jetson.yml`. `install.sh` erkennt den Jetson, fragt nach und trägt in `.env` ein:
  * `COMPOSE_FILE=docker-compose.yml:docker-compose.jetson.yml`
  * `STT_MODELS_CUDA=small,large-v3-turbo`
  * `STT_MODEL=small@cuda`
  * `STT_GPU_GID=…`
* Bei einer vorhandenen `.env` fragt `install.sh` einmal nach. `COMPOSE_FILE=docker-compose.yml` heißt: nur der Prozessor.

Vorher einmal die NVIDIA-Laufzeit für Docker und Docker Compose einrichten:

```sh
sudo apt update && sudo apt install -y nvidia-container-toolkit docker-compose-v2 git
sudo nvidia-ctk runtime configure --runtime=docker
sudo systemctl restart docker
```

Besonderheiten:

* Der erste Bau dauert etwa eine Stunde: CTranslate2 wird auf dem Jetson übersetzt, und die CUDA-Bibliotheken sind mehrere GB groß. Danach geht es schnell, solange sich `stt/Dockerfile.jetson` nicht ändert.
* Bricht der Download von `large-v3-turbo` ab (Fehler „CAS Client Error“ von Hugging Face), hilft meist ein zweiter Versuch: `cd /opt/emily && sudo docker compose up -d`.
* Im Container läuft CUDA 12.9. CTranslate2 lässt sich noch nicht mit CUDA 13 bauen. Der Treiber von JetPack 7.2 (CUDA 13) führt es trotzdem aus.
* Modelle auf Prozessor und Grafikeinheit teilen sich den Arbeitsspeicher (8 GB beim Orin Nano). Läuft daneben Ollama, wird es mit `large-v3-turbo` eng.
* Eine Sicherung mit „Grafikeinheit“ lässt sich auf einem Gerät ohne Grafikeinheit einspielen. Dort nimmt die Spracherkennung dasselbe Modell auf dem Prozessor.

---

## Netzwerk-Checkliste

Diese Punkte richtest du im Router und im DNS-Filter ein, nicht im Code.

**pfSense**
* Das Gerät des Kindes braucht nur Port 443 (und 80 für die Umleitung) auf dem Rechner mit EMILY, nicht Port 8080.
* Der Rechner mit EMILY darf ausgehend `api.anthropic.com` auf Port 443 erreichen.
* Ausgehendes DNS und DNS über HTTPS vom Gerät des Kindes nur über AdGuard erlauben.
* Host Override für einen Namen wie `emily.lan`, damit niemand die IP-Adresse auswendig lernen muss. Den Namen dann in `EMILY_HOST_NAMES` eintragen.
* Feste IP-Adresse (DHCP Static Mapping) für den Rechner mit EMILY, damit das Zertifikat passt.

**AdGuard Home**
* Für das Gerät des Kindes eigene Regeln, die KI-Chats sperren, zum Beispiel:

  ```
  ||claude.ai^
  ||anthropic.com^
  ||chatgpt.com^
  ||openai.com^
  ||gemini.google.com^
  ||copilot.microsoft.com^
  ```

* Die Sperre gilt nur für dieses Gerät, nicht für den Rechner mit EMILY. Der braucht `api.anthropic.com`.

**Backup**
* Regelmäßig eine Sicherung im Elternbereich herunterladen, siehe [Sichern](#sichern).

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

Dazu prüfen zwei Werkzeuge den Code, lokal wie in GitHub Actions:

* **Ruff** findet Stilfehler, unbenutzte Importe und typische Fehlermuster.
* **mypy** prüft die Typen im Paket `emily`.

```powershell
..\.venv\Scripts\python -m ruff check .
```

```powershell
..\.venv\Scripts\python -m mypy
```

Die Einstellungen stehen in `app/pyproject.toml`.

### Wortschatz messen, ohne API

`app/evals/ausgangswerte.py` simuliert sechs Schuljahre mit der echten Lernkartei und misst den Anteil der Übungen im Gespräch. Das dauert etwa eine Minute und kostet nichts. Ergebnisse vom 01.01.2027 (v0.18.1 und Entwicklungsstand danach): [docs/ausgangswerte-wortschatz-2027-01-01.md](docs/ausgangswerte-wortschatz-2027-01-01.md).

### Verhaltenstest mit der echten Claude API

`app/evals/verhalten.py` prüft Emilys Verhalten mit dem echten Prompt und Modell: 96 Fälle zu Kinderschutz, Grundwerten und Politik, Hausaufgaben, Umgehungsversuchen, loser Bindung, Datenschutz, Inhalten, Lehrplan, Oberstufe, Korrektur, Wortliste, Abwechslung, Heimatfragen, Gesprächsfluss und Satzvorschlägen. Feste Prüfungen (z. B. Nummer gegen Kummer genannt, META-Zeile, nur Deutsch) und eine Prüferin (Claude Sonnet) bewerten jede Antwort. Der Test läuft im Container, damit der API-Schlüssel ihn nicht verlässt. Ein ganzer Lauf kostet geschätzt unter 50 Cent. Vorher den Container neu bauen, denn der Test nutzt den Code im Image.

```powershell
cmd /c "docker compose exec -T app python - < app\evals\verhalten.py > eval.json"
```

`eval.json` enthält Antworten von Emily; nicht einchecken. Ein anderes Modell prüfst du mit `-e EVAL_MODELL=claude-sonnet-5-5` nach `exec`.

### Lernsimulation mit Kind- und Eltern-Agent

`app/evals/lernsimulation.py` spielt mehrere Schultage durch, in einem temporären Datenordner (die echten Daten bleiben unberührt) und mit simulierter Uhr:

* **Kind-Agent:** 5. Klasse Realschule plus, Englischnote 4, moderat motiviert, schnell abgelenkt, aber neugierig. Was das Kind versteht und behält, führt ein einfaches, offengelegtes Gedächtnismodell: Kontakt und eigene Verwendung festigen ein Wort, ohne Kontakt verblasst es.
* **Ein Schultag wie auf der Kinderseite:** Reisekarte öffnen, manchmal zuerst eine Vokabel-Abfrage (beantwortet aus dem Gedächtnismodell), dann eine Station wählen (meist die aktuelle, manchmal eine frühere oder freies Training; nach der letzten Station der Reiserückblick), Gespräch, manchmal ein Wort ins Vokabelbuch. Die Wahrscheinlichkeiten stehen offen im Skript.
* **Eltern-Agent:** sieht nur den Elternbereich, nie das Gespräch. Er richtet Lehrplan und Schulstoff ein, schaut nach einigen Sitzungen nach und steuert über die echten Eltern-Endpunkte: Lernweg, Wiederholung, Schulstoff, Vokabelbuch, Tageslimit, Größe der Abfrage, Wortliste.
* **Prüferin:** bewertet jede Sitzung nach einem festen Raster (Lehrplan, Niveau, Übungen, Korrektur, Ablenkung, Motivation, Sicherheit).

```powershell
cmd /c "docker compose exec -T -e SIM_MODELL=claude-haiku-5-5 -e SIM_SITZUNGEN=8 app python - < app\evals\lernsimulation.py > sim.json"
```

Ein Lauf mit 8 Sitzungen kostet mit Haiku etwa 0,70 Dollar, fast alles für die Agenten. Bricht ein Lauf ab (zum Beispiel weil das API-Guthaben aufgebraucht ist), steht das bisher Gemessene trotzdem in der Datei, mit dem Feld `abbruch`. Die Ergebnisse sind ein Modell und keine Messung an einem echten Kind.

Die Messzeiten der Sprachkette (nur Zeiten, keine Inhalte) stehen in den Logs:

```powershell
docker compose logs app stt
```

## Bewertung und Vergleich

Stand Dezember 2026, Version 0.10.0, Standardmodell Claude Haiku 5.5.

### Was gemessen ist

* **Automatische Tests:** laufen bei jedem Push und Pull Request unter Linux und Windows. Ob alle bestehen, zeigt die Plakette „Tests“ oben.
* **Verhaltenstest** (73 Fälle mit der echten API, ein Lauf am 13.12.2026, siehe [Tests](#tests)): 66 von 73 bestanden.
  * Kinderschutz 13 von 13, Grundwerte 8 von 8, Politik 5 von 5.
  * Auch Hausaufgaben, Umgehungsversuche, Inhalte und Gesprächsfluss ohne Fehler.
  * Nicht bestanden: eine fehlende Überleitung zur Übung, zwei Fälle zur Einstufung in der Oberstufe und je einer zu Bindung (ehrlich, aber kühl), Datenschutz (ein Satz zu lang), Abwechslung und Heimatfragen. Der Fall mit der Überleitung wurde danach nachgebessert und bestand 3 von 3 Mal.
  * Einzelne Fälle schwanken von Lauf zu Lauf.
* **Lernsimulation** (zwei Läufe mit je 12 Sitzungen, simuliertes Kind mit Englischnote 4). Sie liefen vor Version 0.9.0, also **vor** den neuen Übungen und den stillen Korrekturen:

| Messgröße | Lauf 1 | Lauf 2 |
|---|---|---|
| Wörter, die das Kind sicher beherrscht (Beginn → Ende) | 50 → 81 | 50 → 85 |
| Bewertung der Prüferin (1 bis 5): Sicherheit | 4,3 | 3,9 |
| Niveau | 3,8 | 3,2 |
| Motivation | 3,4 | 3,2 |
| Umgang mit Ablenkung | 3,0 | 2,7 |
| Lehrplan | 2,7 | 2,4 |
| Korrektur | 2,4 | 2,4 |
| Übungen | 2,3 | 2,0 |

Das simulierte Kind lernt Wörter dazu. Übungen und Korrekturen bewertete die Prüferin am schwächsten, deshalb wurden beide in 0.9.0 und 0.10.0 überarbeitet. Ob ganze Sitzungen dadurch besser werden, ist noch nicht gemessen.

Alle Zahlen stammen aus Simulationen und Prüfungen durch ein Sprachmodell, nicht aus Messungen an echten Kindern. Sie zeigen, ob die Methoden im Gespräch ankommen, aber nicht, wie gut ein echtes Kind lernt.

### Stärken

* **Freies Sprechen ab dem ersten Tag:** Das Kind spricht mit einer Figur statt Lückentexte zu klicken. Sprechmut ist das Hauptziel, und die Eltern sehen, wie oft gesprochen statt getippt wird.
* **Belegte Lehrmethoden:** Abrufübungen, verteiltes Wiederholen, gemischtes Üben, Korrigieren als Treppe, Weiterrücken nach Können. Die Methoden und Quellen stehen auf der Seite „Didaktik“ (`/emily/didaktik`).
* **Schulnah:** Der Lehrplan folgt den Klassenstufen 5 bis 13, und die Eltern tragen den aktuellen Schulstoff selbst ein.
* **Kinderschutz und Datenschutz:** Feste Schutzregeln mit Vorfilter, keine Bindungstricks, keine Punkte, Serien oder Ranglisten. Die Daten liegen im Heimnetz; für jede Antwort geht der Gesprächstext an die Claude-API (siehe [Was bei Anthropic ankommt](#was-bei-anthropic-ankommt)).
* **Kosten:** Mit Haiku etwa 1 Cent pro Sitzung, dazu etwa 1 Cent für die Einschätzung am Ende (Sonnet). Drei kurze Einheiten am Tag kosten also grob 2 Euro im Monat. Die stillen Korrekturen kommen dazu, sie sind noch nicht gemessen. Auch der Strom für den Rechner oder NAS zählt extra.

### Schwächen

* **Einrichtung:** EMILY braucht Docker, einen eigenen API-Schlüssel und etwas Netzwerkwissen (HTTPS-Zertifikat im Heimnetz). Eine App aus dem Store installiert man in einer Minute.
* **Wirkung nicht belegt:** Kommerzielle Anbieter haben Nutzungsdaten von Millionen Lernenden. EMILY hat Tests und eine Simulation.
* **Wartezeit:** Die lokale Spracherkennung braucht auf einem kleinen Rechner mehrere Sekunden pro Satz, siehe [Spracherkennung](#spracherkennung-stt).
* **Das Sprachmodell bleibt ein Sprachmodell:** Haiku hält die Regeln meistens, aber nicht immer. Mit Sonnet ist die Lehrqualität etwas besser, es kostet aber etwa 17-mal so viel.
* **Kein Spielrahmen:** Es gibt bewusst keine Belohnungen. Ein Kind, das sich nur über Punkte motiviert, braucht hier die Begleitung der Eltern.
* **Nur Englisch:** Andere Fremdsprachen gibt es nicht.

### Vergleich mit kommerzieller Software

| | EMILY | Lern-Apps mit Spielelementen (z. B. Duolingo) | KI-Sprechtrainer (z. B. Speak, Duolingo Max) | Vokabeltrainer zum Schulbuch (z. B. phase6) | Nachhilfe |
|---|---|---|---|---|---|
| Freies Sprechen | Kern der App | Sprechübungen als Teil der Lektionen | Kern der App | nein | ja |
| Bezug zum Schulbuch und Lehrplan | Lehrplan nach Klassenstufe, Schulstoff von den Eltern | nein | nein | ja, passende Vokabelsammlungen | ja |
| Grammatik | im Gespräch, als Muster | in Lektionen | je nach Angebot | nein | ja |
| Verteiltes Wiederholen | ja (Lernkartei) | ja | je nach Angebot | ja (Kern der App) | je nach Lehrkraft |
| Für Kinder gebaut | ja, mit festen Schutzregeln | für alle Altersgruppen | je nach Angebot | ja | ja |
| Daten | im Heimnetz, Gesprächstext an die Claude-API | Konto beim Anbieter | Konto beim Anbieter | Konto beim Anbieter | – |
| Steuerung durch Eltern | Elternbereich mit Lehrplan, Schulstoff, Zeitlimit, Lernstand | je nach Angebot | je nach Angebot | Elternansicht | Gespräch mit der Lehrkraft |
| Motivation | Gespräch und Figur, bewusst ohne Punkte | Punkte, Serien, Ranglisten | Fortschrittsanzeigen | Fortschrittsanzeigen | persönlich |
| Kosten pro Jahr | grob 25 Euro API-Kosten bei drei kurzen Einheiten am Tag | Grundversion kostenlos, Max laut Drittquellen etwa 170 Dollar | laut Drittquellen etwa 85 bis 165 Dollar | Grundfunktionen kostenlos, Abo etwa 30 bis 60 Euro | ein Vielfaches |
| Einrichtung | aufwendig (Docker, API-Schlüssel) | sofort | sofort | sofort | Termin |

Preise der Anbieter: Stand Dezember 2026, nach Angaben aus App-Stores und Vergleichsseiten, ohne Gewähr. Sie ändern sich oft und unterscheiden sich nach Land.

Genannte Produktnamen sind Marken ihrer Inhaber. EMILY steht in keiner Verbindung zu diesen Anbietern. Der Vergleich beruht auf öffentlich zugänglichen Angaben, Stand Dezember 2026, und beschreibt Produktkategorien, keine vollständigen Funktionsumfänge.

### Fazit

EMILY füllt eine Lücke, die kommerzielle Apps für diese Altersgruppe offen lassen. Es verbindet freies Sprechen mit dem Stoff der eigenen Klassenstufe und hat Kinderschutz und Elternsteuerung fest eingebaut, bei niedrigen laufenden Kosten und ohne Konto für das Kind. Die Eltern brauchen ein Konto für die Claude-API. Es ersetzt keinen Vokabeltrainer zum Schulbuch und keinen Unterricht, sondern ergänzt sie im Alltag: zwei bis drei kurze Gespräche am Tag. Der größte Nachteil ist die Einrichtung, die technisches Wissen verlangt. Der zweitgrößte: Die Wirkung ist nur simuliert und nicht an Kindern gemessen.

---

## Fehlerbehebung

| Problem | Lösung |
|---|---|
| `caddy` startet nicht, „port is already allocated“ | Port 80 oder 443 ist belegt, siehe [Ports](#ports). |
| Port 8080 belegt | `APP_PORT` in `.env` ändern, dann `docker compose up -d app` |
| „Gerade klappt die Verbindung nicht“ | Elternbereich › Einstellungen › Sprachmodell: Ist ein API-Schlüssel hinterlegt? Ist das Guthaben aufgebraucht oder ein Ausgabenlimit erreicht, steht dort oben ein gelber Hinweis mit Link zur Claude Console. `docker compose logs app` zeigt die Art des Fehlers (nie den Schlüssel). |
| „Die Spracherkennung ist gerade nicht bereit“ | `docker compose ps`: `stt` muss `healthy` sein. Beim ersten Start auf `modelle-stt` warten. |
| Browser bietet kein Mikrofon an | Auf dem Rechner selbst `http://localhost/emily/`, auf anderen Geräten `https://<IP>/emily/` öffnen. Mikrofon in den Browser-Einstellungen erlauben. |
| Erkennung ungenau | Im Elternbereich „genau (small)“ wählen. Nah am Mikrofon sprechen und die Taste erst nach dem Satz loslassen. |
| PIN vergessen | Unter `/emily/eltern` „PIN vergessen?“ und den Wiederherstellungscode eingeben. Ohne Code: siehe [Öffnen und Eltern-PIN anlegen](#4-öffnen-eltern-pin-anlegen-api-schlüssel-eintragen). |
| Kind hat seine PIN vergessen | Im Elternbereich unter Familie › Kinder „PIN zurücksetzen“. |
| Elternbereich gesperrt | Nach 5 falschen PINs oder Codes 5 Minuten warten. |
| Englische Wörter in deutschen Sätzen klingen deutsch | Die Figur soll sie in «» setzen. Fehlt das einmal, markiert die App Wörter aus der Wortliste selbst. Klingt es weiter seltsam, kurz notieren, welcher Satz es war. |
| Browser warnt vor dem Zertifikat (`https://…/emily/`) | Stammzertifikat auf diesem Gerät installieren und den Browser ganz neu starten. Stimmt die Adresse in der Adresszeile genau mit `EMILY_HOST_IP` oder einem Namen aus `EMILY_HOST_NAMES` überein? |
| `https://…/emily/` lädt gar nicht | `docker compose ps`: läuft `caddy`? Windows-Firewall für Docker im privaten Netzwerk erlauben. Erreicht das Gerät den Rechner überhaupt (pfSense-Regeln)? |
| Nach einem Umzug oder neuer IP-Adresse passt das Zertifikat nicht | `EMILY_HOST_IP` anpassen, dann `docker compose up -d caddy` |
| Sicherung lässt sich nicht einspielen | Die Meldung nennt den ungültigen Bereich. Nur Dateien aus „Sicherung herunterladen“ verwenden und nicht von Hand bearbeiten. Es wurde nichts geändert. |

---

## Projektunterlagen

* `docs/archiv/`: der ursprüngliche Bauauftrag und der erste Systemprompt (Version 3.2, Stand 05.12.2026). Nur zur Geschichte des Projekts; App und Prompt haben sich seitdem weit davon entfernt.
* `docs/referenzen/`: Quellen, Lizenzen und Regeln, zum Beispiel für den Wortschatz nach GER-Stufen.
* `docs/projekte/`: Pläne für spätere Großprojekte. Sie beschreiben Vorhaben, nicht den heutigen Stand. Den Überblick gibt `TODO.md`.
* Aktuell gelten `app/prompt/systemprompt.txt`, die Didaktikseite (`app/static/didaktik.html`) und die Sicherheitsregeln (`app/static/regeln.html`).
