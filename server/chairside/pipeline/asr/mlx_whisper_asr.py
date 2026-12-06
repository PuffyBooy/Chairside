"""Whisper über MLX (Apple-GPU). Nur auf Apple Silicon: `uv sync --extra mac`."""

from __future__ import annotations

from typing import Any

from chairside.audio import Signal
from chairside.pipeline.asr import AsrErgebnis
from chairside.pipeline.asr._whisper_gemeinsam import fasse_zusammen


class MlxWhisper:
    name = "mlx-whisper"

    def __init__(self, modell_id: str, temperaturen: list[float], max_compression_ratio: float) -> None:
        try:
            import mlx_whisper
        except ImportError as exc:  # pragma: no cover - nur am Mac
            raise RuntimeError("mlx-whisper fehlt. Am Mac: `uv sync --extra mac`") from exc
        self._mlx = mlx_whisper
        self.modell_id = modell_id
        self.temperaturen = tuple(temperaturen)
        self.max_cr = max_compression_ratio

    def transkribiere(self, signal: Signal, rate: int, kontext: str, sprache: str | None) -> AsrErgebnis:
        ergebnis: dict[str, Any] = self._mlx.transcribe(
            signal,
            path_or_hf_repo=self.modell_id,
            language=sprache,
            initial_prompt=kontext or None,
            temperature=self.temperaturen,
            compression_ratio_threshold=self.max_cr,
            condition_on_previous_text=False,
            word_timestamps=False,
            verbose=None,
        )
        text, lp, nsp, cr = fasse_zusammen(ergebnis.get("segments", []))
        return AsrErgebnis(text, str(ergebnis.get("language") or sprache or ""), lp, nsp, cr)
