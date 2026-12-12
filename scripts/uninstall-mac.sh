#!/usr/bin/env bash
# Chairside: alles wieder entfernen, was scripts/setup-mac.sh (und die Apps) am Mac angelegt haben.
#
#   bash ~/Entwicklung/Chairside/scripts/uninstall-mac.sh
#
# Ablauf: Das Skript sucht zuerst, was da ist, fragt dann für jeden Punkt einzeln (Enter = Vorschlag
# in Großbuchstaben), zeigt die fertige Liste und löscht erst nach der Eingabe „ja“.
#
# Vorschläge:
#   - Chairside-eigene Dinge (Repo mit daten/ und ausgabe/, Modelle, App-Schlüssel): ja.
#   - Werkzeuge, die es auch ohne Chairside geben kann (Ollama, uv, git, Audacity, XcodeGen,
#     Homebrew): nein. Ausnahme: Das Setup hat sich gemerkt, dass es das Werkzeug selbst neu
#     installiert hat (Protokoll in ~/Library/Application Support/Chairside/setup-protokoll.txt).
#   - Xcode und die Command Line Tools entfernt das Skript nie; es sagt nur, wie es geht.
#
# Optionen:
#   --ziel PFAD    wo das Repo liegt (Standard: das Repo, in dem das Skript liegt, sonst
#                  ~/Entwicklung/Chairside)
#   --trocken      nur anzeigen, was entfernt würde; nichts löschen
#   --hilfe        diese Hilfe

set -uo pipefail

fett=$'\033[1m'
gruen=$'\033[32m'
gelb=$'\033[33m'
rot=$'\033[31m'
normal=$'\033[0m'
schritt() { printf '\n%s==> %s%s\n' "$fett" "$1" "$normal"; }
ok() { printf '%s✓%s %s\n' "$gruen" "$normal" "$1"; }
warnung() { printf '%s!%s %s\n' "$gelb" "$normal" "$1"; }
fehler() { printf '%s✗%s %s\n' "$rot" "$normal" "$1" >&2; }
abbruch() {
  fehler "$1"
  exit 1
}

PROTOKOLL="$HOME/Library/Application Support/Chairside/setup-protokoll.txt"
HF_CACHE="${HF_HUB_CACHE:-${HF_HOME:-$HOME/.cache/huggingface}/hub}"
MAC_BUNDLE="at.chairside.mac"
IPAD_BUNDLE="at.chairside.ipad"
SCHLUESSELBUND_DIENST="at.chairside.app"

# Gewählte Punkte: Kennung und Beschreibung, in derselben Reihenfolge
GEWAEHLT=()
BESCHREIBUNG=()
FEHLGESCHLAGEN=0

# Frage mit Vorschlag. $1 = Frage, $2 = j oder n (Vorschlag). Liest vom Terminal, auch wenn das
# Skript über eine Pipe kam.
frage() {
  local antwort hinweis="[j/N]"
  [[ "$2" == "j" ]] && hinweis="[J/n]"
  printf '%s %s ' "$1" "$hinweis"
  read -r antwort </dev/tty || antwort=""
  antwort="$(printf '%s' "$antwort" | tr '[:upper:]' '[:lower:]')"
  [[ -z "$antwort" ]] && antwort="$2"
  [[ "$antwort" == j* || "$antwort" == y* ]]
}

waehle() { # $1 = Kennung, $2 = Beschreibung
  GEWAEHLT+=("$1")
  BESCHREIBUNG+=("$2")
}

gewaehlt() {
  local k
  for k in "${GEWAEHLT[@]+"${GEWAEHLT[@]}"}"; do [[ "$k" == "$1" ]] && return 0; done
  return 1
}

# Hat das Setup diesen Eintrag ins Protokoll geschrieben (also selbst neu installiert)?
vom_setup() { grep -qsx "$1" "$PROTOKOLL"; }
vorschlag() { if vom_setup "$1"; then echo j; else echo n; fi; }
herkunft() { if vom_setup "$1"; then echo "vom Setup installiert"; else echo "war evtl. schon vorher da"; fi; }

groesse() { du -sh "$1" 2>/dev/null | awk '{print $1}'; }

ausfuehren() { # führt aus, merkt sich Fehler, bricht aber nicht ab
  if "$@"; then return 0; fi
  fehler "fehlgeschlagen: $*"
  FEHLGESCHLAGEN=1
  return 1
}

main() {
  local ziel="" trocken=0
  while [[ $# -gt 0 ]]; do
    case "$1" in
      --ziel) ziel="$2"; shift 2 ;;
      --trocken) trocken=1; shift ;;
      --hilfe | -h) echo "Optionen: --ziel PFAD, --trocken (nur anzeigen), --hilfe (Details im Skriptkopf)"; exit 0 ;;
      *) abbruch "Unbekannte Option: $1 (siehe --hilfe)" ;;
    esac
  done

  [[ "$(uname -s)" == "Darwin" ]] || abbruch "Dieses Skript ist für macOS."
  [[ -r /dev/tty ]] || abbruch "Kein Terminal für Rückfragen. Bitte direkt im Terminal starten."

  if ! command -v brew >/dev/null 2>&1 && [[ -x /opt/homebrew/bin/brew ]]; then
    eval "$(/opt/homebrew/bin/brew shellenv)"
  fi
  local hat_brew=0
  command -v brew >/dev/null 2>&1 && hat_brew=1

  # Repo finden (wie im Setup)
  if [[ -z "$ziel" ]]; then
    local hier=""
    if cd "$(dirname "${BASH_SOURCE[0]:-$0}")" 2>/dev/null; then
      hier="$(git rev-parse --show-toplevel 2>/dev/null || true)"
      cd - >/dev/null || true
    fi
    if [[ -n "$hier" ]] && grep -qs '^name = "chairside"' "$hier/server/pyproject.toml"; then
      ziel="$hier"
    else
      ziel="$HOME/Entwicklung/Chairside"
    fi
  fi
  ziel="${ziel%/}"
  cd "$HOME" || abbruch "Kann nicht nach $HOME wechseln."

  echo "${fett}Chairside entfernen${normal}"
  if ((trocken)); then echo "Probelauf (--trocken): Es wird nichts gelöscht."; fi
  if [[ -f "$PROTOKOLL" ]]; then
    ok 'Setup-Protokoll gefunden: Was das Setup selbst installiert hat, ist mit „J“ vorgeschlagen.'
  else
    warnung 'Kein Setup-Protokoll gefunden. Bei Werkzeugen ist deshalb „nein“ vorgeschlagen.'
  fi
  echo "Enter übernimmt den Vorschlag (Großbuchstabe)."

  # -------------------------------------------------------------------------------------------
  schritt "Chairside selbst"

  # Ollama-Modell aus chairside.toml merken, bevor das Repo weg ist
  local modelle=()
  if [[ -f "$ziel/server/chairside.toml" ]]; then
    local m
    m="$(sed -nE '/^\[llm\]/,/^\[/ s|^modell = "ollama:(.*)"|\1|p' "$ziel/server/chairside.toml" | head -1)"
    [[ -n "$m" ]] && modelle+=("$m")
  fi

  if [[ -d "$ziel" ]]; then
    if ! grep -qs '^name = "chairside"' "$ziel/server/pyproject.toml"; then
      warnung "$ziel sieht nicht nach dem Chairside-Repo aus; ich fasse es nicht an."
    else
      echo "Repo: $ziel ($(groesse "$ziel"))"
      local p
      for p in daten ausgabe; do
        [[ -d "$ziel/$p" ]] && warnung "  enthält $p/ ($(groesse "$ziel/$p")): Aufnahmen, Server-Datenbank, Hauptschlüssel, Zertifikate, Ergebnisse"
      done
      if [[ -n "$(git -C "$ziel" status --porcelain 2>/dev/null | grep -v '^??' || true)" ]]; then
        warnung "  hat geänderte Dateien, die nicht committet sind (git status)"
      fi
      local nicht_gepusht
      nicht_gepusht="$(git -C "$ziel" log --branches --not --remotes --oneline 2>/dev/null | wc -l | tr -d ' ')"
      if [[ "$nicht_gepusht" != "0" ]]; then
        warnung "  hat $nicht_gepusht Commit(s), die noch nicht auf GitHub sind"
      fi
      if frage "Repo samt daten/, ausgabe/ und Python-Umgebung löschen?" j; then
        waehle repo "Repo $ziel (inkl. daten/, ausgabe/, .venv) – endgültig, nicht im Papierkorb"
      fi
    fi
  else
    ok "Kein Repo unter $ziel (sonst: --ziel PFAD)"
  fi

  # Whisper-Modelle (Hugging Face)
  local hf_ordner=()
  if [[ -d "$HF_CACHE" ]]; then
    local d
    for d in "$HF_CACHE"/models--mlx-community--whisper-large-v3-turbo*; do
      [[ -d "$d" ]] && hf_ordner+=("$d")
    done
  fi
  if ((${#hf_ordner[@]})); then
    local summe
    summe="$(du -shc "${hf_ordner[@]}" 2>/dev/null | tail -1 | awk '{print $1}')"
    echo "Spracherkennung (Whisper): ${#hf_ordner[@]} Modell(e) in $HF_CACHE, $summe"
    if frage "Whisper-Modelle löschen?" j; then
      waehle whisper "Whisper-Modelle ($summe) in $HF_CACHE"
    fi
  else
    ok "Keine Whisper-Modelle im Hugging-Face-Cache"
  fi

  # Ollama-Modelle (nur die von Chairside; ganz Ollama kommt weiter unten)
  local ollama_modelle=()
  if command -v ollama >/dev/null 2>&1; then
    local liste
    liste="$(ollama list 2>/dev/null | awk 'NR>1 {print $1}' || true)"
    if [[ -z "$liste" ]] && ! curl -fsS http://127.0.0.1:11434/api/tags >/dev/null 2>&1; then
      warnung "Ollama läuft nicht; ich kann die Modelle nicht auflisten. (brew services start ollama)"
    fi
    local name
    for name in $liste; do
      if [[ "$name" == qwen3.5:* ]] || { ((${#modelle[@]})) && [[ "$name" == "${modelle[0]}" ]]; }; then
        ollama_modelle+=("$name")
      fi
    done
    if ((${#ollama_modelle[@]})); then
      echo "Sprachmodell(e) in Ollama: ${ollama_modelle[*]}"
      if frage "Diese Ollama-Modelle löschen?" j; then
        waehle ollama_modelle "Ollama-Modelle: ${ollama_modelle[*]}"
      fi
    else
      ok "Keine Chairside-Modelle in Ollama"
    fi
  fi

  # Apps: Schlüsselbund, Einstellungen, Xcode-Zwischenstände, Simulator
  local hat_schluessel=0 hat_defaults=0 derived=() hat_simctl=0
  security find-generic-password -s "$SCHLUESSELBUND_DIENST" >/dev/null 2>&1 && hat_schluessel=1
  defaults read "$MAC_BUNDLE" >/dev/null 2>&1 && hat_defaults=1
  local d2
  for d2 in "$HOME/Library/Developer/Xcode/DerivedData"/Chairside-*; do
    [[ -d "$d2" ]] && derived+=("$d2")
  done
  xcrun --find simctl >/dev/null 2>&1 && hat_simctl=1
  if ((hat_schluessel || hat_defaults || ${#derived[@]} || hat_simctl)); then
    echo "Apps:"
    ((hat_schluessel)) && echo "  Geräteschlüssel und Anmeldedaten im Schlüsselbund (Dienst $SCHLUESSELBUND_DIENST)"
    ((hat_defaults)) && echo "  Einstellungen der Mac-App ($MAC_BUNDLE: Kopplung, Praxis, Touch ID)"
    ((${#derived[@]})) && echo "  Xcode-Zwischenstände: ${derived[*]}"
    ((hat_simctl)) && echo "  iPad-App in den Simulatoren ($IPAD_BUNDLE), falls installiert"
    if frage "App-Daten entfernen? (Die Geräte sind danach am Server entkoppelt.)" j; then
      waehle apps "App-Daten: Schlüsselbund, Einstellungen, Xcode-Zwischenstände, Simulator-App"
    fi
  else
    ok "Keine App-Daten gefunden"
  fi
  local mac_app=""
  [[ -d "/Applications/Chairside.app" ]] && mac_app="/Applications/Chairside.app"
  if [[ -n "$mac_app" ]] && frage "$mac_app löschen?" j; then
    waehle mac_app "$mac_app"
  fi

  if [[ -f "$PROTOKOLL" ]] || [[ -d "$(dirname "$PROTOKOLL")" ]]; then
    waehle protokoll "Setup-Protokoll $(dirname "$PROTOKOLL")"
  fi

  # -------------------------------------------------------------------------------------------
  schritt "Werkzeuge (kann es auch ohne Chairside geben)"

  if ((hat_brew)) && brew list --formula ollama >/dev/null 2>&1; then
    echo "Ollama: Programm, Hintergrunddienst und ALLE Modelle in ~/.ollama ($(groesse "$HOME/.ollama")) – $(herkunft brew:ollama)"
    if frage "Ollama ganz entfernen?" "$(vorschlag brew:ollama)"; then
      waehle ollama "Ollama (Programm, Dienst, ~/.ollama mit allen Modellen)"
    fi
  fi

  if ((hat_brew)) && brew list --cask audacity >/dev/null 2>&1; then
    echo "Audacity – $(herkunft cask:audacity)"
    if frage "Audacity entfernen?" "$(vorschlag cask:audacity)"; then
      waehle audacity "Audacity"
    fi
  elif [[ -d /Applications/Audacity.app ]]; then
    ok "Audacity ist nicht über Homebrew installiert; bleibt."
  fi

  if ((hat_brew)) && brew list --formula xcodegen >/dev/null 2>&1; then
    echo "XcodeGen (für die Apps) – $(herkunft brew:xcodegen)"
    if frage "XcodeGen entfernen?" "$(vorschlag brew:xcodegen)"; then
      waehle xcodegen "XcodeGen"
    fi
  fi

  if ((hat_brew)) && brew list --formula uv >/dev/null 2>&1; then
    local uv_cache="$HOME/.cache/uv" uv_py="$HOME/.local/share/uv"
    echo "uv mit Cache ($(groesse "$uv_cache")) und Python-Versionen ($(groesse "$uv_py")) – $(herkunft brew:uv)"
    if frage "uv entfernen?" "$(vorschlag brew:uv)"; then
      waehle uv "uv (Programm, ~/.cache/uv, ~/.local/share/uv)"
    fi
  fi

  if [[ -d "$HOME/.cache/pre-commit" ]]; then
    echo "pre-commit-Cache ~/.cache/pre-commit ($(groesse "$HOME/.cache/pre-commit")), auch von anderen Projekten genutzt – $(herkunft precommit)"
    if frage "pre-commit-Cache löschen?" "$(vorschlag precommit)"; then
      waehle precommit "pre-commit-Cache"
    fi
  fi

  if ((hat_brew)) && brew list --formula git >/dev/null 2>&1; then
    echo "git aus Homebrew (das von Apple bleibt) – $(herkunft brew:git)"
    if frage "git aus Homebrew entfernen?" "$(vorschlag brew:git)"; then
      waehle git "git (Homebrew)"
    fi
  fi

  if ((hat_brew)); then
    echo "Homebrew selbst – $(herkunft homebrew). Entfernt ALLES, was über Homebrew installiert ist."
    if frage "Homebrew komplett deinstallieren?" n; then
      waehle homebrew "Homebrew komplett (offizielles Deinstallationsskript, fragt nach dem Mac-Passwort)"
    fi
  fi

  # -------------------------------------------------------------------------------------------
  schritt "Übersicht"
  if ((${#GEWAEHLT[@]} == 0)); then
    ok "Nichts ausgewählt. Es bleibt alles, wie es ist."
    exit 0
  fi
  echo "Das wird entfernt:"
  local i
  for i in "${!BESCHREIBUNG[@]}"; do echo "  - ${BESCHREIBUNG[$i]}"; done
  echo
  echo "Bleibt immer: Xcode, Xcode Command Line Tools, FileVault-Einstellung."
  if ((trocken)); then
    echo "Probelauf: nichts gelöscht."
    exit 0
  fi
  local bestaetigung
  printf '%sWirklich löschen? Tippe „ja“:%s ' "$fett" "$normal"
  read -r bestaetigung </dev/tty || bestaetigung=""
  [[ "$bestaetigung" == "ja" ]] || abbruch "Abgebrochen. Nichts gelöscht."

  # -------------------------------------------------------------------------------------------
  schritt "Entfernen"

  # Ollama-Modelle nur einzeln, wenn Ollama nicht ohnehin ganz geht
  if gewaehlt ollama_modelle && ! gewaehlt ollama; then
    local om
    for om in "${ollama_modelle[@]}"; do ausfuehren ollama rm "$om" >/dev/null && ok "Ollama-Modell $om"; done
  fi
  if gewaehlt ollama; then
    brew services stop ollama >/dev/null 2>&1 || true
    ausfuehren brew uninstall ollama && ok "Ollama-Programm"
    ausfuehren rm -rf "$HOME/.ollama" && ok "Ollama-Daten ($HOME/.ollama)"
  fi

  if gewaehlt whisper; then
    ausfuehren rm -rf "${hf_ordner[@]}" && ok "Whisper-Modelle"
    rmdir "$HF_CACHE" "$(dirname "$HF_CACHE")" 2>/dev/null || true
  fi

  if gewaehlt apps; then
    local n=0
    while security delete-generic-password -s "$SCHLUESSELBUND_DIENST" >/dev/null 2>&1; do n=$((n + 1)); done
    ((n)) && ok "$n Eintrag/Einträge im Schlüsselbund"
    defaults delete "$MAC_BUNDLE" >/dev/null 2>&1 && ok "Einstellungen der Mac-App"
    rm -rf "$HOME/Library/Preferences/$MAC_BUNDLE.plist" "$HOME/Library/Caches/$MAC_BUNDLE" \
      "$HOME/Library/HTTPStorages/$MAC_BUNDLE" "$HOME/Library/Saved Application State/$MAC_BUNDLE.savedState" 2>/dev/null || true
    if ((${#derived[@]})); then ausfuehren rm -rf "${derived[@]}" && ok "Xcode-Zwischenstände"; fi
    if ((hat_simctl)); then
      local udid
      for udid in $(xcrun simctl list devices 2>/dev/null | grep -oE '[0-9A-F]{8}-([0-9A-F]{4}-){3}[0-9A-F]{12}'); do
        xcrun simctl uninstall "$udid" "$IPAD_BUNDLE" >/dev/null 2>&1 || true
      done
      ok "iPad-App aus den Simulatoren"
    fi
    tccutil reset Microphone "$MAC_BUNDLE" >/dev/null 2>&1 || true
  fi
  if gewaehlt mac_app; then ausfuehren rm -rf "$mac_app" && ok "$mac_app"; fi

  if gewaehlt repo; then
    ausfuehren rm -rf "$ziel" && ok "Repo $ziel"
    rmdir "$(dirname "$ziel")" 2>/dev/null && ok "leeren Ordner $(dirname "$ziel")"
  fi

  if gewaehlt audacity; then ausfuehren brew uninstall --cask audacity && ok "Audacity"; fi
  if gewaehlt xcodegen; then ausfuehren brew uninstall xcodegen && ok "XcodeGen"; fi
  if gewaehlt uv; then
    ausfuehren brew uninstall uv && ok "uv"
    ausfuehren rm -rf "$HOME/.cache/uv" "$HOME/.local/share/uv" && ok "uv-Cache und Python-Versionen"
  fi
  if gewaehlt precommit; then ausfuehren rm -rf "$HOME/.cache/pre-commit" && ok "pre-commit-Cache"; fi
  if gewaehlt git; then ausfuehren brew uninstall git && ok "git (Homebrew)"; fi

  if gewaehlt homebrew; then
    echo "Homebrew wird entfernt. Dabei fragt macOS nach deinem Mac-Passwort."
    if ausfuehren /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/uninstall.sh)"; then
      ok "Homebrew"
      if grep -qs 'brew shellenv' "$HOME/.zprofile"; then
        ausfuehren sed -i '' '/brew shellenv/d' "$HOME/.zprofile" && ok "Homebrew-Zeile aus ~/.zprofile"
      fi
    fi
  fi

  if gewaehlt protokoll; then rm -rf "$(dirname "$PROTOKOLL")" 2>/dev/null || true; fi

  # -------------------------------------------------------------------------------------------
  schritt "Fertig"
  if ((FEHLGESCHLAGEN)); then
    warnung "Nicht alles hat geklappt (rote Zeilen oben)."
  else
    ok "Alles Ausgewählte ist entfernt."
  fi
  cat <<EOF

Nicht angefasst:
  - Xcode (App Store): wie jede App in den Papierkorb ziehen.
  - Command Line Tools: sudo rm -rf /Library/Developer/CommandLineTools
  - Am Server gekoppelte Geräte: Der Server lag im Repo-Ordner (daten/server); ist der weg, gibt es
    auch keine Kopplungen mehr.
EOF
  exit "$FEHLGESCHLAGEN"
}

# Alles steht in main (das selbst mit exit endet), damit bash das Skript vollständig gelesen hat,
# bevor es womöglich den Ordner löscht, in dem es selbst liegt.
main "$@"
