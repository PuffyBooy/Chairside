# Chairside – Regeln für die Arbeit im Repo

- Sprache: Deutsch (Code-Bezeichner, Kommentare, Doku). Beispiele nur mit Platzhaltern (`POS-0000`, „Platzhalter A“), nie echte Patientendaten.
- **Branches:** `main` ist stabil (das läuft bei Alex). `test` ist der Stand zum Ausprobieren. Neue Arbeit kommt auf einen eigenen Branch und per Pull Request **gegen `test`**. Wenn Alex `test` am Mac geprüft hat, geht ein PR `test` → `main`. Details: `docs/entwicklung.md`.
- **Checks vor jedem PR:** `uv run --project server pre-commit run --all-files` (oder die Hooks aus `scripts/setup-mac.sh`) und `cd server && uv run pytest -q`. Auf GitHub laufen dieselben Prüfungen (`checks/pre-commit`, `server/tests`); beide sind Pflicht für `main` und `test`.
- **Nie ins Repo:** Audio, Golden Set, Transkripte, `ausgabe/`, `daten/`, `_ergebnisse/`. Ein Hook blockiert das.
- Server-Code: `server/` (Python 3.12, uv, ruff, mypy strict). Plan: `docs/backend-plan.md`.
