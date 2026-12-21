# Auswertung und Golden Set

**Golden-Set-Daten gehören nie ins Repo und nie in die Cloud.** Es sind Stimmen echter Menschen (Plan 12.4). Ins Repo kommen nur Berichte mit Zahlen unter `eval/berichte/`.

## Ordner

Empfohlen: `Chairside/daten/` (steht in `.gitignore`).

```
daten/golden-v1/
├─ r01/
│  ├─ aufnahme.wav               Stereo: links Ärzt:in (Sender 1), rechts Patient:in (Sender 2)
│  ├─ referenz_arzt.txt          von Hand korrigiert: alles, was ins Arzt-Mikro gesprochen wurde
│  ├─ referenz_patient.txt       dasselbe für die Patient:in
│  ├─ referenz_eintrag.json      optional: Eintrag nach schemas/eintrag, wie die Ärztin ihn schreiben würde (belege dürfen leer sein)
│  ├─ referenz_transkript.json   optional: Abschnitte mit Sprecher, Format wie beispiele/rollenspiel-01.transkript.json
│  └─ meta.toml                  optional: behandler = "A", szenario = 7, rauschfilter = "aus", notizen = "…"
├─ r02/ …
└─ _ergebnisse/                  wird erzeugt, enthält Transkripte und Entwürfe (Inhalte!)
```

## Mit der App aufnehmen (Testmodus)

Im Testmodus (`chairside server testmodus`) gibt es im Eintrag nach der Freigabe den Knopf **Ins Golden Set**. Er schreibt den nächsten freien Ordner `rNN/` nach `daten/golden-v1/` (neben dem Testmodus-Datenordner):

- `aufnahme.wav` so, wie das Raumgerät aufgenommen hat (Stereo, 16 kHz, Kanaltausch schon angewendet)
- `entwurf_referenz_arzt.txt`, `entwurf_referenz_patient.txt`: Text der Spracherkennung je Kanal. **Nicht die Referenz.** Gegen die Aufnahme Wort für Wort korrigieren und als `referenz_arzt.txt` / `referenz_patient.txt` speichern, sonst wird die Aufnahme bei `eval asr` übersprungen bzw. misst sich an sich selbst.
- `referenz_transkript.json`: Abschnitte mit Sprecher aus der Erkennung, ebenfalls prüfen
- `referenz_eintrag.json`: der freigegebene Eintrag (also so, wie die Ärztin ihn haben will)
- `meta.toml`: Kürzel, Szenario, Notizen, `quelle = "app-testmodus"`

Geht nur vor „Eingefügt“ (danach ist das Audio gelöscht) und nicht bei Beispielgesprächen ohne Audio.

## Kennzahlen

| Kennzahl | Wie gerechnet | Abnahme (Vorschlag, Plan 14) |
|---|---|---|
| Wortfehlerrate (WER) je Kanal | `jiwer` nach Kleinschreibung, ohne Satzzeichen, Zahlwörter als Ziffern | Arzt-Kanal ≤ 15 % |
| Zahnnummern | eindeutig genannte Zähne in der Referenz: richtig erkannt, oder mehrdeutig erkannt mit der richtigen Nummer unter den Kandidaten (wird zur Rückfrage) | ≥ 95 % |
| falsch eindeutig | Zahnnummer sicher erkannt, aber nicht gesagt. Die gefährlichste Fehlerart | möglichst 0 |
| Fachbegriffe | Glossar-Begriffe aus der Referenz, die im Transkript vorkommen | – |
| Echtzeitfaktor | Rechenzeit ÷ Audiodauer | ≤ 0,1 auf dem Server |
| **stille Fehler** | Befund/Therapie mit falschem Zahn, Typ oder Flächen **ohne** Rückfrage | ≤ 2 % der Felder |
| Precision / Recall | Abgleich über (Typ, Zahn) | – |
| Rückfragen je Behandlung | Median | ≤ 3 |
| Zitate gültig vor Prüfung | Anteil der Modell-Zitate, die wirklich im Transkript stehen (Maß für Halluzination) | – |

## Befehle

```bash
cd server
uv run chairside eval asr --set ../daten/golden-v1 --modelle mlx-whisper,mlx-whisper-german
uv run chairside eval extraktion --set ../daten/golden-v1                      # aus referenz_transkript.json
uv run chairside eval extraktion --set ../daten/golden-v1 --quelle mlx-whisper # aus dem ASR-Ergebnis
```
