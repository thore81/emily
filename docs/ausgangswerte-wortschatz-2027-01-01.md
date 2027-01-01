# Ausgangswerte für den Wortschatz (01.01.2027)

Gemessen ohne Claude-API mit `app/evals/ausgangswerte.py`.

* **Vorher:** Stand v0.18.1.
* **Nachher:** Zweig `dev-wortschatz` mit den Paketen V3 bis V5.

## Lernkartei über sechs Schuljahre

Die Simulation nutzt das echte Lerngedächtnis und die echte Rundenauswahl der Vokabel-Abfrage. **Das Kind ist ein Modell, keine Messung an einem Kind.** Die Zahlen zeigen die Richtung, sie sind keine Vorhersage.

Annahmen: 200 Schultage im Jahr mit Ferienpausen, höchstens 3 neue Wörter am Tag, eine Runde mit 20 oder 40 Wörtern am Tag. Jeder Wert ist das Mittel aus zwei Läufen.

* **sitzt:** das Urteil der App (ab Fach 4)
* **abrufbar:** was das Modellkind am letzten Tag wirklich weiß
* **verloren:** Wörter, die die App vergessen hat, weil der Platz voll war

| Modellkind | Wörter am Tag | sitzt vorher | sitzt nachher | abrufbar vorher | abrufbar nachher | verloren vorher | verloren nachher |
|---|---|---|---|---|---|---|---|
| vergisst, lernt mittel | 20 | 343 | 426 | 341 | 348 | 0 | 0 |
| vergisst, lernt mittel | 40 | 687 | 843 | 662 | 705 | 0 | 0 |
| vergisst, lernt schnell | 20 | 690 | 1001 | 599 | 957 | 0 | 0 |
| vergisst, lernt schnell | 40 | 1260 | 1756 | 1078 | 1493 | 0 | 0 |
| feste Quote 75 / 85 % | 20 | 2277 | 2271 | – | – | 0 | 0 |
| feste Quote 75 / 85 % | 40 | 2988 | 3534 | – | – | 550 | 0 |
| feste Quote 85 / 92 % | 20 | 2956 | 2950 | – | – | 0 | 0 |
| feste Quote 85 / 92 % | 40 | 2989 | 3586 | – | – | 598 | 0 |

Was daraus folgt:

* Die Abstände von 150 und 300 Tagen schaffen Platz für neue Wörter. Am meisten hilft das Kindern, die schnell lernen.
* Keinem Modellkind schaden sie. Beim mittleren Kind mit 20 Wörtern am Tag ist der Gewinn klein (341 zu 348).
* Dort zeigt die App auch mehr sichere Wörter an, als das Kind wirklich weiß (426 zu 348). „Sitzt“ ist also eher zu freundlich.
* Es gehen keine Wörter mehr verloren. Vorher war bei 3000 Schluss, jetzt bei 12000.
* Mit festen Quoten und 20 Wörtern am Tag ändert sich nichts.
* Die Menge der Abfragen zählt am meisten: 40 statt 20 Wörter am Tag bringen fast doppelt so viel.
* A1 (bis 1500 Wörter) allein mit EMILY erreicht in diesem Modell höchstens das schnelle Kind mit 40 Wörtern am Tag. EMILY ergänzt den Unterricht.

## Gespräch

Ein Kind, das immer etwas erzählt, 15 Beiträge. Claude ist durch einen festen Satz ersetzt.

| Klasse | Schulwörter | Anteil der Übungen vorher | nachher | Zeichen je Anfrage vorher | nachher |
|---|---|---|---|---|---|
| 5 | 0 | 33 % | 33 % | 56590 | 56590 |
| 5 | 80 | 33 % | 33 % | 58821 | 58821 |
| 9 | 0 | 20 % | 20 % | 56823 | 56823 |
| 9 | 80 | 20 % | 20 % | 59052 | 59052 |

Ab 81 Schulwörtern sieht Emily nur die ersten 80, die noch nicht sitzen. Die Länge bleibt deshalb etwa gleich.

## Wörter im Lehrplan

| bis Klasse | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 |
|---|---|---|---|---|---|---|---|---|---|
| verschiedene Wörter | 164 | 245 | 316 | 373 | 422 | 467 | 514 | 541 | 569 |

## Nicht gemessen

* Kein Kind hat damit gelernt. Das prüft der Test mit Kindern (0.4).
* Kein Verhaltenstest mit der echten API: Prompt und Gesprächsregeln sind bis 80 Schulwörter Zeichen für Zeichen gleich geblieben.

## Wiederholen

Im Ordner `app`, dauert etwa eine Minute:

```powershell
..\.venv\Scripts\python evals/ausgangswerte.py > werte.json
```
