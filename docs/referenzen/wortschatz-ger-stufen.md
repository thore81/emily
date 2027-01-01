# Wortschatz nach GER-Stufen: Quellen und Regeln

Stand: 01.01.2027. Hier steht, woher die Wörter der Niveau-Listen A1 bis C2 kommen und welche Regeln gelten. Der Plan dazu steht in der [ROADMAP.md](../../ROADMAP.md), Abschnitt 4.

Im Repository liegt keine Wortliste aus diesen Quellen.

## 1. Oxford 3000 und 5000: nur als Verweis

Seite: [Oxford 3000 und Oxford 5000](https://www.oxfordlearnersdictionaries.com/about/wordlists/oxford3000-5000), Oxford University Press.

* Lernempfehlung: die wichtigsten Wörter für Englischlernende, ausgewählt nach Häufigkeit im Oxford English Corpus und Nutzen für Lernende.
* Oxford 3000: Stufen A1 bis B2. Oxford 5000: dazu 2000 weitere Wörter für B2 und C1.
* C2 ist keine eigene Stufe.
* Die Stufe hängt von der Wortart ab: „book“ ist als Substantiv A1, als Verb A2.

Diese Angaben stammen vom Benutzer und wurden nicht noch einmal auf der Seite geprüft.

**EMILY speichert keine Oxford-Wortliste**, auch nicht aus Drittquellen wie dem R-Paket `word.lists`. Oxford ist nur ein Link zum Nachlesen.

## 2. Datenquellen für die Niveau-Listen

Beide liegen im Repository [openlanguageprofiles/olp-en-cefrj](https://github.com/openlanguageprofiles/olp-en-cefrj). Die Lizenzangaben wurden am 01.01.2027 gelesen.

| | CEFR-J Vocabulary Profile | Octanove Vocabulary Profile |
|---|---|---|
| Stufen | A1 bis B2 | C1 und C2 |
| Version | 1.5 | 1.0 |
| Datei | `cefrj-vocabulary-profile-1.5.csv` | `octanove-vocabulary-profile-c1c2-1.0.csv` |
| Rechte | Copyright Tono Laboratory, TUFS | CC BY-SA 4.0 |
| Nutzung | kostenlos, auch kommerziell, mit Quellenangabe | auch kommerziell, mit Namensnennung |
| Ändern | erlaubt, mit Quellenangabe | erlaubt, Ergebnis wieder unter CC BY-SA 4.0 |
| Weitergeben der Datei | **nicht geregelt** | erlaubt |

**Quellenangaben**

* CEFR-J: „The CEFR-J Wordlist Version 1.5. Compiled by Yukio Tono, Tokyo University of Foreign Studies. Retrieved from http://www.cefr-j.org/download.html on“ und das Datum des Abrufs.
* Octanove: Octanove Vocabulary Profile C1/C2 (ver 1.0), Octanove Labs, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).

**Zu beachten**

* Das Repository hat keine eigene Lizenzdatei, die Angaben stehen in der README und auf der [Seite von CEFR-J](https://www.cefr-j.org/download_eng.html).
* Weil das Weitergeben der CEFR-J-Datei nicht geregelt ist, lädt jede Installation die Dateien selbst von der Quelle. EMILY verteilt sie nicht.
* CEFR-J bietet selbst schon Version 1.6 an (24.03.2020).
* CEFR-J beruht auf Englisch-Schulbüchern aus China, Taiwan und Korea. Die Stufen müssen nicht zu deutschen Schulen passen. Das ist gewollt: Die Schullisten decken die Schule ab, die Niveau-Listen gehen darüber hinaus.
* Manche Einträge nennen mehrere Schreibweisen („emphasize/emphasise“). In EMILY gilt die britische.
* Die Zahlen der Oxford-Listen gelten nicht für diese Quellen. Die Einträge je Stufe werden nach dem Laden gezählt.

## 3. Regeln

1. Schlüssel ist immer Wort plus Wortart, nie das Wort allein. Groß- und Kleinschreibung zählt (`March`, `march`).
2. Wörter und Stufen werden nie aus Modellwissen ergänzt. Fehlt ein Eintrag, gilt er als „nicht eingestuft“.
3. Die Listen sind ein Kernwortschatz, keine Obergrenze. Ein fehlendes Wort ist weder falsch noch automatisch C2. Alle Einträge der Quellen bleiben drin, die Eltern streichen. Was der Filter für ungeeignet hält, ist gesperrt, bis die Eltern es freigeben.
4. Jeder Eintrag steht nur in seiner niedrigsten Stufe. Eine höhere Stufe umfasst die unteren.
5. Jede Quelle bleibt in einer eigenen Datei, mit Version und Lizenz.
6. Britische und amerikanische Fassung werden nicht gemischt. Es gilt die britische.

## 4. Dateiformat

CSV, UTF-8, Semikolon. Dateien aus Excel (Windows-Zeichensatz, auch mit Komma oder Tabulator) werden erkannt.

```csv
aktion;wort;wortart;stufe;de;thema
neu;pencil case;noun;A1;Federmäppchen;Schule
aendern;mate;noun;;Kumpel, Freund;
aus;vicar;noun;;;
```

| Spalte | Inhalt |
|---|---|
| `aktion` | `neu`, `aendern` oder `aus`. Leer bedeutet `neu` |
| `wort` | englisches Wort oder Wendung, Pflicht, höchstens 60 Zeichen |
| `wortart` | `noun`, `verb`, `adjective`, `adverb`, `pronoun`, `determiner`, `preposition`, `conjunction`, `number`, `interjection`, `phrase` oder `unbestimmt`. Deutsche Namen gehen auch |
| `stufe` | `A1` bis `C2`. Leer bedeutet „nicht eingestuft“, bei einem bekannten Wort bleibt die Stufe |
| `de` | deutsche Bedeutung, höchstens 60 Zeichen. Ohne sie ist das Wort nicht aktiv |
| `thema` | frei, höchstens 60 Zeichen |

Fehlt die Wortart, nimmt EMILY die des bekannten Eintrags. Gibt es mehrere, ist die Zeile ein Fehler. Gibt es keinen, gilt `unbestimmt`.

Die Quelle steht nicht in der Datei: EMILY merkt sie sich je Schicht.
