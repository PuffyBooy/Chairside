# M0: Rollenspiel-Aufnahmetag in der Praxis

Ziel: 15–20 gespielte Behandlungen im echten Behandlungsraum, mit echtem Dialekt und echtem Lärm (Absauger, Bohrer, Ultraschall). Daraus entsteht das Golden Set v1, auf dem wir das Spracherkennungsmodell auswählen (Plan 14, M0).

**Keine echten Patient:innen.** Patient:in spielen Alex oder Personal. Alle Namen, Medikamente und Präparate sind Platzhalter („Platzhalter A“). Vorher unterschreiben alle, die sprechen, die [Einwilligung](vorlagen/einwilligung-rollenspiel.md).

## Vorbereitung (Alex)

- [ ] Termin mit beiden Ärzt:innen, ein halber bis ganzer Tag ohne Patient:innen (Vorschlag: erste Jännerhälfte).
- [ ] Einwilligungen ausdrucken, eine pro sprechender Person.
- [ ] DJI Mic 2: beide Sender und Empfänger voll geladen, interne Aufnahme an beiden Sendern eingeschaltet, Speicher leer. Uhrzeit der Sender gestellt (hilft beim Zuordnen).
- [ ] Mac mit Audacity, Empfänger per USB-C, Stereo-Modus geprüft (links Sender 1 = Ärzt:in).
- [ ] `uv run chairside einrichtung` grün; eine Probeaufnahme zu Hause gemacht (Anleitung 3).
- [ ] Liste zum Abhaken (unten) ausgedruckt.

## Ablauf pro Behandlung (ca. 10–15 min)

1. Kurze Ansage auf beiden Kanälen: „Aufnahme R07, Szenario 7, Rauschfilter aus“. Hilft später beim Zuordnen.
2. Sender 1 an die Ärztin / den Arzt (Kragen, ca. 15–20 cm vom Mund), Sender 2 an die Patient:in.
3. Behandlung spielen, **so wie sonst gesprochen wird**: Dialekt, Füllwörter, Unterbrechungen. Kein Vorlesen. Die Szenarien unten geben nur vor, *was* vorkommen soll, nicht den Wortlaut.
4. Instrumente laufen lassen, wo es passt (Absauger, Bohrer ohne Zahn, Ultraschall).
5. Danach notieren: Aufnahme-Nr., Szenario, wer Ärzt:in war, Rauschfilter an/aus, Besonderheiten (z. B. „Assistenz hat Präparat vorgelesen“).

Etwa die Hälfte der Aufnahmen mit DJI-Rauschunterdrückung an, die Hälfte aus. Beide Ärzt:innen möglichst je 7–10 Aufnahmen.

## Szenarien

Jedes Szenario hat eine Checkliste der Fakten. Daraus entsteht später der `referenz_eintrag.json` (der Eintrag, den die Ärztin schreiben würde). Positionen, Präparate und Medikamente sind Platzhalter.

| # | Szenario | Muss vorkommen | Absichtlich schwierig |
|---|---|---|---|
| 1 | Füllung, Standard | Anlass Kälteschmerz; Befund Karies an einem Seitenzahn mit Flächen; Leitungsanästhesie mit Präparat und Menge; Kompositfüllung; Aufklärung Empfindlichkeit; Folgetermin | Zahn als „der Sechser unten links“ gesagt |
| 2 | Füllung, Frontzahn | Frontzahn abgebrochen, Flächen mesial und inzisal; Infiltrationsanästhesie; Komposit | Zahn als Zahl („einundzwanzig“) |
| 3 | Zwei Füllungen | zwei Zähne in einer Sitzung, verschiedene Flächen | Ärztin korrigiert sich: „nein, der Siebener, nicht der Sechser“ |
| 4 | Extraktion | Weisheitszahn; Aufklärung Risiken (Schwellung, Nachblutung, Nerv); Einverständnis; Anästhesie; Naht; Verhaltenshinweise; Fadenziehen | Patient:in fragt viel nach, redet dazwischen |
| 5 | Wurzelbehandlung, Beginn | Schmerz, Befund nicht vital/perkussionsempfindlich; Trepanation; medikamentöse Einlage (Platzhalter); Provisorium | Fachbegriffe im Dialekt |
| 6 | Kontrolle ohne Befund | Kontrolle, alles in Ordnung, Mundhygiene-Hinweis; Folgetermin in 6 Monaten | fast nichts zu dokumentieren: Chairside darf nichts erfinden |
| 7 | Kontrolle mit Befunden | mehrere Zähne angeschaut, zwei mit Befund, Therapie beim nächsten Termin | Zahn ohne Quadrant („der Sechser schaut auch nicht gut aus“) |
| 8 | Mundhygiene / PZR | Zahnstein, Zahnfleischbluten, PZR, Putzanleitung | lange Geräuschphase (Ultraschall) |
| 9 | Neue Medikamente | Anamnese-Änderung: neues Medikament (Platzhalter), Allergie (Platzhalter); dann kurze Kontrolle | Patient:in nennt Medikament falsch, Ärztin korrigiert |
| 10 | Abdruck / Krone vorbereiten | Kronenpräparation an einem Zahn, Abdruck, Provisorium, Farbe (Platzhalter) | Zahntechnik-Begriffe, Assistenz sagt Farbe |
| 11 | Englischsprachige Patient:in | Füllung wie 1, Gespräch mit Patient:in auf Englisch, Ärztin spricht zur Assistenz Deutsch | Sprachwechsel mitten im Satz |
| 12 | Patient:in beschreibt Zahn selbst | Patient:in sagt „unten rechts hinten tut's weh“; Ärztin findet den Zahn und benennt ihn | Patienten-Aussage ist kein Befund |
| 13 | Ablehnung | Ärztin erklärt Behandlung, Patient:in will nicht oder später | Aufklärung mit Reaktion „lieber nicht“ |
| 14 | Zahlen, die keine Zähne sind | Kontrolle; „in drei, vier Wochen“, „zwei Karpulen“, „seit zwölf Jahren“, Uhrzeit des nächsten Termins | Zahlen dürfen nicht als Zahnnummern landen |
| 15 | Assistenz spricht viel | Assistenz liest Material und Menge vor, fragt nach | Assistenz hat kein Mikro |
| 16 | Sender vertauscht | Szenario 1, aber Sender 1 an die Patient:in | Kanal sagt falsche Rolle (für spätere Stimmprofil-Tests) |
| 17 | Lang und durcheinander | 25–30 min, mehrere Themen, Smalltalk, Unterbrechung durch Telefon | Realistische Länge, viel Irrelevantes |
| 18 | Diktat-Gewohnheit | Behandlung wie 1, am Ende fasst die Ärztin zusammen: „Zusammenfassung: sechsunddreißig MO Komposit, Leitung, Kontrolle in sechs Monaten“ | Test für Plan B, falls Dialekt nicht reicht |

## Danach (Alex, zu Hause)

Einfacher, wenn der Server im Testmodus läuft: gleich mit iPad oder Raum-Mac aufnehmen, freigeben und im Eintrag **Ins Golden Set** klicken. Dann entfallen Schritt 1 und das Erzeugen des Rohtranskripts in Schritt 2; die Entwürfe liegen schon im Ordner (siehe [apps-start.md](apps-start.md#golden-set-mit-der-app-aufnehmen-testmodus)). Korrigieren muss man sie trotzdem von Hand.

1. Dateien in `daten/golden-v1/r01/` usw. ablegen (siehe [eval/README.md](../eval/README.md)); bei interner Aufnahme mit `chairside kombiniere` zusammenlegen.
2. Rohtranskript mit `uv run chairside transkribiere …` erzeugen und **von Hand korrigieren** → `referenz_arzt.txt`, `referenz_patient.txt`. Dialekt so schreiben, wie es Hochdeutsch gemeint ist („Sechsa“ → „Sechser“), Fachbegriffe korrekt. Das ist die mühsamste Arbeit: grob 30–45 min pro 15-min-Aufnahme (Schätzung).
3. Für 5–10 Aufnahmen zusätzlich `referenz_eintrag.json` mit der Ärztin aus der Checkliste erstellen.
4. `uv run chairside eval asr --set ../daten/golden-v1 --modelle mlx-whisper,mlx-whisper-german` und den Bericht teilen (nur Zahlen).

Die Aufnahmen bleiben verschlüsselt auf dem Mac (FileVault) und später auf dem Server. Nicht in iCloud, Dropbox, Mail oder Chat. Nach Ende des Projekts oder bei Widerruf löschen.
