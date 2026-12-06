from __future__ import annotations

from pathlib import Path

from chairside.regeln import berechne_leistungen, fuehre_regeltests_aus, lade_regeln


def test_alle_mitgelieferten_regeltests_gruen() -> None:
    regeln = lade_regeln()
    assert regeln
    assert fuehre_regeltests_aus(regeln) == []


def test_eigener_regelordner_und_roter_test(tmp_path: Path) -> None:
    (tmp_path / "r.yaml").write_text(
        """id: R-X
version: 2
wenn: {therapie.typ: pzr}
dann: [{position: POS-9999, je: behandlung}]
tests:
  - eingabe: {therapie: [{typ: pzr}]}
    erwartet: [POS-0000]
""",
        encoding="utf-8",
    )
    regeln = lade_regeln(tmp_path)
    assert fuehre_regeltests_aus(regeln) == ["R-X Test 1: erwartet ['POS-0000'], bekommen ['POS-9999']"]
    l = berechne_leistungen({"therapie": [{"typ": "pzr"}]}, regeln)[0]  # noqa: E741
    assert (l.regel_id, l.regel_version, l.quelle_pfad, l.zahn_fdi) == ("R-X", 2, "therapie[0]", None)
