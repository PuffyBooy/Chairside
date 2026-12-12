from __future__ import annotations

import copy
from typing import Any

from chairside.config import Einstellungen
from chairside.extraktion import leerer_entwurf
from chairside.pruefung import pruefe
from tests.conftest import mache_transkript

T = mache_transkript(
    [
        ("patient", "Unten links tut mir seit einer Woche was weh."),
        ("arzt", "Die Füllung auf dem Sechser unten links ist undicht."),
        ("arzt", "Oben der Sechser schaut auch nicht gut aus."),
        ("arzt", "Ich mache eine Kompositfüllung auf sechsunddreißig mesial-okklusal."),
        ("arzt", "Am Elfer ist inzisal etwas abgesplittert."),
    ]
)


def entwurf(**felder: Any) -> dict[str, Any]:
    e = leerer_entwurf()
    e.update(felder)
    return e


def befund(
    zahn: str | None, text: str, aid: str, zitat: str, flaechen: list[str] | None = None
) -> dict[str, Any]:
    return {
        "zahn_fdi": zahn,
        "flaechen": flaechen or [],
        "beschreibung": text,
        "belege": [{"abschnitt": aid, "zitat": zitat}],
    }


def typen(ergebnis: Any) -> list[str]:
    return sorted(r.regel for r in ergebnis.rueckfragen)


def test_sauberer_befund_ohne_rueckfrage(einst: Einstellungen) -> None:
    e = entwurf(
        befunde=[
            befund("36", "Füllung undicht", "a-0002", "Die Füllung auf dem Sechser unten links ist undicht")
        ]
    )
    erg = pruefe(
        mache_transkript(list(zip(["patient", "arzt"], [a.text for a in T.abschnitte[:2]], strict=True))),
        e,
        einst,
    )
    assert typen(erg) == []
    assert erg.entwurf["befunde"][0]["zahn_fdi"] == "36"


def test_v1_v2_erfundenes_zitat_entfernt_feld(einst: Einstellungen) -> None:
    e = entwurf(
        befunde=[befund("36", "Füllung undicht", "a-0002", "der Zahn ist komplett zerstört und muss raus")]
    )
    erg = pruefe(T, e, einst)
    assert erg.entwurf["befunde"] == []
    assert "V1" in typen(erg)
    assert erg.ausgeloest["V2"] == 1


def test_v2_zitat_zu_kurz(einst: Einstellungen) -> None:
    e = entwurf(befunde=[befund("36", "Füllung undicht", "a-0002", "undicht")])
    assert "V1" in typen(pruefe(T, e, einst))


def test_v2_nachbarabschnitt_zaehlt(einst: Einstellungen) -> None:
    e = entwurf(
        befunde=[
            befund("36", "Füllung undicht", "a-0003", "Die Füllung auf dem Sechser unten links ist undicht")
        ]
    )
    erg = pruefe(T, e, einst)
    assert erg.entwurf["befunde"][0]["belege"][0]["abschnitt"] == "a-0002"


def test_v3_hinzugedichtet(einst: Einstellungen) -> None:
    e = entwurf(
        befunde=[
            befund(
                "36",
                "Sekundärkaries mit Pulpabeteiligung, Fraktur",
                "a-0002",
                "Die Füllung auf dem Sechser unten links",
            )
        ]
    )
    assert "V3" in typen(pruefe(T, e, einst))


def test_v4_geratener_quadrant_wird_rueckfrage(einst: Einstellungen) -> None:
    e = entwurf(
        befunde=[befund("26", "schaut nicht gut aus", "a-0003", "Oben der Sechser schaut auch nicht gut aus")]
    )
    erg = pruefe(T, e, einst)
    assert erg.entwurf["befunde"][0]["zahn_fdi"] is None
    frage = next(r for r in erg.rueckfragen if r.regel == "V4")
    assert frage.knoepfe == ["16", "26"]


def test_v4_zahn_null_bei_befund_fragt(einst: Einstellungen) -> None:
    e = entwurf(
        befunde=[befund(None, "schaut nicht gut aus", "a-0003", "Oben der Sechser schaut auch nicht gut aus")]
    )
    assert "V4" in typen(pruefe(T, e, einst))


def test_v4_falscher_zahn(einst: Einstellungen) -> None:
    e = entwurf(
        befunde=[
            befund("37", "Füllung undicht", "a-0002", "Die Füllung auf dem Sechser unten links ist undicht")
        ]
    )
    erg = pruefe(T, e, einst)
    assert erg.entwurf["befunde"][0]["zahn_fdi"] is None


def test_v5_flaeche_passt_nicht(einst: Einstellungen) -> None:
    e = entwurf(
        befunde=[befund("11", "abgesplittert", "a-0005", "Am Elfer ist inzisal etwas abgesplittert", ["O"])]
    )
    e["befunde"][0]["belege"][0] = {
        "abschnitt": "a-0001",
        "zitat": "Zahn elf ist inzisal etwas abgesplittert",
    }
    erg = pruefe(mache_transkript([("arzt", "Zahn elf ist inzisal etwas abgesplittert")]), e, einst)
    assert "V5" in typen(erg)
    assert erg.entwurf["befunde"][0]["flaechen"] == []


def test_v6_patient_aussage_ist_kein_befund(einst: Einstellungen) -> None:
    e = entwurf(
        befunde=[
            befund(None, "Schmerzen unten links", "a-0001", "Unten links tut mir seit einer Woche was weh")
        ]
    )
    assert "V6" in typen(pruefe(T, e, einst))


def therapie(typ: str, zahn: str | None, aid: str, zitat: str, **mehr: Any) -> dict[str, Any]:
    d = {"typ": typ, "zahn_fdi": zahn, "flaechen": [], "material": None, "anaesthesie": None,
         "beschreibung": mehr.pop("beschreibung", "Füllung"), "belege": [{"abschnitt": aid, "zitat": zitat}]}  # fmt: skip
    d.update(mehr)
    return d


def test_v7_fuellung_und_extraktion_am_selben_zahn(einst: Einstellungen) -> None:
    z = "Ich mache eine Kompositfüllung auf sechsunddreißig"
    e = entwurf(
        therapie=[
            therapie("fuellung", "36", "a-0004", z),
            therapie("extraktion", "36", "a-0004", z, beschreibung="Kompositfüllung"),
        ]
    )
    assert "V7" in typen(pruefe(T, e, einst))


def test_v8_aufklaerung_fehlt_bei_extraktion(einst: Einstellungen) -> None:
    t = mache_transkript([("arzt", "Den Achter unten rechts ziehen wir heute.")])
    e = entwurf(
        therapie=[
            therapie(
                "extraktion", "48", "a-0001", "Den Achter unten rechts ziehen", beschreibung="Extraktion"
            )
        ]
    )
    erg = pruefe(t, e, einst)
    assert "V8" in typen(erg)
    assert "V4" not in typen(erg)


def test_v8_praeparat_fehlt(einst: Einstellungen) -> None:
    t = mache_transkript([("arzt", "Ich gebe eine Leitungsanästhesie unten links.")])
    e = entwurf(therapie=[therapie("anaesthesie", None, "a-0001", "Ich gebe eine Leitungsanästhesie unten links",
                                   beschreibung="Leitungsanästhesie", anaesthesie={"art": "Leitung", "praeparat": None, "menge": None})])  # fmt: skip
    assert "V8" in typen(pruefe(t, e, einst))


def test_v9_empfehlung_wird_entfernt(einst: Einstellungen) -> None:
    e = entwurf(
        befunde=[
            befund(
                "36",
                "Füllung undicht, Erneuerung empfohlen",
                "a-0002",
                "Die Füllung auf dem Sechser unten links ist undicht",
            )
        ]
    )
    erg = pruefe(T, e, einst)
    assert erg.entwurf["befunde"] == []
    assert "V9" in typen(erg)


def test_v9_wenn_woertlich_gesagt_ok(einst: Einstellungen) -> None:
    t = mache_transkript([("arzt", "Am Sechser unten links sollte die Füllung erneuert werden.")])
    e = entwurf(
        befunde=[
            befund(
                "36",
                "Füllung sollte erneuert werden",
                "a-0001",
                "Am Sechser unten links sollte die Füllung erneuert werden",
            )
        ]
    )
    assert "V9" not in typen(pruefe(t, e, einst))


def test_v10_unsichere_erkennung(einst: Einstellungen) -> None:
    t = mache_transkript(
        [("arzt", "Die Füllung auf dem Sechser unten links ist undicht.")],
        **{"a-0001": {"avg_logprob": -1.2}},
    )
    e = entwurf(
        befunde=[
            befund("36", "Füllung undicht", "a-0001", "Die Füllung auf dem Sechser unten links ist undicht")
        ]
    )
    assert "V10" in typen(pruefe(t, e, einst))


def test_v11_sprecher_unsicher(einst: Einstellungen) -> None:
    t = mache_transkript(
        [("arzt", "Die Füllung auf dem Sechser unten links ist undicht.")],
        **{"a-0001": {"sprecher_sicherheit": 0.1}},
    )
    e = entwurf(
        befunde=[
            befund("36", "Füllung undicht", "a-0001", "Die Füllung auf dem Sechser unten links ist undicht")
        ]
    )
    assert "V11" in typen(pruefe(t, e, einst))


def test_v12_nicht_zuordenbar(einst: Einstellungen) -> None:
    e = entwurf(
        nicht_zuordenbar=[{"abschnitt": "a-0003", "zitat": "Oben der Sechser", "grund": "Quadrant fehlt"}]
    )
    assert "V12" in typen(pruefe(T, e, einst))


def test_v13_vergessen_hoechstens_drei(einst: Einstellungen) -> None:
    t = mache_transkript([("arzt", f"Am Zahn {z} ist Karies.") for z in ("16", "26", "36", "46", "17")])
    erg = pruefe(t, leerer_entwurf(), einst)
    assert typen(erg).count("V13") == 3


def test_v14_leerer_entwurf_bei_langer_aufnahme(einst: Einstellungen) -> None:
    t = mache_transkript([("arzt", "Wir reden über das Wetter.")] * 31)
    assert "V14" in typen(pruefe(t, leerer_entwurf(), einst))
    assert "V14" in typen(pruefe(T, leerer_entwurf(), einst, extraktion_ok=False))
    assert "V14" not in typen(pruefe(mache_transkript([("arzt", "Hallo")]), leerer_entwurf(), einst))


def test_reihenfolge_zahn_zuerst_und_pfade_neu(einst: Einstellungen) -> None:
    e = entwurf(
        befunde=[
            befund(
                "36", "Erneuerung empfohlen", "a-0002", "Die Füllung auf dem Sechser unten links ist undicht"
            ),
            befund("26", "schaut nicht gut aus", "a-0003", "Oben der Sechser schaut auch nicht gut aus"),
        ],
        nicht_zuordenbar=[{"abschnitt": "a-0001", "zitat": "Unten links tut mir", "grund": "unklar"}],
    )
    erg = pruefe(T, copy.deepcopy(e), einst)
    assert erg.rueckfragen[0].regel == "V4"
    assert erg.rueckfragen[0].feld == "befunde[0]"  # nach dem Entfernen von befunde[0] verschoben
    assert any(r.feld == "entfernt:befunde[0]" for r in erg.rueckfragen)


# Erster echter Lauf am Mac (12.12.): Füllung am 36, nebenbei der Fünfer
LAUF = mache_transkript(
    [
        ("patient", "Mir tut unten links was weh, wenn ich was Kaltes trinke."),
        ("arzt", "Da ist der Sechser unten links. Die alte Füllung ist am Rand nicht mehr dicht."),
        ("arzt", "Beim Fünfer ist eine kleine Verfärbung, aber die ist oberflächlich."),
        ("arzt", "Wir machen die alte Füllung raus und machen eine neue weiße Kunststofffüllung."),
        ("arzt", "Die Alternative wäre nur Provisor, aber das würde ich bei dem Befund nicht empfehlen."),
    ]
)


def test_eindeutiger_zahn_wird_uebernommen_ohne_rueckfrage(einst: Einstellungen) -> None:
    e = entwurf(befunde=[befund(None, "Alte Füllung am Rand nicht dicht", "a-0002",
                                "Die alte Füllung ist am Rand nicht mehr dicht")])  # fmt: skip
    erg = pruefe(LAUF, e, einst)
    assert erg.entwurf["befunde"][0]["zahn_fdi"] == "36"
    assert "V4" not in typen(erg)


def test_quadrant_aus_dem_zusammenhang_angenommen(einst: Einstellungen) -> None:
    """Alex 12.12.: Zahn aus dem Zusammenhang ohne Rückfrage übernehmen, aber als angenommen markieren."""
    e = entwurf(befunde=[befund(None, "Kleine oberflächliche Verfärbung", "a-0003",
                                "Beim Fünfer ist eine kleine Verfärbung")])  # fmt: skip
    erg = pruefe(LAUF, e, einst)
    b = erg.entwurf["befunde"][0]
    assert b["zahn_fdi"] == "35" and b["zahn_angenommen"] is True
    assert "V4" not in typen(erg)


def test_therapie_ohne_zahnangabe_bekommt_zahn_von_davor(einst: Einstellungen) -> None:
    t = {"typ": "fuellung", "zahn_fdi": None, "flaechen": [], "beschreibung": "Neue Kunststofffüllung",
         "material": "Komposit",
         "belege": [{"abschnitt": "a-0004", "zitat": "machen eine neue weiße Kunststofffüllung"}]}  # fmt: skip
    erg = pruefe(LAUF, entwurf(therapie=[t]), einst)
    assert erg.entwurf["therapie"][0]["zahn_fdi"] == "36"
    assert erg.entwurf["therapie"][0]["zahn_angenommen"] is True
    assert "V4" not in typen(erg)


def test_ohne_zusammenhang_weiter_rueckfrage_und_nie_vom_modell_markiert(einst: Einstellungen) -> None:
    e = entwurf(
        befunde=[befund(None, "schaut nicht gut aus", "a-0003", "Oben der Sechser schaut auch nicht gut aus")]
    )
    e["befunde"][0]["zahn_angenommen"] = True  # Modell darf das nicht setzen
    erg = pruefe(T, e, einst)
    assert erg.entwurf["befunde"][0]["zahn_fdi"] is None
    assert "zahn_angenommen" not in erg.entwurf["befunde"][0]
    assert next(r for r in erg.rueckfragen if r.regel == "V4").knoepfe == ["16", "26"]


def test_nicht_zuordenbar_mit_hinweis_als_zitat_ohne_doppel(einst: Einstellungen) -> None:
    e = entwurf(
        befunde=[
            befund(None, "Füllung undicht", "a-0002", "Die alte Füllung ist am Rand nicht mehr dicht"),
            befund(None, "Kleine Verfärbung", "a-0003", "Beim Fünfer ist eine kleine Verfärbung"),
        ],
        nicht_zuordenbar=[
            {"abschnitt": "a-0003", "zitat": "{zahn: 15|25|35|45}", "grund": "Quadrant nicht gesagt"},
            {"abschnitt": "a-0002", "zitat": "{zahn: 36}", "grund": "Zahn nur als Hinweis"},
        ],
    )
    erg = pruefe(LAUF, e, einst)
    # Beide Zähne stehen fest (36 gesagt, 35 angenommen): keine Rückfrage zum Zahn mehr
    assert [r for r in erg.rueckfragen if r.regel == "V12"] == []
    assert all("{" not in z["zitat"] for r in erg.rueckfragen for z in r.zitate)


def test_nicht_zuordenbar_hinweis_zitat_wird_abschnitt(einst: Einstellungen) -> None:
    e = entwurf(
        nicht_zuordenbar=[
            {"abschnitt": "a-0003", "zitat": "{zahn: 15|25|35|45}", "grund": "Wer ist gemeint?"}
        ]
    )
    v12 = [r for r in pruefe(LAUF, e, einst).rueckfragen if r.regel == "V12"]
    assert len(v12) == 1 and v12[0].zitate[0]["zitat"] == LAUF.abschnitte[2].text


def test_v9_wortfamilie_empfehlen(einst: Einstellungen) -> None:
    e = entwurf(aufklaerung=[{
        "thema": "Füllung", "inhalt": "Alternativen besprochen",
        "risiken": [], "kosten": [], "fragen": [], "zustimmung": None,
        "alternativen": [{"text": "Nur Provisor (nicht empfohlen)",
                          "belege": [{"abschnitt": "a-0005", "zitat": "Die Alternative wäre nur Provisor, aber das würde ich bei dem Befund nicht empfehlen"}]}],
        "belege": [],
    }])  # fmt: skip
    erg = pruefe(LAUF, e, einst)
    assert "V9" not in typen(erg)
    assert erg.entwurf["aufklaerung"][0]["alternativen"]


def test_zahn_angenommen_passt_zum_schema_und_patch() -> None:
    """Die App nimmt die Markierung per PATCH weg („Passt“) oder setzt einen anderen Zahn („Ändern“)."""
    from chairside.extraktion import validiere
    from chairside.jsonpatch import wende_an

    e = entwurf(befunde=[{**befund("35", "Verfärbung", "a-0003", "Beim Fünfer ist eine kleine Verfärbung"),
                          "zahn_angenommen": True}])  # fmt: skip
    assert validiere(e) == []
    neu = wende_an(e, [{"op": "replace", "path": "/befunde/0/zahn_fdi", "value": "34"},
                       {"op": "remove", "path": "/befunde/0/zahn_angenommen"}])  # fmt: skip
    assert validiere(neu) == []
    assert neu["befunde"][0]["zahn_fdi"] == "34" and "zahn_angenommen" not in neu["befunde"][0]
