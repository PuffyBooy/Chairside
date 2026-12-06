"""Zwei Mono-Aufnahmen (interne Aufnahme der DJI-Mic-2-Sender) zu einer Stereo-Datei zusammenlegen.

Die Sender starten ihre Aufnahme nie exakt gleichzeitig. Weil jedes Mikro die andere Stimme leise
mitnimmt, lässt sich der Versatz über eine Kreuzkorrelation der Lautstärkeverläufe finden.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import numpy.typing as npt
import soundfile as sf
import soxr

from chairside.audio import ZIEL_RATE, Signal

HUELLKURVE_HZ = 200  # Auflösung der Ausrichtung: 5 ms


def _mono(pfad: Path) -> Signal:
    daten, rate = sf.read(str(pfad), dtype="float32", always_2d=True)
    mono = daten.mean(axis=1)
    if rate != ZIEL_RATE:
        mono = soxr.resample(mono, rate, ZIEL_RATE)
    return np.asarray(mono, dtype=np.float32)


def _huellkurve(signal: Signal) -> npt.NDArray[np.float64]:
    n = ZIEL_RATE // HUELLKURVE_HZ
    k = len(signal) // n
    h = np.sqrt(np.mean(signal[: k * n].reshape(k, n).astype(np.float64) ** 2, axis=1))
    h = np.log10(h + 1e-5)
    return h - h.mean()


def versatz_sekunden(a: Signal, b: Signal, max_s: float = 30.0) -> float:
    """Versatz zwischen a und b. Positiv: a hat vorne mehr Audio (a wird gekürzt); negativ: b."""
    ha, hb = _huellkurve(a), _huellkurve(b)
    n = 1 << int(np.ceil(np.log2(len(ha) + len(hb))))
    korr = np.fft.irfft(np.fft.rfft(ha, n) * np.conj(np.fft.rfft(hb, n)), n)
    grenze = min(int(max_s * HUELLKURVE_HZ), min(len(ha), len(hb)) // 2)
    kandidaten = np.concatenate([korr[: grenze + 1], korr[-grenze:]])
    verschiebungen = np.concatenate([np.arange(grenze + 1), np.arange(-grenze, 0)])
    return float(verschiebungen[int(np.argmax(kandidaten))]) / HUELLKURVE_HZ


def kombiniere(arzt: Path, patient: Path, ziel: Path) -> float:
    a, b = _mono(arzt), _mono(patient)
    v = versatz_sekunden(a, b)
    s = int(abs(v) * ZIEL_RATE)
    if v > 0:
        a = a[s:]
    elif v < 0:
        b = b[s:]
    n = min(len(a), len(b))
    ziel.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(ziel), np.stack([a[:n], b[:n]], axis=1), ZIEL_RATE, subtype="PCM_16")
    return v
