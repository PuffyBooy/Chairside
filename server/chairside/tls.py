"""Praxis-CA und Server-Zertifikat (Plan 8.2). Die Apps pinnen den Fingerabdruck der CA, den sie beim
Koppeln per QR-Code bekommen; dem restlichen iPad/Mac wird nichts installiert."""

from __future__ import annotations

import hashlib
import ipaddress
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID


def _schreibe_geheim(pfad: Path, daten: bytes) -> None:
    fd = os.open(pfad, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(daten)


def ca_fingerabdruck(ca_pem: Path) -> str:
    cert = x509.load_pem_x509_certificate(ca_pem.read_bytes())
    return hashlib.sha256(cert.public_bytes(serialization.Encoding.DER)).hexdigest()


def erzeuge(ordner: Path, namen: list[str], jahre_ca: int = 10, tage_server: int = 397) -> dict[str, Path]:
    """Legt CA (falls nicht vorhanden) und ein neues Server-Zertifikat an."""
    ordner.mkdir(parents=True, exist_ok=True)
    ca_key_p, ca_p = ordner / "ca.key", ordner / "ca.pem"
    jetzt = datetime.now(UTC)
    if ca_p.exists():
        ca_key = serialization.load_pem_private_key(ca_key_p.read_bytes(), None)
        ca = x509.load_pem_x509_certificate(ca_p.read_bytes())
    else:
        ca_key = ec.generate_private_key(ec.SECP256R1())
        name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Chairside Praxis-CA")])
        ca = (
            x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(ca_key.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(jetzt - timedelta(minutes=5))
            .not_valid_after(jetzt + timedelta(days=365 * jahre_ca))
            .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
            .add_extension(x509.KeyUsage(False, False, False, False, False, True, True, False, False), critical=True)
            .add_extension(x509.SubjectKeyIdentifier.from_public_key(ca_key.public_key()), critical=False)
            .sign(ca_key, hashes.SHA256())
        )  # fmt: skip
        _schreibe_geheim(ca_key_p, ca_key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                                         serialization.NoEncryption()))  # fmt: skip
        ca_p.write_bytes(ca.public_bytes(serialization.Encoding.PEM))
    assert isinstance(ca_key, ec.EllipticCurvePrivateKey)
    key = ec.generate_private_key(ec.SECP256R1())
    sans: list[x509.GeneralName] = []
    for n in namen:
        try:
            sans.append(x509.IPAddress(ipaddress.ip_address(n)))
        except ValueError:
            sans.append(x509.DNSName(n))
    cert = (
        x509.CertificateBuilder()
        .subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, namen[0])]))
        .issuer_name(ca.subject).public_key(key.public_key()).serial_number(x509.random_serial_number())
        .not_valid_before(jetzt - timedelta(minutes=5)).not_valid_after(jetzt + timedelta(days=tage_server))
        .add_extension(x509.SubjectAlternativeName(sans), critical=False)
        .add_extension(x509.ExtendedKeyUsage([x509.oid.ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
        .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()), critical=False)
        .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_key.public_key()), critical=False)
        .add_extension(x509.KeyUsage(True, False, False, False, False, False, False, False, False), critical=True)
        .sign(ca_key, hashes.SHA256())
    )  # fmt: skip
    _schreibe_geheim(ordner / "server.key", key.private_bytes(serialization.Encoding.PEM,
                     serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))  # fmt: skip
    # Kette: Server-Zertifikat + CA. Die Apps finden die CA darin über den gepinnten Fingerabdruck
    # und nehmen sie als einzigen Vertrauensanker (apps/ChairsideKit, Pinning.swift).
    (ordner / "server.pem").write_bytes(
        cert.public_bytes(serialization.Encoding.PEM) + ca.public_bytes(serialization.Encoding.PEM)
    )
    return {"ca": ca_p, "zertifikat": ordner / "server.pem", "schluessel": ordner / "server.key"}


def zertifikat_ablauf(pem: Path) -> datetime | None:
    if not pem.exists():
        return None
    return x509.load_pem_x509_certificate(pem.read_bytes()).not_valid_after_utc
