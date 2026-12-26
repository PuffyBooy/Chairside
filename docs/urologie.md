# Fachversion Urologie

Chairside für eine urologische Kassenordination. Gleicher Server, gleiche Apps, gleicher Ablauf (aufnehmen, Rückfragen beantworten, freigeben) wie in der Zahnmedizin. Ausgetauscht wird nur das **Fachmodul**: Felder, Anweisung ans Sprachmodell, Prüfregeln, Glossar, Leistungsregeln.

> **Stand:** erster Entwurf zum Ausprobieren. Felder, Wortlisten und Regeln hat **noch keine Urologin und kein Urologe geprüft**. Nicht für echte Patientendaten.

## Ausprobieren

- **Am Mac:** `scripts/Chairside-Testmodus-Urologie.command` doppelklicken. Eigener Datenordner (`daten/testmodus-urologie`), Termine mit 10 Minuten. War die App vorher mit der Zahnmedizin gekoppelt, in den Einstellungen „Gerät entkoppeln“ und neu koppeln. Immer nur einen der beiden Testmodi laufen lassen.
- **Ohne Sprachmodell und ohne App:** `cd server && uv run chairside --fach urologie server vorfuehrung` spielt das erfundene Beispielgespräch bis zum Arztbrief durch.
- **Dauerhaft:** `fach = "urologie"` in `server/chairside.toml`. Ein Server läuft in genau einem Fach.

## Was im Eintrag steht

| Feld | Inhalt |
|---|---|
| Anlass, Anamnese | Beschwerden, Medikamente, Allergien, Vorerkrankungen |
| Befunde | Untersuchung (z. B. Ultraschall, Tastbefund, Labor), Organ, **Seite**, Beschreibung, **Messwerte** mit Einheit |
| Diagnosen | nur, was die Ärztin oder der Arzt selbst ausgesprochen hat, mit Sicherheit (gesichert, Verdacht, ausgeschlossen, Zustand nach) |
| Therapie | Medikament mit Dosierung und Dauer, Katheter, Eingriff usw. |
| Aufklärung, Folgetermin, Aufgaben, Kurzfassung | wie in der Zahnmedizin |

Bewusst nicht dabei: Diagnosevorschläge, ICD-Codes, Bewertung von Messwerten, Empfehlungen.

## Zusätzliche Prüfregeln

| Regel | Was sie verhindert | Was passiert |
|---|---|---|
| V17 | Zahl steht anders im Eintrag als gesagt (in der Urologie auch mit Komma genau) | Rückfrage |
| V19 | falsche oder nicht gesagte Seite | Seite wird geleert, Knöpfe „Links / Rechts / Beidseits“ |
| V20 | falscher oder vertauschter Messwert, erfundene Einheit | Rückfrage mit den gesagten Werten; Einheit wird entfernt |
| V21 | Verdacht steht als gesicherte Diagnose da | Rückfrage |
| V22 | „kein Blut“ wird zu „Blut“ | Rückfrage |

## Arztbrief

Nach der Freigabe gibt es am Mac den Knopf **Arztbrief kopieren**. Der Text wird fest aus dem freigegebenen Eintrag zusammengesetzt, ohne Sprachmodell, kann also nichts Neues enthalten. Kosten, Fragen und Entscheidungen aus der Aufklärung bleiben draußen. Es ist ein Entwurf zum Einfügen; versendet wird nichts.

## Kasse und Leistungen

Die Regeln in `server/chairside/regeln/urologie/` sind **Platzhalter** (`POS-0100` usw.) und zeigen nur, dass die Technik geht. Limits, Ausschlüsse, e-card und Abrechnung bleiben in der Ordinationssoftware.

## Mit einer Urologin oder einem Urologen klären

1. Welche Ordinationssoftware läuft, und wie kommt Text dort am schnellsten hinein?
2. Wie sieht ein typischer Karteieintrag aus, und wie ein typischer Arztbrief (Beispiel ohne Patientendaten)?
3. Welche Felder fehlen, welche sind überflüssig?
4. Welche Messwerte werden immer angesagt, und welche nur abgelesen?
5. Wie viele Minuten dauert ein Termin, und wie viele Sekunden zum Prüfen sind realistisch?
6. Wer ist im Raum, und wer würde die Aufnahme starten?
7. Wie holt man bei kurzen Kassenterminen die Einwilligung ein? (Rechtlich mit Fachanwalt klären.)

## Grenzen

- Nur mit einer vorbereiteten Modellantwort getestet, nicht mit echtem Sprachmodell oder echter Aufnahme.
- Was nur am Gerät abgelesen und nicht gesagt wird, steht nicht im Eintrag.
- Die Apps sind auf GitHub gebaut, aber mit der Urologie noch nicht von Hand bedient worden.
- Keine Anbindung an eine Ordinationssoftware, nur Kopieren und Einfügen.
- Die klickbare Vorschau im Web zeigt nur die Zahnmedizin.
