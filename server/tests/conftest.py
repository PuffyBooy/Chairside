from __future__ import annotations

from pathlib import Path

import pytest

from chairside.config import Einstellungen
from chairside.modelle import Abschnitt, Transkript
from chairside.normalisierung import normalisiere_abschnitt

BEISPIELE = Path(__file__).resolve().parents[2] / "beispiele"


@pytest.fixture
def einst() -> Einstellungen:
    e = Einstellungen()
    e.vad.verfahren = "energie"
    return e


def mache_transkript(zeilen: list[tuple[str, str]], **extra: object) -> Transkript:
    abschnitte = []
    for i, (sprecher, text) in enumerate(zeilen, start=1):
        a = Abschnitt(
            id=f"a-{i:04d}", start=i * 5.0, ende=i * 5.0 + 4, kanal="-", sprecher=sprecher,
            sprecher_sicherheit=1.0, text=text, avg_logprob=-0.2,
        )  # fmt: skip
        for k, v in extra.get(a.id, {}).items():  # type: ignore[attr-defined]
            setattr(a, k, v)
        normalisiere_abschnitt(a)
        abschnitte.append(a)
    return Transkript(abschnitte, dauer_s=len(zeilen) * 5.0)


# Server-Fixtures (Phase 2)
from tests.server_hilfen import praxis  # noqa: E402, F401
