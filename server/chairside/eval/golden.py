"""Golden Set: ein Ordner pro Aufnahme.

    <set>/<aufnahme>/
        aufnahme.wav               Stereo, links Ärzt:in, rechts Patient:in (DJI Mic 2)
        referenz_arzt.txt          von Hand korrigiertes Transkript, nur was ins Arzt-Mikro gesprochen wurde
        referenz_patient.txt       dasselbe für die Patient:in
        referenz_eintrag.json      optional: Eintrag nach Schema, wie die Ärztin/der Arzt ihn schreiben würde
        referenz_transkript.json   optional: Abschnitte mit Sprecher (für Extraktion ohne ASR)
        meta.toml                  optional: behandler, behandlungsart, rauschfilter = "an"/"aus", notizen

Ergebnisse (enthalten Inhalte!) landen in <set>/_ergebnisse/, nie im Repo.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass
class Aufnahme:
    name: str
    ordner: Path

    @property
    def audio(self) -> Path | None:
        for endung in ("wav", "flac", "aiff", "m4a"):
            p = self.ordner / f"aufnahme.{endung}"
            if p.exists():
                return p
        return None

    def referenz(self, kanal: str) -> str | None:
        p = self.ordner / f"referenz_{kanal}.txt"
        return p.read_text(encoding="utf-8") if p.exists() else None

    @property
    def meta(self) -> dict[str, Any]:
        p = self.ordner / "meta.toml"
        if not p.exists():
            return {}
        with open(p, "rb") as f:
            return tomllib.load(f)


def lade_set(ordner: Path) -> list[Aufnahme]:
    if not ordner.is_dir():
        raise FileNotFoundError(f"Golden-Set-Ordner fehlt: {ordner}")
    return [
        Aufnahme(p.name, p)
        for p in sorted(ordner.iterdir())
        if p.is_dir() and not p.name.startswith(("_", "."))
    ]
