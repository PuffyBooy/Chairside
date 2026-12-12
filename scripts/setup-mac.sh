#!/usr/bin/env bash
# Chairside: Einrichtung am Mac mit einem Befehl.
#
#   bash -c "$(curl -fsSL https://raw.githubusercontent.com/PuffyBooy/Chairside/main/scripts/setup-mac.sh)"
#
# oder im geklonten Repo:  scripts/setup-mac.sh
#
# Das Skript ist idempotent: Ein zweiter Lauf aktualisiert alles (git pull, uv sync, Modelle) und
# überspringt, was schon da ist. Es fragt nur nach dem Mac-Passwort, wenn Homebrew installiert wird.
#
# Optionen:
#   --branch NAME      main (Standard, stabil) oder test (zum Ausprobieren neuer Stände)
#   --ziel PFAD        wohin das Repo kommt (Standard: ~/Entwicklung/Chairside)
#   --modell NAME      Ollama-Modell (Standard: nach Arbeitsspeicher, qwen3.5:9b oder qwen3.5:4b)
#   --ohne-modelle     keine großen Downloads (Sprachmodell, Whisper)
#   --ohne-audacity    Audacity (zum Aufnehmen mit dem DJI-Empfänger) nicht installieren
#   --hilfe            diese Hilfe

set -euo pipefail

REPO_URL="https://github.com/PuffyBooy/Chairside.git"
BRANCH="main"
ZIEL="$HOME/Entwicklung/Chairside"
MODELL=""
MIT_MODELLEN=1
MIT_AUDACITY=1
WHISPER_REPOS=("mlx-community/whisper-large-v3-turbo" "mlx-community/whisper-large-v3-turbo-german-f16")

fett=$'\033[1m'
gruen=$'\033[32m'
gelb=$'\033[33m'
rot=$'\033[31m'
normal=$'\033[0m'
schritt() { printf '\n%s==> %s%s\n' "$fett" "$1" "$normal"; }
ok() { printf '%s✓%s %s\n' "$gruen" "$normal" "$1"; }
warnung() { printf '%s!%s %s\n' "$gelb" "$normal" "$1"; }
abbruch() {
  printf '%s✗ %s%s\n' "$rot" "$1" "$normal" >&2
  exit 1
}
# Merkt sich, was dieses Skript selbst neu installiert hat. scripts/uninstall-mac.sh schlägt dann
# genau das zum Entfernen vor und lässt Werkzeuge in Ruhe, die schon vorher da waren.
PROTOKOLL="$HOME/Library/Application Support/Chairside/setup-protokoll.txt"
merke() {
  mkdir -p "$(dirname "$PROTOKOLL")"
  grep -qsx "$1" "$PROTOKOLL" || echo "$1" >>"$PROTOKOLL"
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --branch) BRANCH="$2"; shift 2 ;;
    --ziel) ZIEL="$2"; shift 2 ;;
    --modell) MODELL="$2"; shift 2 ;;
    --ohne-modelle) MIT_MODELLEN=0; shift ;;
    --ohne-audacity) MIT_AUDACITY=0; shift ;;
    --hilfe | -h) echo "Optionen: --branch main|test, --ziel PFAD, --modell NAME, --ohne-modelle, --ohne-audacity (Details im Skriptkopf)"; exit 0 ;;
    *) abbruch "Unbekannte Option: $1 (siehe --hilfe)" ;;
  esac
done

# ---------------------------------------------------------------------------------------------
schritt "Rechner prüfen"
[[ "$(uname -s)" == "Darwin" ]] || abbruch "Dieses Skript ist für macOS."
[[ "$(uname -m)" == "arm64" ]] || abbruch "Apple Silicon (M1 oder neuer) nötig; Whisper über MLX läuft nur dort."
RAM_GB=$(($(sysctl -n hw.memsize) / 1024 / 1024 / 1024))
ok "macOS $(sw_vers -productVersion), Apple Silicon, ${RAM_GB} GB Arbeitsspeicher"
if [[ -z "$MODELL" ]]; then
  if ((RAM_GB >= 16)); then MODELL="qwen3.5:9b"; else MODELL="qwen3.5:4b"; fi
fi
FREI_GB=$(df -g "$HOME" | awk 'NR==2 {print $4}')
if ((FREI_GB < 25)); then
  warnung "Nur ${FREI_GB} GB frei. Modelle und Werkzeuge brauchen ca. 15–20 GB."
fi

# ---------------------------------------------------------------------------------------------
schritt "Apple-Entwicklerwerkzeuge (Xcode Command Line Tools)"
if xcode-select -p >/dev/null 2>&1; then
  ok "schon installiert"
else
  xcode-select --install || true
  echo "Ein Fenster zur Installation ist aufgegangen. Bitte dort auf 'Installieren' klicken."
  until xcode-select -p >/dev/null 2>&1; do sleep 10; done
  merke clt
  ok "installiert"
fi

# ---------------------------------------------------------------------------------------------
schritt "Homebrew"
if ! command -v brew >/dev/null 2>&1 && [[ -x /opt/homebrew/bin/brew ]]; then
  eval "$(/opt/homebrew/bin/brew shellenv)"
fi
if command -v brew >/dev/null 2>&1; then
  ok "schon installiert"
else
  echo "Homebrew wird installiert. Dabei fragt macOS nach deinem Mac-Passwort."
  /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
  eval "$(/opt/homebrew/bin/brew shellenv)"
  merke homebrew
  ok "installiert"
fi
if ! grep -qs 'brew shellenv' "$HOME/.zprofile"; then
  # shellcheck disable=SC2016  # soll wörtlich in .zprofile stehen
  echo 'eval "$(/opt/homebrew/bin/brew shellenv)"' >>"$HOME/.zprofile"
  ok "Homebrew in ~/.zprofile eingetragen"
fi

# ---------------------------------------------------------------------------------------------
schritt "Werkzeuge: uv, git, ollama"
for w in uv git ollama; do
  brew list --formula "$w" >/dev/null 2>&1 || merke "brew:$w"
done
brew install uv git ollama
if ((MIT_AUDACITY)); then
  if [[ -d "/Applications/Audacity.app" ]]; then
    ok "Audacity schon installiert"
  else
    brew install --cask audacity
    merke cask:audacity
  fi
fi
ok "Werkzeuge bereit"

schritt "Ollama starten"
brew services start ollama >/dev/null 2>&1 || brew services restart ollama >/dev/null
for _ in $(seq 1 30); do
  if curl -fsS http://127.0.0.1:11434/api/tags >/dev/null 2>&1; then break; fi
  sleep 1
done
curl -fsS http://127.0.0.1:11434/api/tags >/dev/null 2>&1 || abbruch "Ollama antwortet nicht. Versuch: brew services restart ollama"
ok "Ollama läuft auf 127.0.0.1:11434 (nur lokal)"

# ---------------------------------------------------------------------------------------------
schritt "Repository"
HIER=""
if cd "$(dirname "${BASH_SOURCE[0]:-$0}")" 2>/dev/null; then
  HIER="$(git rev-parse --show-toplevel 2>/dev/null || true)"
  cd - >/dev/null
fi
if [[ -n "$HIER" ]] && grep -qs '^name = "chairside"' "$HIER/server/pyproject.toml"; then
  ZIEL="$HIER"
  ok "Skript läuft im Repo: $ZIEL"
elif [[ -d "$ZIEL/.git" ]]; then
  ok "schon geklont: $ZIEL"
else
  mkdir -p "$(dirname "$ZIEL")"
  git clone "$REPO_URL" "$ZIEL"
  ok "geklont nach $ZIEL"
fi
case "$ZIEL" in
  "$HOME/Documents"* | "$HOME/Desktop"* | *"Mobile Documents"* | *CloudStorage*)
    warnung "Das Repo liegt in einem Ordner, den iCloud oder ein Cloud-Dienst synchronisieren kann."
    warnung "Aufnahmen kämen so in die Cloud. Besser: --ziel ~/Entwicklung/Chairside"
    ;;
esac
cd "$ZIEL"
if [[ -n "$(git status --porcelain --untracked-files=no)" ]]; then
  warnung "Es gibt lokale Änderungen; ich wechsle den Branch nicht und ziehe nichts. (git status)"
else
  git fetch --quiet origin
  git switch --quiet "$BRANCH" 2>/dev/null || git switch --quiet -c "$BRANCH" --track "origin/$BRANCH"
  git pull --quiet --ff-only
  ok "Branch $BRANCH, Stand $(git log -1 --format='%h %s')"
fi

# ---------------------------------------------------------------------------------------------
schritt "Python-Umgebung (uv)"
cd "$ZIEL/server"
uv sync --extra mac --extra silero
if [[ ! -f chairside.toml ]]; then
  cp chairside.toml.beispiel chairside.toml
  ok "chairside.toml angelegt"
fi
# Modell in chairside.toml eintragen (nur die Zeile im Abschnitt [llm])
sed -i '' -E "/^\[llm\]/,/^\[/ s|^modell = \".*\"|modell = \"ollama:${MODELL}\"|" chairside.toml
ok "Sprachmodell in chairside.toml: ollama:${MODELL}"

schritt "Commit-Checks (pre-commit)"
cd "$ZIEL"
[[ -d "$HOME/.cache/pre-commit" ]] || merke precommit
uv run --project server pre-commit install --install-hooks --hook-type pre-commit --hook-type pre-push >/dev/null
ok "Prüfungen laufen ab jetzt vor jedem Commit (schnell) und vor jedem Push (Tests)"
if [[ -z "$(git config user.name || true)" ]]; then
  warnung "git kennt deinen Namen noch nicht: git config --global user.name \"Vorname Nachname\""
fi

# ---------------------------------------------------------------------------------------------
if ((MIT_MODELLEN)); then
  schritt "Modelle laden (einmalig, dauert je nach Internet 5–20 min)"
  ollama pull "$MODELL"
  ok "Sprachmodell $MODELL"
  cd "$ZIEL/server"
  for r in "${WHISPER_REPOS[@]}"; do
    uv run python -c "from huggingface_hub import snapshot_download; snapshot_download('$r')" >/dev/null
    ok "Spracherkennung $r"
  done
else
  warnung "Modelle übersprungen (--ohne-modelle). Später: ollama pull $MODELL"
fi

# ---------------------------------------------------------------------------------------------
schritt "Datenschutz am Mac"
if fdesetup status 2>/dev/null | grep -q "On"; then
  ok "FileVault ist an"
else
  warnung "FileVault ist AUS. Bitte einschalten: Systemeinstellungen → Datenschutz & Sicherheit → FileVault."
fi

schritt "Prüfung"
cd "$ZIEL/server"
uv run chairside einrichtung || true
uv run chairside verarbeite ../beispiele/rollenspiel-01.transkript.json \
  --llm "fake:../beispiele/rollenspiel-01.modellantwort.json" --aus "$ZIEL/ausgabe/setup-probe" >/dev/null
ok "Probelauf ohne Modell erfolgreich: $ZIEL/ausgabe/setup-probe/ergebnis.md"

cat <<EOF

${fett}Fertig.${normal} Nächste Schritte (Anleitung: docs/phase1-start.md, Abschnitt 2):

  cd $ZIEL/server
  uv run chairside verarbeite ../beispiele/rollenspiel-01.transkript.json
  uv run chairside testaudio ../beispiele/rollenspiel-02.transkript.json ../daten/golden-test/synth-02
  uv run chairside verarbeite ../daten/golden-test/synth-02/aufnahme.wav

Aktualisieren: dieses Skript einfach noch einmal laufen lassen (scripts/setup-mac.sh).
Neuen Stand zum Testen: scripts/setup-mac.sh --branch test
Alles wieder entfernen: scripts/uninstall-mac.sh (fragt vor jedem Punkt)
EOF
