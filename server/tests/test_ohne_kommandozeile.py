"""Was die Apps brauchen, damit man im Testmodus ohne Kommandozeile auskommt: Akte (Behandlungen einer
Person), Testmodus-Kennung und das Beispielgespräch statt einer Aufnahme."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from chairside.api import erzeuge_app
from chairside.geraetesim import ApiFehler
from tests.server_hilfen import Praxis


def test_behandlungen_einer_person(praxis: Praxis) -> None:
    p1, p2 = praxis.patient(), praxis.patient()
    b1 = praxis.behandlung_bis_entwurf(patient_id=p1)
    praxis.behandlung_bis_entwurf(patient_id=p2)
    liste = praxis.mac.get("/behandlungen", params={"patient": p1})
    assert [b["id"] for b in liste] == [b1]
    assert liste[0]["erstellt_am"]
    assert len(praxis.mac.get("/behandlungen")) == 2


def test_beispielgespraech_nur_im_testmodus(praxis: Praxis) -> None:
    tid = praxis.termin(praxis.patient())
    assert praxis.mac.get("/system/status")["testmodus"] is False
    with pytest.raises(ApiFehler) as e:
        praxis.mac.post("/test/beispielgespraech", {"termin_id": tid})
    assert e.value.status == 404


def test_beispielgespraech_im_testmodus(praxis: Praxis) -> None:
    tid = praxis.termin(praxis.patient())
    with TestClient(erzeuge_app(praxis.k, "ca", "https://test", testmodus=True)) as c:
        praxis.mac.client = c
        assert praxis.mac.get("/system/status")["testmodus"] is True
        with pytest.raises(ApiFehler) as e:
            praxis.mac.post("/test/beispielgespraech", {"termin_id": tid, "beispiel": "../geheim"})
        assert e.value.status == 422
        b = praxis.mac.post("/test/beispielgespraech", {"termin_id": tid})
        assert b["termin_id"] == tid and b["status"] != "angelegt"
        praxis.worker.bis_leer()
        assert praxis.mac.get(f"/behandlungen/{b['id']}")["status"] in ("rueckfragen", "bereit")
