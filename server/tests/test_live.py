"""Live-Aufnahme über WebSocket (Plan 5.3, 11, 12.2): Puffer, Nachsenden, Lücken, CRC, Unterbrechung,
Live-Transkription, Kanäle, Nachhören."""

from __future__ import annotations

from typing import Any

import numpy as np
import pytest
from starlette.websockets import WebSocketDisconnect

from chairside.asr_live import AsrLive
from chairside.geraetesim import SimAufnahme
from chairside.live import baue_block, pcm_gesamt, pegel, ueberwachen
from chairside.testaudio import baue_stereo
from tests.server_hilfen import Praxis
from tests.test_audio_kanal import ton

TEXTE = [
    "Die Füllung auf dem Sechser unten links ist undicht.",
    "Mir tut es weh.",
    "Ich mache eine Kompositfüllung auf sechsunddreißig mesial-okklusal.",
]


def pcm_beispiel() -> bytes:
    """ca. 13 s: Ärzt:in 2 s, Patient:in 1,5 s, Ärzt:in 2 s, dazwischen längere Pausen (ein Abschnitt
    soll schon während der Aufnahme abgeschlossen sein) und Übersprechen."""
    still = np.zeros(int(1.5 * 16000), dtype=np.float32)
    stereo = baue_stereo(
        [("arzt", ton(2.0)), ("arzt", still), ("patient", ton(1.5, 300)), ("arzt", still), ("arzt", ton(2.0))]
    )
    return (np.clip(stereo, -1, 1) * 32767).astype("<i2").tobytes()


def neue_behandlung(praxis: Praxis) -> tuple[str, str]:
    b = praxis.ipad.post("/behandlungen", {"termin_id": praxis.termin(praxis.patient())})
    praxis.k.asr_texte[:] = list(TEXTE)  # type: ignore[attr-defined]
    return str(b["id"]), str(b["aufnahme_token"])


def ws(praxis: Praxis, bid: str, token: str) -> Any:
    return praxis.c.websocket_connect(f"/ws/aufnahme/{bid}?aufnahme_token={token}")


def test_live_aufnahme_bis_entwurf(praxis: Praxis) -> None:
    bid, token = neue_behandlung(praxis)
    sim = SimAufnahme(pcm_beispiel())
    n = len(sim.bloecke)
    with ws(praxis, bid, token) as w:
        hallo = sim.verbinden(w)
        assert hallo["naechste_seq"] == 0 and hallo["format"] == "pcm_s16le_16k_2ch"
        sim.sende(list(range(5)))
        sim.abgleichen()
        assert praxis.mac.get(f"/behandlungen/{bid}")["status"] == "aufnahme"
        praxis.asr.ein_schritt()  # live: erster Abschnitt schon während der Aufnahme
        st = praxis.mac.get(f"/behandlungen/{bid}")
        assert st["transkribiert_s"] > 0 and st["aufgenommen_s"] == 5.0
        live = praxis.mac.get(f"/behandlungen/{bid}/transkript")["abschnitte"]
        assert live and live[0]["sprecher"] == "arzt"
        sim.sende(list(range(5, n)))
        sim.stoppen()
    assert not sim.unbestaetigt  # alles bestätigt → App darf den Puffer leeren
    assert any(m["typ"] == "pegel" for m in sim.nachrichten)
    praxis.verarbeite()
    st = praxis.mac.get(f"/behandlungen/{bid}")
    assert st["status"] == "rueckfragen" or st["status"] == "bereit"
    t = praxis.mac.get(f"/behandlungen/{bid}/transkript")["abschnitte"]
    assert [a["sprecher"] for a in t if not a["verworfen_grund"]] == ["arzt", "patient", "arzt"]
    assert [a["id"] for a in t] == [f"a-{i:04d}" for i in range(1, len(t) + 1)]


def test_wiederverbinden_luecken_und_crc(praxis: Praxis) -> None:
    bid, token = neue_behandlung(praxis)
    pcm = pcm_beispiel()
    sim = SimAufnahme(pcm)
    n = len(sim.bloecke)
    with ws(praxis, bid, token) as w:
        sim.verbinden(w)
        sim.sende([0, 1, 2, 3, 5, 6, 7], kaputt={7})  # 4 geht verloren, 7 kommt kaputt an
        sim.abgleichen()
    fehler = [m for m in sim.nachrichten if m["typ"] == "fehler"]
    assert fehler == [{"typ": "fehler", "code": "block_crc", "seq": 7}]
    assert {0, 1, 2, 3}.isdisjoint(sim.unbestaetigt) and sim.unbestaetigt == {5, 6, 7}
    # WLAN wieder da: Server sagt, ab wo er braucht und was fehlt
    with ws(praxis, bid, token) as w:
        hallo = sim.verbinden(w)
        assert hallo["naechste_seq"] == 4 and hallo["fehlt"] == [4]
        sim.sende([4] + list(range(7, n)) + [5])  # 5 doppelt: wird ignoriert
        sim.stoppen()
    st = praxis.mac.get(f"/behandlungen/{bid}")
    assert st["status"] == "nachlauf" and st["fehlende_bloecke"] == 0
    with praxis.k.sperre:
        gespeichert, _ = pcm_gesamt(praxis.k, bid, mit_luecken=True)
    assert gespeichert == pcm  # verlustfrei, bitgenau


def test_stopp_meldet_fehlende_bloecke(praxis: Praxis) -> None:
    bid, token = neue_behandlung(praxis)
    sim = SimAufnahme(pcm_beispiel())
    with ws(praxis, bid, token) as w:
        sim.verbinden(w)
        sim.sende([0, 2])
        w.send_json({"typ": "stopp"})
        while (m := w.receive_json())["typ"] != "fehlt":
            pass
        assert m["seq"] == [1]
        sim.sende([1])
        sim.stoppen()


def test_rest_stopp_mit_luecke_und_spaete_bloecke(praxis: Praxis) -> None:
    bid, token = neue_behandlung(praxis)
    sim = SimAufnahme(pcm_beispiel())
    with ws(praxis, bid, token) as w:
        sim.verbinden(w)
        sim.sende([0, 1, 3])
        sim.abgleichen()
    st = praxis.ipad.post(f"/behandlungen/{bid}/stopp", idempotent=True)
    assert st["status"] == "nachlauf" and st["fehlende_bloecke"] == 1
    # Token gilt nach dem Stopp nicht mehr
    with pytest.raises(WebSocketDisconnect) as e, ws(praxis, bid, token):
        pass
    assert e.value.code == 4401
    praxis.verarbeite()
    assert praxis.mac.get(f"/behandlungen/{bid}")["status"] in ("rueckfragen", "bereit")


def test_aufnahme_ohne_sitzung(praxis: Praxis) -> None:
    """Plan 8.3: Läuft die Sitzung während der Behandlung ab, nimmt das iPad weiter auf."""
    bid, token = neue_behandlung(praxis)
    sim = SimAufnahme(pcm_beispiel())
    with ws(praxis, bid, token) as w:
        sim.verbinden(w)
        sim.sende([0, 1])
        sim.abgleichen()
    praxis.uhr.vor(minutes=20)
    with pytest.raises(Exception):  # noqa: B017
        praxis.ipad.get("/ich")
    with ws(praxis, bid, token) as w:
        assert sim.verbinden(w)["naechste_seq"] == 2
        sim.sende(list(range(2, len(sim.bloecke))))
        sim.stoppen()


def test_ohne_token_oder_falsches_token(praxis: Praxis) -> None:
    bid, _ = neue_behandlung(praxis)
    for url in (f"/ws/aufnahme/{bid}", f"/ws/aufnahme/{bid}?aufnahme_token=falsch"):
        with pytest.raises(WebSocketDisconnect) as e, praxis.c.websocket_connect(url):
            pass
        assert e.value.code == 4401
    # mit Sitzung geht es auch (z. B. Mac im Raum), aber nicht aus einem anderen Raum
    praxis.ipad2.anmelden_pin("AS-B", "735104")
    with (
        pytest.raises(WebSocketDisconnect) as e,
        praxis.c.websocket_connect(f"/ws/aufnahme/{bid}?token={praxis.ipad2.token}"),
    ):
        pass
    assert e.value.code == 4403
    with praxis.c.websocket_connect(f"/ws/aufnahme/{bid}?token={praxis.ipad.token}") as w:
        assert w.receive_json()["typ"] == "hallo"


def test_unterbrochen_und_automatischer_stopp(praxis: Praxis) -> None:
    bid, token = neue_behandlung(praxis)
    sim = SimAufnahme(pcm_beispiel())
    with ws(praxis, bid, token) as w:
        sim.verbinden(w)
        sim.sende([0, 1])
        sim.abgleichen()
    praxis.uhr.vor(seconds=61)
    assert ueberwachen(praxis.k)["unterbrochen"] == [bid]
    assert praxis.ipad.get(f"/behandlungen/{bid}")["unterbrochen"]
    with ws(praxis, bid, token) as w:  # App startet neu: „Aufnahme fortsetzen“
        sim.verbinden(w)
        sim.sende([2])
        sim.abgleichen()
    assert not praxis.ipad.get(f"/behandlungen/{bid}")["unterbrochen"]
    praxis.uhr.vor(minutes=45)
    praxis.ipad.anmelden_pin("AS-B", "735104")
    assert ueberwachen(praxis.k)["gestoppt"] == [bid]
    assert praxis.ipad.get(f"/behandlungen/{bid}")["status"] == "nachlauf"
    gruende = [
        a["details"].get("grund") for a in praxis.admin.get("/audit", params={"aktion": "aufnahme_stopp"})
    ]
    assert "zeitueberschreitung" in gruende


def test_kanaele_umschalten(praxis: Praxis) -> None:
    """Sender vertauscht: Belegung umschalten, auch für schon transkribierte Abschnitte."""
    bid, token = neue_behandlung(praxis)
    sim = SimAufnahme(pcm_beispiel())
    with ws(praxis, bid, token) as w:
        sim.verbinden(w)
        sim.sende(list(range(5)))
        sim.abgleichen()
        praxis.asr.ein_schritt()
        vorher = praxis.mac.get(f"/behandlungen/{bid}/transkript")["abschnitte"]
        assert vorher[0]["sprecher"] == "arzt"
        praxis.ipad.anfrage("PUT", f"/behandlungen/{bid}/kanaele", json={"L": "patient", "R": "arzt"})
        assert praxis.mac.get(f"/behandlungen/{bid}/transkript")["abschnitte"][0]["sprecher"] == "patient"
        sim.sende(list(range(5, len(sim.bloecke))))
        sim.stoppen()
    praxis.asr.bis_fertig()
    t = praxis.mac.get(f"/behandlungen/{bid}/transkript")["abschnitte"]
    assert [a["sprecher"] for a in t if not a["verworfen_grund"]] == ["patient", "arzt", "patient"]


def test_asr_neustart_ohne_doppelte_abschnitte(praxis: Praxis) -> None:
    bid, token = neue_behandlung(praxis)
    sim = SimAufnahme(pcm_beispiel())
    with ws(praxis, bid, token) as w:
        sim.verbinden(w)
        sim.sende(list(range(6)))
        sim.abgleichen()
        praxis.asr.ein_schritt()
        erster = AsrLive(praxis.k.zweitverbindung())  # „kill -9“: neuer Prozess macht weiter
        sim.sende(list(range(6, len(sim.bloecke))))
        sim.stoppen()
    erster.bis_fertig()
    t = praxis.mac.get(f"/behandlungen/{bid}/transkript")["abschnitte"]
    assert len([a for a in t if not a["verworfen_grund"]]) == 3
    starts = [a["start_ms"] for a in t]
    assert starts == sorted(starts) and len(set(starts)) == len(starts)


def test_nachhoeren(praxis: Praxis) -> None:
    bid, token = neue_behandlung(praxis)
    sim = SimAufnahme(pcm_beispiel())
    with ws(praxis, bid, token) as w:
        sim.verbinden(w)
        sim.sende(list(range(len(sim.bloecke))))
        sim.stoppen()
    praxis.verarbeite()
    r = praxis.c.get(f"/api/v1/behandlungen/{bid}/abschnitte/a-0001/audio", headers=praxis.mac._kopf())
    assert r.status_code == 200 and r.content[:4] == b"RIFF" and r.headers["content-type"] == "audio/wav"
    assert (
        praxis.c.get(
            f"/api/v1/behandlungen/{bid}/abschnitte/a-0001/audio", headers=praxis.ipad._kopf()
        ).status_code
        == 403
    )
    assert praxis.admin.get("/audit", params={"aktion": "audio_nachgehoert"})
    praxis.alle_beantworten(bid)
    praxis.mac.freigeben(bid, kid=praxis.kid)
    praxis.ipad.post(f"/behandlungen/{bid}/uebergabe/bestaetigen", idempotent=True)
    r = praxis.c.get(f"/api/v1/behandlungen/{bid}/abschnitte/a-0001/audio", headers=praxis.mac._kopf())
    assert r.status_code == 410


def test_abbruch_waehrend_aufnahme(praxis: Praxis) -> None:
    bid, token = neue_behandlung(praxis)
    sim = SimAufnahme(pcm_beispiel())
    with ws(praxis, bid, token) as w:
        sim.verbinden(w)
        sim.sende([0, 1])
        sim.abgleichen()
        praxis.mac.post(f"/behandlungen/{bid}/abbrechen", {"grund": "Patient:in will nicht"})
        assert not praxis.k.audio_pfad(bid).exists()
        sim.sende([2])
        m = w.receive_json()
        while m["typ"] != "fehler":
            m = w.receive_json()
        assert m["code"] == "aufnahme_beendet"


def test_rueckstau_im_systemstatus(praxis: Praxis) -> None:
    bid, token = neue_behandlung(praxis)
    sim = SimAufnahme(pcm_beispiel())
    with ws(praxis, bid, token) as w:
        sim.verbinden(w)
        sim.sende(list(range(4)))
        sim.abgleichen()
    assert praxis.admin.get("/system/status")["asr_rueckstau_s"] == {praxis.raum1: 4.0}


def test_pegel_und_blockformat() -> None:
    stille = np.zeros((16000, 2), dtype="<i2")
    laut = stille.copy()
    laut[:, 0] = 32767
    p = pegel(laut.tobytes())
    assert p["clipping"] and p["L"] > -1 and p["R"] < -100 and not p["mono"]
    assert pegel(stille.tobytes())["mono"]
    blk = baue_block(3, 48000, laut.tobytes())
    assert len(blk) == 24 + 64000 and blk[:4] == b"CSA1"


def test_wav_upload_laeuft_ueber_denselben_weg(praxis: Praxis) -> None:
    """Datei-Upload wird zu 1-s-Blöcken und läuft durch den asr-Prozess."""
    import soundfile as sf

    bid, _ = neue_behandlung(praxis)
    stereo = baue_stereo([("arzt", ton(2.0)), ("patient", ton(1.5, 300)), ("arzt", ton(2.0))])
    sf.write(str(praxis.tmp / "u.wav"), stereo, 48000 // 3)
    praxis.lade_hoch(bid, praxis.tmp / "u.wav", art="wav")
    st = praxis.mac.get(f"/behandlungen/{bid}")
    assert st["status"] == "nachlauf" and st["aufgenommen_s"] > 7
    praxis.verarbeite()
    assert praxis.mac.get(f"/behandlungen/{bid}")["status"] in ("rueckfragen", "bereit")


def test_vorfuehrung_mit_live_wav(praxis: Praxis) -> None:
    """`chairside server vorfuehrung --wav`: derselbe Ablauf, Aufnahme kommt live über den WebSocket."""
    import soundfile as sf

    from chairside.vorfuehrung import fuehre_durch

    praxis.k.asr_texte[:] = list(TEXTE)  # type: ignore[attr-defined]
    pcm = np.frombuffer(pcm_beispiel(), dtype="<i2").reshape(-1, 2)
    sf.write(str(praxis.tmp / "live.wav"), pcm, 16000, subtype="PCM_16")
    code = praxis.admin.post("/geraete/kopplungscode", {"typ": "mac", "name": "Mac 3"})["code"]
    zeilen: list[str] = []
    ergebnis = fuehre_durch(praxis.c, code, "ADMIN", "907153", sag=zeilen.append, worker=praxis.worker.bis_leer,
                            uhr=praxis.uhr, wav=praxis.tmp / "live.wav", ws_fabrik=praxis.c.websocket_connect,
                            asr_schritt=praxis.asr.bis_fertig)  # fmt: skip
    assert ergebnis["status"] == "uebertragen" and ergebnis["audit_ok"]
    assert any("alle Blöcke bestätigt" in z for z in zeilen)


def test_asr_fehler_wird_sichtbar_und_erholt_sich(praxis: Praxis) -> None:
    """Fehlt das Modell oder stürzt es ab, hängt die Behandlung nicht still im Nachlauf."""
    bid, token = neue_behandlung(praxis)
    sim = SimAufnahme(pcm_beispiel())
    with ws(praxis, bid, token) as w:
        sim.verbinden(w)
        sim.sende(list(range(len(sim.bloecke))))
        sim.stoppen()
    asr = AsrLive(praxis.k)

    class Kaputt:
        name = "kaputt"

        def transkribiere(self, *_: Any, **__: Any) -> Any:
            raise RuntimeError("Modell fehlt")

    asr._asr = Kaputt()  # type: ignore[assignment]
    for _ in range(3):
        asr._warten_bis.clear()
        asr.ein_schritt()
    st = praxis.mac.get(f"/behandlungen/{bid}")
    assert st["status"] == "nachlauf" and st["asr_fehler"] == "RuntimeError"
    typen = [r[0] for r in praxis.k.conn.execute("SELECT typ FROM ereignis WHERE typ = 'asr_fehler'")]
    assert len(typen) == 3  # Raum, Zentrale und behandelnde Ärzt:in, einmal
    asr.ein_schritt()  # Pause läuft noch: kein neuer Versuch
    assert (
        praxis.k.conn.execute("SELECT asr_fehlversuche FROM behandlung WHERE id = ?", (bid,)).fetchone()[0]
        == 3
    )
    asr._asr = None  # Modell wieder da
    asr._warten_bis.clear()
    asr.bis_fertig()
    st = praxis.mac.get(f"/behandlungen/{bid}")
    assert st["asr_fehler"] is None
    praxis.verarbeite()
    assert praxis.mac.get(f"/behandlungen/{bid}")["status"] in ("rueckfragen", "bereit")
