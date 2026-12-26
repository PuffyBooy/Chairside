"""Was eine Fachversion ausmacht. Reine Daten, keine Abhängigkeit vom Rest (auch config.py liest hier)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Fach:
    id: str
    name: str
    praxis_wort: str  # Einleitung für den Whisper-Kontext
    schema: str  # Datei in schemas/ (ohne .schema.json)
    regel_ordner: str  # Ordner in regeln/ mit den Leistungsregeln
    prompt: str
    glossar: tuple[str, ...]
    pflicht_aufklaerung_bei: tuple[str, ...]  # Therapietypen (V8)
    beispiel: str  # Beispielgespräch in beispiele/ für den Testmodus
    zaehne: bool = False  # Zahnnummern und Flächen erkennen und prüfen (V4, V5)
    termin_min: int = 20  # Abstand der freien Termine im Testmodus
    synonyme: Mapping[str, tuple[str, ...]] = field(default_factory=dict)  # Belegdeckung (V3)
    arztbrief: bool = False
