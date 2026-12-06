"""Künstliche Stereo-Testaufnahme aus einem Drehbuch, mit der macOS-Sprachausgabe (`say`).

Nur zum Ausprobieren der Pipeline: Computerstimmen sprechen Hochdeutsch, kein Tiroler Dialekt, und
es gibt keinen Praxislärm. Aussagekräftig für M0 sind nur echte Rollenspiel-Aufnahmen.

Links = Ärzt:in, rechts = Patient:in; der jeweils andere Kanal bekommt leises Übersprechen (−18 dB),
wie bei zwei Ansteckmikros im selben Raum.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf

from chairside.audio import ZIEL_RATE

UEBERSPRECHEN = 10 ** (-18 / 20)
PAUSE_S = 0.6


def deutsche_stimmen() -> list[str]:
    aus = subprocess.run(["say", "-v", "?"], capture_output=True, text=True, check=True).stdout
    stimmen = []
    for zeile in aus.splitlines():
        m = re.match(r"^(.+?)\s{2,}(de_DE|de_AT|de_CH)\b", zeile)
        if m:
            stimmen.append(m.group(1).strip())
    return stimmen


def sprich(text: str, stimme: str, ordner: Path, nr: int) -> np.ndarray:
    ziel = ordner / f"{nr:04d}.aiff"
    subprocess.run(["say", "-v", stimme, "--data-format=LEI16@16000", "-o", str(ziel), text], check=True)
    daten, rate = sf.read(str(ziel), dtype="float32")
    if daten.ndim > 1:
        daten = daten.mean(axis=1)
    assert rate == ZIEL_RATE
    return np.asarray(daten, dtype=np.float32)


def baue_stereo(teile: list[tuple[str, np.ndarray]]) -> np.ndarray:
    """teile: (sprecher, mono) → Stereo mit Übersprechen und Pausen."""
    pause = np.zeros(int(PAUSE_S * ZIEL_RATE), dtype=np.float32)
    links: list[np.ndarray] = [pause]
    rechts: list[np.ndarray] = [pause]
    for sprecher, mono in teile:
        haupt, neben = (links, rechts) if sprecher != "patient" else (rechts, links)
        haupt.append(mono * 0.7)
        neben.append(mono * 0.7 * UEBERSPRECHEN)
        links.append(pause)
        rechts.append(pause)
    l_, r_ = np.concatenate(links), np.concatenate(rechts)
    rauschen = np.random.default_rng(0).normal(0, 0.002, size=(len(l_), 2)).astype(np.float32)
    return np.stack([l_, r_], axis=1) + rauschen


def erzeuge(drehbuch: Path, golden_ordner: Path) -> Path:
    if shutil.which("say") is None:
        raise RuntimeError("`say` gibt es nur am Mac.")
    daten = json.loads(drehbuch.read_text(encoding="utf-8"))
    stimmen = deutsche_stimmen() or ["Anna"]
    stimme = {"arzt": stimmen[0], "patient": stimmen[1 % len(stimmen)]}
    golden_ordner.mkdir(parents=True, exist_ok=True)
    teile = []
    with tempfile.TemporaryDirectory() as tmp:
        for i, a in enumerate(daten["abschnitte"]):
            sprecher = a.get("sprecher", "arzt")
            teile.append((sprecher, sprich(a["text"], stimme.get(sprecher, stimmen[0]), Path(tmp), i)))
    sf.write(str(golden_ordner / "aufnahme.wav"), baue_stereo(teile), ZIEL_RATE, subtype="PCM_16")
    for kanal in ("arzt", "patient"):
        text = " ".join(a["text"] for a in daten["abschnitte"] if a.get("sprecher", "arzt") == kanal)
        (golden_ordner / f"referenz_{kanal}.txt").write_text(text + "\n", encoding="utf-8")
    (golden_ordner / "referenz_transkript.json").write_text(
        json.dumps(daten, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    ref = drehbuch.with_name(drehbuch.name.replace(".transkript.json", ".referenz_eintrag.json"))
    if ref.exists() and ref != drehbuch:
        shutil.copy(ref, golden_ordner / "referenz_eintrag.json")
    (golden_ordner / "meta.toml").write_text(
        f'behandler = "synthetisch"\nrauschfilter = "–"\nnotizen = "macOS say: {stimme["arzt"]} / {stimme["patient"]}"\n',
        encoding="utf-8",
    )
    return golden_ordner / "aufnahme.wav"
