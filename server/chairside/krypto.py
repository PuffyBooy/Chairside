"""Verschlüsselung (Plan 9): Hauptschlüssel (KEK) verpackt Datenschlüssel (DEK).

- Ein DEK pro Behandlung, einer für Stammdaten. Löschen heißt: DEK-Zeile löschen. Danach ist alles,
  was damit verschlüsselt wurde, unlesbar, auch Reste auf der SSD (Crypto-Shredding).
- AES-256-GCM, Nonce 96 Bit zufällig, Associated Data = Tabelle|Spalte|Zeilen-ID, damit niemand mit
  DB-Zugriff verschlüsselte Werte zwischen Zeilen vertauschen kann.
- DEKs sind mit AES Key Wrap (RFC 3394) verpackt.

Ehrlich: Der KEK liegt in Phase 2 als Datei mit Rechten 0400 im Datenordner. Plan 9.1 sieht auf dem
Mac-Server den System-Schlüsselbund vor; das kommt mit der Installation auf dem Server (M3).
"""

from __future__ import annotations

import os
import sqlite3
import struct
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.keywrap import aes_key_unwrap, aes_key_wrap

from chairside.zeit import Uhr

STAMMDATEN = "stammdaten"
_VERSION = b"\x01"


class SchluesselFehlt(RuntimeError):
    """Der DEK ist vernichtet (Inhalte gelöscht) oder nie angelegt worden."""


def lade_oder_erzeuge_kek(pfad: Path) -> bytes:
    if pfad.exists():
        kek = pfad.read_bytes()
        if len(kek) != 32:
            raise RuntimeError(f"Hauptschlüssel {pfad} ist beschädigt (Länge {len(kek)})")
        return kek
    pfad.parent.mkdir(parents=True, exist_ok=True)
    kek = AESGCM.generate_key(bit_length=256)
    fd = os.open(pfad, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o400)
    with os.fdopen(fd, "wb") as f:
        f.write(kek)
    return kek


def _ad(tabelle: str, spalte: str, zeile: str) -> bytes:
    return f"{tabelle}|{spalte}|{zeile}".encode()


class Tresor:
    """Ver- und Entschlüsseln von Feldern und Audio-Blöcken mit dem passenden DEK."""

    def __init__(self, conn: sqlite3.Connection, kek: bytes, uhr: Uhr | None = None, kek_version: int = 1):
        self.conn = conn
        self.kek = kek
        self.kek_version = kek_version
        self.uhr = uhr or Uhr()

    # ── Schlüssel ──────────────────────────────────────────────────────────
    def neuer_dek(self, schluessel_id: str) -> None:
        dek = AESGCM.generate_key(bit_length=256)
        self.conn.execute(
            "INSERT INTO schluessel (id, dek_wrapped, kek_version, erstellt_am) VALUES (?, ?, ?, ?)",
            (schluessel_id, aes_key_wrap(self.kek, dek), self.kek_version, self.uhr.iso()),
        )

    def _dek(self, schluessel_id: str) -> bytes:
        zeile = self.conn.execute(
            "SELECT dek_wrapped FROM schluessel WHERE id = ?", (schluessel_id,)
        ).fetchone()
        if zeile is None:
            if schluessel_id == STAMMDATEN:
                self.neuer_dek(STAMMDATEN)
                return self._dek(STAMMDATEN)
            raise SchluesselFehlt(schluessel_id)
        return aes_key_unwrap(self.kek, zeile[0])

    def vernichte(self, schluessel_id: str) -> bool:
        return self.conn.execute("DELETE FROM schluessel WHERE id = ?", (schluessel_id,)).rowcount > 0

    def hat_schluessel(self, schluessel_id: str) -> bool:
        return (
            self.conn.execute("SELECT 1 FROM schluessel WHERE id = ?", (schluessel_id,)).fetchone()
            is not None
        )

    # ── Felder ─────────────────────────────────────────────────────────────
    def ver(self, schluessel_id: str, tabelle: str, spalte: str, zeile: str, klartext: str | bytes) -> bytes:
        daten = klartext.encode("utf-8") if isinstance(klartext, str) else klartext
        nonce = os.urandom(12)
        return (
            _VERSION
            + nonce
            + AESGCM(self._dek(schluessel_id)).encrypt(nonce, daten, _ad(tabelle, spalte, zeile))
        )

    def ent(self, schluessel_id: str, tabelle: str, spalte: str, zeile: str, geheim: bytes) -> bytes:
        if not geheim or geheim[:1] != _VERSION:
            raise ValueError("unbekanntes Format")
        return AESGCM(self._dek(schluessel_id)).decrypt(
            geheim[1:13], geheim[13:], _ad(tabelle, spalte, zeile)
        )

    def ent_text(self, schluessel_id: str, tabelle: str, spalte: str, zeile: str, geheim: bytes) -> str:
        return self.ent(schluessel_id, tabelle, spalte, zeile, geheim).decode("utf-8")

    # ── Audio-Container (Plan 9.3) ────────────────────────────────────────
    # Datei: Kopf "CSAC" + Version + Länge der Behandlungs-ID + ID, danach Datensätze
    # [länge uint32 | seq uint32 | nonce 12 | ciphertext | tag 16]. Jeder Block (1 s) ist einzeln
    # lesbar. Blöcke dürfen in beliebiger Reihenfolge kommen (Nachsenden nach WLAN-Ausfall); bei
    # doppelter seq gilt der letzte. Ein abgebrochener Schreibvorgang beschädigt nur den letzten Block.
    def _kopf(self, behandlung_id: str) -> bytes:
        bid = behandlung_id.encode()
        return b"CSAC" + _VERSION + struct.pack("<H", len(bid)) + bid

    def audio_schreiben(
        self, pfad: Path, behandlung_id: str, bloecke: list[bytes], start_seq: int = 0
    ) -> list[int]:
        """Hängt Blöcke mit fortlaufender seq ab `start_seq` an und gibt ihre Datei-Positionen zurück."""
        dek = AESGCM(self._dek(behandlung_id))
        pfad.parent.mkdir(parents=True, exist_ok=True)
        offsets = []
        with open(pfad, "ab") as f:
            if f.tell() == 0:
                f.write(self._kopf(behandlung_id))
            for seq, block in enumerate(bloecke, start=start_seq):
                offsets.append(f.tell())
                nonce = os.urandom(12)
                geheim = dek.encrypt(nonce, block, _ad("audio", behandlung_id, str(seq)))
                f.write(struct.pack("<II", len(geheim), seq) + nonce + geheim)
            f.flush()
            os.fsync(f.fileno())
        return offsets

    def audio_block_schreiben(self, pfad: Path, behandlung_id: str, seq: int, block: bytes) -> int:
        return self.audio_schreiben(pfad, behandlung_id, [block], start_seq=seq)[0]

    def _datensaetze(self, roh: bytes, behandlung_id: str) -> tuple[int, int]:
        if roh[:5] != b"CSAC" + _VERSION:
            raise ValueError("kein Chairside-Audio-Container")
        (n,) = struct.unpack("<H", roh[5:7])
        if roh[7 : 7 + n].decode() != behandlung_id:
            raise ValueError("Container gehört zu einer anderen Behandlung")
        return 7 + n, len(roh)

    def audio_bloecke(self, pfad: Path, behandlung_id: str) -> dict[int, bytes]:
        roh = pfad.read_bytes()
        pos, ende = self._datensaetze(roh, behandlung_id)
        dek = AESGCM(self._dek(behandlung_id))
        bloecke: dict[int, bytes] = {}
        while pos + 8 <= ende:
            laenge, seq = struct.unpack("<II", roh[pos : pos + 8])
            nonce = roh[pos + 8 : pos + 20]
            geheim = roh[pos + 20 : pos + 20 + laenge]
            if len(geheim) < laenge:
                break  # abgebrochener letzter Block
            bloecke[seq] = dek.decrypt(nonce, geheim, _ad("audio", behandlung_id, str(seq)))
            pos += 20 + laenge
        return bloecke

    def audio_lesen(self, pfad: Path, behandlung_id: str) -> list[bytes]:
        """Alle Blöcke nach seq sortiert."""
        b = self.audio_bloecke(pfad, behandlung_id)
        return [b[i] for i in sorted(b)]
