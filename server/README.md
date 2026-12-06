# Chairside Server (Phase 1, 2 und Live-Aufnahme)

Python-Paket `chairside`: Spracherkennung messen (M0), Pipeline-Prototyp (M1) und Zentralserver mit Datenbank, Login und API (M2) und Live-Aufnahme mit Transkription während der Behandlung, alles lokal.

**Start:** [docs/phase1-start.md](../docs/phase1-start.md), [docs/phase2-start.md](../docs/phase2-start.md), [docs/live-aufnahme.md](../docs/live-aufnahme.md) · Plan: [docs/backend-plan.md](../docs/backend-plan.md)

```
chairside/
├─ audio.py, kombinieren.py      Laden, 16 kHz, Hochpass; DJI-Sender zusammenlegen
├─ pipeline/                     VAD, Kanalwahl, Spracherkennung (Schnittstelle + Backends), Halluzinationsfilter
├─ normalisierung/               Zahlwörter, FDI-Parser, Flächen (deterministisch, nie raten)
├─ extraktion/                   Prompt, Sprachmodell-Schnittstelle (Ollama, OpenAI-kompatibel, Fake), Schema-Prüfung
├─ schemas/eintrag.schema.json   Vertrag des Entwurfs; ohne Empfehlungsfelder (MDR)
├─ pruefung/                     Prüfregeln V1–V14, Rückfragen
├─ regeln/                       Regel-Engine Leistungen, Platzhalter-Regelsatz mit Testfällen
├─ kartei.py                     Kartei-Text zum Kopieren
├─ eval/                         Golden Set, Kennzahlen, Berichte nur mit Zahlen
├─ testaudio.py                  Testaufnahme mit macOS-Sprachausgabe
├─ cli.py                        `uv run chairside …`
│
│  Phase 2 (Server)
├─ db/                           SQLite, Migrationen (Schema aus Plan 3)
├─ krypto.py                     Hauptschlüssel, Schlüssel pro Behandlung, AES-GCM, Audio-Container
├─ auth.py                       Kopplung, Challenges, PIN, Touch ID, Sitzungen
├─ audit.py                      Hash-Kette, nur anhängen
├─ zustand.py, jobs.py           Zustände einer Behandlung, Warteschlange mit Lease
├─ stammdaten.py                 Räume, Patient:innen, Einwilligung, manueller Kalender
├─ behandlung.py                 Aufnahme annehmen, Entwurf, Rückfragen, Freigabe, Übergabe, Abbruch
├─ loeschung.py                  Löschfristen, Crypto-Shredding, Löschbericht
├─ worker.py                     Jobs abarbeiten (eingebaut oder eigener Prozess)
├─ api.py                        FastAPI-Endpunkte (Plan 5), Vertrag: ../schemas/openapi.json
├─ tls.py, logfilter.py          Praxis-CA und Zertifikat; Logs nur mit erlaubten Feldern
├─ live.py                       Live-Aufnahme: Blockformat, Annehmen, Lücken, Stopp, Unterbrechung
├─ asr_live.py                   Transkription während der Aufnahme (eingebaut oder `chairside server asr`)
├─ geraetesim.py, vorfuehrung.py simuliertes iPad/Mac und ganzer Durchlauf
└─ server.py                     `uv run chairside server …`
```

Entwickeln: `uv sync`, `uv run pytest -q`, `uv run ruff check chairside tests`, `uv run mypy`.
