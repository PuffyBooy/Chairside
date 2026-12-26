#!/bin/bash
# Wie Chairside-Testmodus.command, aber in der Fachversion Urologie (eigener Datenordner, nur Platzhalterdaten).
# Immer nur eine der beiden Versionen starten. Mehr dazu: docs/urologie.md
set -euo pipefail
export CHAIRSIDE_FACH=urologie
exec "$(cd "$(dirname "$0")" && pwd)/Chairside-Testmodus.command" "$@"
