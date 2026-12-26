"""Integrationstests über die echte API mit Fake-ASR und Fake-LLM (Plan 12.2, 12.3)."""

from __future__ import annotations

import json
import logging
from pathlib import Path

import pytest

from chairside.geraetesim import ApiFehler, SimGeraet
from chairside.loeschung import loeschlauf
from chairside.vorfuehrung import fuehre_durch
from tests.conftest import BEISPIELE
from tests.server_hilfen import (
    ADMIN_PIN,
    ARZT2_PIN,
    ARZT_PIN,
    ASS_PIN,
    KANARIE,
    VERW_PIN,
    Praxis,
    schreibe_transkript,
)
from tests.test_audio_kanal import schreibe


def fehler(code: str, f: object, *a: object, **kw: object) -> ApiFehler:
    with pytest.raises(ApiFehler) as e:
        f(*a, **kw)  # type: ignore[operator]
    assert e.value.code == code, e.value.daten
    return e.value


# ── Ganzer Durchlauf ───────────────────────────────────────────────────────
def test_vorfuehrung_ganz(praxis: Praxis) -> None:
    from chairside.server import ersteinrichtung  # noqa: F401 – Admin gibt es schon; neuer Mac-Code:

    code = praxis.admin.post("/geraete/kopplungscode", {"typ": "mac", "name": "Mac 2"})["code"]
    ergebnis = fuehre_durch(praxis.c, code, "ADMIN", "907153", sag=lambda _: None,
                            worker=praxis.worker.bis_leer, uhr=praxis.uhr)  # fmt: skip
    assert ergebnis["status"] == "uebertragen" and ergebnis["audit_ok"]
    assert "Befund 26" in ergebnis["kartei_text"] and "empfohlen" not in ergebnis["kartei_text"]
    assert not praxis.k.audio_pfad(ergebnis["behandlung_id"]).exists()


def test_vorfuehrung_offen_lassen(praxis: Praxis) -> None:
    """Für die Apps: Entwurf mit Rückfragen bleibt offen, nichts ist freigegeben."""
    code = praxis.admin.post("/geraete/kopplungscode", {"typ": "mac", "name": "Mac 2"})["code"]
    ergebnis = fuehre_durch(praxis.c, code, "ADMIN", "907153", sag=lambda _: None,
                            worker=praxis.worker.bis_leer, uhr=praxis.uhr, offen_lassen=True)  # fmt: skip
    assert ergebnis["status"] in ("rueckfragen", "bereit")
    zeile = praxis.k.conn.execute(
        "SELECT status FROM behandlung WHERE id = ?", (ergebnis["behandlung_id"],)
    ).fetchone()
    assert zeile["status"] == ergebnis["status"]


def test_vorfuehrung_nur_termin(praxis: Praxis) -> None:
    """Für die eigene Aufnahme in der App: Termin ab jetzt, noch ohne Behandlung."""
    code = praxis.admin.post("/geraete/kopplungscode", {"typ": "mac", "name": "Mac 2"})["code"]
    ergebnis = fuehre_durch(praxis.c, code, "ADMIN", "907153", sag=lambda _: None,
                            uhr=praxis.uhr, nur_termin=True, termine=3)  # fmt: skip
    assert len(ergebnis["termin_ids"]) == 3
    for tid in ergebnis["termin_ids"]:
        zeile = praxis.k.conn.execute("SELECT id FROM behandlung WHERE termin_id = ?", (tid,))
        assert zeile.fetchone() is None


def test_testmodus_kopplungs_json(tmp_path: Path) -> None:
    """Das JSON muss so aussehen wie der QR-Inhalt, den die App liest (KopplungsDaten)."""
    from chairside.config import Einstellungen
    from chairside.testmodus import datenordner, kopplungs_json

    d = json.loads(kopplungs_json("https://localhost:8443", "ABCDEFGHJK", "ab" * 32))
    assert d == {"server": "https://localhost:8443", "code": "ABCDEFGHJK", "ca_sha256": "ab" * 32}
    e = Einstellungen()
    assert datenordner(e, None).name == "testmodus"
    assert datenordner(e, str(tmp_path)) == tmp_path.resolve()


def test_kopplungscode_fuer_ipad(praxis: Praxis) -> None:
    from chairside.server import notfall_kopplungscode

    code = notfall_kopplungscode(praxis.k, "ADMIN", "Raum 1")
    ipad = SimGeraet(praxis.c, "iPad")
    antwort = ipad.koppeln(code)
    assert antwort["typ"] == "ipad" and antwort["raum_id"] is not None
    with pytest.raises(RuntimeError):
        notfall_kopplungscode(praxis.k, "ADMIN", "Raum 99")
    # iMac im Behandlungsraum statt iPad
    code = notfall_kopplungscode(praxis.k, "ADMIN", mac_raum="Raum 1")
    antwort = SimGeraet(praxis.c, "iMac").koppeln(code)
    assert antwort["typ"] == "mac" and antwort["raum_id"] is not None


def test_audio_weg_mit_wav(praxis: Praxis) -> None:
    wav = schreibe(praxis.tmp / "a.wav", [("arzt", 2.0), ("patient", 1.5), ("arzt", 2.0)])
    praxis.k.asr_texte[:] = [  # type: ignore[attr-defined]
        "Die Füllung auf dem Sechser unten links ist undicht.",
        "Mir tut es weh.",
        "Ich mache eine Kompositfüllung auf sechsunddreißig mesial-okklusal.",
    ]
    antwort = {
        "schema_version": "1.1", "kurzfassung": None, "anlass": None, "anamnese_aenderungen": [],
        "aufklaerung": [], "aufgaben": [],
        "folgetermin": None, "nicht_zuordenbar": [], "befunde": [],
        "therapie": [{"typ": "fuellung", "zahn_fdi": "36", "flaechen": ["M", "O"], "material": "Komposit",
                      "anaesthesie": None, "beschreibung": "Kompositfüllung",
                      "belege": [{"abschnitt": "a-0003", "zitat": "Kompositfüllung auf sechsunddreißig mesial-okklusal"}]}],
    }  # fmt: skip
    praxis.llm_antwort.write_text(json.dumps(antwort), encoding="utf-8")
    bid = praxis.ipad.post("/behandlungen", {"termin_id": praxis.termin(praxis.patient())})["id"]
    praxis.lade_hoch(bid, wav, art="wav")
    assert b"RIFF" not in praxis.k.audio_pfad(bid).read_bytes()  # verschlüsselt
    praxis.verarbeite()
    assert praxis.mac.get(f"/behandlungen/{bid}")["status"] == "bereit"
    t = praxis.mac.get(f"/behandlungen/{bid}/transkript")
    assert [a["sprecher"] for a in t["abschnitte"] if not a["verworfen_grund"]] == ["arzt", "patient", "arzt"]
    praxis.mac.freigeben(bid, kid=praxis.kid)
    praxis.ipad.post(f"/behandlungen/{bid}/uebergabe/bestaetigen", idempotent=True)
    assert not praxis.k.audio_pfad(bid).exists()
    assert (
        praxis.k.conn.execute("SELECT COUNT(*) FROM audio_block WHERE behandlung_id = ?", (bid,)).fetchone()[
            0
        ]
        == 0
    )


# ── Datenschutz (Plan 12.3) ────────────────────────────────────────────────
def test_kanarienwort_nirgends_im_klartext(praxis: Praxis, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    tr = schreibe_transkript(praxis.tmp / "k.json", [
        ("arzt", "Grüß Gott, was führt Sie her?"),
        ("patient", f"Ich habe gestern {KANARIE} gegessen und jetzt tut es weh."),
        ("arzt", "Ich mache eine Kompositfüllung auf sechsunddreißig mesial-okklusal."),
    ])  # fmt: skip
    bid = praxis.behandlung_bis_entwurf(tr)
    praxis.alle_beantworten(bid)
    praxis.mac.get(f"/behandlungen/{bid}/transkript")  # Klartext nur in der Antwort
    k = praxis.k
    for tabelle in ("audit", "ereignis", "job", "idempotenz", "qualitaet", "behandlung"):
        for zeile in k.conn.execute(f"SELECT * FROM {tabelle}"):
            assert KANARIE not in json.dumps([str(x) for x in zeile]), tabelle
    db_roh = (k.daten / "chairside.db").read_bytes() + (k.daten / "chairside.db-wal").read_bytes()
    assert KANARIE.encode() not in db_roh
    assert KANARIE.encode("utf-8") not in k.audio_pfad(bid).read_bytes()
    assert KANARIE not in caplog.text
    assert b"Platzhalter Patient:in" not in db_roh  # Namen verschlüsselt


def test_loeschfristen(praxis: Praxis) -> None:
    bid = praxis.behandlung_bis_entwurf()
    praxis.alle_beantworten(bid)
    praxis.mac.freigeben(bid, kid=praxis.kid)
    praxis.ipad.post(f"/behandlungen/{bid}/uebergabe/bestaetigen", idempotent=True)
    abbruch = praxis.behandlung_bis_entwurf()
    praxis.mac.post(f"/behandlungen/{abbruch}/abbrechen", {"grund": "Test"})
    assert not praxis.k.audio_pfad(abbruch).exists()

    praxis.uhr.vor(days=7, minutes=1)
    b = loeschlauf(praxis.k)
    assert b["inhalte_geloescht"] == [abbruch]
    praxis.uhr.vor(days=23)
    b = loeschlauf(praxis.k)
    assert b["inhalte_geloescht"] == [bid]
    assert not praxis.k.tresor.hat_schluessel(bid)
    praxis.mac.anmelden_touchid(praxis.kid)  # Sitzung ist nach 30 Tagen natürlich abgelaufen
    praxis.admin.anmelden_pin("ADMIN", ADMIN_PIN)
    st = praxis.mac.get(f"/behandlungen/{bid}")
    assert st["status"] == "abgeschlossen" and st["inhalte_geloescht"]
    fehler("inhalte_geloescht", praxis.mac.get, f"/behandlungen/{bid}/entwurf")
    # Metadaten und Freigabe-Hash bleiben (Dokumentationspflicht)
    assert praxis.k.conn.execute(
        "SELECT eintrag_sha256 FROM freigabe WHERE behandlung_id = ?", (bid,)
    ).fetchone()
    assert praxis.k.conn.execute("SELECT COUNT(*) FROM entwurf WHERE behandlung_id = ? AND inhalt_enc IS NOT NULL",
                                 (bid,)).fetchone()[0] == 0  # fmt: skip
    assert praxis.admin.get("/audit/pruefen")["ok"]


def test_audio_nie_uebergeben_nach_7_tagen_weg(praxis: Praxis) -> None:
    bid = praxis.behandlung_bis_entwurf()
    praxis.uhr.vor(days=5, minutes=1)
    b = loeschlauf(praxis.k)
    assert {"behandlung_id": bid, "grund": "audio_wird_bald_geloescht"} in b["warnungen"]
    praxis.uhr.vor(days=2)
    assert loeschlauf(praxis.k)["audio_geloescht"] == [bid]
    assert not praxis.k.audio_pfad(bid).exists()
    praxis.mac.anmelden_touchid(praxis.kid)
    assert praxis.mac.get(f"/behandlungen/{bid}/entwurf")["inhalt"]  # Entwurf bleibt


# ── Anmeldung und Geräte (Plan 8) ─────────────────────────────────────────
def test_pin_sperre(praxis: Praxis) -> None:
    g = praxis.geraet("ipad", praxis.raum1)
    for _ in range(4):
        fehler("anmeldung_fehlgeschlagen", g.anmelden_pin, "AS-B", "000001")
    fehler("anmeldung_fehlgeschlagen", g.anmelden_pin, "AS-B", "000001")  # 5. → gesperrt
    fehler("gesperrt", g.anmelden_pin, "AS-B", ASS_PIN)
    praxis.uhr.vor(minutes=5, seconds=1)
    g.anmelden_pin("AS-B", ASS_PIN)  # Sperre vorbei, Zähler zurück
    for _ in range(10):
        try:
            g.anmelden_pin("AS-B", "000001")
        except ApiFehler:
            praxis.uhr.vor(minutes=6)
    e = fehler("gesperrt", g.anmelden_pin, "AS-B", ASS_PIN)
    assert e.daten["dauerhaft"]
    praxis.admin.anmelden_pin("ADMIN", ADMIN_PIN)  # Admin-Sitzung ist inzwischen abgelaufen
    ab = [b for b in praxis.admin.get("/benutzer") if b["kuerzel"] == "AS-B"][0]
    praxis.admin.post(f"/benutzer/{ab['id']}/entsperren")
    g.anmelden_pin("AS-B", ASS_PIN)
    fehler_audit = praxis.admin.get("/audit", params={"aktion": "anmeldung_fehler"})
    assert fehler_audit and all("pin" not in json.dumps(x["details"]) for x in fehler_audit)


def test_unbekanntes_kuerzel_gleiche_meldung(praxis: Praxis) -> None:
    fehler("anmeldung_fehlgeschlagen", praxis.ipad.anmelden_pin, "GIBTSNICHT", "482916")


def test_geraetesignatur_und_challenge(praxis: Praxis) -> None:
    g = praxis.ipad
    ch = g.post("/anmelden/challenge", {"geraet_id": g.geraet_id})["challenge"]
    fremd = SimGeraet(praxis.c)
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import ec

    from chairside.geraetesim import _b64

    sig = fremd.schluessel.sign(f"chairside-anmelden|{ch}".encode(), ec.ECDSA(hashes.SHA256()))
    anfrage = {
        "geraet_id": g.geraet_id,
        "kuerzel": "AS-B",
        "pin": ASS_PIN,
        "challenge": ch,
        "geraete_signatur": _b64(sig),
    }
    fehler("geraetesignatur_ungueltig", g.post, "/anmelden/pin", anfrage)
    fehler("challenge_ungueltig", g.post, "/anmelden/pin", anfrage)  # schon verbraucht
    ch2 = g.post("/anmelden/challenge", {"geraet_id": g.geraet_id})["challenge"]
    praxis.uhr.vor(seconds=61)
    sig2 = g.schluessel.sign(f"chairside-anmelden|{ch2}".encode(), ec.ECDSA(hashes.SHA256()))
    fehler(
        "challenge_ungueltig",
        g.post,
        "/anmelden/pin",
        {**anfrage, "challenge": ch2, "geraete_signatur": _b64(sig2)},
    )


def test_kopplungscode_einmalig_und_ablauf(praxis: Praxis) -> None:
    code = praxis.admin.post("/geraete/kopplungscode", {"typ": "ipad", "name": "x", "raum_id": praxis.raum1})
    assert code["qr"]["ca_sha256"] == "ca"
    SimGeraet(praxis.c).koppeln(code["code"])
    fehler("kopplungscode_ungueltig", SimGeraet(praxis.c).koppeln, code["code"])
    code2 = praxis.admin.post("/geraete/kopplungscode", {"typ": "mac", "name": "y"})["code"]
    praxis.uhr.vor(minutes=11)
    fehler("kopplungscode_ungueltig", SimGeraet(praxis.c).koppeln, code2)
    fehler("raum_fehlt", praxis.admin.post, "/geraete/kopplungscode", {"typ": "ipad", "name": "z"})


def test_sitzung_laeuft_ab_und_geraet_widerrufen(praxis: Praxis) -> None:
    praxis.uhr.vor(minutes=14)
    praxis.ipad.get("/ich")  # Aktivität verlängert
    praxis.uhr.vor(minutes=14)
    praxis.ipad.get("/ich")
    praxis.uhr.vor(minutes=16)
    fehler("nicht_angemeldet", praxis.ipad.get, "/ich")
    praxis.mac.get("/ich")  # Mac: 60 min seit letzter Aktivität? nein, 44 min → noch gültig
    praxis.admin.post(f"/geraete/{praxis.mac.geraet_id}/widerrufen")
    fehler("nicht_angemeldet", praxis.mac.get, "/ich")
    fehler("geraet_unbekannt", praxis.mac.anmelden_touchid, praxis.kid)


def test_touchid_nur_am_mac_und_mit_pin(praxis: Praxis) -> None:
    fehler("nur_mac", praxis.ipad.touchid_einrichten, ASS_PIN)
    fehler("pin_falsch", praxis.mac.touchid_einrichten, "111222")


def test_benutzer_regeln(praxis: Praxis) -> None:
    fehler("pin_zu_einfach", praxis.admin.post, "/benutzer",
           {"anzeigename": "x", "kuerzel": "X", "rollen": ["arzt"], "pin": "123456"})  # fmt: skip
    fehler("rolle_ungueltig", praxis.admin.post, "/benutzer",
           {"anzeigename": "x", "kuerzel": "X", "rollen": ["chef"], "pin": "583920"})  # fmt: skip
    fehler("kuerzel_vergeben", praxis.admin.post, "/benutzer",
           {"anzeigename": "x", "kuerzel": "DR-A", "rollen": ["arzt"], "pin": "583920"})  # fmt: skip


# ── Rechte-Matrix (Plan 8.6, 12.2) ────────────────────────────────────────
def _angemeldet(praxis: Praxis, rolle: str) -> SimGeraet:
    if rolle == "admin":
        return praxis.admin
    if rolle == "arzt":
        return praxis.mac
    if rolle == "assistenz":
        return praxis.ipad
    g = praxis.geraet("mac")
    g.anmelden_pin("VW-V", VERW_PIN)
    return g


# (Methode, Pfad, Körper, erlaubte Rollen) – {b} wird durch eine Behandlung in "bereit"/"rueckfragen" ersetzt
MATRIX = [
    ("GET", "/raeume/{r}/tagesplan", None, {"arzt", "assistenz", "verwaltung"}),
    ("GET", "/patienten", None, {"arzt", "assistenz", "verwaltung"}),
    ("GET", "/behandlungen/{b}", None, {"arzt", "assistenz", "verwaltung"}),
    ("GET", "/behandlungen/{b}/entwurf", None, {"arzt", "assistenz"}),
    ("GET", "/behandlungen/{b}/transkript", None, {"arzt"}),
    ("GET", "/behandlungen/{b}/rueckfragen", None, {"arzt", "assistenz"}),
    ("POST", "/behandlungen/{b}/freigabe/challenge", None, {"arzt"}),
    ("GET", "/benutzer", None, {"arzt", "assistenz", "verwaltung", "admin"}),
    ("POST", "/raeume", {"name": "Neu"}, {"admin"}),
    ("GET", "/geraete", None, {"admin"}),
    ("GET", "/audit", None, {"admin"}),
    ("GET", "/audit/pruefen", None, {"admin"}),
    ("GET", "/system/loeschbericht", None, {"admin"}),
    (
        "POST",
        "/behandlungen",
        {"patient_id": "{p}", "behandler_id": "{a}", "raum_id": "{r2}"},
        {"arzt", "assistenz"},
    ),
]


@pytest.mark.parametrize("methode,pfad,koerper,erlaubt", MATRIX)
@pytest.mark.parametrize("rolle", ["arzt", "assistenz", "verwaltung", "admin"])
def test_rechte_matrix(praxis: Praxis, rolle: str, methode: str, pfad: str, koerper: dict[str, str] | None,
                       erlaubt: set[str]) -> None:  # fmt: skip
    bid = praxis.behandlung_bis_entwurf()
    praxis.alle_beantworten(bid)  # Status "bereit", damit auch die Freigabe-Challenge geht
    pid = praxis.patient()
    ersetze = {"{b}": bid, "{r}": praxis.raum1, "{r2}": praxis.raum2, "{p}": pid, "{a}": praxis.arzt_id}
    for alt, neu in ersetze.items():
        pfad = pfad.replace(alt, neu)
    if koerper:
        koerper = {k: ersetze.get(v, v) for k, v in koerper.items()}
        if rolle == "assistenz":
            koerper.pop("raum_id", None)  # iPad nimmt immer den eigenen Raum
    g = _angemeldet(praxis, rolle)
    r = praxis.c.request(methode, "/api/v1" + pfad, json=koerper, headers=g._kopf())
    if rolle in erlaubt:
        assert r.status_code == 200, (rolle, pfad, r.text)
    else:
        assert r.status_code == 403, (rolle, pfad, r.text)


def test_admin_sieht_keine_inhalte(praxis: Praxis) -> None:
    bid = praxis.behandlung_bis_entwurf()
    for pfad in (
        f"/behandlungen/{bid}/entwurf",
        f"/behandlungen/{bid}/transkript",
        "/patienten",
        f"/behandlungen/{bid}",
    ):
        fehler("rolle_fehlt", praxis.admin.get, pfad)


def test_ipad_nur_eigener_raum(praxis: Praxis) -> None:
    bid = praxis.behandlung_bis_entwurf()
    praxis.ipad2.anmelden_pin("AS-B", ASS_PIN)
    fehler("anderer_raum", praxis.ipad2.get, f"/behandlungen/{bid}/entwurf")
    fehler("anderer_raum", praxis.ipad2.post, "/behandlungen", {"termin_id": praxis.termin(praxis.patient())})


# ── Ablaufregeln ──────────────────────────────────────────────────────────
def test_einwilligung_fehlt_und_raum_belegt(praxis: Praxis) -> None:
    ohne = praxis.patient(einwilligung=False)
    fehler(
        "einwilligung_fehlt",
        praxis.ipad.post,
        "/behandlungen",
        {"patient_id": ohne, "behandler_id": praxis.arzt_id},
    )
    praxis.ipad.post("/behandlungen", {"termin_id": praxis.termin(praxis.patient())})
    fehler("raum_belegt", praxis.ipad.post, "/behandlungen", {"termin_id": praxis.termin(praxis.patient())})


def test_behandler_muss_arzt_sein(praxis: Praxis) -> None:
    ass = [b for b in praxis.admin.get("/benutzer") if b["kuerzel"] == "AS-B"][0]["id"]
    fehler(
        "behandler_kein_arzt",
        praxis.ipad.post,
        "/behandlungen",
        {"patient_id": praxis.patient(), "behandler_id": ass},
    )


def test_widerruf_bricht_ab_und_loescht_audio(praxis: Praxis) -> None:
    pid = praxis.patient()
    bid = praxis.behandlung_bis_entwurf(patient_id=pid)
    ew = praxis.mac.get(f"/patienten/{pid}")["einwilligung"]["id"]
    erg = praxis.mac.post(f"/einwilligungen/{ew}/widerruf")
    assert erg["abgebrochene_behandlungen"] == [bid]
    assert praxis.mac.get(f"/behandlungen/{bid}")["status"] == "abgebrochen"
    assert not praxis.k.audio_pfad(bid).exists()
    fehler(
        "einwilligung_fehlt",
        praxis.ipad.post,
        "/behandlungen",
        {"patient_id": pid, "behandler_id": praxis.arzt_id},
    )


def test_rueckfragen_und_entwurf(praxis: Praxis) -> None:
    bid = praxis.behandlung_bis_entwurf()
    rf = praxis.mac.get(f"/behandlungen/{bid}/rueckfragen")
    zahn = next(r for r in rf if r["typ"] == "zahn_unklar")
    assert zahn["knoepfe"] == ["16", "26"] and zahn["zitate"]
    fehler("rolle_fehlt", praxis.ipad.post, f"/behandlungen/{bid}/rueckfragen/{zahn['id']}/antwort",
           {"art": "vorschlag", "wert": "16"}, idempotent=True)  # fmt: skip
    fehler("zahn_ungueltig", praxis.mac.post, f"/behandlungen/{bid}/rueckfragen/{zahn['id']}/antwort",
           {"art": "freitext", "wert": "19"}, idempotent=True)  # fmt: skip
    fehler("nicht_bereit", praxis.mac.post, f"/behandlungen/{bid}/freigabe/challenge")
    v = praxis.mac.get(f"/behandlungen/{bid}/entwurf")["version"]
    praxis.mac.post(
        f"/behandlungen/{bid}/rueckfragen/{zahn['id']}/antwort",
        {"art": "nicht_dokumentieren"},
        idempotent=True,
    )
    e = praxis.mac.get(f"/behandlungen/{bid}/entwurf")
    assert e["version"] == v + 1 and all(b["zahn_fdi"] for b in e["inhalt"]["befunde"])
    praxis.alle_beantworten(bid)
    assert praxis.mac.get(f"/behandlungen/{bid}")["status"] == "bereit"


def test_entwurf_patch_if_match(praxis: Praxis) -> None:
    bid = praxis.behandlung_bis_entwurf()
    e = praxis.mac.get(f"/behandlungen/{bid}/entwurf")
    ops = [{"op": "replace", "path": "/folgetermin/wann", "value": "in 2 Wochen"}]
    fehler(
        "if_match_fehlt", praxis.mac.anfrage, "PATCH", f"/behandlungen/{bid}/entwurf", json=ops, erwartet=200
    )
    neu = praxis.mac.anfrage(
        "PATCH", f"/behandlungen/{bid}/entwurf", json=ops, kopf={"If-Match": str(e["version"])}
    )
    assert neu["inhalt"]["folgetermin"]["wann"] == "in 2 Wochen"
    fehler("version_veraltet", praxis.mac.anfrage, "PATCH", f"/behandlungen/{bid}/entwurf", json=ops,
           kopf={"If-Match": str(e["version"])})  # fmt: skip
    fehler("entwurf_ungueltig", praxis.mac.anfrage, "PATCH", f"/behandlungen/{bid}/entwurf",
           json=[{"op": "replace", "path": "/therapie/0/typ", "value": "zauberei"}],
           kopf={"If-Match": str(neu["version"])})  # fmt: skip
    audit = praxis.admin.get("/audit", params={"aktion": "entwurf_geaendert"})
    assert audit[0]["details"]["felder"] == ["/folgetermin/wann"]  # Pfad ja, Wert nein


def test_leistung_streichen(praxis: Praxis) -> None:
    bid = praxis.behandlung_bis_entwurf()
    lst = praxis.mac.get(f"/behandlungen/{bid}/entwurf")["leistungen"]
    a = praxis.mac.anfrage(
        "PATCH", f"/behandlungen/{bid}/leistungen/{lst[0]['id']}", json={"status": "gestrichen"}
    )
    assert [x["status"] for x in a["leistungen"]].count("gestrichen") == 1


def test_freigabe_regeln(praxis: Praxis) -> None:
    bid = praxis.behandlung_bis_entwurf()
    praxis.alle_beantworten(bid)
    # andere Ärztin darf nicht freigeben (Vertretung Q7 offen)
    mac2 = praxis.geraet("mac")
    mac2.anmelden_pin("DR-C", ARZT2_PIN)
    fehler("nicht_eigene_behandlung", mac2.post, f"/behandlungen/{bid}/freigabe/challenge")
    # Signatur über falschen Hash
    c = praxis.mac.post(f"/behandlungen/{bid}/freigabe/challenge")
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import ec

    from chairside.geraetesim import _b64

    falsch = praxis.mac.touchid[praxis.kid].sign(f"chairside-freigabe|{bid}|{'0' * 64}|{c['challenge']}".encode(),
                                                 ec.ECDSA(hashes.SHA256()))  # fmt: skip
    fehler("signatur_ungueltig", praxis.mac.post, f"/behandlungen/{bid}/freigabe",
           {"entwurf_version": c["entwurf_version"], "challenge": c["challenge"], "methode": "touchid",
            "signatur": _b64(falsch)}, idempotent=True)  # fmt: skip
    # Entwurf nach der Challenge geändert → veraltet
    c = praxis.mac.post(f"/behandlungen/{bid}/freigabe/challenge")
    praxis.mac.anfrage("PATCH", f"/behandlungen/{bid}/entwurf", kopf={"If-Match": str(c["entwurf_version"])},
                       json=[{"op": "replace", "path": "/folgetermin/wann", "value": "morgen"}])  # fmt: skip
    sig = praxis.mac.touchid[praxis.kid].sign(c["zu_signieren"].encode(), ec.ECDSA(hashes.SHA256()))
    fehler("version_veraltet", praxis.mac.post, f"/behandlungen/{bid}/freigabe",
           {"entwurf_version": c["entwurf_version"], "challenge": c["challenge"], "methode": "touchid",
            "signatur": _b64(sig)}, idempotent=True)  # fmt: skip
    # PIN-Freigabe (z. B. am iPad): falsche PIN zählt als Fehlversuch
    fehler("pin_falsch", praxis.mac.freigeben, bid, pin="000111")
    erg = praxis.mac.freigeben(bid, pin=ARZT_PIN)
    assert erg["status"]["status"] == "uebergabe"
    f = praxis.k.conn.execute("SELECT * FROM freigabe WHERE behandlung_id = ?", (bid,)).fetchone()
    assert f["methode"] == "pin" and f["eintrag_sha256"] == erg["eintrag_sha256"]
    fehler("zustand_ungueltig", praxis.mac.post, f"/behandlungen/{bid}/abbrechen", {"grund": "zu spät"})


def test_freigabe_idempotent(praxis: Praxis) -> None:
    bid = praxis.behandlung_bis_entwurf()
    praxis.alle_beantworten(bid)
    c = praxis.mac.post(f"/behandlungen/{bid}/freigabe/challenge")
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import ec

    from chairside.geraetesim import _b64

    sig = praxis.mac.touchid[praxis.kid].sign(c["zu_signieren"].encode(), ec.ECDSA(hashes.SHA256()))
    anfrage = {
        "entwurf_version": c["entwurf_version"],
        "challenge": c["challenge"],
        "methode": "touchid",
        "signatur": _b64(sig),
    }
    a = praxis.mac.post(f"/behandlungen/{bid}/freigabe", anfrage, kopf={"Idempotency-Key": "k1"})
    b = praxis.mac.post(
        f"/behandlungen/{bid}/freigabe", anfrage, kopf={"Idempotency-Key": "k1"}
    )  # doppelter Tipp
    assert a["freigabe_id"] == b["freigabe_id"]
    assert len(praxis.admin.get("/audit", params={"aktion": "freigabe"})) == 1
    fehler("idempotency_key_fehlt", praxis.mac.post, f"/behandlungen/{bid}/uebergabe/bestaetigen")


def test_kartei_text_vor_freigabe_markiert(praxis: Praxis) -> None:
    bid = praxis.behandlung_bis_entwurf()
    assert praxis.mac.get(f"/behandlungen/{bid}/kartei-text")["text"].startswith("[ENTWURF")


def test_tagesplan_und_storno(praxis: Praxis) -> None:
    pid = praxis.patient()
    tid = praxis.termin(pid)
    tag = praxis.uhr.jetzt().date().isoformat()
    plan = praxis.ipad.get(f"/raeume/{praxis.raum1}/tagesplan", params={"datum": tag})
    assert [t["termin_id"] for t in plan] == [tid] and plan[0]["patient"]["einwilligung"]
    praxis.mac.post(f"/termine/{tid}/stornieren")
    assert praxis.ipad.get(f"/raeume/{praxis.raum1}/tagesplan", params={"datum": tag}) == []


def test_patientensuche(praxis: Praxis) -> None:
    praxis.patient(nr="SUCH-1")
    assert [p["externe_id"] for p in praxis.mac.get("/patienten", params={"suche": "such-1"})] == ["SUCH-1"]
    assert praxis.mac.get("/patienten", params={"suche": "platzhalter patient"})


def test_ereignisse_websocket(praxis: Praxis) -> None:
    with praxis.c.websocket_connect(f"/ws/ereignisse?token={praxis.ipad.token}") as ws:
        bid = praxis.behandlung_bis_entwurf()
        typen = [ws.receive_json() for _ in range(3)]
    assert {"typ": "entwurf_fertig", "behandlung_id": bid} in [
        {k: e[k] for k in ("typ", "behandlung_id") if k in e} for e in typen
    ]
    assert all(set(e) <= {"id", "typ", "behandlung_id", "status", "raum_id"} for e in typen)


def test_system_status_und_openapi(praxis: Praxis) -> None:
    st = praxis.admin.get("/system/status")
    assert st["tote_jobs"] == 0 and "platte_frei_prozent" in st
    assert set(praxis.ipad.get("/system/status")) == {"version", "zeit", "testmodus", "fach"}
    schema = praxis.c.get("/openapi.json").json()
    assert "/api/v1/behandlungen/{bid}/freigabe" in schema["paths"]


def test_beispiele_sind_platzhalter() -> None:
    """Das Repo ist öffentlich: Beispielnamen bleiben eindeutig Platzhalter."""
    text = (Path(__file__).parent / "server_hilfen.py").read_text(encoding="utf-8")
    assert "Platzhalter" in text
    assert (BEISPIELE / "README.md").read_text(encoding="utf-8").count("erfunden") >= 1


def test_openapi_datei_aktuell(tmp_path: Path) -> None:
    """schemas/openapi.json ist der Vertrag mit den Apps. Neu schreiben mit
    `uv run chairside server openapi --aus ../schemas/openapi.json`."""
    from chairside.cli import main

    ziel = tmp_path / "o.json"
    assert main(["server", "openapi", "--aus", str(ziel)]) == 0
    gespeichert = Path(__file__).resolve().parents[2] / "schemas" / "openapi.json"
    assert json.loads(ziel.read_text(encoding="utf-8")) == json.loads(gespeichert.read_text(encoding="utf-8"))


def test_einstellung_nach_aufnahme(praxis: Praxis) -> None:
    """Pro Person: gleich im Raum freigeben oder später am Mac. Standard: sofort."""
    assert praxis.mac.get("/ich")["einstellungen"] == {"nach_aufnahme": "sofort"}
    antwort = praxis.mac.anfrage("PUT", "/ich/einstellungen", json={"nach_aufnahme": "spaeter"})
    assert antwort["einstellungen"]["nach_aufnahme"] == "spaeter"
    assert praxis.mac.get("/ich")["einstellungen"]["nach_aufnahme"] == "spaeter"
    with pytest.raises(ApiFehler) as e:
        praxis.mac.anfrage("PUT", "/ich/einstellungen", json={"nach_aufnahme": "irgendwann"})
    assert e.value.code == "einstellung_ungueltig"


def test_sperre_bei_parallelen_anfragen(praxis: Praxis) -> None:
    """FastAPI gibt die Sperre der Abhängigkeit `kern` oft in einem anderen Thread frei als dem, der sie nahm.
    Mit RLock hing danach der ganze Server (erster Lauf am Mac, 12.12.)."""
    from concurrent.futures import ThreadPoolExecutor

    with ThreadPoolExecutor(16) as ex:
        laeufe = [ex.submit(praxis.mac.get, "/raeume") for _ in range(300)]
        for lauf in laeufe:
            lauf.result(timeout=30)
    assert praxis.k.sperre.acquire(timeout=5)
    praxis.k.sperre.release()
