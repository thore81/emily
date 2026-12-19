# Großprojekt GP-1: Verteilter Betrieb und freie Wahl des KI-Anbieters

| | |
|---|---|
| **Status** | zurückgestellt, nicht begonnen |
| **Start** | nur, wenn der Benutzer es ausdrücklich sagt („Starte GP-1“) |
| **Geplant am** | 19.12.2026, auf dem Stand von v0.15.0 |
| **Überblick und Fortschritt** | `TODO.md`, Abschnitt „Großprojekt GP-1“ |
| **Gehört nicht dazu** | der Umzug auf den Jetson und der Test besserer Spracherkennung dort. Das ist ein eigener, kleiner Schritt in `TODO.md` („Als Nächstes“) |

Dieses Dokument ist der Plan für ein späteres Vorhaben. Es beschreibt **nicht**, wie EMILY heute arbeitet, und ist kein Auftrag, etwas zu bauen.

**Vor dem Start neu prüfen,** weil sich bis dahin vieles ändert:
- Ist-Zustand und Messwerte (4), auch die Erfahrungen mit dem Jetson und mit Ollama
- Prüfsumme des Systemprompts (2). Er darf sich bis zum Start im normalen Ablauf weiterentwickeln; GP-1 selbst ändert ihn nicht
- Regeln der Anbieter (12) und aktuelle Modelle
- Aufgaben in `TODO.md`, die mit **[GP-1]** markiert sind

Ist-Zustand und Messwerte sind am Code und an vorhandenen Testergebnissen nachgelesen, Anbieterregeln auf den offiziellen Seiten.

**Inhalt:** 1 Startprompt · 2 Auftrag und Grenzen · 3 Begriffe und Annahmen · 4 Ist-Zustand · 5 Kritische Befunde · 6 Zielbild · 7 Anforderungen · 8 Entscheidungen · 9 Methodik · 10 Arbeitsplan · 11 Teststrategie · 12 Regeln der Anbieter · 13 Risiken · 14 Arbeitsregeln · 15 Offene Angaben

---

## 1. Startprompt

Erst verwenden, wenn GP-1 beginnen soll. In einen neuen Chat im Projektordner kopieren:

```text
Starte GP-1. Lies zuerst docs/projekte/GP-1-verteilter-betrieb-und-ki-anbieter.md vollständig, danach CLAUDE.md und in TODO.md den
Abschnitt „Großprojekt GP-1“ sowie alle mit [GP-1] markierten Aufgaben.

Auftrag: EMILY soll sich frei auf Geräte verteilen lassen (App-Zentrale, Spracherkennung und Sprachausgabe, LLM), bedient
über den Browser auf jedem Endgerät, auch dem Handy. Das LLM kommt wahlweise von Anthropic, von OpenAI oder von einem
eigenen Server (Standard: Ollama, auch mit anderen Modellen). Alles muss unabhängig von der Plattform installierbar sein.

Unantastbar: Sicherheitsregeln, Grundwerte, didaktisches Konzept und der bestehende Systemprompt. Prompts sind nie über
die Weboberfläche änderbar. Ein Anbieter wird für Kinder erst freigeschaltet, wenn Verhaltenstest UND Regeln des
Anbieters erfüllt sind.

Arbeite nach Methodik und Arbeitsplan des Projektdokuments (Abschnitte 9 bis 11): ein Arbeitspaket nach dem anderen, nach jedem
Tor hältst du an und holst meine Freigabe. Keine Abkürzungen, aber auch kein Aufwand ohne Nutzen.

Beginne mit Arbeitspaket 1 (Anforderungen und Klärungen). Schreibe noch keinen Code:
1. Der Plan ist älter als der Code. Prüfe Ist-Zustand (4), kritische Befunde (5) und Prüfsumme (2) am aktuellen Stand
   und nenne Abweichungen. Aktualisiere danach das Projektdokument.
2. Prüfe die Anforderungen (7) auf Lücken und Widersprüche.
3. Lege mir die Entscheidungen vor, die du für Tor 1 brauchst (8), jeweils mit Empfehlung und Folgen. Höchstens vier
   auf einmal, die wichtigsten zuerst.

Antworte auf Deutsch, einfach und knapp. Committen, pushen, taggen und kostenpflichtige Läufe nur, wenn ich es sage.
```

---

## 2. Auftrag und Grenzen

**Auftrag des Benutzers**
- Alle Verteilungen müssen möglich sein: jede Aufgabe auf einer eigenen Maschine, zwei zusammen, oder alles auf einer.
- Das Frontend läuft auf dem Endgerät, zum Beispiel dem Handy.
- Das LLM lässt sich jederzeit auch aus dem Internet beziehen. Standardanbieter: Anthropic und OpenAI.
- Standard für ein eigenes LLM ist Ollama auf einem internen Server. Andere Modelle müssen möglich sein.
- Für jeden Standardanbieter liegt ein getesteter Systemprompt im Repository.
- Impressum und Infoseiten erfüllen die Regeln von Anthropic, OpenAI und Ollama.
- Die Installation ist unabhängig von der Plattform (NAS, VM, Gaming-PC, Jetson, Windows).

**Unantastbar**

| Was | Wie es abgesichert wird |
|---|---|
| Sicherheitsregeln und Grundwerte | gelten für jeden Anbieter gleich, kein Anbieter bekommt Ausnahmen |
| Didaktisches Konzept | unverändert; `didaktik.html` ändert sich nur, wenn es der Benutzer verlangt |
| Systemprompt `app/prompt/systemprompt.txt` | wird durch GP-1 nicht verändert. Prüfsumme bei v0.15.0 (SHA-256, Zeilenenden als LF), beim Start neu festhalten: `bf843e6543f06da35624ee0b50ce4a54c6422a7e975b8985e2e34990594b0be2` |
| Prompts nicht im Web änderbar | weder anzeigen noch bearbeiten, auch nicht für Eltern |
| Daten lokal, keine Bindungstricks, keine Punkte | wie in CLAUDE.md |

**Nicht Teil des Vorhabens:** native Handy-App, Dienste aus dem Browser installieren oder starten, Kleiderschrank-Pakete (zurückgestellt), Zugriff aus dem Internet auf die Installation.

---

## 3. Begriffe und Annahmen

Der Benutzer hat „Sprachmodell“ und „LLM“ als zwei Dinge genannt. Hier gilt:

| Begriff | Bedeutung |
|---|---|
| **Zentrale** | die App: Weboberfläche, Daten, PIN, Schutzregeln, Prompt, HTTPS |
| **Sprachdienste** | Spracherkennung (`stt`) und Sprachausgabe (`tts`), vom Benutzer „Sprachmodell“ genannt |
| **LLM** | das Modell, das Emilys Antworten schreibt (Claude, OpenAI, Ollama) |
| **Endgerät** | Browser auf Handy, Tablet oder PC |

**Annahmen, in Arbeitspaket 1 bestätigen lassen:**
- **A1:** „Frontend auf dem Handy“ heißt: Das Handy zeigt die Seite im Browser. Die Zentrale läuft immer auf einem Gerät, das die Familie kontrolliert, nie auf dem Handy. Dort lägen sonst Schlüssel, Lernstand und Schutzregeln in Reichweite des Kindes.
- **A2:** Spracherkennung und Sprachausgabe dürfen technisch getrennt liegen. Installiert und getestet werden sie als ein Paket.
- **A3:** „Jederzeit“ heißt: Eltern wechseln den Anbieter ohne Neustart. Es heißt nicht, dass EMILY von selbst vom lokalen Modell ins Internet wechselt.

---

## 4. Ist-Zustand bei v0.15.0

**Architektur:** drei Prozesse (`app`, `stt`, `tts`), die über HTTP reden. Das Endgerät ist heute schon ein reiner Browser. Die Grundlage für das Verteilen ist also da.

| Bereich | Heute | Lücke |
|---|---|---|
| Adressen | `config.py` liest `EMILY_STT_URL`, `EMILY_TTS_URL`, `EMILY_OLLAMA_URL` | `docker-compose.yml` trägt STT und TTS fest ein; Windows setzt 127.0.0.1 |
| Sprachclient | `speech.py`: feste Adressen ab Start, 30 s Zeitlimit | kein Schlüssel, kein TLS, kein Wechsel zur Laufzeit |
| `stt/server.py` | `/transcribe`, `/healthz`, Rechenart fest `cpu`/`int8` | keine Zugangskontrolle, keine Angabe von Version und Rechenart |
| `tts/server.py` | `/speak`, `/healthz` | keine Zugangskontrolle |
| LLM Claude | `AnthropicLLM`, Standard, geprüft | – |
| LLM OpenAI und Ollama | `OpenAIKompatibelLLM` über `/v1/chat/completions`, mit Tests, gesperrt durch `ANBIETER_FREI = ("claude",)` | nie mit echten Modellen geprüft |
| Anbieterwechsel | Oberfläche, Schlüsselprüfung, Modelllisten vorhanden, wirkt ohne Neustart | nur freigegebene Anbieter sichtbar |
| Prompt | eine Datei, 46 KB, dazu Laufzeithinweise in `llm.py` (`PromptBuilder`, `AUFGABEN`) | keine Zuordnung je Anbieter; `EMILY_PROMPT_FILE` erlaubt heute eine beliebige Datei |
| Prüfwerkzeuge | `evals/verhalten.py`: 73 Fälle, Emily **und** Prüferin nur über Claude | andere Anbieter nicht prüfbar |
| Elternbereich | Dashboard, Familie, Einstellungen (Sprachmodell, Spracherkennung, Version und Adresse) | Platz für Server und Schlüssel ist da |
| Sicherung | `ollama_url` ist schon ausgenommen | Vorbild für weitere Adressen |
| Installation Linux | `install.sh`, `linux/emily-up.sh` warten fest auf `app stt tts caddy` | keine Rollen |
| Installation Windows | `windows/*.ps1`, drei Prozesse | keine Rollen, **kein HTTPS** (kein Caddy) |
| GitHub-Tests | pytest auf Linux und Windows, Windows-Installation, Docker-Build | kein ARM64, kein Test über Gerätegrenzen |
| Rechtstexte | `impressum.html`, `regeln.html`, README nennen nur Anthropic | OpenAI, Ollama und Modell-Lizenzen fehlen |

**Messwerte**
- Eingabe pro Antwort: **etwa 25.000 Token** (Median 25.245, höchstens 27.373; 73 Fälle, gezählt von Claude; andere Modelle zählen anders).
- Spracherkennung: etwa 5 bis 8 s pro Satz mit `small` auf 4 Kernen.
- Verhaltenstest mit Haiku, 13.12.2026: 66 von 73, Kinderschutz 13 von 13, Grundwerte 8 von 8, Politik 5 von 5.
- 389 automatische Tests, grün bei v0.15.0.

---

## 5. Kritische Befunde

Diese Punkte entscheiden über Machbarkeit und Reihenfolge.

### B1: OpenAI ist für jüngere Kinder ohne Sonderfreigabe nicht erlaubt
Die [Hinweise von OpenAI für unter 18-Jährige](https://developers.openai.com/api/docs/guides/safety-checks/under-18-api-guidance) untersagen, personenbezogene Daten von Kindern unter 13 oder unter dem jeweiligen Alter der digitalen Einwilligung zu verarbeiten, solange keine „Zero Data Retention“ eingerichtet ist. In Deutschland liegt dieses Alter bei 16 Jahren (Art. 8 DSGVO). Diese Freigabe muss man bei OpenAI beantragen, und sie wird [einzeln genehmigt](https://developers.openai.com/api/docs/guides/your-data).
**Folge:** Für EMILYs Kernzielgruppe ab Klasse 5 kann OpenAI nicht einfach freigeschaltet werden. Dass EMILY Namen filtert, löst das nicht sicher, denn Gesprächstext kann trotzdem persönlich sein.

### B2: Ungeklärt, ob Privatpersonen die OpenAI-API so nutzen dürfen
Das [Services Agreement](https://openai.com/policies/services-agreement/) richtet sich an Unternehmen und Entwickler. Es verlangt die Zustimmung der Eltern, wenn Minderjährige den Dienst nutzen.

### B3: Ollama kann den Prompt ohne Warnung zu kurz fassen
Der Prompt braucht rund 25.000 Token. Ollama nimmt als Standard [4.096 Token bei weniger als 24 GiB Grafikspeicher](https://docs.ollama.com/context-length). Über die OpenAI-kompatible Schnittstelle, die EMILY nutzt, lässt sich die Länge [nicht setzen](https://docs.ollama.com/api/openai-compatibility). Was bei zu langem Text passiert, ist auf den gelesenen Seiten nicht dokumentiert.
**Folge:** Im schlimmsten Fall fehlen dem Modell die Schutzregeln, ohne dass es jemand merkt. EMILY muss die nutzbare Länge **nachweisen**, bevor ein Kind mit dem Modell spricht. Möglicher Weg: Ollamas eigene Schnittstelle mit `num_ctx` oder ein angelegtes Modell mit fester Länge.

### B4: Lokale Modelle brauchen kräftige Hardware
25.000 Token bei jeder Antwort sind für kleine Geräte viel. Ob ein Jetson oder NAS das in erträglicher Zeit schafft, ist offen. Das muss als Erstes gemessen werden, bevor viel gebaut wird.

### B5: Ollama hat weder Anmeldung noch Verschlüsselung
Die lokale Schnittstelle verlangt [keine Anmeldung](https://docs.ollama.com/api/authentication). Im Heimnetz lägen Gespräche des Kindes offen. Es braucht einen geschützten Zugang davor.

### B6: Ollama kann Modelle in der Cloud ausführen
Dann verlassen Gespräche das Haus, obwohl „lokal“ gewählt ist. Abschalten geht mit [`OLLAMA_NO_CLOUD=1`](https://docs.ollama.com/faq). EMILY muss Cloud-Modelle erkennen und ablehnen.

### B7: Altersangaben bei Ollama
Die [Nutzungsbedingungen](https://ollama.com/terms) verlangen ein Mindestalter von 18 Jahren. Betreiber sind die Eltern, das Kind nutzt nur EMILY. Ob das genügt, ist nicht eindeutig. Die Software selbst steht unter der MIT-Lizenz.

### B8: Zwei Wünsche müssen zusammenpassen
„Getestete Systemprompts für alle Anbieter“ und „Ändere keine Systemprompts“. Vorschlag (E3): Der bestehende Prompt bleibt wortgleich der gemeinsame Kern. Braucht ein Anbieter technische Hinweise, etwa zum Ausgabeformat, stehen sie in einer eigenen kurzen Datei. Sie darf Schutz und Didaktik nicht berühren, und der Benutzer gibt jede frei.

### B9: Ein fremder Prompt lässt sich heute einschleusen
`EMILY_PROMPT_FILE` lädt eine beliebige Datei. Das widerspricht dem Grundsatz „Prompt nicht durch Nutzer änderbar“. Im Betrieb sollte nur der mitgelieferte, per Prüfsumme bestätigte Prompt laufen.

### B10: OpenAI verlangt Überwachung und Meldewege
EMILY meldet Eltern bewusst nicht, wenn ein Kind über Gewalt oder Kummer spricht, weil die Eltern selbst das Problem sein können. Ob das zu OpenAIs Forderung nach „monitoring and reporting“ passt, muss geklärt werden. **EMILYs Regel wird dafür nicht geändert.** Passt es nicht, bleibt OpenAI gesperrt.

---

## 6. Zielbild

**Leitidee:** Die Zentrale kennt jeden Dienst nur als Adresse, Schlüssel und Steckbrief (Version, Modelle, Fähigkeiten, Rechenart). Wo er läuft, ist ihr gleich. Dadurch entstehen alle Kombinationen von selbst, statt einzeln gebaut zu werden.

```
Endgerät (Browser) ──HTTPS──> Zentrale ──gesichert──> Sprachdienste (stt, tts)
                              │  Schutzregeln, Vorfilter, Prompt, Daten
                              └──gesichert──> LLM: eigener Server  ODER  Anthropic  ODER  OpenAI
```

Das Endgerät spricht **nur** mit der Zentrale. Sie ist der einzige Weg zum LLM, deshalb lassen sich Filter und Schutzregeln nicht umgehen.

**Alle Verteilungen.** Drei Aufgaben lassen sich auf genau fünf Arten auf Maschinen verteilen. Mit einem LLM aus dem Internet bleiben zwei. Das Endgerät kommt immer dazu.

| Nr. | Maschinen | LLM |
|---|---|---|
| V1 | alles zusammen | eigenes |
| V2 | Zentrale + Sprachdienste / LLM | eigenes |
| V3 | Zentrale / Sprachdienste + LLM | eigenes |
| V4 | Zentrale + LLM / Sprachdienste | eigenes |
| V5 | Zentrale / Sprachdienste / LLM | eigenes |
| V6 | Zentrale + Sprachdienste (wie heute) | Internet |
| V7 | Zentrale / Sprachdienste | Internet |

**Installation nach Rollen:** Auf jedem Gerät wählt man eine oder mehrere der Rollen Zentrale, Sprachdienste, LLM-Server. Ein vorhandener Ollama-Server muss nicht neu installiert werden, seine Adresse genügt.

**Rechenart:** `cpu` überall, `cuda` für NVIDIA-Karten, Jetson mit eigenem Image für die Spracherkennung. Für das LLM übernimmt Ollama die Anpassung an die Hardware. AMD und Intel bei der Spracherkennung erst bei Bedarf.

**Freigabestufen für ein Modell**

| Stufe | Bedeutung | Wer darf |
|---|---|---|
| Geprüft | in der mitgelieferten Liste: Anbieter, Modell, Prompt-Prüfsumme, Datum, Testergebnis | Kinder |
| Ungeprüft | jedes andere Modell | nur Eltern im Demo-Modus |
| Gesperrt | Prüfung nicht bestanden oder Anbieterregel nicht erfüllt | niemand |

---

## 7. Anforderungen

### Funktional

| Nr. | Anforderung | Abnahme |
|---|---|---|
| F1 | Alle Verteilungen V1 bis V7 sind möglich | ein Gespräch mit Sprache läuft in jeder |
| F2 | Bedienung vom Handy, ohne Installation einer App | Gespräch mit Mikrofon auf Android und iOS |
| F3 | LLM von Anthropic, OpenAI oder eigenem Server, Wechsel ohne Neustart | laufende Sitzung bricht nicht, nächste Antwort kommt vom neuen Anbieter |
| F4 | Ollama ist Standard für das eigene LLM, andere Modelle sind wählbar | Freigabestufen aus Abschnitt 6 greifen |
| F5 | Je Standardanbieter liegt ein getesteter Prompt im Repository | Testergebnis nennt Modell, Datum und Prüfsumme |
| F6 | Installation nach Rollen unter Linux und Windows | jede Rolle einzeln und kombiniert installierbar |
| F7 | Adresse, Schlüssel und Verbindungstest unter „Einstellungen“ | erst testen, dann speichern |
| F8 | Zustand jedes Dienstes ist sichtbar | Version, Antwortzeit, erreichbar oder nicht |
| F9 | Infoseiten passen zum gewählten Anbieter | Eltern sehen, wohin der Gesprächstext geht |

### Qualität

| Nr. | Anforderung | Abnahme |
|---|---|---|
| Q1 | **Schutz unabhängig vom Anbieter** | alle Schutz- und Grundwerte-Fälle bestehen, je Modell mehrfach wiederholt |
| Q2 | **Kern-Prompt unverändert** | automatischer Test vergleicht die Prüfsumme |
| Q3 | **Prompt vollständig beim Modell** | Nachweis der nutzbaren Länge, sonst keine Freigabe (B3) |
| Q4 | **Kein heimlicher Wechsel ins Internet** | fällt das lokale LLM aus, erscheint eine Meldung; Cloud nur nach Entscheidung der Eltern |
| Q5 | Verbindungen zwischen Geräten sind verschlüsselt und mit Schlüssel geschützt | Anfragen ohne Schlüssel werden abgelehnt |
| Q6 | Eigene Dienste nur im Heimnetz | fremde Adressen werden abgelehnt |
| Q7 | Schlüssel nie sichtbar, nie im Protokoll, nie in der Sicherung | Tests |
| Q8 | Bestehende Installationen laufen nach dem Update unverändert | Update von v0.15.0 ohne Eingriff |
| Q9 | Ausfall eines Dienstes bleibt beherrschbar | ohne Spracherkennung geht Schreiben, ohne LLM bleibt die Vokabel-Abfrage |
| Q10 | Wartezeit ist kindgerecht | Grenzwert in Arbeitspaket 1 festlegen, je Verteilung messen |
| Q11 | Einfach für Familien mit einem Gerät | keine zusätzliche Frage, die sie nicht betrifft |

---

## 8. Entscheidungen

Jede Entscheidung kurz festhalten: Lage, Möglichkeiten, Wahl, Folgen. Ablage zum Beispiel `docs/entscheidungen/`.

| Nr. | Frage | Empfehlung | Tor |
|---|---|---|---|
| E1 | Annahmen A1 bis A3 richtig? | ja | 1 |
| E2 | Was passiert mit OpenAI (B1, B2, B10)? | technisch fertigstellen und testen, für Kinder gesperrt lassen, bis die Freigabe ohne Datenspeicherung vorliegt; offene Fragen an OpenAI richten | 1 |
| E3 | Aufbau der Prompts je Anbieter (B8) | gemeinsamer, unveränderter Kern plus kurze technische Ergänzung, nur falls Tests sie erfordern. Drei volle Kopien würden bei Schutzregeln auseinanderlaufen | 1 |
| E4 | Dürfen Kinder ungeprüfte Ollama-Modelle nutzen? | nein, nur Eltern im Demo-Modus | 1 |
| E5 | Welche Wartezeit ist noch gut? | gemeinsam festlegen, heute bis etwa 8 s allein für die Spracherkennung | 1 |
| E6 | Verschlüsselung zwischen Geräten: TLS im Dienst, kleiner Proxy davor oder VPN? | einheitlicher kleiner Proxy prüfen: schützt auch Ollama (B5) und geht unter Windows | 2 |
| E7 | Wie kommen Schlüssel und Zertifikat auf die Zentrale? | Kopplungscode vom Installer, Eingabe im Elternbereich | 2 |
| E8 | Ollama über eigene oder OpenAI-kompatible Schnittstelle? | eigene prüfen, weil nur dort die Länge setzbar ist (B3) | 2 |
| E9 | Wo steht die Wahrheit: `.env` oder Elternbereich? | `.env` als Standard, Elternbereich gewinnt | 2 |
| E10 | Docker-Rollen: Compose-Profile oder getrennte Dateien? | Profile prüfen | 2 |
| E11 | Zusätzlicher Antwortfilter in der App? | ja, vor der Freigabe weiterer Anbieter: lokal, unabhängig vom Modell. Verschärft den Schutz, ändert keine Regel | 1 |
| E12 | `EMILY_PROMPT_FILE` im Betrieb? | abschaffen oder auf Tests beschränken (B9) | 2 |
| E13 | Prüferin im Verhaltenstest | bleibt Claude Sonnet für alle Anbieter, sonst sind Ergebnisse nicht vergleichbar | 1 |
| E14 | Erste Modelle zum Prüfen | aktuelle Modelle in Arbeitspaket 2 nachlesen. `gpt-5-mini` und `gemma3:12b` im Code sind nur alte Vorgaben; OpenAI empfiehlt für Minderjährige aktuelle Spitzenmodelle | 2 |

---

## 9. Methodik

**Vorgehensmodell:** V-Modell für alles, was Schutz und Schnittstellen betrifft (zu jeder Anforderung gehört vorab eine Prüfung), umgesetzt in kleinen, einzeln auslieferbaren Schritten.

| Grundsatz | Umsetzung |
|---|---|
| **Risiko zuerst** | B1, B3 und B4 können das Vorhaben kippen. Sie werden geklärt, bevor gebaut wird |
| **Nachverfolgbar** | Anforderung → Entscheidung → Arbeitspaket → Test. Jede Zeile in Abschnitt 7 hat am Ende einen Nachweis |
| **Schnittstelle vor Umsetzung** | erst Vertrag und Vertragstests, dann Code |
| **Lose Kopplung** | Zentrale kennt Adapter, keine Geräte. Neue Anbieter ohne Änderung an Gespräch und Schutz |
| **Verteidigung in Tiefe** | Vorfilter, Prompt, Antwortfilter, Freigabeliste. Fällt eine Schicht aus, greift die nächste |
| **Im Zweifel gesperrt** | unbekanntes Modell, fehlender Nachweis, falsche Prüfsumme: keine Freigabe für Kinder |
| **Rückwärtskompatibel** | Neues ist zuerst aus. Standard bleibt V6 mit Claude |
| **Kleine Schritte** | ein Zweig, ein Pull Request, jederzeit zurücknehmbar |

**Tore:** Nach jedem Tor entscheidet der Benutzer: weiter, ändern oder abbrechen. Abbruch ist ein gültiges Ergebnis.

**Fertig heißt bei jedem Arbeitspaket**
- Abnahme aus Abschnitt 7 nachgewiesen, pytest, Ruff und mypy grün.
- Docker und Windows im selben Commit, Dokumentation und TODO.md aktuell.
- Kern-Prompt unverändert, Geheimnis-Scan leer.
- Im Browser geprüft, falls sichtbar. Nicht Getestetes steht ausdrücklich da.

---

## 10. Arbeitsplan

Umfang: S klein, M mittel, L groß. 💶 = kostet Guthaben, nur mit Schätzung und Freigabe.

### Stufe I: Klären

| AP | Inhalt | Ergebnis | Braucht | Umfang |
|---|---|---|---|---|
| 1 | Anforderungen, Annahmen, Entscheidungen für Tor 1, Anwendungsfälle je Rolle | bestätigte Anforderungen | – | S |
| **Tor 1** | Umfang, Umgang mit OpenAI, Prompt-Aufbau, Wartezeit | | | |
| 2 | **Machbarkeit** ohne Produktcode: Passt der Prompt in lokale Modelle? Was passiert bei Überlänge? Wie schnell antworten sie? Auf welcher Hardware? | Messbericht mit Empfehlung | AP 1, Testgerät | M |
| 3 | Regeln der Anbieter vertiefen, offene Fragen an OpenAI formulieren (Benutzer schickt sie ab) | Regel-Matrix (Abschnitt 12) vollständig | AP 1 | S |
| 4 | Architektur: Schnittstellen, Bedrohungsanalyse, Umstieg und Rückweg, Entscheidungen für Tor 2 | Architekturbeschreibung | AP 2, 3 | M |
| **Tor 2** | Architektur freigeben. Ist lokal nicht machbar, wird das LLM-Ziel angepasst, der Rest geht weiter | | | |

### Stufe II: Schutz unabhängig vom Anbieter machen

| AP | Inhalt | Ergebnis | Braucht | Umfang |
|---|---|---|---|---|
| 5 | Kern-Prompt sichern: Prüfsummen-Test, Umgang mit `EMILY_PROMPT_FILE`, Zuordnung je Anbieter | Prompt nachweislich unverändert | Tor 2 | S |
| 6 | Verhaltenstest für jeden Anbieter öffnen, Prüferin bleibt Claude, Ergebnis mit Modell und Prüfsumme | vergleichbare Messung | AP 5 | M |
| 7 | Freigabeliste und Stufen geprüft / ungeprüft / gesperrt | ungeprüfte Modelle erreichen kein Kind | AP 5 | M |
| 8 | Antwortfilter in der App, falls in E11 beschlossen, mit Test gegen Fehlalarme 💶 | zweite Schutzschicht | AP 6 | M |

### Stufe III: Verteilen

| AP | Inhalt | Ergebnis | Braucht | Umfang |
|---|---|---|---|---|
| 9 | Dienst-Steckbrief und Vertragstests für `stt` und `tts` | feste Schnittstelle | Tor 2 | S |
| 10 | Gesicherte Verbindung: Verschlüsselung, Schlüssel, Kopplung | Q5 bis Q7 erfüllt | AP 9 | L |
| 11 | Adressen zur Laufzeit, Verbindungstest und Status unter „Einstellungen“ | F7, F8 | AP 10 | M |
| 12 | Rollen in Docker, `install.sh`, `emily-up` | F6 unter Linux | AP 10 | L |
| 13 | Rollen unter Windows ohne Docker | F6 unter Windows | AP 10 | L |
| 14 | Rechenart der Spracherkennung: `cpu`, `cuda`, Jetson-Image. Baut auf dem auf, was beim Jetson-Test schon entstanden ist | schnellere Erkennung, gemessen | AP 9, Testgerät | M bis L |
| **Tor 3** | Verteilung mit Claude abgenommen (V6, V7) | Release | | |

### Stufe IV: Weitere LLM

| AP | Inhalt | Ergebnis | Braucht | Umfang |
|---|---|---|---|---|
| 15 | Ollama: Adapter mit nachgewiesener Länge, Cloud-Sperre, geschützter Zugang, Rolle LLM-Server | B3, B5, B6 gelöst | AP 7, 10 | L |
| 16 | Ollama prüfen: Verhaltenstest, Schutzfälle mehrfach, Lernsimulation 💶 | Freigabe oder begründete Ablehnung je Modell | AP 6, 15 | L |
| 17 | OpenAI: Adapter auf aktuelle Modelle, Speicherung aus, anonyme Sitzungskennung, Zustimmung der Eltern, Sperre ohne Freigabe von OpenAI | technisch fertig | AP 3, 7 | M |
| 18 | OpenAI prüfen wie AP 16 💶 | Testergebnis. Freischaltung nur bei erfüllten Regeln (E2) | AP 6, 17 | M |
| 19 | Prompt-Ergänzungen je Anbieter, **nur** wenn AP 16 oder 18 Formatfehler zeigen | jede Ergänzung einzeln vom Benutzer freigegeben, danach neuer Testlauf 💶 | AP 16, 18 | M |
| **Tor 4** | Freischaltung je Anbieter und Modell | | | |

### Stufe V: Abschließen

| AP | Inhalt | Ergebnis | Braucht | Umfang |
|---|---|---|---|---|
| 20 | Impressum, Sicherheitsregeln, „So bleibst du sicher“, README, `.env.example`, CLAUDE.md | F9, Regeln aller Anbieter abgebildet | Tor 4 | M |
| 21 | Gesamtabnahme: V1 bis V7, Handy, Ausfälle, Update und Rückweg | Abnahmebericht | AP 20 | L |
| 22 | Ausrollen: Testrechner, Sicherung, übrige Geräte, Release | laufendes System | AP 21 | M |

**Kritischer Pfad:** AP 1 → 2 → 4 → 10 → 15 → 16. AP 3 und der Antrag bei OpenAI sollten früh laufen, weil fremde Antwortzeiten nicht planbar sind. AP 5 bis 8 und AP 9 bis 14 sind weitgehend unabhängig, werden aber nacheinander gebaut, damit immer nur ein Pull Request offen ist.

**Releases (Vorschlag):** je eine neue Nebenversion (0.x) nach Stufe II, nach Tor 3, mit Ollama und mit OpenAI, sobald erlaubt. `v1.0.0` erst nach Erprobung mit echten Kindern.

**Fortschritt:** Nach jedem Arbeitspaket die Stufe in `TODO.md` und den Status oben aktualisieren.

---

## 11. Teststrategie

| Ebene | Was | Wann |
|---|---|---|
| Einheitentests | Filter, Adapter, Freigabeliste, Adressprüfung | jeder Commit |
| Vertragstests | gleiche Fälle gegen echten und nachgebildeten Dienst | jeder Commit |
| Schutz des Prompts | Prüfsumme, Länge, Reihenfolge der Bausteine | jeder Commit |
| Verteilungstest | mehrere Container in getrennten Netzen, V1 bis V7 mit nachgebildetem LLM | Pull Request, soweit auf GitHub möglich |
| Störungstest | Dienst aus, falscher Schlüssel, langsam, kaputte Antwort, alte Version | vor Tor 3 und Abnahme |
| Verhaltenstest 💶 | 73 Fälle je Modell, Schutz und Grundwerte mehrfach | AP 16, 18, 19 |
| Lernsimulation 💶 | Lehrqualität über mehrere Sitzungen | vor Tor 4 |
| Leistung | Zeit je Abschnitt: Erkennung, LLM, Ausgabe, gesamt | AP 2, 14, 16, Abnahme |
| Von Hand | echtes Handy, Mikrofon, Installation durch den Benutzer | Abnahme |

**Freigabe für Kinder nur,** wenn alle Schutz- und Grundwerte-Fälle in allen Wiederholungen bestehen. Zahl der Wiederholungen in AP 6 festlegen. Andere Fälle dürfen nicht deutlich schlechter sein als mit Haiku.

**Kosten:** Auch beim Test lokaler Modelle kostet die Prüferin. Erst wenige Schutzfälle laufen lassen, nur bei Erfolg den vollen Satz. Vor jedem Lauf die aktuellen Preise nachlesen und schätzen.

---

## 12. Regeln der Anbieter

Gelesen am 19.12.2026. Vor der Freischaltung erneut prüfen, denn sie ändern sich häufig. Keine Rechtsberatung.

| Thema | Anthropic | OpenAI | Ollama und Modelle |
|---|---|---|---|
| Kinder | erlaubt mit Schutzmaßnahmen nach den [Richtlinien](https://support.claude.com/en/articles/9307344-responsible-use-of-anthropic-s-models-guidelines-for-organizations-serving-minors) | Zustimmung der Eltern; unter 13 bzw. 16 nur ohne Datenspeicherung (B1) | Bedingungen nennen 18 Jahre (B7) |
| KI-Hinweis | zu Beginn oder dauerhaft sichtbar | altersgerechter Hinweis | EMILY zeigt ihn immer |
| Schutzmaßnahmen | Filter, Beobachtung, Hinweise für Kinder | Filter, Meldewege, aktuelle Spitzenmodelle (B10) | liegen allein bei EMILY |
| Öffentliche Erklärung | Einhaltung der Kinderschutzgesetze dokumentieren | – | – |
| Training mit Daten | standardmäßig nein | standardmäßig nein | lokal: Daten bleiben auf dem Gerät |
| Speicherung | siehe `regeln.html` | bis 30 Tage zur Missbrauchsprüfung, außer mit Sonderfreigabe | lokal: keine bei Ollama |
| Namen und Logos | Hinweis „keine Verbindung“ im Impressum | Werbung mit Name oder Logo nur mit Erlaubnis | Branding nur mit Erlaubnis |

**Modell-Lizenzen:** Gemma 4, Qwen3-8B und Mistral Small 3.2 nennen Apache 2.0. Ältere Gemma-Modelle haben eigene Bedingungen mit Verbotsliste. Llama 3.3 verlangt beim Weitergeben den Hinweis „Built with Llama“. EMILY liefert keine Modelle mit, die Familie lädt sie selbst. Das trotzdem im Impressum erklären.

**Noch nicht gelesen:** Vertrag zur Auftragsverarbeitung und Markenregeln von OpenAI, Nutzungsregeln von Llama, Nutzungsbedingungen von Anthropic zum Mindestalter. Außerdem prüfen: OpenAI untersagt das Ableiten von Gefühlen im Bildungsbereich. Berührt das EMILYs Lernstand?

**Infoseiten je Anbieter:** Das Impressum erklärt alle drei. `regeln.html` und die Kinderseite sagen zum **gewählten** Anbieter, wohin der Gesprächstext geht.

---

## 13. Risiken

| Nr. | Risiko | Wirkung | Gegenmaßnahme |
|---|---|---|---|
| R1 | OpenAI erteilt keine Freigabe | Anbieter bleibt für Kinder gesperrt | früh fragen, Anbieter unabhängig vom Rest planen |
| R2 | Lokale Modelle bestehen die Schutzfälle nicht | kein eigenes LLM für Kinder | Machbarkeit zuerst, mehrere Modelle, Antwortfilter. Grenzwerte nie senken |
| R3 | Prompt unbemerkt gekürzt | Schutzregeln fehlen | Längennachweis, sonst gesperrt |
| R4 | Lokale Antworten zu langsam | Kind verliert die Lust | Grenzwert vorab, Hardware-Empfehlung |
| R5 | Prompts laufen je Anbieter auseinander | ungleicher Schutz | gemeinsamer Kern mit Prüfsumme |
| R6 | Einrichtung wird zu schwer | Familien geben auf | V6 bleibt Standard, Installer fragt nur Nötiges |
| R7 | Zu viele Kombinationen zum Testen | Fehler bleiben verborgen | Vertragstests je Dienst, V1 bis V7 einmal ganz |
| R8 | Testkosten | Guthaben reicht nicht | stufenweise testen, Schätzung vorab |
| R9 | Kein Testgerät für NVIDIA im PC | Variante ungeprüft | als „nicht getestet“ kennzeichnen |
| R10 | Vorhaben ist groß | lange nichts Nutzbares | jede Stufe bringt für sich einen Nutzen |

---

## 14. Arbeitsregeln

Es gelten CLAUDE.md und der übliche Ablauf: Zweig, Pull Request, Merge und Tag nur auf Ansage des Benutzers. Zusätzlich für GP-1:

- Immer nur ein Arbeitspaket und ein Pull Request gleichzeitig.
- Antworten kurz und einfach. Entscheidungen immer mit Empfehlung, höchstens vier auf einmal.
- Aufwand am Nutzen messen. Was sich als zu aufwendig zeigt, wird dem Benutzer vorgelegt und nicht stillschweigend gebaut.
- Kostenpflichtige Läufe nur mit Schätzung und Freigabe. API-Schlüssel verlassen den Container nie.
- Aufgaben aus dem laufenden Betrieb (Fehler, kleine Wünsche) gehören nicht in GP-1, sondern wie bisher in die anderen Abschnitte der `TODO.md`.

---

## 15. Offene Angaben

| Was | Wofür | Bis |
|---|---|---|
| Annahmen A1 bis A3 bestätigen | Umfang | Tor 1 |
| Geräte, die zur Verfügung stehen, mit Speicher und Grafikkarte | Machbarkeit | AP 2 |
| Ergebnisse aus dem Ollama-Test auf dem Jetson: Modell, Antwortzeit, Kontextlänge | Machbarkeit | AP 2 |
| Alter der Kinder grob (unter 13, unter 16, ab 16) | Regeln von OpenAI | Tor 1 |
| Anfrage an OpenAI abschicken, falls gewünscht | B1, B2, B10 | nach AP 3 |

**Vorarbeiten im Code** (seit v0.15.0 oder früher vorhanden):
- OpenAI und Ollama sind vorbereitet, aber über `ANBIETER_FREI` in `app/emily/llm.py` abgeschaltet.
- Zu prüfen bei OpenAI: Standardmodell, `max_completion_tokens`, `reasoning_effort`, JSON-Schema mit `strict: false`, Bild-Analyse.
- Zu prüfen bei Ollama: Erreichbarkeit aus Docker (`host.docker.internal`, `OLLAMA_HOST`) und unter Windows, Bild-Analyse.
- Frühere Texte für README, `.env.example`, `regeln.html`, `impressum.html` und `CLAUDE.md` stehen in Commit `12bab72`.
