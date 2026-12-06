"""Gemeinsame Auswertung der Whisper-Segmente (mlx-whisper und faster-whisper)."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any


def fasse_zusammen(segmente: Iterable[Any]) -> tuple[str, float | None, float | None, float | None]:
    """Text und nach Dauer gewichtete Mittelwerte von avg_logprob, no_speech_prob, compression_ratio."""
    texte: list[str] = []
    summen = [0.0, 0.0, 0.0]
    gewicht = 0.0
    for s in segmente:
        get = s.get if isinstance(s, dict) else lambda k, s=s: getattr(s, k, None)
        texte.append(str(get("text") or "").strip())
        dauer = max(0.01, float(get("end") or 0) - float(get("start") or 0))
        for i, k in enumerate(("avg_logprob", "no_speech_prob", "compression_ratio")):
            summen[i] += float(get(k) or 0.0) * dauer
        gewicht += dauer
    text = " ".join(t for t in texte if t)
    if gewicht == 0:
        return text, None, None, None
    return text, summen[0] / gewicht, summen[1] / gewicht, summen[2] / gewicht
