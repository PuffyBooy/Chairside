"""Halluzinationsfilter (Plan 6.3, Schritt 6), deterministisch."""

from __future__ import annotations

import re

from chairside.config import AsrEinstellungen
from chairside.modelle import Abschnitt


def _norm(t: str) -> str:
    return re.sub(r"[^\wäöüß ]", "", t.lower()).strip()


def kuerze_wiederholungen(text: str) -> tuple[str, bool]:
    """Derselbe Satz ≥ 3× hintereinander → einmal behalten."""
    saetze = re.split(r"(?<=[.!?])\s+", text.strip())
    ergebnis: list[str] = []
    gekuerzt = False
    i = 0
    while i < len(saetze):
        j = i
        while j + 1 < len(saetze) and _norm(saetze[j + 1]) == _norm(saetze[i]) and _norm(saetze[i]):
            j += 1
        if j - i + 1 >= 3:
            gekuerzt = True
            ergebnis.append(saetze[i])
        else:
            ergebnis.extend(saetze[i : j + 1])
        i = j + 1
    return " ".join(ergebnis), gekuerzt


def filtere(abschnitt: Abschnitt, e: AsrEinstellungen) -> None:
    """Setzt `verworfen_grund` oder kürzt Wiederholungen. Verworfene Abschnitte bleiben erhalten."""
    if not abschnitt.text.strip():
        abschnitt.verworfen_grund = "leer"
        return
    if (
        abschnitt.no_speech_prob is not None
        and abschnitt.avg_logprob is not None
        and abschnitt.no_speech_prob > e.verwerfen_no_speech_prob
        and abschnitt.avg_logprob < e.verwerfen_avg_logprob
    ):
        abschnitt.verworfen_grund = "keine_sprache"
        return
    rest = _norm(abschnitt.text)
    for floskel in e.floskeln:
        rest = rest.replace(_norm(floskel), "")
    if not rest.strip():
        abschnitt.verworfen_grund = "floskel"
        return
    abschnitt.text, gekuerzt = kuerze_wiederholungen(abschnitt.text)
    if gekuerzt:
        abschnitt.text += " [Wiederholung gekürzt]"
