from __future__ import annotations

from chairside.eval.metriken import extraktion_vergleichen, wortfehlerrate, zaehne_vergleichen


def test_wer_ignoriert_zahlschreibweise_und_satzzeichen() -> None:
    assert wortfehlerrate("Füllung auf sechsunddreißig, mesial.", "füllung auf 36 mesial") == 0.0
    assert wortfehlerrate("eins zwei drei vier", "eins zwei drei") == 0.25
    assert wortfehlerrate("", "x") is None


def test_zaehne_richtig_rueckfrage_falsch() -> None:
    z = zaehne_vergleichen(
        "Karies auf 36. Der Sechser oben rechts. Zahn 47 extrahiert.",
        "Karies auf 36. Der Sechser oben. Zahn 46 extrahiert.",
    )
    assert (z.referenz, z.richtig, z.als_rueckfrage, z.falsch_eindeutig) == (3, 1, 1, 1)
    assert z.quote() == 2 / 3


def test_stille_fehler() -> None:
    ref = {
        "befunde": [{"zahn_fdi": "36"}],
        "therapie": [{"typ": "fuellung", "zahn_fdi": "36", "flaechen": ["M", "O"]}],
    }
    ent = {
        "befunde": [{"zahn_fdi": "36"}, {"zahn_fdi": "26"}],
        "therapie": [{"typ": "fuellung", "zahn_fdi": "36", "flaechen": ["M", "O", "D"]}],
    }
    z = extraktion_vergleichen(ent, ref, felder_mit_rueckfrage={"befunde[1]"})
    assert (z.vorhergesagt, z.richtig, z.referenz, z.still_falsch) == (3, 1, 2, 1)
