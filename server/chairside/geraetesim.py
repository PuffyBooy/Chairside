"""Simuliertes Gerät (iPad/Mac) für Tests und die Vorführung, bis es die Apps gibt (M3/M4).

Macht genau das, was die Apps tun werden: Schlüsselpaar erzeugen (in der App: Secure Enclave),
koppeln, Challenge signieren, mit PIN oder „Touch ID" anmelden, Freigabe signieren.
"""

from __future__ import annotations

import base64
import json
import time
import uuid
from typing import Any, Protocol

import httpx
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

from chairside.auth import anmelde_nachricht

P = "/api/v1"


def _b64(b: bytes) -> str:
    return base64.b64encode(b).decode()


def _pub(key: ec.EllipticCurvePrivateKey) -> bytes:
    return key.public_key().public_bytes(
        serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo
    )


class ApiFehler(RuntimeError):
    def __init__(self, antwort: httpx.Response) -> None:
        try:
            daten = antwort.json()
        except ValueError:
            daten = {"code": "?", "title": antwort.text[:300]}
        if "detail" in daten and "code" not in daten:
            daten = {"code": "validierung", "title": str(daten["detail"])[:300]}
        super().__init__(f"{antwort.status_code} {daten.get('code')}: {daten.get('title')}")
        self.status = antwort.status_code
        self.code = daten.get("code")
        self.daten = daten


class SimGeraet:
    def __init__(self, client: httpx.Client, name: str = "Simulation") -> None:
        self.client = client
        self.name = name
        self.schluessel = ec.generate_private_key(ec.SECP256R1())
        self.touchid: dict[str, ec.EllipticCurvePrivateKey] = {}  # anmeldeschluessel_id → Schlüssel
        self.geraet_id: str | None = None
        self.token: str | None = None

    # ── HTTP ─────────────────────────────────────────────────────────────
    def _kopf(self, extra: dict[str, str] | None = None) -> dict[str, str]:
        k = {"Authorization": f"Bearer {self.token}"} if self.token else {}
        return {**k, **(extra or {})}

    def anfrage(self, methode: str, pfad: str, erwartet: int = 200, idempotent: bool = False,
                kopf: dict[str, str] | None = None, **kw: Any) -> Any:  # fmt: skip
        extra = dict(kopf or {})
        if idempotent:
            extra.setdefault("Idempotency-Key", str(uuid.uuid4()))
        r = self.client.request(methode, P + pfad, headers=self._kopf(extra), **kw)
        if r.status_code != erwartet:
            raise ApiFehler(r)
        return r.json()

    def get(self, pfad: str, **kw: Any) -> Any:
        return self.anfrage("GET", pfad, **kw)

    def post(self, pfad: str, json: Any = None, **kw: Any) -> Any:
        return self.anfrage("POST", pfad, json=json, **kw)

    # ── Kopplung und Anmeldung ───────────────────────────────────────────
    def koppeln(self, code: str) -> dict[str, Any]:
        antwort: dict[str, Any] = self.post(
            "/geraete/koppeln", {"code": code, "public_key": _b64(_pub(self.schluessel))}
        )
        self.geraet_id = antwort["geraet_id"]
        return antwort

    def _challenge(self) -> str:
        return str(self.post("/anmelden/challenge", {"geraet_id": self.geraet_id})["challenge"])

    def anmelden_pin(self, kuerzel: str, pin: str, erwartet: int = 200) -> dict[str, Any]:
        self.token = None
        ch = self._challenge()
        sig = self.schluessel.sign(anmelde_nachricht(ch).encode(), ec.ECDSA(hashes.SHA256()))
        antwort: dict[str, Any] = self.post("/anmelden/pin", {"geraet_id": self.geraet_id, "kuerzel": kuerzel, "pin": pin,
                                            "challenge": ch, "geraete_signatur": _b64(sig)}, erwartet=erwartet)  # fmt: skip
        if erwartet == 200:
            self.token = antwort["token"]
        return antwort

    def touchid_einrichten(self, pin: str) -> str:
        key = ec.generate_private_key(ec.SECP256R1())
        kid = str(
            self.post("/anmeldeschluessel", {"public_key": _b64(_pub(key)), "pin": pin})[
                "anmeldeschluessel_id"
            ]
        )
        self.touchid[kid] = key
        return kid

    def anmelden_touchid(self, kid: str) -> dict[str, Any]:
        self.token = None
        ch = self._challenge()
        sig = self.touchid[kid].sign(anmelde_nachricht(ch).encode(), ec.ECDSA(hashes.SHA256()))
        antwort: dict[str, Any] = self.post("/anmelden/touchid", {"geraet_id": self.geraet_id,
                                            "anmeldeschluessel_id": kid, "challenge": ch, "signatur": _b64(sig)})  # fmt: skip
        self.token = antwort["token"]
        return antwort

    def abmelden(self) -> None:
        self.post("/abmelden")
        self.token = None

    # ── Freigabe ─────────────────────────────────────────────────────────
    def freigeben(
        self, bid: str, pin: str | None = None, kid: str | None = None, **kw: Any
    ) -> dict[str, Any]:
        """Mit `kid`: Touch-ID-Signatur über Hash und Challenge. Sonst PIN."""
        c = self.post(f"/behandlungen/{bid}/freigabe/challenge")
        anfrage: dict[str, Any] = {"entwurf_version": c["entwurf_version"], "challenge": c["challenge"]}
        if kid:
            sig = self.touchid[kid].sign(c["zu_signieren"].encode(), ec.ECDSA(hashes.SHA256()))
            anfrage.update(methode="touchid", signatur=_b64(sig))
        else:
            anfrage.update(methode="pin", pin=pin)
        ergebnis: dict[str, Any] = self.post(f"/behandlungen/{bid}/freigabe", anfrage, idempotent=True, **kw)
        return ergebnis

    def warte_auf_status(
        self, bid: str, ziele: tuple[str, ...], sekunden: float = 300, takt: float = 0.5
    ) -> str:
        ende = time.monotonic() + sekunden
        while True:
            st = str(self.get(f"/behandlungen/{bid}")["status"])
            if st in ziele or time.monotonic() > ende:
                return st
            time.sleep(takt)


# ── Live-Aufnahme wie die iPad-App (Plan 5.3, 11) ─────────────────────────
class WsVerbindung(Protocol):
    def send_bytes(self, daten: bytes) -> None: ...
    def send_json(self, daten: Any) -> None: ...
    def receive_json(self) -> Any: ...
    def close(self) -> None: ...


class WebsocketsAdapter:
    """Echte Verbindung über `websockets` (für `--url`), gleiche Methoden wie der TestClient."""

    def __init__(self, url: str, ssl_kontext: Any = None) -> None:
        from websockets.sync.client import connect

        self.ws = connect(url, ssl=ssl_kontext, open_timeout=10)

    def send_bytes(self, daten: bytes) -> None:
        self.ws.send(daten)

    def send_json(self, daten: Any) -> None:
        self.ws.send(json.dumps(daten))

    def receive_json(self) -> Any:
        return json.loads(self.ws.recv(timeout=60))

    def close(self) -> None:
        self.ws.close()

    def __enter__(self) -> WebsocketsAdapter:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()


class SimAufnahme:
    """Puffert Blöcke wie die App: Ein Block bleibt im Puffer, bis der Server ihn bestätigt (`ack`).
    Nach einem Verbindungsabbruch wird ab `naechste_seq` und alles aus `fehlt` nachgesendet."""

    def __init__(self, pcm: bytes, block_samples: int = 16_000) -> None:
        from chairside.live import BYTES_PRO_SAMPLE

        n = block_samples * BYTES_PRO_SAMPLE
        self.bloecke = [pcm[i : i + n] for i in range(0, len(pcm), n)]
        self.block_samples = block_samples
        self.unbestaetigt: set[int] = set()
        self.nachrichten: list[dict[str, Any]] = []
        self.ws: WsVerbindung | None = None

    def roh(self, seq: int, crc: int | None = None) -> bytes:
        from chairside.live import baue_block

        return baue_block(seq, seq * self.block_samples, self.bloecke[seq], crc)

    def verbinden(self, ws: WsVerbindung) -> dict[str, Any]:
        self.ws = ws
        hallo: dict[str, Any] = ws.receive_json()
        assert hallo["typ"] == "hallo", hallo
        self.nachrichten.append(hallo)
        return hallo

    def sende(self, seqs: list[int], kaputt: set[int] | None = None) -> None:
        assert self.ws is not None
        for seq in seqs:
            self.unbestaetigt.add(seq)
            self.ws.send_bytes(self.roh(seq, crc=0xDEADBEEF if seq in (kaputt or set()) else None))

    def _verarbeite(self, m: dict[str, Any]) -> None:
        self.nachrichten.append(m)
        if m["typ"] == "ack":
            self.unbestaetigt = {s for s in self.unbestaetigt if s > m["bis_seq"]}

    def lies(self, anzahl: int) -> None:
        assert self.ws is not None
        for _ in range(anzahl):
            self._verarbeite(self.ws.receive_json())

    def abgleichen(self) -> None:
        """`ping` senden und bis `pong` lesen: danach hat der Server alle vorher gesendeten Blöcke
        verarbeitet (eine Verbindung wird der Reihe nach abgearbeitet)."""
        assert self.ws is not None
        self.ws.send_json({"typ": "ping"})
        while True:
            m = self.ws.receive_json()
            if m["typ"] == "pong":
                return
            self._verarbeite(m)

    def stoppen(self, max_runden: int = 5) -> list[dict[str, Any]]:
        """`stopp` senden, fehlende Blöcke nachsenden, bis der Server `gestoppt` meldet."""
        assert self.ws is not None
        for _ in range(max_runden):
            self.ws.send_json({"typ": "stopp"})
            while True:
                m = self.ws.receive_json()
                self._verarbeite(m)
                if m["typ"] == "gestoppt":
                    return self.nachrichten
                if m["typ"] == "fehlt":
                    self.sende(m["seq"])
                    break
        raise RuntimeError("Server meldet weiter fehlende Blöcke")

    def trennen(self) -> None:
        if self.ws is not None:
            self.ws.close()
            self.ws = None
