from __future__ import annotations

from chairside.config import AsrEinstellungen
from chairside.modelle import Abschnitt
from chairside.pipeline.halluzination import filtere


def ab(text: str, nsp: float = 0.0, lp: float = -0.2) -> Abschnitt:
    return Abschnitt("a-0001", 0, 1, "links", "arzt", 1.0, text, avg_logprob=lp, no_speech_prob=nsp)


def test_floskel_verworfen() -> None:
    a = ab("Untertitel im Auftrag des ZDF, 2021")
    a.text = "Untertitel im Auftrag des ZDF"
    filtere(a, AsrEinstellungen())
    assert a.verworfen_grund == "floskel"


def test_keine_sprache() -> None:
    a = ab("Ja.", nsp=0.9, lp=-1.5)
    filtere(a, AsrEinstellungen())
    assert a.verworfen_grund == "keine_sprache"


def test_wiederholung_gekuerzt() -> None:
    a = ab("Bitte spülen. Bitte spülen. Bitte spülen. Bitte spülen. Danke.")
    filtere(a, AsrEinstellungen())
    assert a.verworfen_grund is None
    assert a.text.startswith("Bitte spülen. Danke.")
    assert "gekürzt" in a.text


def test_normaler_text_bleibt() -> None:
    a = ab("Die Füllung ist undicht.")
    filtere(a, AsrEinstellungen())
    assert a.verworfen_grund is None and a.text == "Die Füllung ist undicht."
