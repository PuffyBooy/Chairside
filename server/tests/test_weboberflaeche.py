"""Oberfläche für den Raum-PC (`/raum/`): Auslieferung, Zertifikat, Kopplung und die reinen JS-Funktionen."""

from __future__ import annotations

import base64
import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from chairside import tls
from chairside.auth import signatur_gueltig
from chairside.live import lies_block
from chairside.server import notfall_kopplungscode
from chairside.weboberflaeche import WEB, kopplungslink
from tests.server_hilfen import Praxis, praxis  # noqa: F401


def test_auslieferung_mit_strengen_kopfzeilen(praxis: Praxis) -> None:  # noqa: F811
    r = praxis.c.get("/", follow_redirects=False)
    assert r.status_code == 307 and r.headers["location"] == "/raum/"
    for pfad in ["", "stil.css", "js/app.js", "js/aufnehmer.worklet.js", "manifest.webmanifest"]:
        r = praxis.c.get(f"/raum/{pfad}")
        assert r.status_code == 200, pfad
        csp = r.headers["content-security-policy"]
        assert "default-src 'none'" in csp and "unsafe" not in csp and "http" not in csp
        assert r.headers["cache-control"] == "no-cache"
    assert praxis.c.get("/raum/../server.py").status_code == 404


def test_keine_fremden_adressen_und_kein_uebersetzer() -> None:
    """Die Seite zeigt Patientendaten: nichts von außen laden, Browser-Übersetzer (schickt Text ins Netz) aus."""
    for datei in WEB.rglob("*"):
        if datei.suffix in {".html", ".css", ".js", ".webmanifest"}:
            fremd = set(re.findall(r"(?:https?|wss?)://[\w.]+", datei.read_text("utf-8")))
            assert fremd <= {"http://www.w3.org"}, datei  # nur der SVG-Namensraum
    seite = (WEB / "index.html").read_text("utf-8")
    assert 'translate="no"' in seite and 'content="notranslate"' in seite


def test_alle_importe_gibt_es() -> None:
    for datei in (WEB / "js").glob("*.js"):
        for ziel in re.findall(r'from "(\./[^"]+)"', datei.read_text("utf-8")):
            assert (datei.parent / ziel).is_file(), f"{datei.name} → {ziel}"


def test_praxis_ca_datei_hat_den_angezeigten_fingerabdruck(praxis: Praxis) -> None:  # noqa: F811
    assert praxis.c.get("/raum/praxis-ca.crt").status_code == 404
    pfade = tls.erzeuge(praxis.k.daten / "tls", ["127.0.0.1"])
    r = praxis.c.get("/raum/praxis-ca.crt")
    assert r.status_code == 200
    assert hashlib.sha256(r.content).hexdigest() == tls.ca_fingerabdruck(pfade["ca"])
    assert b"PRIVATE" not in r.content


def test_code_fuer_raum_pc(praxis: Praxis) -> None:  # noqa: F811
    code = notfall_kopplungscode(praxis.k, "ADMIN", pc_raum="Raum 1")
    g = praxis.k.conn.execute("SELECT * FROM kopplungscode WHERE name = 'PC Raum 1'").fetchone()
    assert g["typ"] == "mac" and g["raum_id"] == praxis.raum1
    assert kopplungslink("https://praxis:8443/", code) == f"https://praxis:8443/raum/#code={code}"


@pytest.mark.skipif(shutil.which("node") is None, reason="node fehlt")
def test_js_bloecke_signatur_und_code(tmp_path: Path) -> None:
    """block.js muss genau das liefern, was der Server liest: CSA1-Block und DER-Signatur aus WebCrypto."""
    skript = tmp_path / "t.mjs"
    skript.write_text(
        f"""
import * as b from {json.dumps((WEB / "js" / "block.js").as_uri())};
const pcm = Int16Array.from({{ length: 32000 }}, (_, i) => (i * 37) % 65536 - 32768);
const k = await crypto.subtle.generateKey({{ name: "ECDSA", namedCurve: "P-256" }}, false, ["sign", "verify"]);
const sig = [];
for (let i = 0; i < 300; i++) sig.push(b.base64(b.derAusRoh(new Uint8Array(await crypto.subtle.sign(
  {{ name: "ECDSA", hash: "SHA-256" }}, k.privateKey, new TextEncoder().encode("probe|ä" + i))))));
console.log(JSON.stringify({{
  block: Buffer.from(b.baueBlock(7, 5_000_000_000, pcm)).toString("base64"),
  spki: Buffer.from(await crypto.subtle.exportKey("spki", k.publicKey)).toString("base64"), sig,
  codes: ["ab cd-12", "https://x:8443/raum/#code=ABCD12", '{{"code":"abcd12"}}'].map(b.kopplungscode),
}}));
""",
        "utf-8",
    )
    aus = json.loads(subprocess.run(["node", str(skript)], check=True, capture_output=True, text=True).stdout)
    block = lies_block(base64.b64decode(aus["block"]))
    assert (block.seq, block.start_sample, block.samples) == (7, 5_000_000_000, 16000)
    # 300 Signaturen: führende Nullen und gesetztes oberstes Bit in r und s kommen dabei sicher vor
    schluessel = base64.b64decode(aus["spki"])
    assert all(
        signatur_gueltig(schluessel, base64.b64decode(s), f"probe|ä{i}") for i, s in enumerate(aus["sig"])
    )
    assert aus["codes"] == ["ABCD12"] * 3
