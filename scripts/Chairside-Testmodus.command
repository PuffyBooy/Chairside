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
uv run chairside server testmodus "$@" || {
  echo
  read -r -p "Der Server ist beendet (siehe oben). Enter zum Schließen …" _
}
