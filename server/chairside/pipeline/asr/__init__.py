"""Spracherkennung hinter einer Schnittstelle (Plan 6.3). Welches Modell gewinnt, entscheidet M0."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from chairside.audio import Signal


@dataclass
class AsrErgebnis:
    text: str
    sprache: str
    avg_logprob: float | None = None
    no_speech_prob: float | None = None
    compression_ratio: float | None = None


class Spracherkennung(Protocol):
    name: str

    def transkribiere(self, signal: Signal, rate: int, kontext: str, sprache: str | None) -> AsrErgebnis:
        """Ein Abschnitt (≤ 25 s, 16 kHz mono). `sprache=None` heißt automatisch erkennen."""
        ...


# Name → (Modul, Klasse, Modell-ID). Neue Kandidaten hier eintragen.
MODELLE: dict[str, tuple[str, str, str]] = {
    "mlx-whisper": ("mlx_whisper_asr", "MlxWhisper", "mlx-community/whisper-large-v3-turbo"),
    "mlx-whisper-german": (
        "mlx_whisper_asr",
        "MlxWhisper",
        "mlx-community/whisper-large-v3-turbo-german-f16",
    ),
    "faster-whisper": ("faster_whisper_asr", "FasterWhisper", "large-v3-turbo"),
    "voxtral-mini": ("voxtral_asr", "Voxtral", "mistralai/Voxtral-Mini-3B-2507"),
}


def erzeuge_asr(name: str, temperaturen: list[float], max_compression_ratio: float) -> Spracherkennung:
    """`name` ist ein Eintrag aus MODELLE, `fake`, oder `<backend>:<modell-id>` für eigene Modelle."""
    import importlib

    if name == "fake":
        from chairside.pipeline.asr.fake import FakeAsr

        return FakeAsr()
    if name in MODELLE:
        modul, klasse, modell_id = MODELLE[name]
    elif ":" in name:
        backend, modell_id = name.split(":", 1)
        if backend not in MODELLE:
            raise ValueError(f"Unbekanntes ASR-Backend: {backend}")
        modul, klasse, _ = MODELLE[backend]
    else:
        raise ValueError(f"Unbekanntes ASR-Modell: {name}. Möglich: {', '.join([*MODELLE, 'fake'])}")
    m = importlib.import_module(f"chairside.pipeline.asr.{modul}")
    asr: Spracherkennung = getattr(m, klasse)(modell_id, temperaturen, max_compression_ratio)
    asr.name = name
    return asr
