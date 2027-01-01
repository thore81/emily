# Prüfbericht EMILY, 31.12.2026

Geprüfter Stand: `5201b49`, Zweig `dev-mitschrift`. Nur geprüft, nichts geändert. Keine Aufrufe der Claude-API.

## 1. Der strukturierte Prüfauftrag

> **Rolle:** Du prüfst EMILY unabhängig, als Fachperson für Fremdsprachendidaktik, Bedienbarkeit und Softwarequalität.
>
> **Ziel:** Feststellen, ob Konzept und Umsetzung zusammenpassen, was fehlt und was zuerst verbessert werden sollte.
>
> **Rahmen:** Nur prüfen, nichts ändern. Keine API-Kosten. Der Test mit echter Stimme und echtem Modell folgt morgen. Kinderschutz und Grundwerte werden nicht zur Disposition gestellt.
>
> **Prüffelder und Fragen**
> 1. *Gesamtkonzept:* Passen Ziel, Zielgruppe, Methoden und Grenzen zusammen? Verspricht EMILY mehr, als es kann?
> 2. *Lernkonzept und Didaktik:* Tut der Code, was die Didaktik-Seite sagt? Reichen Umfang und Tempo für das genannte Ziel?
> 3. *Konsolidierung:* Was ist doppelt, widersprüchlich, veraltet oder unbenutzt?
> 4. *Bedienung:* Finden Kind und Eltern ohne Erklärung zum Ziel, auch am Handy?
> 5. *Professionelle Umsetzung:* messbare Gütekriterien (Tabelle in Abschnitt 3).
>
> **Vorgehen je Feld:** Kriterium festlegen, messen oder am Code belegen, bewerten (erfüllt, teilweise, nicht erfüllt), Gegenprobe bei schweren Befunden.
>
> **Ergebnis:** Befunde nach Wirkung auf das Kind sortiert, jeder mit Beleg und Vorschlag. Dazu, was nicht geprüft wurde.

## 2. Ergebnis in Kürze

- **Technik, Sicherheit und Kinderschutz-Konzept sind solide.**
- **Die größte Schwäche liegt in der Lernsteuerung:** Wiederholungen verdrängen den Stoff des aktuellen Bausteins, und trotzdem gilt der Baustein danach als geschafft.
- **Am Handy ist zu wenig vom Gespräch zu sehen.**
- **Das Ziel „Niveau der Schulform“ ist zu groß formuliert** für den Wortschatz und die Fertigkeiten, die EMILY übt.

## 3. Gütekriterien

| Kriterium | Maßstab | Gemessen | Bewertung |
|---|---|---|---|
| Automatische Tests | alle grün | 448 von 448 | erfüllt |
| Zeilenabdeckung Python | mindestens 80 % | 94 % (6886 von 7337 Zeilen) | erfüllt |
| Tests für JavaScript | vorhanden | keine Ausführungstests und keine Codeprüfung für 3651 Zeilen | nicht erfüllt |
| Stil und Typen | Ruff und mypy ohne Fehler | 0 Fehler (im strengen Modus von mypy 437 Hinweise) | erfüllt |
| Komplexität | höchstens 10 je Funktion | 13 Funktionen darüber, höchster Wert 30 (`frage_emily`), dann 26 (`parse_reply`) | teilweise |
| Bekannte Sicherheitslücken in Paketen | keine | 58 Pakete bei OSV abgefragt, 0 Treffer | erfüllt |
| Sicherheitsheader | strenge CSP, kein Einbetten | vorhanden, nur eigene Skripte und Stile | erfüllt |
| Container | ohne Root, schreibgeschützt, ohne Rechte | erfüllt, mit Zustandsprüfung | erfüllt |
| Kontrast (WCAG 2.2 AA) | mindestens 4,5 zu 1 | ein Verstoß: „Abmelden“ mit 4,22 | teilweise |
| Name für jedes Bedienelement | alle | alle geprüften Ansichten in Ordnung | erfüllt |
| Zielgröße (WCAG 2.2 AA) | mindestens 24 × 24 Pixel | kurze antippbare Wörter teils 21 breit, Aufklapper „Welches Claude-Modell passt?“ 22 hoch | teilweise |
| Bequeme Größe für Kinder | etwa 44 Pixel | „Zur Karte“, „Untertitel“, „Eltern“ 34, „Nochmal hören“ 30 | teilweise |
| Kein Querrollen am Handy | 0 Pixel | 0 in allen geprüften Ansichten | erfüllt |
| Lesbarkeit der Kinderseite „So bleibst du sicher“ | LIX unter 30 | 24 | erfüllt |
| Wirkung auf echte Kinder | gemessen | nur simuliert | nicht erfüllt |

## 4. Befunde

### Hoch

**H1. Der aktuelle Baustein wird im Gespräch kaum geübt.**
- Beleg: `uebungsziel` in `app/emily/dienste/gespraech.py` nimmt neuen Lehrplanstoff erst, wenn weder ein Wort noch ein Grammatikthema fällig ist.
- Simulation mit den echten Speichern und der echten Auswahl, 12 Läufe mit verschiedenen Annahmen: Nur 2 bis 16 % der Übungen betrafen den aktuellen Baustein. In Klasse 5 wurden 3 bis 20 von 164 Lehrplanwörtern im Gespräch geübt.
- Die Themen des Bausteins kommen im Gespräch trotzdem vor, und die Vokabel-Abfrage fragt seine Wörter ab. Betroffen sind die Übungen im Gespräch.
- Vorschlag: feste Mischung, zum Beispiel jede zweite Übung aus dem aktuellen Baustein.

**H2. Ein Baustein gilt als geschafft, ohne dass er geprüft wurde.**
- Beleg: `LehrplanStore.uebung` in `app/emily/lehrplan.py` zählt jede Übung für den aktuellen Baustein, auch die Wiederholung eines alten Wortes. In der Simulation hatten 7 bis 21 von 23 Bausteinen keine einzige eigene Übung.
- Nach einer Festigungssitzung geht es in jedem Fall weiter. Die Überschrift „Weiter erst, wenn es sitzt“ auf der Didaktik-Seite stimmt so nicht.
- Vorschlag: Nur Übungen mit Stoff des Bausteins zählen und den Text der Didaktik-Seite angleichen.

**H3. Wörter, die sitzen, bremsen neue Wörter aus.**
- Beleg: Der größte Abstand ist 16 Tage (`WIEDERHOL_ABSTAND` in `app/emily/store.py`). Gefestigte Wörter werden deshalb immer wieder fällig und zählen als „wartend“. Ab 24 wartenden Wörtern nimmt EMILY aus dem Gespräch keine neuen mehr auf.
- Simulation: Außer im Lauf ganz ohne neue Gesprächswörter und ohne Abfrage war an 58 bis 92 % der Übungstage Schluss mit neuen Wörtern. In den sechs Läufen über 200 Tage waren die wartenden Wörter ab Tag 100 fast alle schon gefestigt.
- Forschung: Für Behalten über ein Jahr lag der beste Abstand bei etwa 5 bis 10 % der Zeit, also etwa 18 bis 36 Tagen ([Cepeda u. a. 2008](https://pubmed.ncbi.nlm.nih.gov/19076480/)).
- Vorschlag: weitere Fächer mit etwa 35 und 70 Tagen; gefestigte Wörter bei der Bremse nicht mitzählen.

**H4. Am Handy bleibt kaum Platz für das Gespräch.**
- Gemessene Höhe des Gesprächsbereichs: 99 von 667 Pixeln bei 375 Pixeln Breite, 16 von 568 bei 320 Pixeln Breite. Selbst Emilys erste Nachricht ist abgeschnitten.
- Ursachen: Kopf (153), Sprechtaste (88), leere Wörterliste (82) und Fußzeile bleiben immer stehen.
- Vorschlag: Am Handy den Kopf auf eine Zeile kürzen, die Wörterliste einklappen und die Fußzeile im Gespräch ausblenden. Der Hinweis auf die KI und der Weg zu „So bleibst du sicher“ müssen sichtbar bleiben.

**H5. Eine Hilfenummer für Kinder ist nicht bestätigt.**
- „0800 111 0 333“ steht im Prompt, auf zwei Seiten und in der README. In den gefundenen offiziellen Quellen steht für Kinder nur 116 111 ([Bundesministerium](https://www.bmbfsfj.bund.de/resource/blob/202288/743f813975cea52ddb9330ad5bd7e1e0/nummer-gegen-kummer-materialien-schulbox-flyer-kinder-und-jugendtelefon-data.pdf)). Der Punkt steht schon in der TODO.
- Vorschlag: kurz anrufen. Gilt sie nicht mehr, überall nur 116 111 nennen.

### Mittel

**M1. Das Ziel ist größer als der Umfang.**
- Der Lehrplan enthält 569 verschiedene Wörter für Klasse 5 bis 13, davon 164 in Klasse 5. Als Richtwert gelten für B1 etwa 2750 bis 3250 und für B2 3250 bis 3750 bekannte Wörter ([Milton und Alexiou](https://www.enl.auth.gr/gala/14th/Papers/English%20papers/Milton&Alexiou.pdf)). Dazu kommen Schulstoff und Wörter aus Gesprächen, aber H3 bremst diese.
- Die Bildungsstandards umfassen auch Lesen, Schreiben und Sprachmittlung ([Berliner Rahmenlehrplan](https://berlin.de/sen/bildung/unterricht/faecher-rahmenlehrplaene/rahmenlehrplaene/klasse-1-10/moderne-fremdsprachen-teil-c.pdf)). EMILY übt vor allem Hören und Sprechen.
- Vorschlag: Ziel ehrlicher fassen: „mündliches Englisch passend zur Schulform, ergänzend zum Unterricht“. Den Schulstoff als Hauptquelle für Wörter stärker herausstellen.

**M2. Der Lehrplan ist sehr schnell durch.**
- Klasse 5 besteht aus 30 Sitzungen, mit Festigung und Rückblick in der Simulation 38 bis 44. Bei zwei Einheiten an fünf Tagen pro Woche sind das vier Wochen für ein Schuljahr. Danach folgt höchstens noch die nächste Klasse, dann wiederholt sich alles als Extratour.
- Vorschlag: zusammen mit H1 und H2 lösen, denn echte Beherrschung bremst von selbst.

**M3. Ein Teil des Lehrplans wird nie als neue Übung angeboten.**
- Beleg: `heute_dran` in `app/emily/lehrplan.py` gibt nur die ersten 8 Wörter und 2 Grammatikthemen weiter. Betroffen sind 52 von 164 Wörtern und 6 von 33 Grammatikthemen in Klasse 5, insgesamt 150 Wörter.
- Vorschlag: die Wörter je Sitzung weiterrücken lassen.

**M4. Zwei Minuten gedrückt halten ist anstrengend.**
- Lange Antworten sind ab B1 gewollt, die Taste muss aber die ganze Zeit gehalten werden. Unter der Taste steht am Handy „oder die Leertaste gedrückt halten“, obwohl es dort keine gibt.
- Vorschlag: einmal antippen zum Starten, noch einmal zum Senden; Halten bleibt möglich.

**M5. Die Browser-Oberfläche hat keine automatischen Tests.**
- Alle Abläufe im Browser werden nur von Hand geprüft. Fehler dort fallen erst beim Benutzen auf.
- Vorschlag: ESLint und fünf bis acht Abläufe mit Playwright in GitHub Actions.

**M6. Wörter lassen sich an zwei Stellen eintragen,** unter „Wörter“ und unter „Schulstoff“, mit verschiedener Wirkung. Steht schon in der TODO. Vorschlag: eine Eingabe mit der Auswahl „Schulstoff“ oder „Vokabelbuch“.

### Niedrig (Konsolidierung)

- **Widerspruch im Prompt:** Abschnitt 10 nennt für den Aufstieg drei Sitzungen, der Code (`neue_stufe`) und die Didaktik-Seite zwei. Es wirkt nur, wenn die getrennte Einschätzung ausfällt.
- **70 %-Regel:** „Teilweise richtig“ zählt im Code halb. Das steht nicht auf der Didaktik-Seite.
- **Veraltete Messwerte in der README:** Verhaltenstest mit 73 Fällen und Version 0.10.0, inzwischen 78 Fälle.
- **README sehr lang:** rund 14 700 Wörter in einer Datei. Vorschlag: Einstieg kurz halten, Betrieb, Jetson und Elternhandbuch nach `docs/`.
- **Drei Texte zum selben Thema:** Schutzregeln stehen ausführlich in Prompt, Regelseite und README. In der README reicht ein Verweis.
- **Unbenutzt:** `buch_dran` in `store.py` (nur noch in Tests). Sonst fand die Suche keinen toten Code in Python, JavaScript und CSS.
- **Große Dateien:** `app.js` mit 1951 und `eltern.js` mit 1700 Zeilen. Aufteilen erst, wenn es Tests gibt (M5).
- **Alte Ergebnisdateien** im Projektordner (`eval*`, `sim-*`, `eltern-pruefung*`, zusammen 2 MB). Sie sind nicht im Repository und stören nur die Übersicht.

## 5. Was gut ist

- Der Schutz ist mehrfach abgesichert: Vorfilter, Regeln im Prompt, fester Notfalltext, vorsichtiger Modus bis zum Ende der Sitzung.
- Keine Punkte, Serien oder Bindungstricks, und das durchgehend umgesetzt.
- Abrufen, gemischtes Üben, dosierte Korrektur und Üben mit eigenen Sätzen sind im Code nachweisbar.
- Der Start ist kurz: Ein Tipp auf „Startpunkt“, dann spricht Emily. Das Ende stellt eine klare Frage mit drei Möglichkeiten.
- Die Didaktik-Seite nennt ihre Quellen und ihre Grenzen offen.
- Eltern- und Kinderdaten sind sauber getrennt, Protokolle enthalten keine Inhalte.

## 6. Vorschlag für die Reihenfolge

1. **Lernsteuerung:** H1, H2, H3 und M3 zusammen, eigener Zweig, mit der Simulation vorher und nachher verglichen. Didaktik-Seite im selben Commit.
2. **Handy-Ansicht:** H4 und M4.
3. **Hilfenummer:** H5, sobald geklärt.
4. **Ziel und Texte:** M1 und die Punkte zur Konsolidierung.
5. **Browser-Tests:** M5, danach erst große Umbauten an der Oberfläche.

## 7. Grenzen dieser Prüfung

- Nicht geprüft: echtes Modell, echte Stimme, echte Kinder, Vorleseprogramme, Safari und echte Handys (nur simulierte Bildschirmgrößen).
- Kinderschutz wurde am Konzept und Code gelesen, nicht erneut mit dem Modell getestet. Der volle Verhaltenstest steht noch aus.
- Die Simulation nutzt den echten Code für Auswahl, Speicher und Lehrplan, aber ein vereinfachtes Kind: feste Trefferquoten, drei Übungen je Sitzung, falsche Wörter kommen erst in der nächsten Sitzung wieder, keine Grammatikfehler aus stillen Korrekturen, kein eingetragener Schulstoff. Die Richtung ist über alle Läufe gleich, die genauen Zahlen sind Schätzwerte.
- Die Zeilenabdeckung ist mit einem einfachen eigenen Messgerät bestimmt, nicht mit coverage.py.
- Die Fachquellen wurden über Suchergebnisse gelesen, nicht im Volltext.
