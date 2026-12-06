# Arbeitsablauf: Branches, Checks, Einrichtung

## Einrichtung am Mac (ein Befehl)

```bash
bash -c "$(curl -fsSL https://raw.githubusercontent.com/PuffyBooy/Chairside/main/scripts/setup-mac.sh)"
```

Installiert Xcode-Werkzeuge, Homebrew, uv, git, Ollama und Audacity, lädt das passende Sprachmodell (nach Arbeitsspeicher) und die beiden Whisper-Modelle, klont das Repo nach `~/Entwicklung/Chairside`, richtet Python und die Commit-Checks ein, prüft FileVault und macht einen Probelauf. Fragt nur nach dem Mac-Passwort, wenn Homebrew neu installiert wird. Dauer: je nach Internet 15–40 min.

Noch einmal ausführen = aktualisieren (`scripts/setup-mac.sh`). Optionen: `--branch test`, `--ohne-modelle`, `--modell qwen3.5:4b`, `--ziel PFAD`, `--ohne-audacity`.

## Branches

```
 claude/… oder eigener Branch ──PR──▶ test ──PR (nach Test am Mac)──▶ main
```

| Branch | Wofür | Wer schreibt | Schutz |
|---|---|---|---|
| `main` | stabiler Stand, den du normalerweise laufen lässt | nur per PR aus `test` (oder dringender Fix) | PR nötig, Checks müssen grün sein |
| `test` | neuester Stand zum Ausprobieren | per PR aus Arbeits-Branches | Checks müssen grün sein |
| Arbeits-Branches | eine Aufgabe pro Branch | Claude oder du | keiner |

**So läuft eine Änderung durch:**
1. Claude (oder du) öffnet einen PR gegen `test`. GitHub prüft automatisch (`checks/pre-commit`, `server/tests`).
2. Grün → du mergst in `test`.
3. Am Mac: `scripts/setup-mac.sh --branch test` (oder `git switch test && git pull`, dann `cd server && uv sync --extra mac --extra silero`) und ausprobieren.
4. Passt → PR `test` → `main`: https://github.com/PuffyBooy/Chairside/compare/main...test → „Create pull request“ → mergen.
5. Wieder auf den stabilen Stand: `scripts/setup-mac.sh` (ohne `--branch`).

Als Admin kannst du im Notfall trotz roter Checks mergen („Merge without waiting for requirements“). Bitte nur, wenn du weißt, warum ein Check rot ist.

## Commit-Checks

Lokal (eingerichtet vom Setup-Skript), definiert in `.pre-commit-config.yaml`:

| Wann | Was |
|---|---|
| vor jedem Commit | keine Audio-/Datendateien, keine großen Dateien (> 1 MB), keine privaten Schlüssel, YAML/TOML/JSON gültig, Zeilenenden, ruff (Fehler und Format), mypy strict, Leistungsregel-Tests, shellcheck |
| vor jedem Push | alle Tests (`pytest`, ca. 2 s) |

Alles von Hand prüfen: `uv run --project server pre-commit run --all-files`.
Auf GitHub laufen dieselben Prüfungen auf den geänderten Dateien (Workflow `checks`) plus die volle Testsuite (Workflow `server`).
