"""Zertifikate (Plan 8.2): Der Server schickt Zertifikat und CA, damit die Apps die CA pinnen können."""

import hashlib
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import serialization

from chairside import tls


def test_server_pem_enthaelt_kette_mit_ca(tmp_path: Path) -> None:
    pfade = tls.erzeuge(tmp_path / "tls", ["praxis-server.local", "127.0.0.1"])
    kette = x509.load_pem_x509_certificates(pfade["zertifikat"].read_bytes())
    assert len(kette) == 2
    blatt, ca = kette
    assert blatt.issuer == ca.subject
    blatt.verify_directly_issued_by(ca)
    # Fingerabdruck, den die Apps im QR-Code bekommen und in der Kette suchen
    assert hashlib.sha256(ca.public_bytes(serialization.Encoding.DER)).hexdigest() == tls.ca_fingerabdruck(
        pfade["ca"]
    )
    assert tls.zertifikat_ablauf(pfade["zertifikat"]) == blatt.not_valid_after_utc
