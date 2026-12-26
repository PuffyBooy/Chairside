"""Fachversionen: ein gemeinsamer Kern (Aufnahme, Sprecher, Prüfung, Freigabe, Übergabe), dazu je Fach
Schema, Prompt, Glossar, Leistungsregeln und Prüfregeln.

Ein Server hat genau ein Fach (`fach = "urologie"` in chairside.toml). Ein gespeicherter Entwurf trägt sein
Fach selbst (`fach` im Inhalt; fehlt es, ist es Zahnmedizin), damit er immer nach dem richtigen Schema
gelesen wird.
"""

from __future__ import annotations

from typing import Any

from chairside.fach.typ import Fach
from chairside.fach.urologie import UROLOGIE
from chairside.fach.zahnmedizin import ZAHNMEDIZIN

STANDARD = ZAHNMEDIZIN.id
FAECHER: dict[str, Fach] = {f.id: f for f in (ZAHNMEDIZIN, UROLOGIE)}

__all__ = ["FAECHER", "STANDARD", "Fach", "fach_von", "lade_fach"]


def lade_fach(name: str = STANDARD) -> Fach:
    if name not in FAECHER:
        raise ValueError(f"Unbekanntes Fach: {name} (möglich: {', '.join(sorted(FAECHER))})")
    return FAECHER[name]


def fach_von(entwurf: Any) -> Fach:
    """Fach eines Entwurfs. Unbekanntes gilt als Zahnmedizin und fällt dann bei der Schemaprüfung auf."""
    name = entwurf.get("fach") if isinstance(entwurf, dict) else None
    return FAECHER.get(str(name), ZAHNMEDIZIN)
