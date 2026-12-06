"""Deterministische Prüfung nach der Extraktion (Plan 7.1, Regeln V1–V14) und Rückfragen (7.2).

Grundsatz: Lieber eine Rückfrage zu viel als ein stiller Fehler. Ein Feld, dessen Zahn nicht belegt
ist, behält keinen geratenen Zahn, sondern bekommt `zahn_fdi = null` und eine Rückfrage.
"""

from chairside.pruefung.regeln import PruefErgebnis, pruefe

__all__ = ["PruefErgebnis", "pruefe"]
