"""Live-Aufnahme (Plan 5.3, 11): Blöcke annehmen, Lücken erkennen, stoppen, Ausfälle überwachen.

Protokoll `/ws/aufnahme/{behandlung_id}` (Binärnachricht je Block, 1 s = 16 000 Samples):

    Offset  Länge  Inhalt
    0       4      Magic "CSA1"
    4       4      seq            uint32 LE, ab 0
    8       8      start_sample   uint64 LE, Sample-Index ab Aufnahmestart
    16      4      samples        uint32 LE, i. d. R. 16000
    20      4      crc32          über die Nutzdaten
    24      n      PCM s16le, 16 kHz, interleaved L/R (n = samples * 4)

Server → Client (JSON): `hallo` (naechste_seq, fehlt), `ack` (bis_seq), `pegel` (L, R, clipping, mono),
`fehler` (seq, code), `fehlt` (seq-Liste beim Stopp), `gestoppt`. Client → Server (Text): `stopp`, `ping`.
"""

from __future__ import annotations

import hashlib
import io
import json
import secrets
import struct
import wave
import zlib
from dataclasses import dataclass
from datetime import timedelta
from typing import Any

import numpy as np

from chairside import audit
from chairside.db import Transaktion
from chairside.fehler import Problem, nicht_gefunden
from chairside.kern import Kern
from chairside.zeit import aus_iso
from chairside.zustand import wechsel

MAGIC = b"CSA1"
KOPF = struct.Struct("<4sIQII")
RATE = 16_000
KANAELE = 2
BYTES_PRO_SAMPLE = 2 * KANAELE
MAX_BLOCK_SAMPLES = 4 * RATE
FORMAT = "pcm_s16le_16k_2ch"
ROLLEN_KANAL = ("arzt", "patient", "assistenz", "unbekannt")


@dataclass
class Block:
    seq: int
    start_sample: int
    samples: int
    pcm: bytes


def baue_block(seq: int, start_sample: int, pcm: bytes, crc: int | None = None) -> bytes:
    """So baut das iPad einen Block (für Tests und das simulierte Gerät)."""
    samples = len(pcm) // BYTES_PRO_SAMPLE
    return KOPF.pack(MAGIC, seq, start_sample, samples, zlib.crc32(pcm) if crc is None else crc) + pcm


def lies_block(daten: bytes) -> Block:
    if len(daten) < KOPF.size:
        raise Problem(422, "block_zu_kurz", "Block kürzer als der Kopf")
    magic, seq, start, samples, crc = KOPF.unpack_from(daten)
    pcm = daten[KOPF.size :]
    if magic != MAGIC:
        raise Problem(422, "block_format", "Unbekanntes Blockformat")
    if samples == 0 or samples > MAX_BLOCK_SAMPLES or len(pcm) != samples * BYTES_PRO_SAMPLE:
        raise Problem(422, "block_laenge", "Länge passt nicht zur Sample-Anzahl", seq=seq)
    if zlib.crc32(pcm) != crc:
        raise Problem(422, "block_crc", "Prüfsumme falsch, bitte erneut senden", seq=seq)
    return Block(seq, start, samples, pcm)


def pegel(pcm: bytes) -> dict[str, Any]:
    """Pegel in dBFS je Kanal (Plan 5.3, Schritt 5). Assistenz sieht sofort einen stummen Sender."""
    x = np.frombuffer(pcm, dtype="<i2").reshape(-1, 2).astype(np.float64) / 32768.0
    rms = np.sqrt(np.mean(x**2, axis=0))
    db = 20 * np.log10(np.maximum(rms, 1e-6))
    return {
        "typ": "pegel",
        "L": round(float(db[0]), 1),
        "R": round(float(db[1]), 1),
        "clipping": bool(np.max(np.abs(x)) >= 0.999),
        "mono": bool(np.allclose(x[:, 0], x[:, 1], atol=1e-4)),
    }


# ── Token für die Aufnahme ───────────────────────────────────────────────
def neues_aufnahme_token(k: Kern, bid: str, geraet_id: str) -> str:
    """Innerhalb der Transaktion von `anlegen`. Die Aufnahme braucht keine Sitzung (Plan 8.3)."""
    token = secrets.token_urlsafe(32)
    k.conn.execute(
        "UPDATE behandlung SET aufnahme_token_hash = ?, aufnahme_geraet_id = ? WHERE id = ?",
        (hashlib.sha256(token.encode()).hexdigest(), geraet_id, bid),
    )
    return token


def pruefe_aufnahme_token(k: Kern, bid: str, token: str) -> Any:
    b = k.conn.execute("SELECT * FROM behandlung WHERE id = ?", (bid,)).fetchone()
    if b is None or not b["aufnahme_token_hash"]:
        raise Problem(401, "aufnahme_token_ungueltig", "Aufnahme nicht (mehr) möglich")
    if not secrets.compare_digest(b["aufnahme_token_hash"], hashlib.sha256(token.encode()).hexdigest()):
        raise Problem(401, "aufnahme_token_ungueltig", "Aufnahme nicht (mehr) möglich")
    g = k.conn.execute("SELECT widerrufen_am FROM geraet WHERE id = ?", (b["aufnahme_geraet_id"],)).fetchone()
    if g is None or g["widerrufen_am"]:
        raise Problem(401, "geraet_unbekannt", "Gerät wurde widerrufen")
    return b


# ── Blöcke ───────────────────────────────────────────────────────────────
def vorhandene_seqs(k: Kern, bid: str) -> set[int]:
    return {r[0] for r in k.conn.execute("SELECT seq FROM audio_block WHERE behandlung_id = ?", (bid,))}


def naechste_seq(seqs: set[int]) -> int:
    n = 0
    while n in seqs:
        n += 1
    return n


def fehlende(seqs: set[int]) -> list[int]:
    if not seqs:
        return []
    return [i for i in range(max(seqs)) if i not in seqs]


def block_annehmen(k: Kern, bid: str, block: Block, akteur: str, geraet_id: str | None) -> bool:
    """Speichert einen Block verschlüsselt. False, wenn er schon da war (Wiederholung)."""
    with Transaktion(k.conn):
        b = k.conn.execute("SELECT * FROM behandlung WHERE id = ?", (bid,)).fetchone()
        if b is None:
            raise nicht_gefunden("Behandlung")
        if b["status"] not in ("angelegt", "aufnahme"):
            raise Problem(409, "aufnahme_beendet", "Die Aufnahme ist beendet", zustand=b["status"])
        if k.conn.execute(
            "SELECT 1 FROM audio_block WHERE behandlung_id = ? AND seq = ?", (bid, block.seq)
        ).fetchone():
            return False
        if (block.start_sample + block.samples) > k.e.server.max_aufnahme_min * 60 * RATE:
            raise Problem(422, "aufnahme_zu_lang", "Höchstdauer der Aufnahme überschritten", seq=block.seq)
        if b["status"] == "angelegt":
            wechsel(k.conn, k.uhr, bid, "aufnahme", akteur, geraet_id=geraet_id)
            k.conn.execute("UPDATE behandlung SET aufnahme_start = ? WHERE id = ?", (k.uhr.iso(), bid))
            audit.schreibe(k.conn, k.uhr, akteur, "aufnahme_start", "behandlung", bid, {"art": "live"},
                           geraet_id=geraet_id)  # fmt: skip
            k.ereignis(
                f"raum:{b['raum_id']}", "aufnahme_status", {"behandlung_id": bid, "status": "aufnahme"}
            )
        off = k.tresor.audio_block_schreiben(k.audio_pfad(bid), bid, block.seq, block.pcm)
        k.conn.execute(
            "INSERT INTO audio_block (behandlung_id, seq, start_sample, samples, datei_offset, empfangen_am)"
            " VALUES (?,?,?,?,?,?)",
            (bid, block.seq, block.start_sample, block.samples, off, k.uhr.iso()),
        )
        k.conn.execute("UPDATE behandlung SET letzter_block_am = ?, unterbrochen_seit = NULL WHERE id = ?",
                       (k.uhr.iso(), bid))  # fmt: skip
        if b["unterbrochen_seit"]:
            k.ereignis(
                f"raum:{b['raum_id']}", "aufnahme_status", {"behandlung_id": bid, "status": "aufnahme"}
            )
    return True


def stoppen(k: Kern, bid: str, akteur: str, geraet_id: str | None, grund: str = "stopp") -> None:
    """aufnahme → nachlauf. Fehlende Blöcke zählen als Stille (in `fehlende_bloecke` vermerkt).
    Muss in einer Transaktion laufen."""
    b = k.conn.execute("SELECT * FROM behandlung WHERE id = ?", (bid,)).fetchone()
    if b is None:
        raise nicht_gefunden("Behandlung")
    if b["status"] == "angelegt":
        raise Problem(409, "keine_aufnahme", "Es wurde noch nichts aufgenommen")
    if b["status"] != "aufnahme":
        raise Problem(409, "zustand_ungueltig", "Die Aufnahme ist schon beendet", zustand=b["status"])
    ende = (
        k.conn.execute(
            "SELECT MAX(start_sample + samples) FROM audio_block WHERE behandlung_id = ?", (bid,)
        ).fetchone()[0]
        or 0
    )
    luecken = fehlende(vorhandene_seqs(k, bid))
    wechsel(k.conn, k.uhr, bid, "nachlauf", akteur, geraet_id=geraet_id)
    dauer_ms = int(ende * 1000 // RATE)
    k.conn.execute(
        "UPDATE behandlung SET aufnahme_ende = ?, dauer_ms = ?, fehlende_bloecke = ?, aufnahme_token_hash = NULL,"
        " unterbrochen_seit = NULL WHERE id = ?",
        (k.uhr.iso(), dauer_ms, len(luecken), bid),
    )
    audit.schreibe(k.conn, k.uhr, akteur, "aufnahme_stopp", "behandlung", bid,
                   {"dauer_ms": dauer_ms, "anzahl": len(luecken), "grund": grund}, geraet_id=geraet_id)  # fmt: skip
    k.ereignis(f"raum:{b['raum_id']}", "aufnahme_status", {"behandlung_id": bid, "status": "nachlauf"})


def ueberwachen(k: Kern) -> dict[str, list[str]]:
    """Plan 11: > 60 s ohne Block → „unterbrochen"; 45 min ohne Block → automatischer Stopp."""
    e = k.e.server
    jetzt = k.uhr.jetzt()
    erg: dict[str, list[str]] = {"unterbrochen": [], "gestoppt": []}
    with Transaktion(k.conn):
        for b in k.conn.execute("SELECT * FROM behandlung WHERE status = 'aufnahme'").fetchall():
            if not b["letzter_block_am"]:
                continue
            still = jetzt - aus_iso(b["letzter_block_am"])
            if still >= timedelta(minutes=e.auto_stopp_nach_min):
                stoppen(k, b["id"], "system:asr", None, "zeitueberschreitung")
                erg["gestoppt"].append(b["id"])
            elif still >= timedelta(seconds=e.unterbrochen_nach_s) and not b["unterbrochen_seit"]:
                k.conn.execute(
                    "UPDATE behandlung SET unterbrochen_seit = ? WHERE id = ?", (k.uhr.iso(), b["id"])
                )
                audit.schreibe(k.conn, k.uhr, "system:asr", "aufnahme_unterbrochen", "behandlung", b["id"])
                k.ereignis(
                    f"raum:{b['raum_id']}",
                    "aufnahme_status",
                    {"behandlung_id": b["id"], "status": "unterbrochen"},
                )
                k.ereignis(
                    "zentrale", "aufnahme_status", {"behandlung_id": b["id"], "status": "unterbrochen"}
                )
                erg["unterbrochen"].append(b["id"])
    return erg


# ── Audio zusammensetzen ─────────────────────────────────────────────────
def pcm_gesamt(k: Kern, bid: str, mit_luecken: bool) -> tuple[bytes, int]:
    """PCM ab Aufnahmestart. Ohne `mit_luecken` nur bis zur ersten Lücke (für die Live-Transkription),
    mit `mit_luecken` bis zum Ende, Lücken als Stille. Zweiter Wert: Länge in Samples."""
    lage = {r["seq"]: (r["start_sample"], r["samples"]) for r in k.conn.execute(
        "SELECT seq, start_sample, samples FROM audio_block WHERE behandlung_id = ?", (bid,))}  # fmt: skip
    if not lage:
        return b"", 0
    bloecke = k.tresor.audio_bloecke(k.audio_pfad(bid), bid)
    if mit_luecken:
        ende = max(s + n for s, n in lage.values())
    else:
        ende = 0
        seq = 0
        while seq in lage and seq in bloecke and lage[seq][0] == ende:
            ende += lage[seq][1]
            seq += 1
    puffer = bytearray(ende * BYTES_PRO_SAMPLE)
    for seq, (start, n) in lage.items():
        if seq in bloecke and start + n <= ende:
            puffer[start * BYTES_PRO_SAMPLE : (start + n) * BYTES_PRO_SAMPLE] = bloecke[seq]
    return bytes(puffer), ende


def als_wav(pcm: bytes) -> bytes:
    f = io.BytesIO()
    with wave.open(f, "wb") as w:
        w.setnchannels(KANAELE)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(pcm)
    return f.getvalue()


def kanal_belegung(k: Kern, b: Any) -> dict[str, str]:
    if b["kanal_belegung"]:
        return dict(json.loads(b["kanal_belegung"]))
    r = k.conn.execute("SELECT kanal_belegung FROM raum WHERE id = ?", (b["raum_id"],)).fetchone()
    return dict(json.loads(r["kanal_belegung"])) if r else {"L": "arzt", "R": "patient"}
