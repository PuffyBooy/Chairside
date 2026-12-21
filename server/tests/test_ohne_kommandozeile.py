"""Was die Apps brauchen, damit man im Testmodus ohne Kommandozeile auskommt: Akte (Behandlungen einer
Person), Testmodus-Kennung und das Beispielgespräch statt einer Aufnahme."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from chairside.api import erzeuge_app
from chairside.auth import WIEN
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


# ── Lernen: Vokabel-Bausteine ────────────────────────────────────────────
def _korrigiere(praxis: Praxis, bid: str, text: str) -> None:
    v = praxis.mac.get(f"/behandlungen/{bid}/entwurf")["version"]
    praxis.mac.anfrage("PATCH", f"/behandlungen/{bid}/entwurf", kopf={"If-Match": str(v)},
                       json=[{"op": "replace", "path": "/anlass/text", "value": text}])  # fmt: skip


def test_vokabel_vorschlag_aus_korrekturen(praxis: Praxis) -> None:
    for _ in range(3):
        bid = praxis.behandlung_bis_entwurf()
        _korrigiere(praxis, bid, "Kälteschmerz seit einer Woche, Zwetschkenbaum-Test")
    vorschlaege = praxis.mac.get("/lernbausteine", params={"status": "vorgeschlagen"})
    woerter = {v["wort"]: v for v in vorschlaege}
    assert "Zwetschkenbaum-Test" in woerter and woerter["Zwetschkenbaum-Test"]["herkunft"] == "korrektur:3"
    # noch nicht aktiv: wirkt erst nach Zustimmung
    with praxis.k.sperre:
        from chairside.lernen import aktive_vokabeln

        assert "Zwetschkenbaum-Test" not in aktive_vokabeln(praxis.k)[0]
    lid = woerter["Zwetschkenbaum-Test"]["id"]
    assert (
        praxis.mac.post(f"/lernbausteine/{lid}/entscheiden", {"aktion": "uebernehmen"})["status"] == "aktiv"
    )
    # kein zweiter Vorschlag für dasselbe Wort, und die Assistenz darf nicht entscheiden
    assert not [
        v for v in praxis.mac.get("/lernbausteine") if v["wort"] == "Zwetschkenbaum-Test" and v["id"] != lid
    ]
    with pytest.raises(ApiFehler):
        praxis.ipad.get("/lernbausteine")

    # Wirkung: nächster Entwurf entsteht mit dem Wort im Glossar und merkt sich die Bausteinversion
    bid = praxis.behandlung_bis_entwurf()
    with praxis.k.sperre:
        versionen = praxis.k.conn.execute(
            "SELECT bausteinversionen FROM behandlung WHERE id = ?", (bid,)
        ).fetchone()[0]
    assert lid in versionen
    assert (
        praxis.mac.post(f"/lernbausteine/{lid}/entscheiden", {"aktion": "entfernen"})["status"] == "abgeloest"
    )


def test_vokabel_von_hand(praxis: Praxis) -> None:
    w = praxis.mac.post("/lernbausteine", {"wort": "Platzhalterkomposit"})
    assert w["status"] == "aktiv" and w["herkunft"].startswith("manuell:")
    with pytest.raises(ApiFehler) as e:
        praxis.mac.post("/lernbausteine", {"wort": "platzhalterkomposit"})
    assert e.value.code == "schon_vorhanden"


# ── Leistungen freigegebener Einträge ────────────────────────────────────
def test_leistungsliste(praxis: Praxis) -> None:
    bid = praxis.behandlung_bis_entwurf()
    heute = praxis.uhr.jetzt().astimezone(WIEN).date().isoformat()
    assert praxis.mac.get("/leistungen", params={"von": heute, "bis": heute}) == []  # vor der Freigabe nichts
    praxis.alle_beantworten(bid)
    praxis.mac.freigeben(bid, kid=praxis.kid)
    liste = praxis.mac.get("/leistungen", params={"von": heute, "bis": heute})
    assert liste and all(x["behandlung_id"] == bid for x in liste)
    assert (
        liste[0]["patient"]["anzeigename"] == "Platzhalter Patient:in"
        and liste[0]["behandler_kuerzel"] == "DR-A"
    )
    with pytest.raises(ApiFehler):
        praxis.ipad.get("/leistungen", params={"von": heute, "bis": heute})  # Assistenz nicht


# ── Ereignisse: die Zentrale hört Raum-Ereignisse mit ─────────────────────
def test_zentrale_hoert_tagesplan(praxis: Praxis) -> None:
    pid = praxis.patient()
    with praxis.c.websocket_connect(f"/ws/ereignisse?token={praxis.mac.token}") as ws:
        praxis.termin(pid)
        e = ws.receive_json()
    assert e["typ"] == "tagesplan_geaendert"


# ── Golden Set aus einer App-Aufnahme ────────────────────────────────────
def test_golden_export(praxis: Praxis) -> None:
    from tests.test_live import TEXTE, pcm_beispiel

    tid = praxis.termin(praxis.patient())
    b = praxis.ipad.post("/behandlungen", {"termin_id": tid})
    praxis.k.asr_texte[:] = list(TEXTE)  # type: ignore[attr-defined]
    wav = praxis.tmp / "r.wav"
    import io
    import wave

    f = io.BytesIO()
    with wave.open(f, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(pcm_beispiel())
    wav.write_bytes(f.getvalue())
    praxis.lade_hoch(str(b["id"]), wav, art="wav")
    praxis.verarbeite()
    bid = str(b["id"])
    with TestClient(erzeuge_app(praxis.k, "ca", "https://test", testmodus=True)) as c:
        praxis.mac.client = c
        with pytest.raises(ApiFehler) as e:
            praxis.mac.post(f"/test/behandlungen/{bid}/golden", {"szenario": 1})
        assert e.value.code == "nicht_freigegeben"
        praxis.alle_beantworten(bid)
        praxis.mac.freigeben(bid, kid=praxis.kid)
        r = praxis.mac.post(f"/test/behandlungen/{bid}/golden", {"szenario": 1, "notizen": "Probe"})
    ordner = praxis.k.daten.parent / "golden-v1" / "r01"
    assert r["name"] == "r01" and ordner.is_dir()
    assert {p.name for p in ordner.iterdir()} == {
        "aufnahme.wav", "entwurf_referenz_arzt.txt", "entwurf_referenz_patient.txt",
        "referenz_transkript.json", "referenz_eintrag.json", "meta.toml"}  # fmt: skip
    assert "szenario = 1" in (ordner / "meta.toml").read_text(encoding="utf-8")
    from chairside.eval.golden import lade_set

    assert [a.name for a in lade_set(ordner.parent)] == ["r01"]

    # „Sender vertauscht“: im Golden Set steht die Ärztin trotzdem links
    praxis.k.conn.execute("UPDATE behandlung SET kanal_belegung = ? WHERE id = ?",
                          ('{"L": "patient", "R": "arzt"}', bid))  # fmt: skip
    with TestClient(erzeuge_app(praxis.k, "ca", "https://test", testmodus=True)) as c:
        praxis.mac.client = c
        r2 = praxis.mac.post(f"/test/behandlungen/{bid}/golden", {})
    zwei = ordner.parent / r2["name"]
    assert r2["name"] == "r02"
    with wave.open(str(ordner / "aufnahme.wav")) as w1, wave.open(str(zwei / "aufnahme.wav")) as w2:
        f1, f2 = w1.readframes(w1.getnframes()), w2.readframes(w2.getnframes())
    import numpy as np

    s1 = np.frombuffer(f1, dtype="<i2").reshape(-1, 2)
    s2 = np.frombuffer(f2, dtype="<i2").reshape(-1, 2)
    assert (s2[:, 0] == s1[:, 1]).all() and (s2[:, 1] == s1[:, 0]).all()
    lies = lambda o, n: (o / f"entwurf_referenz_{n}.txt").read_text(encoding="utf-8")  # noqa: E731
    assert lies(zwei, "arzt") == lies(ordner, "patient") and lies(zwei, "patient") == lies(ordner, "arzt")
    assert "kanaele_getauscht = true" in (zwei / "meta.toml").read_text(encoding="utf-8")
