"""Gemeinsame Hilfen für die Server-Tests (Phase 2): Wegwerf-Server mit Test-Uhr und Fake-Modellen."""

from __future__ import annotations

import json
import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from chairside.api import erzeuge_app
from chairside.asr_live import AsrLive
from chairside.auth import WIEN
from chairside.config import Einstellungen
from chairside.extraktion.llm import FakeLlm
from chairside.geraetesim import SimGeraet
from chairside.kern import Kern
from chairside.pipeline.asr.fake import FakeAsr
from chairside.server import ersteinrichtung
from chairside.worker import Worker
from chairside.zeit import FesteUhr, iso

BEISPIELE = Path(__file__).resolve().parents[2] / "beispiele"

ADMIN_PIN = "907153"
ARZT_PIN = "482916"
ARZT2_PIN = "551938"
ASS_PIN = "735104"
VERW_PIN = "260471"
KANARIE = "Zwetschkenröster"


@dataclass
class Praxis:
    k: Kern
    uhr: FesteUhr
    c: TestClient
    worker: Worker
    asr: AsrLive
    tmp: Path
    raum1: str
    raum2: str
    arzt_id: str
    arzt2_id: str
    admin: SimGeraet  # Mac Zentrale, als Admin angemeldet
    mac: SimGeraet  # Mac Zentrale (zweites Gerät), Ärztin DR-A mit Touch ID
    kid: str  # Touch-ID-Schlüssel von DR-A an `mac`
    ipad: SimGeraet  # iPad Raum 1, Assistenz AS-B
    ipad2: SimGeraet  # iPad Raum 2, nicht angemeldet
    llm_antwort: Path

    def geraet(self, typ: str, raum: str | None = None) -> SimGeraet:
        g = SimGeraet(self.c)
        g.koppeln(
            self.admin.post("/geraete/kopplungscode", {"typ": typ, "name": f"{typ}-test", "raum_id": raum})[
                "code"
            ]
        )
        return g

    def patient(self, einwilligung: bool = True, nr: str | None = None) -> str:
        nr = nr or f"P-{uuid.uuid4().hex[:10]}"
        p = self.mac.post(
            "/patienten", {"externe_id": nr, "anzeigename": "Platzhalter Patient:in", "geburtsjahr": 1975}
        )
        if einwilligung:
            self.mac.post(
                f"/patienten/{p['id']}/einwilligungen", {"umfang": {"aufnahme": True}, "form": "papier_scan"}
            )
        return str(p["id"])

    def termin(self, patient_id: str, raum: str | None = None, arzt: str | None = None) -> str:
        beginn = self.uhr.jetzt().astimezone(WIEN) + timedelta(minutes=10)
        return str(self.mac.post("/termine", {
            "patient_id": patient_id, "raum_id": raum or self.raum1, "behandler_id": arzt or self.arzt_id,
            "beginn": iso(beginn), "ende": iso(beginn + timedelta(minutes=30)), "titel": "Kontrolle"})["id"])  # fmt: skip

    def behandlung_bis_entwurf(self, transkript: Path | None = None, patient_id: str | None = None) -> str:
        pid = patient_id or self.patient()
        bid = str(self.ipad.post("/behandlungen", {"termin_id": self.termin(pid)})["id"])
        self.lade_hoch(bid, transkript or BEISPIELE / "rollenspiel-01.transkript.json")
        self.worker.bis_leer()
        return bid

    def lade_hoch(
        self, bid: str, datei: Path, art: str = "transkript", geraet: SimGeraet | None = None
    ) -> Any:
        with open(datei, "rb") as f:
            return (geraet or self.ipad).anfrage(
                "POST", f"/behandlungen/{bid}/aufnahme", files={"datei": (datei.name, f)}, data={"art": art}
            )

    def verarbeite(self) -> None:
        """asr-Prozess und Worker einmal leer laufen lassen."""
        self.asr.bis_fertig()
        self.worker.bis_leer()

    def alle_beantworten(self, bid: str) -> None:
        for r in self.mac.get(f"/behandlungen/{bid}/rueckfragen"):
            if not r["beantwortet"]:
                self.mac.post(
                    f"/behandlungen/{bid}/rueckfragen/{r['id']}/antwort",
                    {"art": "bestaetigt"},
                    idempotent=True,
                )


def einst_fuer_tests() -> Einstellungen:
    e = Einstellungen()
    e.vad.verfahren = "energie"
    e.server.pin_argon_speicher_kib = 1024
    e.server.pin_argon_zeit = 1
    e.server.ack_intervall_s = 0  # jede Bestätigung sofort, damit Tests nicht warten
    e.server.pegel_intervall_s = 0
    return e


@pytest.fixture
def praxis(tmp_path: Path) -> Iterator[Praxis]:
    e = einst_fuer_tests()
    uhr = FesteUhr()
    antwort = tmp_path / "llm.json"
    antwort.write_text(
        (BEISPIELE / "rollenspiel-01.modellantwort.json").read_text(encoding="utf-8"), encoding="utf-8"
    )
    asr_texte: list[str] = []
    k = Kern.oeffne(e, tmp_path / "daten", uhr=uhr, llm_fabrik=lambda: FakeLlm(str(antwort)),
                    asr_fabrik=lambda: FakeAsr(list(asr_texte)))  # fmt: skip
    k.asr_texte = asr_texte  # type: ignore[attr-defined]
    code = ersteinrichtung(k, "ADMIN", ADMIN_PIN)
    with TestClient(erzeuge_app(k, "ca", "https://test")) as c:
        admin = SimGeraet(c)
        admin.koppeln(code)
        admin.anmelden_pin("ADMIN", ADMIN_PIN)
        r1 = admin.post("/raeume", {"name": "Raum 1"})["id"]
        r2 = admin.post("/raeume", {"name": "Raum 2"})["id"]
        arzt = admin.post(
            "/benutzer", {"anzeigename": "Dr. A", "kuerzel": "DR-A", "rollen": ["arzt"], "pin": ARZT_PIN}
        )["id"]
        arzt2 = admin.post(
            "/benutzer", {"anzeigename": "Dr. C", "kuerzel": "DR-C", "rollen": ["arzt"], "pin": ARZT2_PIN}
        )["id"]
        admin.post(
            "/benutzer",
            {"anzeigename": "Assistenz B", "kuerzel": "AS-B", "rollen": ["assistenz"], "pin": ASS_PIN},
        )
        admin.post(
            "/benutzer",
            {"anzeigename": "Verwaltung V", "kuerzel": "VW-V", "rollen": ["verwaltung"], "pin": VERW_PIN},
        )
        p = Praxis(k, uhr, c, Worker(k.zweitverbindung()), AsrLive(k.zweitverbindung()), tmp_path, r1, r2, arzt, arzt2, admin,
                   SimGeraet(c), "", SimGeraet(c), SimGeraet(c), antwort)  # fmt: skip
        p.mac = p.geraet("mac")
        p.mac.anmelden_pin("DR-A", ARZT_PIN)
        p.kid = p.mac.touchid_einrichten(ARZT_PIN)
        p.mac.anmelden_touchid(p.kid)
        p.ipad = p.geraet("ipad", r1)
        p.ipad.anmelden_pin("AS-B", ASS_PIN)
        p.ipad2 = p.geraet("ipad", r2)
        yield p


def schreibe_transkript(pfad: Path, zeilen: list[tuple[str, str]]) -> Path:
    pfad.write_text(
        json.dumps({"abschnitte": [{"sprecher": s, "text": t} for s, t in zeilen]}), encoding="utf-8"
    )
    return pfad
