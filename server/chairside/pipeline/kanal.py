"""Kanalwahl (Plan 6.2): wer spricht gerade, Ärzt:in (links) oder Patient:in (rechts)?

Ein Ansteckmikro nimmt auch die Stimme des Gegenübers leise mit (Übersprechen). Deshalb reicht es
nicht, pro VAD-Abschnitt einmal zu vergleichen: Ein VAD-Abschnitt auf dem Arzt-Kanal kann
Übersprechen der Patientin enthalten. Wir vergleichen daher in Rahmen von 30 ms (geglättet über
300 ms) die Energie beider Kanäle und schneiden jeden VAD-Abschnitt dort, wo der andere Kanal um
≥ 6 dB lauter ist. Liegen beide näher beieinander, ist die Stelle "überlappend" und wird auf beiden
Kanälen getrennt transkribiert.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

from chairside.audio import Audio, Signal
from chairside.config import KanalEinstellungen, VadEinstellungen
from chairside.pipeline.vad import Vad

RAHMEN_S = 0.03
GLAETTUNG_RAHMEN = 10  # 300 ms


@dataclass
class KanalAbschnitt:
    start: float
    ende: float
    kanal_index: int  # 0 = links, 1 = rechts
    differenz_db: float  # eigener Kanal minus anderer Kanal (Mittel)
    ueberlappend: bool

    def sicherheit(self, dominanz_db: float) -> float:
        """0..1. Bei doppelter Dominanzschwelle (12 dB) volle Sicherheit."""
        return max(0.0, min(1.0, self.differenz_db / (2 * dominanz_db)))


def _rahmen_db(signal: Signal, rate: int) -> npt.NDArray[np.float64]:
    n = int(rate * RAHMEN_S)
    k = len(signal) // n
    if k == 0:
        return np.zeros(0)
    energie = np.mean(signal[: k * n].reshape(k, n).astype(np.float64) ** 2, axis=1)
    kern = np.ones(GLAETTUNG_RAHMEN) / GLAETTUNG_RAHMEN
    geglaettet = np.convolve(energie, kern, mode="same")
    return 10 * np.log10(np.maximum(geglaettet, 1e-12))


def _laeufe(maske: npt.NDArray[np.bool_]) -> list[tuple[int, int]]:
    laeufe: list[tuple[int, int]] = []
    start = None
    for i, m in enumerate(maske):
        if m and start is None:
            start = i
        elif not m and start is not None:
            laeufe.append((start, i))
            start = None
    if start is not None:
        laeufe.append((start, len(maske)))
    return laeufe


def kanal_abschnitte(
    audio: Audio, vad: Vad, e: KanalEinstellungen, v: VadEinstellungen | None = None
) -> list[KanalAbschnitt]:
    v = v or VadEinstellungen()
    db = [_rahmen_db(audio.kanal(0), audio.rate), _rahmen_db(audio.kanal(1), audio.rate)]
    ergebnis: list[KanalAbschnitt] = []
    for idx in (0, 1):
        diff = db[idx] - db[1 - idx]
        for s, en in vad.bereiche(audio.kanal(idx), audio.rate):
            a, b = int(s / RAHMEN_S), max(int(s / RAHMEN_S) + 1, int(en / RAHMEN_S))
            eigen = diff[a:b] > -e.dominanz_db  # alles außer klarem Übersprechen
            laeufe = [(a + x, a + y) for x, y in _laeufe(eigen)]
            # kurze Lücken schließen, kurze Schnipsel verwerfen
            zusammen: list[tuple[int, int]] = []
            for x, y in laeufe:
                if zusammen and (x - zusammen[-1][1]) * RAHMEN_S < v.min_pause_ms / 1000:
                    zusammen[-1] = (zusammen[-1][0], y)
                else:
                    zusammen.append((x, y))
            for x, y in zusammen:
                if (y - x) * RAHMEN_S < v.min_sprechdauer_ms / 1000:
                    continue
                d = float(np.mean(diff[x:y]))
                start = max(s, x * RAHMEN_S)
                ende = min(en, y * RAHMEN_S)
                ergebnis.append(KanalAbschnitt(start, ende, idx, d, ueberlappend=d < e.dominanz_db))
    ergebnis.sort(key=lambda k: (k.start, k.kanal_index))
    return ergebnis
