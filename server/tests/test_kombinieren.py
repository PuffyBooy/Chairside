from __future__ import annotations

from pathlib import Path

import numpy as np
import soundfile as sf

from chairside.kombinieren import kombiniere
from chairside.testaudio import baue_stereo
from tests.test_audio_kanal import ton


def test_versatz_wird_gefunden_und_ausgeglichen(tmp_path: Path) -> None:
    rate = 16_000
    stereo = baue_stereo(
        [("arzt", ton(1.5)), ("patient", ton(1.0, 330)), ("arzt", ton(0.7)), ("patient", ton(2.0, 330))]
    )
    links, rechts = stereo[:, 0], stereo[:, 1]
    versatz = int(1.234 * rate)  # Sender 2 startet 1,234 s früher → hat vorne mehr Audio
    rechts_lang = np.concatenate(
        [np.random.default_rng(1).normal(0, 0.002, versatz).astype(np.float32), rechts]
    )
    sf.write(str(tmp_path / "s1.wav"), links, rate)
    sf.write(str(tmp_path / "s2.wav"), rechts_lang, 48_000 // 3)
    v = kombiniere(tmp_path / "s1.wav", tmp_path / "s2.wav", tmp_path / "aus.wav")
    assert abs(v - (-1.234)) < 0.01
    aus, _ = sf.read(str(tmp_path / "aus.wav"))
    assert aus.shape[1] == 2
