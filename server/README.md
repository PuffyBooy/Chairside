# Chairside Server (Phase 1)

Python-Paket `chairside`: Spracherkennung messen (M0) und Pipeline-Prototyp (M1), alles lokal.

**Start:** [docs/phase1-start.md](../docs/phase1-start.md) · Plan: [docs/backend-plan.md](../docs/backend-plan.md)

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
└─ cli.py                        `uv run chairside …`
```

Entwickeln: `uv sync`, `uv run pytest -q`, `uv run ruff check chairside tests`, `uv run mypy`.
