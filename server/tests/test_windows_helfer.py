"""Übergabe über die Windows-Einfügehilfe (windows/): Audit hält Weg und Abgleich fest."""

from __future__ import annotations

import json

import pytest

from chairside.geraetesim import ApiFehler
from tests.server_hilfen import Praxis


def _freigegeben(praxis: Praxis) -> str:
    bid = praxis.behandlung_bis_entwurf()
    praxis.alle_beantworten(bid)
    praxis.mac.freigeben(bid, kid=praxis.kid)
    return bid


def test_bestaetigung_mit_abgleich(praxis: Praxis) -> None:
    bid = _freigegeben(praxis)
    assert [b["id"] for b in praxis.mac.get("/behandlungen", params={"status": "uebergabe"})] == [bid]
    pfad = f"/behandlungen/{bid}/uebergabe/bestaetigen"
    for falsch in ({"adapter": "unbekannt"}, {"adapter": "windows_helfer", "abgleich": "geraten"}):
        with pytest.raises(ApiFehler) as f:
            praxis.mac.post(pfad, falsch, idempotent=True)
        assert f.value.status == 422
    st = praxis.mac.post(pfad, {"adapter": "windows_helfer", "abgleich": "nummer"}, idempotent=True)
    assert st["status"] == "uebertragen" and st["audio_geloescht"]
    zeile = praxis.k.conn.execute(
        "SELECT details FROM audit WHERE aktion = 'uebergabe_bestaetigt' AND objekt_id = ?", (bid,)
    ).fetchone()
    assert json.loads(zeile["details"]) == {"adapter": "windows_helfer", "methode": "nummer"}
    adapter = praxis.k.conn.execute(
        "SELECT adapter FROM uebergabe WHERE behandlung_id = ?", (bid,)
    ).fetchone()
    assert adapter["adapter"] == "windows_helfer"


def test_bestaetigung_ohne_angaben_bleibt_zwischenablage(praxis: Praxis) -> None:
    """Mac- und iPad-App schicken keinen Inhalt mit."""
    bid = _freigegeben(praxis)
    praxis.ipad.post(f"/behandlungen/{bid}/uebergabe/bestaetigen", idempotent=True)
    zeile = praxis.k.conn.execute(
        "SELECT details FROM audit WHERE aktion = 'uebergabe_bestaetigt' AND objekt_id = ?", (bid,)
    ).fetchone()
    assert json.loads(zeile["details"]) == {"adapter": "zwischenablage"}
