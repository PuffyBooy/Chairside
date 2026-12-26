#!/bin/bash
# Doppelklick im Finder startet den Chairside-Server im Testmodus (eigener Datenordner, nur Platzhalterdaten).
# Das Fenster offen lassen, solange getestet wird. Beenden: Strg+C oder Fenster schließen.
# Alles Weitere (Räume, Personen, Geräte koppeln, Patient:innen, Termine) geht danach in der Mac-App.
set -euo pipefail

# uv liegt je nach Installation hier; ein Doppelklick lädt nicht immer das ganze Profil
export PATH="$HOME/.local/bin:$HOME/.cargo/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"

ordner="$(cd "$(dirname "$0")/.." && pwd)"
if ! command -v uv >/dev/null 2>&1; then
  echo "uv fehlt. Einmal das Setup ausführen: bash \"$ordner/scripts/setup-mac.sh\""
  read -r -p "Enter zum Schließen …" _
  exit 1
fi

cd "$ordner/server"

# Sprachmodell (für den Eintrag): bei „ollama:…“ Ollama starten und das Modell holen, falls es fehlt.
# Ohne Sprachmodell läuft der Server trotzdem; Einträge bleiben dann mit Fehler stehen.
llm="$(sed -n '/^\[llm\]/,/^\[/ s/^modell = "\(.*\)"/\1/p' chairside.toml 2>/dev/null | head -n 1)"
llm="${llm:-ollama:qwen3.5:9b}"
if [[ "$llm" == ollama:* ]]; then
  modell="${llm#ollama:}"
  if ! command -v ollama >/dev/null 2>&1; then
    echo "Hinweis: Ollama fehlt. Einmal das Setup ausführen: bash \"$ordner/scripts/setup-mac.sh\""
  else
    if ! curl -fsS http://127.0.0.1:11434/api/tags >/dev/null 2>&1; then
      echo "Starte Ollama …"
      brew services start ollama >/dev/null 2>&1 || open -ga Ollama 2>/dev/null || (ollama serve >/dev/null 2>&1 &)
      for _ in $(seq 1 30); do
        curl -fsS http://127.0.0.1:11434/api/tags >/dev/null 2>&1 && break
        sleep 1
      done
    fi
    if ! curl -fsS http://127.0.0.1:11434/api/tags >/dev/null 2>&1; then
      echo "Hinweis: Ollama antwortet nicht. Einträge entstehen erst, wenn es läuft (brew services restart ollama)."
    elif ! ollama list 2>/dev/null | awk 'NR>1 {print $1}' | grep -qx "$modell"; then
      echo "Lade Sprachmodell $modell (einmalig, einige GB) …"
      ollama pull "$modell" || echo "Hinweis: Modell konnte nicht geladen werden."
    else
      echo "Sprachmodell bereit: $modell"
    fi
  fi
fi

# Fachversion: leer = wie in chairside.toml (Standard Zahnmedizin). Chairside-Testmodus-Urologie.command setzt sie.
fach="${CHAIRSIDE_FACH:-}"
uv run chairside ${fach:+--fach "$fach"} server testmodus "$@" || {
  echo
  read -r -p "Der Server ist beendet (siehe oben). Enter zum Schließen …" _
}
