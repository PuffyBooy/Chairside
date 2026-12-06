"""Fake-ASR für Tests: liefert vorgegebene Texte der Reihe nach, sonst leer."""

from __future__ import annotations

from chairside.audio import Signal
from chairside.pipeline.asr import AsrErgebnis


class FakeAsr:
    name = "fake"

    def __init__(self, texte: list[str] | None = None) -> None:
        self.texte = list(texte or [])

    def transkribiere(self, signal: Signal, rate: int, kontext: str, sprache: str | None) -> AsrErgebnis:
        text = self.texte.pop(0) if self.texte else ""
        return AsrErgebnis(text=text, sprache=sprache or "de", avg_logprob=-0.2, no_speech_prob=0.01)
