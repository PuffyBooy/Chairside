#!/usr/bin/env bash
# Erzeugt das Xcode-Projekt aus apps/project.yml und öffnet es.
# Einmalig nötig: Xcode aus dem App Store (nicht nur die Command Line Tools) und Homebrew.
set -euo pipefail
cd "$(dirname "$0")"

if ! xcode-select -p 2>/dev/null | grep -q "Xcode.app"; then
  echo "Bitte Xcode aus dem App Store installieren und einmal starten."
  echo "Danach: sudo xcode-select -s /Applications/Xcode.app"
  exit 1
fi
if ! command -v xcodegen >/dev/null 2>&1; then
  echo "Installiere XcodeGen (einmalig) ..."
  brew install xcodegen
  # Für scripts/uninstall-mac.sh: XcodeGen kam von uns, darf wieder weg
  mkdir -p "$HOME/Library/Application Support/Chairside"
  echo "brew:xcodegen" >>"$HOME/Library/Application Support/Chairside/setup-protokoll.txt"
fi

xcodegen generate --spec project.yml
open Chairside.xcodeproj
