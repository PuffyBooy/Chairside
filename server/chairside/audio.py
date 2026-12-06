"""Audio laden: Stereo-WAV (DJI Mic 2: links Ärzt:in, rechts Patient:in) → 16 kHz float32."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

import numpy as np
import numpy.typing as npt
import soundfile as sf
import soxr
from scipy.signal import butter, sosfilt

ZIEL_RATE = 16_000
Signal = npt.NDArray[np.float32]


@dataclass
class Audio:
    kanaele: Signal  # Form (n, 2)
    rate: int

    @property
    def dauer_s(self) -> float:
        return float(self.kanaele.shape[0]) / self.rate

    def kanal(self, i: int) -> Signal:
        return np.ascontiguousarray(self.kanaele[:, i])


def lade_audio(pfad: Path | BinaryIO, hochpass_hz: float = 80.0) -> Audio:
    """Lädt eine Datei (WAV, FLAC, AIFF …), macht daraus 2 Kanäle mit 16 kHz und filtert Brummen weg.

    Mono-Dateien werden auf beide Kanäle gelegt (dann gibt es keine Kanaltrennung; Hinweis im Bericht).
    """
    daten, rate = sf.read(str(pfad) if isinstance(pfad, Path) else pfad, dtype="float32", always_2d=True)
    if daten.shape[1] == 1:
        daten = np.repeat(daten, 2, axis=1)
    elif daten.shape[1] > 2:
        daten = daten[:, :2]
    if rate != ZIEL_RATE:
        daten = soxr.resample(daten, rate, ZIEL_RATE, quality="HQ").astype(np.float32)
    if hochpass_hz > 0:
        sos = butter(4, hochpass_hz, btype="highpass", fs=ZIEL_RATE, output="sos")
        daten = sosfilt(sos, daten, axis=0).astype(np.float32)
    return Audio(kanaele=np.ascontiguousarray(daten, dtype=np.float32), rate=ZIEL_RATE)


def rms_db(signal: Signal) -> float:
    if signal.size == 0:
        return -120.0
    rms = float(np.sqrt(np.mean(np.square(signal, dtype=np.float64))))
    return 20.0 * float(np.log10(max(rms, 1e-6)))


def ist_mono_dupliziert(audio: Audio) -> bool:
    return bool(np.allclose(audio.kanaele[:, 0], audio.kanaele[:, 1], atol=1e-4))
