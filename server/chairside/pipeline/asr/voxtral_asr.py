"""Voxtral über transformers (experimentell): `uv sync --extra voxtral`.

Ehrlicher Hinweis: Dieser Weg ist nicht auf Apple-Hardware getestet. Voxtral kennt keinen
Kontext-Prompt wie Whisper und liefert keine Sicherheitswerte; der Halluzinationsfilter greift
deshalb nur über Floskeln und Wiederholungen. Für M0 reicht das, um die Wortfehlerrate zu vergleichen.
"""

from __future__ import annotations

from typing import Any

from chairside.audio import Signal
from chairside.pipeline.asr import AsrErgebnis


class Voxtral:
    name = "voxtral-mini"

    def __init__(self, modell_id: str, temperaturen: list[float], max_compression_ratio: float) -> None:
        try:
            import torch
            from transformers import AutoProcessor, VoxtralForConditionalGeneration
        except ImportError as exc:
            raise RuntimeError("Voxtral-Abhängigkeiten fehlen: `uv sync --extra voxtral`") from exc
        if torch.cuda.is_available():
            self.geraet = "cuda"
        elif torch.backends.mps.is_available():
            self.geraet = "mps"
        else:
            self.geraet = "cpu"
        self.torch = torch
        self.modell_id = modell_id
        self.processor = AutoProcessor.from_pretrained(modell_id)
        dtype = torch.bfloat16 if self.geraet != "cpu" else torch.float32
        self.modell = VoxtralForConditionalGeneration.from_pretrained(modell_id, torch_dtype=dtype).to(
            self.geraet
        )

    def transkribiere(self, signal: Signal, rate: int, kontext: str, sprache: str | None) -> AsrErgebnis:
        eingabe: Any = self.processor.apply_transcription_request(
            language=sprache or "de", audio=signal, sampling_rate=rate, model_id=self.modell_id
        )
        eingabe = eingabe.to(self.geraet, dtype=self.modell.dtype)
        with self.torch.no_grad():
            aus = self.modell.generate(**eingabe, max_new_tokens=500, do_sample=False)
        text = self.processor.batch_decode(aus[:, eingabe.input_ids.shape[1] :], skip_special_tokens=True)[0]
        return AsrErgebnis(text=str(text).strip(), sprache=sprache or "de")
