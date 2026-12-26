"""Deterministische Normalisierung (Plan 6.5).

Erzeugt eine zweite Fassung `text_norm` mit Ziffern und Annotationen für Zähne und Flächen.
Der Rohtext bleibt unverändert; Zitate beziehen sich immer auf den Rohtext.
"""

from __future__ import annotations

from chairside.modelle import Abschnitt, Annotation
from chairside.normalisierung.fdi import finde_zaehne, ist_gueltige_fdi
from chairside.normalisierung.flaechen import finde_flaechen, flaechen_passen
from chairside.normalisierung.zahlen import zahlwoerter_zu_ziffern

__all__ = [
    "finde_flaechen",
    "finde_zaehne",
    "flaechen_passen",
    "ist_gueltige_fdi",
    "normalisiere",
    "normalisiere_abschnitt",
    "zahlwoerter_zu_ziffern",
]


def normalisiere(text: str, zaehne: bool = True) -> tuple[str, list[Annotation]]:
    """`zaehne=False` (Fächer ohne Zahnschema): nur Zahlen, sonst würde „36 Milliliter“ zu Zahn 36."""
    norm, paare = zahlwoerter_zu_ziffern(text)
    if not zaehne:
        return norm, []
    annotationen = finde_zaehne(norm, paare) + finde_flaechen(norm)
    annotationen.sort(key=lambda a: a.start)
    return norm, annotationen


def normalisiere_abschnitt(abschnitt: Abschnitt, zaehne: bool = True) -> None:
    abschnitt.text_norm, abschnitt.annotationen = normalisiere(abschnitt.text, zaehne)
