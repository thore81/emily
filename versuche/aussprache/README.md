# Machbarkeitstest: Klingt das Wort richtig?

Der Test klärt, ob eine lokale Lauterkennung deutsch gelesene Wörter erkennt, ohne gute Aussprache zu bemängeln. Das Lautmodell (`stt/laute.py`) und die Wortliste (`app/emily/aussprache_woerter.json`) sind dieselben, die EMILY probeweise benutzt (Einstellung `STT_LAUTE`).

**Ziel der Übung:** Das Wort soll richtig klingen, nicht perfekt sein. Ein deutscher Akzent ist in Ordnung. Feinheiten wie west/vest zählen nicht.

**Bestanden, wenn** höchstens 1 von 20 guten Aussprachen bemängelt wird (auch mit Akzent) und trotzdem genug deutsche Lesarten erkannt werden.

## Was geprüft wird

* 20 Wörter, die Kinder gern deutsch lesen: „knife“ mit k, „island“ mit s, „liked“ mit zwei Silben.
* Jede Aufnahme wird mit der richtigen Aussprache und mit der deutschen Lesart verglichen. Formen mit Akzent gelten als richtig.
* Verglichen werden fünf Wege: EMILY heute (Whisper mit dem Wort als Hinweis), nur Laute, Laute mit Nullpunkt je Wort, Laute mit veränderten Aufnahmen, Laute mit Whisper.
* Die Betonung („HOtel“ statt „hoTEL“) wird nicht geprüft.

## Ablauf

Alle Befehle im Projektordner.

**1. Aufnehmen** (braucht keine weiteren Pakete), dann <http://localhost:8766> öffnen:

```powershell
.venv\Scripts\python versuche\aussprache\aufnehmen.py
```

* **Erwachsene:** 90 Aufnahmen. Die Seite sagt, wie das Wort klingen soll: richtig, deutsch gelesen oder mit Akzent.
* **Kinder:** 40 Aufnahmen. Sie lesen die Wörter einfach vor, ohne sie vorher zu hören. Das zeigt echte Fehler und zählt am meisten.
* Kürzel statt Namen: `E1` für Erwachsene, `K1` für Kinder. Pausen sind jederzeit möglich, der Stand bleibt erhalten.
* Nach jeder Aufnahme entscheidet ein Erwachsener nach dem Klang: richtig, Akzent, deutsch gelesen oder anders falsch.
* Den Rauschfilter einmal an und einmal aus testen, wenn die Geduld reicht. „An“ ist wichtiger, so nimmt EMILY auf.
* Am besten mindestens drei Personen, darunter ein Kind.

**2. Pakete und Modelle holen** (einmalig, 0,8 GB Modelle):

```powershell
py -3 -m venv versuche\aussprache\.venv
```

```powershell
versuche\aussprache\.venv\Scripts\python -m pip install -r versuche\aussprache\requirements.txt
```

```powershell
versuche\aussprache\.venv\Scripts\python versuche\aussprache\messen.py laden
```

**3. Messen und auswerten.** Das Messen dauert etwa 10 s pro Aufnahme, also rund 15 Minuten für eine Person. Es darf unterbrochen werden, und schon Gemessenes wird nicht wiederholt.

```powershell
versuche\aussprache\.venv\Scripts\python versuche\aussprache\messen.py
```

```powershell
versuche\aussprache\.venv\Scripts\python versuche\aussprache\auswerten.py
```

## Daten

* Aufnahmen und Ergebnisse liegen in `data/aussprache/runde2/`, die Modelle in `data/aussprache/modelle/`. Der Ordner `data` ist von Git ausgeschlossen.
* Nichts verlässt den Computer.
* Aufnahmen einer Person löschen: ihren Ordner in `data/aussprache/runde2/aufnahmen/` löschen, danach neu messen. Nach dem Test alles löschen.

## Grenzen

* Es wird nur die deutsche Lesart erkannt, die in der Wortliste steht. Was bei anderen Fehlern passiert, zeigt die Spalte „anders Falsches“.
* Die Grenzwerte werden immer ohne die Person bestimmt, die gerade geprüft wird. Mit nur einer Person sagt der Test wenig über andere Stimmen.
* Gemessen wird das kleinere Modell (int8). Das volle Modell (1,26 GB) lässt sich mit `LAUT_DATEI=onnx/model.onnx` vergleichen.

## Ergebnis Runde 2 (28.12.2026, eine erwachsene Person, 90 Aufnahmen)

| Weg | Gutes bemängelt | deutsche Lesart erkannt |
|---|---|---|
| EMILY ohne Lautprüfung | 5 von 50 | 11 von 40 |
| nur Laute | 3 von 50 | 28 von 40 |
| so eingebaut (Tipp nur, wenn es deutlich ist) | 2 von 50 | 22 von 40 |

* Die Grenzwerte für den Einbau stammen aus denselben Aufnahmen. Mit neuen Stimmen kann das Ergebnis schlechter sein.
* Andere Wörter lösen kaum Tipps aus: Jede Aufnahme gegen die 19 anderen Wörter geprüft ergab 6 Tipps in 1710 Vergleichen.
* Schwach sind „climb“, „write“ und „fruit“ (deutsche Lesart kaum erkannt) und „cupboard“ (Gutes bemängelt).
* Kinderstimmen fehlen noch.

## Automatische Lesarten (28.12.2026, probeweise eingebaut)

Statt einer Liste von Hand erzeugt `app/emily/lesarten.py` die deutsche Lesart aus der Schreibweise. Weil Kinder oft nur eine Stelle deutsch lesen („K-neif“), zählt auch jede einzelne Abweichung.

Dieselben 90 Aufnahmen, dieselben Grenzwerte (`automatik.py`):

| Lesarten | Gutes bemängelt | deutsche Lesart erkannt |
|---|---|---|
| von Hand | 2 von 50 | 22 von 40 |
| automatisch, mit einzelnen Abweichungen | 1 von 50 | 20 von 40 |
| automatisch, nur ganz deutsch gelesen | 1 von 50 | 18 von 40 |
| espeak-ng mit deutscher Stimme | 1 von 50 | 12 von 40 |

Jede Aufnahme gegen die 19 anderen Testwörter geprüft: 29 Tipps und 17-mal „Klingt gut!“ in 1710 Vergleichen.

93 andere Wörter, einmalig von EMILYs eigenen Stimmen gesprochen: 74 haben eine deutsche Lesart. Gut gesprochen, mit und ohne Akzent, gab es 0 falsche Tipps in 148 Fällen. Deutsch gelesen kamen 30 Tipps in 74 Fällen. „council“ war nicht darunter.

* Künstliche Stimmen sind nur ein grober Anhalt: Sie sprechen genau die Laute, mit denen verglichen wird.
* Die Regeln entstanden mit Blick auf die 20 Testwörter. Mit neuen Aufnahmen kann das Ergebnis schlechter sein.

## Runde 1 (28.12.2026, verworfen)

Die erste Fassung prüfte einzelne Laute an Wortpaaren (think/sink, west/vest, dog/dock). Mit 90 Aufnahmen einer Person wurden 7 von 44 richtigen Wörtern bemängelt und 17 von 46 Fehlern erkannt. Solche Feinheiten sind für Kinder ab Klasse 5 auch nicht wichtig.

Lautmodell: [wav2vec2-lv-60-espeak-cv-ft](https://huggingface.co/facebook/wav2vec2-lv-60-espeak-cv-ft) (Apache 2.0), umgewandelt von der [ONNX Community](https://huggingface.co/onnx-community/wav2vec2-lv-60-espeak-cv-ft-ONNX).
