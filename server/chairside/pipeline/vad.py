"""Sprach-Erkennung pro Kanal (VAD). Silero, wenn installiert; sonst eine einfache Energie-VAD."""

from __future__ import annotations

import logging
from typing import Protocol

import numpy as np

from chairside.audio import Signal
from chairside.config import VadEinstellungen

log = logging.getLogger(__name__)

Bereich = tuple[float, float]  # Sekunden


class Vad(Protocol):
    name: str

    def bereiche(self, signal: Signal, rate: int) -> list[Bereich]: ...


def _teile_lange(bereiche: list[Bereich], max_s: float) -> list[Bereich]:
    ergebnis: list[Bereich] = []
    for s, e in bereiche:
        while e - s > max_s:
            ergebnis.append((s, s + max_s))
            s += max_s
        ergebnis.append((s, e))
    return ergebnis


class EnergieVad:
    """Rahmen von 30 ms; Sprache, wenn ein Rahmen deutlich über dem Grundrauschen liegt.

    Einfach und ohne Modell. Reicht für Tests und als Rückfallebene; Silero ist robuster bei Lärm.
    """

    name = "energie"

    def __init__(self, e: VadEinstellungen) -> None:
        self.e = e

    def bereiche(self, signal: Signal, rate: int) -> list[Bereich]:
        rahmen = int(rate * 0.03)
        n = len(signal) // rahmen
        if n == 0:
            return []
        teile = signal[: n * rahmen].reshape(n, rahmen).astype(np.float64)
        db = 10 * np.log10(np.maximum(np.mean(teile**2, axis=1), 1e-12))
        rauschen = float(np.percentile(db, 10))
        schwelle = max(rauschen + self.e.energie_ueber_rauschen_db, -55.0)
        aktiv = db > schwelle
        bereiche: list[Bereich] = []
        start: int | None = None
        for i, a in enumerate(aktiv):
            if a and start is None:
                start = i
            elif not a and start is not None:
                bereiche.append((start * 0.03, i * 0.03))
                start = None
        if start is not None:
            bereiche.append((start * 0.03, n * 0.03))
        # kurze Pausen schließen, kurze Schnipsel verwerfen
        zusammen: list[Bereich] = []
        for s, e in bereiche:
            if zusammen and s - zusammen[-1][1] < self.e.min_pause_ms / 1000:
                zusammen[-1] = (zusammen[-1][0], e)
            else:
                zusammen.append((s, e))
        lang_genug = [(s, e) for s, e in zusammen if e - s >= self.e.min_sprechdauer_ms / 1000]
        return _teile_lange(lang_genug, self.e.max_abschnitt_s)


class SileroVad:
    name = "silero"

    def __init__(self, e: VadEinstellungen) -> None:
        from silero_vad import load_silero_vad

        self.e = e
        self.modell = load_silero_vad(onnx=True)

    def bereiche(self, signal: Signal, rate: int) -> list[Bereich]:
        import torch
        from silero_vad import get_speech_timestamps

        ts = get_speech_timestamps(
            torch.from_numpy(signal),
            self.modell,
            threshold=self.e.schwelle,
            sampling_rate=rate,
            min_speech_duration_ms=self.e.min_sprechdauer_ms,
            min_silence_duration_ms=self.e.min_pause_ms,
            max_speech_duration_s=self.e.max_abschnitt_s,
            return_seconds=True,
        )
        return [(float(t["start"]), float(t["end"])) for t in ts]


def erzeuge_vad(e: VadEinstellungen) -> Vad:
    if e.verfahren == "silero":
        try:
            return SileroVad(e)
        except ImportError:
            log.warning("Silero VAD nicht installiert (uv sync --extra silero); nehme Energie-VAD.")
    return EnergieVad(e)
