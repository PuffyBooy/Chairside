from __future__ import annotations

from pathlib import Path

import numpy as np
import soundfile as sf

from chairside.audio import lade_audio
from chairside.config import Einstellungen
from chairside.pipeline.kanal import kanal_abschnitte
from chairside.pipeline.vad import EnergieVad
from chairside.testaudio import baue_stereo

RATE = 16_000


def ton(sekunden: float, freq: float = 220.0) -> np.ndarray:
    t = np.arange(int(sekunden * RATE)) / RATE
    # amplitudenmoduliert, damit es eher nach Sprache klingt
    return (0.3 * np.sin(2 * np.pi * freq * t) * (0.6 + 0.4 * np.sin(2 * np.pi * 3 * t))).astype(np.float32)


def schreibe(pfad: Path, teile: list[tuple[str, float]], rate: int = 48_000) -> Path:
    stereo = baue_stereo([(s, ton(d)) for s, d in teile])
    if rate != RATE:
        import soxr

        stereo = soxr.resample(stereo, RATE, rate)
    sf.write(str(pfad), stereo, rate)
    return pfad


def test_kanal_dominanz_und_uebersprechen(tmp_path: Path, einst: Einstellungen) -> None:
    datei = schreibe(tmp_path / "a.wav", [("arzt", 2.0), ("patient", 1.5), ("arzt", 1.0)])
    audio = lade_audio(datei)
    assert audio.rate == RATE
    abschnitte = kanal_abschnitte(audio, EnergieVad(einst.vad), einst.kanal)
    # Übersprechen (−18 dB) wird verworfen: genau drei Abschnitte, abwechselnd links/rechts/links
    assert [a.kanal_index for a in abschnitte] == [0, 1, 0]
    assert all(not a.ueberlappend for a in abschnitte)
    assert all(a.sicherheit(einst.kanal.dominanz_db) == 1.0 for a in abschnitte)
    # Abschnitt deckt die 2 s Sprache ab; etwas Stille am Rand ist normal (≤ Mindestpause)
    assert abschnitte[0].start <= 0.65 and 2.55 <= abschnitte[0].ende <= 3.3


def test_ueberlappend_wenn_beide_gleich_laut(einst: Einstellungen) -> None:
    from chairside.audio import Audio

    s = np.concatenate([np.zeros(RATE // 2, np.float32), ton(2.0), np.zeros(RATE // 2, np.float32)])
    audio = Audio(np.stack([s, s * 0.8], axis=1), RATE)
    abschnitte = kanal_abschnitte(audio, EnergieVad(einst.vad), einst.kanal)
    assert len(abschnitte) == 2
    assert all(a.ueberlappend for a in abschnitte)


def test_lange_abschnitte_werden_geteilt(einst: Einstellungen) -> None:
    from chairside.audio import Audio

    s = np.concatenate([np.zeros(RATE, np.float32), ton(60.0), np.zeros(RATE, np.float32)])
    audio = Audio(np.stack([s, s * 0.01], axis=1), RATE)
    abschnitte = kanal_abschnitte(audio, EnergieVad(einst.vad), einst.kanal)
    assert len(abschnitte) == 3
    assert max(a.ende - a.start for a in abschnitte) <= einst.vad.max_abschnitt_s + 1e-6


def test_mono_wird_dupliziert(tmp_path: Path) -> None:
    from chairside.audio import ist_mono_dupliziert

    sf.write(str(tmp_path / "m.wav"), ton(1.0), RATE)
    assert ist_mono_dupliziert(lade_audio(tmp_path / "m.wav"))
