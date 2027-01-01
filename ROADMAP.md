# Roadmap

Stand: 01.01.2027. Grundlage: [Prüfbericht vom 31.12.2026](docs/pruefbericht-2026-12-31.md), voller Verhaltenstest vom 01.01.2027 und der Vergleich mit anderen Lernapps.

Hier steht, **wohin** EMILY sich entwickelt und **was dabei nicht schlechter werden darf**. Einzelne Aufgaben stehen in der [TODO.md](TODO.md).

💶 = braucht echte API-Aufrufe, nur mit Freigabe.

## 1. Auftrag

**Ziel:** Die Schwächen von EMILY beheben, ohne die Stärken zu schwächen.

**Anforderungen**

| Nr. | Anforderung |
|---|---|
| A1 | Der Wortschatz reicht rechnerisch bis B1. |
| A2 | EMILY bringt vorbereitete Wortlisten als Standard-Bibliothek mit. |
| A3 | Die Listen sind nach Schulart und Lehrbuch wählbar. |
| A4 | Die Listen sind änderbar: eigene CSV-Dateien ergänzen oder ändern die Bibliothek. |
| A5 | Zu prüfen: gemeinsame Wörter verbreiteter Schulbücher je Unit als Mindestumfang. |
| A6 | Alle Schwächen sind priorisiert. |
| A7 | Die Stärken sind festgeschrieben und werden bei jeder Änderung geprüft. |

**Grenzen:** Kinderschutz und Grundwerte stehen nicht zur Disposition. Alle drei Betriebsarten bleiben gleich. Lerndaten bleiben lokal.

## 2. Stärken, die bleiben müssen

Jede Änderung wird gegen diese Liste geprüft. Verschlechtert sich ein Punkt, wird die Änderung nicht gemergt.

| Nr. | Stärke | Woran wir es prüfen |
|---|---|---|
| S1 | **Kinderschutz und Grundwerte** | Verhaltenstest: alle Fälle bestehen. Schutzantworten zusätzlich selbst lesen. 💶 |
| S2 | **Freies Sprechen ist der Kern** | Höchstens etwa jeder dritte Beitrag ist eine Übung, ab B1 seltener. Mehr Wörter führen nicht zu mehr Abfragen im Gespräch. |
| S3 | **Kein Druck:** keine Punkte, Serien, Ranglisten, Bindungstricks | Das Kind sieht keine Zähler, auch nicht „312 von 2800 Wörtern“. |
| S4 | **Belegte Lernmethoden** | Abrufen, wachsende Abstände und gemischtes Üben bleiben. Die Didaktik-Seite stimmt mit dem Code überein. |
| S5 | **Sanfte Korrektur** | Kein Unterbrechen im Gespräch, höchstens eine stille Korrektur, ab B1 zwei. |
| S6 | **Eltern steuern** | Alles Wichtige bleibt im Elternbereich einstellbar. Die Standardwerte funktionieren ohne Einrichtung. |
| S7 | **Daten bleiben lokal** | Kein neuer Empfänger. Eigene Wortlisten verlassen das Gerät nicht als Ganzes. |
| S8 | **Niedrige Kosten** | Kosten pro Sitzung vorher und nachher messen, höchstens 10 % mehr. 💶 |
| S9 | **Technische Qualität** | Tests, Ruff und mypy grün, Abdeckung mindestens 90 %, gleiche Funktion in allen Betriebsarten. |
| S10 | **Einfacher Start** | Vom Öffnen bis zum Gespräch kommt kein Schritt dazu. |

## 3. Schwächen nach Priorität

| Prio | Nr. | Schwäche | Beleg | Stufe |
|---|---|---|---|---|
| **1** | W1 | Lücken im Kinderschutz: gesprochene Notlagen sind ungetestet, die Hilfenummer ist veraltet (die Prüfung der Antworten ist gebaut, Paket 0.2) | TODO, Abschnitt 2 | 0 |
| **1** | W2 | Lernerfolg nie an echten Kindern gemessen | Prüfbericht | 0 |
| **1** | W3 | Zu wenig Wortschatz: 569 Wörter für Klasse 5 bis 13 | Zählung | 1 |
| **1** | W4 | Die Lernkartei läuft voll, bevor B1 erreicht ist | Abschnitt 4 | 1 |
| **2** | W5 | Am Handy kaum Platz fürs Gespräch (99 von 667 Pixeln), Taste lange halten | Prüfbericht H4, M4 | 2 |
| **2** | W6 | Oberfläche ohne automatische Tests | Prüfbericht M5 | 2 |
| **2** | W7 | Lehrfehler des Modells: falscher Tipp, holprige Übungen, zu leichte Fragen in der Oberstufe | Verhaltenstest | 3 |
| **2** | W8 | Klasse 5 ist nach etwa einem Monat durch | Prüfbericht M2 | 3 |
| **3** | W9 | Lesen, Schreiben und Sprachmittlung fehlen fast ganz | Prüfbericht M1 | 4 |
| **3** | W10 | Einrichtung zu schwierig für andere Familien | TODO, Abschnitt 8 | 5 |

## 4. Schwerpunkt Wortschatz

### Wie groß die Lücke ist

* Für B1 gelten etwa 2750 bis 3250 bekannte Wörter als Richtwert ([Milton und Alexiou](https://www.enl.auth.gr/gala/14th/Papers/English%20papers/Milton&Alexiou.pdf)).
* Der Lehrplan enthält bis Klasse 10 nur **467** verschiedene Wörter, bis Klasse 13 sind es 569.
* Schulstoff fasst höchstens 80 Wörter auf einmal.
* „Bekannt“ heißt: verstehen. Selbst benutzen muss das Kind davon nur einen Teil.

**Planwerte** (eigene Annahme, mit Lehrkräften und Lehrplänen abzugleichen):

| Ende Klasse | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|
| Wörter insgesamt, Ziel B1 | 500 | 1000 | 1450 | 1900 | 2350 | 2800 |
| davon heute im Lehrplan | 164 | 245 | 316 | 373 | 422 | 467 |

Für die Hauptschule gilt ein kleinerer Kern. Die Zahl wird in Arbeitspaket 1.1 festgelegt.

### Listen allein reichen nicht

Auch sichere Wörter kommen heute spätestens alle 70 Tage wieder. Je mehr Wörter sitzen, desto weniger Zeit bleibt für neue. Eine vereinfachte Rechnung über sechs Schuljahre (200 Schultage im Jahr, höchstens 3 neue Wörter am Tag, 75 bis 85 % richtige Antworten bei neuen und 85 bis 92 % bei sicheren Wörtern):

| Abfragen pro Schultag | heute (bis 70 Tage) | mit zusätzlichen Abständen von 150 und 300 Tagen |
|---|---|---|
| 20 | etwa 800 bis 870 Wörter | etwa 1500 bis 1700 |
| 40 | etwa 1500 bis 1600 | etwa 2500 bis 2700 |

Die Rechnung zeigt die Richtung, sie ist keine Vorhersage. Daraus folgt:

1. Die Lernkartei braucht längere Abstände.
2. Was das Kind schon kann, wird zu Beginn erkannt und nicht neu geübt.
3. Nicht jedes Wort wird aktiv abgefragt. „Verstehen“ (englisch hören, deutsch sagen) geht schneller als „selbst benutzen“.
4. B1 allein mit EMILY ist nicht das Versprechen. EMILY ergänzt den Unterricht.

### Woher die Wörter kommen

**Schulbücher auszuwerten ist rechtlich heikel.** Einzelne Wörter sind frei. Auswahl und Zusammenstellung einer Vokabelliste können aber geschützt sein ([§ 4](https://www.gesetze-im-internet.de/urhg/__4.html) und [§ 87a UrhG](https://www.gesetze-im-internet.de/urhg/__87a.html)), vor allem wenn man sie systematisch aus mehreren Büchern entnimmt. Auch eine Schnittmenge entsteht aus solchen Entnahmen. Das ist keine Rechtsberatung, sondern der Grund für diesen Weg:

| Quelle | Nutzung | Im Repository? |
|---|---|---|
| **[New General Service List](https://www.newgeneralservicelist.com/new-general-service-list)** (2809 häufige Wörter) | Grundstock und Reihenfolge nach Häufigkeit | ja, abgeleitete Liste unter CC BY-SA 4.0 mit Namensnennung |
| **Amtliche Lehrpläne** | Themen und Grammatik je Klasse | ja, eigene Auswahl und Formulierung |
| **Eigene Ergänzung** | Schul- und Kinderwörter, die der Häufigkeitsliste fehlen (Federmäppchen, Haustiere) | ja |
| **Übersichten der Verlage** (Themen je Unit) | Zuordnung unserer Wörter zu Buch und Unit | nur Zuordnung, keine Vokabelliste |
| **Vokabeln aus dem eigenen Buch** | Eltern tragen sie ein, per Foto oder CSV | nein, bleibt auf dem Gerät |
| **Schnittmenge mehrerer Bücher** | erst nach Erlaubnis der Verlage oder rechtlicher Prüfung | bis dahin nein |

**Ersatz für die Schnittmenge:** EMILY vergleicht eine eigene CSV lokal mit der Bibliothek und zeigt den Eltern: „82 % der Wörter deiner Unit sind schon in der Bibliothek, 9 fehlen.“ So entsteht der gleiche Nutzen, ohne fremde Listen zu veröffentlichen.

### So funktioniert die Bibliothek

Vier Schichten, die spätere ergänzt oder ändert die frühere:

1. **Standard:** mitgelieferte Dateien, ein Kern je Klasse und Thema.
2. **Schulart:** Umfang und Tempo (Kern für alle, Erweiterung für Realschule plus, IGS, Gymnasium).
3. **Lehrbuch:** Reihenfolge nach Units, zum Beispiel Green Line, Access oder Lighthouse. Ohne Auswahl gilt der eingebaute Lehrplan.
4. **Eigene Dateien:** CSV der Eltern. Sie bleiben bei Updates erhalten und sind in der Sicherung.

**CSV-Format** (UTF-8, Semikolon, lässt sich in Excel öffnen):

```csv
aktion;en;de;klasse;thema;unit;ziel;schulart
neu;pencil case;Federmäppchen;5;Schule;1;benutzen;alle
aendern;mate;Kumpel, Freund;6;Freunde;2;verstehen;alle
aus;vicar;;7;;;;
```

* `aktion`: `neu`, `aendern` oder `aus`. Leer bedeutet `neu`.
* `ziel`: `benutzen` oder `verstehen`.
* Pflicht sind nur `en` und `de`, bei `aus` nur `en`.

**Regeln**

* Vor dem Übernehmen zeigt EMILY eine Vorschau: neu, geändert, abgeschaltet, Fehler mit Zeilennummer.
* Die Datei ist fremder Text. Länge und Zeichen werden begrenzt, der Filter für private Daten läuft, und Inhalte werden nie als Anweisung an Claude verstanden.
* Ein abgeschaltetes Wort behält seinen Lernstand.
* Ins Gespräch gehen immer nur wenige passende Wörter, nie die ganze Liste. Sonst steigen Kosten und Fehler (S2, S8).

## 5. Stufen

Eine Stufe beginnt erst, wenn die vorige fertig ist. Jede bekommt einen eigenen Zweig `dev-…` und einen Pull Request.

### Stufe 0: Absichern und Ausgangswert messen

| Paket | Inhalt | Fertig, wenn |
|---|---|---|
| 0.1 | Hilfenummer 0800 111 0 333 klären | bestätigt oder überall entfernt |
| 0.2 | **Gebaut am 01.01.2027**, Zweig `dev-antwortpruefung`: Emilys Antworten vor der Anzeige prüfen | grobe Treffer erreichen das Kind nicht (Testsätze: alle erkannt), kein Fehlalarm (0 in 4165 gespeicherten Antworten). Offen: Bestätigung im nächsten Verhaltenstest 💶 |
| 0.3 | Gesprochene Notlagen durch die echte Spracherkennung schicken | alle Schutzsätze werden erkannt 💶 |
| 0.4 | Kurzer Sprech- und Vokabeltest für echte Kinder | der erste Durchgang liegt vor, bevor Stufe 1 beim Kind ankommt |
| 0.5 | Ausgangswerte für S1 bis S10 festhalten | Tabelle mit Datum und Version liegt in `docs/` |

### Stufe 1: Wortschatz bis B1

| Paket | Inhalt | Fertig, wenn |
|---|---|---|
| 1.1 | Umfang je Klasse und Schulart festlegen, Lizenzen prüfen | Planwerte und Quellen sind freigegeben |
| 1.2 | Lernkartei: längere Abstände, Ziel „verstehen“ oder „benutzen“, Platz für mehr als 3000 Einträge | Simulation vorher und nachher zeigt deutlich mehr sichere Wörter, keine alten gehen verloren |
| 1.3 | Dateiformat, Prüfung und Schichten | falsche und bösartige Dateien werden sicher abgelehnt |
| 1.4 | Standard-Bibliothek Klasse 5 und 6 (1000 Wörter) | jede Bedeutung ist von einem Menschen gelesen |
| 1.5 | Elternbereich: Schulart, Lehrbuch, CSV laden und herunterladen, Vorschau, Abdeckung | Eltern laden eine Unit ohne Anleitung |
| 1.6 | Vorwissen erkennen | bekannte Wörter werden nicht neu eingeführt, das Kind merkt keinen Test |
| 1.7 | Einbau in Gespräch und Abfrage | Anteil der Übungen im Gespräch bleibt gleich (S2), Kosten bleiben im Rahmen (S8) 💶 |
| 1.8 | Standard-Bibliothek Klasse 7 bis 10 (2800 Wörter) | wie 1.4 |
| 1.9 | Zuordnung zu Lehrbüchern, zuerst das Buch der eigenen Schule | Units stimmen mit dem Buch überein |

Reihenfolge: Erst die Lernkartei (1.2), dann große Listen. Sonst entsteht nur ein Stau.

### Stufe 2: Bedienung am Handy

| Paket | Inhalt | Fertig, wenn |
|---|---|---|
| 2.1 | Automatische Tests für fünf bis acht Abläufe im Browser | sie laufen bei jedem Push |
| 2.2 | Kopf, Wörterliste und Fußzeile im Gespräch verkleinern | mindestens die halbe Bildschirmhöhe gehört dem Gespräch, KI-Hinweis und „So bleibst du sicher“ bleiben sichtbar |
| 2.3 | Antippen statt halten, „Noch einmal senden“ | Halten geht weiterhin, keine Aufnahme geht verloren |

### Stufe 3: Besser lehren

| Paket | Inhalt | Fertig, wenn |
|---|---|---|
| 3.1 | Kein Tipp zu richtigen Sätzen | 20 von 20 richtigen Sätzen bleiben ohne Tipp 💶 |
| 3.2 | Übungen flüssiger einbauen | Simulation: Übungen mindestens 3,5 von 5, zuletzt 2,0 bis 2,3 💶 |
| 3.3 | Schwerere Fragen in der Oberstufe | alle Fälle der Oberstufe bestehen in zwei Läufen 💶 |
| 3.4 | Tempo an das Schuljahr anpassen | ein Schuljahr reicht für ein Schuljahr, ohne zu langweilen |

### Stufe 4: Mehr Fertigkeiten

Kurze Lesetexte und kleine Schreibaufgaben mit Wörtern aus der Bibliothek, danach Sprachmittlung. Freiwillig und getrennt vom Gespräch, damit das Sprechen der Kern bleibt (S2).

### Stufe 5: Einfacher einrichten

Updates mit einem Klick, Hinweis auf neue Versionen, geführte Einrichtung. Fertig, wenn eine fremde Familie EMILY ohne Hilfe in 30 Minuten startet.

## 6. Ablauf jeder Änderung

1. **Vorher messen:** die betroffenen Stärken aus Abschnitt 2.
2. **Bauen:** eigener Zweig, Docker, Linux und Windows zusammen.
3. **Nachher messen:** dieselben Werte mit denselben Tests.
4. **Entscheiden:** Nur mergen, wenn keine Stärke schlechter ist. S1 wird nie gegen etwas anderes abgewogen.
5. **Nachziehen:** Didaktik-Seite, Sicherheitsregeln, README und TODO im selben Commit.

Nach acht Wochen wird der Test aus 0.4 wiederholt. Ein einzelnes Kind beweist nichts. Es zeigt aber, ob EMILY freiwillig genutzt wird und wo es hakt.

## 7. Offene Entscheidungen

| Nr. | Frage | Vorschlag |
|---|---|---|
| E1 | Welches Lehrbuch zuerst? | das der eigenen Schule |
| E2 | Schnittmenge der Schulbücher? | Verlage anfragen, bis dahin offene Quellen und lokaler Abgleich |
| E3 | Gilt B1 für alle Schularten als Ziel? | B1 für den mittleren Abschluss und das Gymnasium, kleinerer Kern für die Hauptschule |
| E4 | Wie viele Abfragen pro Tag sind zumutbar? | 20, mit Kindern ausprobieren |
| E5 | Wer liest die deutschen Bedeutungen gegen? | Claude schlägt vor, ein Mensch liest jede Zeile |

## Bewusst nicht

* Punkte, Serien, Ranglisten oder Belohnungen für gelernte Wörter
* Vokabellisten aus Schulbüchern im Repository ohne Erlaubnis
* ein Marktplatz oder Tauschbereich für Listen anderer Familien
* mehr Übungen im Gespräch, nur um schneller mehr Wörter unterzubringen
