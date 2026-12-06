"""Whisper über CTranslate2 (NVIDIA-Karte oder CPU): `uv sync --extra nvidia`."""

from __future__ import annotations

from chairside.audio import Signal
from chairside.pipeline.asr import AsrErgebnis
from chairside.pipeline.asr._whisper_gemeinsam import fasse_zusammen


class FasterWhisper:
    name = "faster-whisper"

    def __init__(self, modell_id: str, temperaturen: list[float], max_compression_ratio: float) -> None:
        try:
            from faster_whisper import WhisperModel
        except ImportError as exc:
            raise RuntimeError("faster-whisper fehlt: `uv sync --extra nvidia`") from exc
        self.modell = WhisperModel(modell_id, device="auto", compute_type="default")
        self.temperaturen = list(temperaturen)
        self.max_cr = max_compression_ratio

    def transkribiere(self, signal: Signal, rate: int, kontext: str, sprache: str | None) -> AsrErgebnis:
        segmente, info = self.modell.transcribe(
            signal,
            language=sprache,
            initial_prompt=kontext or None,
            temperature=self.temperaturen,
            compression_ratio_threshold=self.max_cr,
            condition_on_previous_text=False,
            vad_filter=False,
            beam_size=5,
        )
        text, lp, nsp, cr = fasse_zusammen(list(segmente))
        return AsrErgebnis(text, str(info.language or sprache or ""), lp, nsp, cr)
