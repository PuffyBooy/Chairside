"""Audit (Plan 10.1): wer hat was getan. Nur anhängen, Hash-Kette, keine Gesprächsinhalte.

hash = SHA-256(hash_vorher || kanonisches JSON(zeitpunkt, akteur, geraet_id, aktion, objekt_typ,
objekt_id, details)). Der erste Eintrag beginnt mit 64 Nullen.

Kanonisches JSON: sortierte Schlüssel, keine Leerzeichen, UTF-8. Das entspricht RFC 8785 für die Werte,
die hier vorkommen (Text, ganze Zahlen, Wahrheitswerte); Gleitkommazahlen sind in Audit-Details nicht
erlaubt.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from typing import Any

from chairside.zeit import Uhr

NULL_HASH = "0" * 64

# Diese Schlüssel dürfen in Audit-Details stehen. Alles andere wird abgelehnt (Datenschutz-Test 12.3).
ERLAUBTE_DETAILS = frozenset(
    {
        "grund", "methode", "rollen", "raum_id", "typ", "geraet_typ", "kuerzel", "felder", "anzahl",
        "dauer_ms", "modell", "modelle", "version", "entwurf_version", "von", "nach", "regel",
        "antwort_art", "rueckfragen", "adapter", "fehlversuche", "gesperrt", "textversion", "umfang",
        "form", "quelle", "behandlungen", "status", "eintrag_sha256", "frist", "art", "erfolgreich",
        "aufgaben",
    }
)  # fmt: skip


def kanonisch(daten: Any) -> str:
    return json.dumps(daten, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _hash(vorher: str, eintrag: dict[str, Any]) -> str:
    return hashlib.sha256((vorher + kanonisch(eintrag)).encode("utf-8")).hexdigest()


def _pruefe_details(details: dict[str, Any]) -> None:
    unbekannt = set(details) - ERLAUBTE_DETAILS
    if unbekannt:
        raise ValueError(f"Audit-Details mit unbekannten Feldern: {sorted(unbekannt)}")
    for wert in details.values():
        if isinstance(wert, float):
            raise ValueError("Gleitkommazahlen sind in Audit-Details nicht erlaubt")


def schreibe(
    conn: sqlite3.Connection,
    uhr: Uhr,
    akteur: str,
    aktion: str,
    objekt_typ: str,
    objekt_id: str,
    details: dict[str, Any] | None = None,
    geraet_id: str | None = None,
) -> str:
    """Muss innerhalb der Transaktion der eigentlichen Änderung laufen."""
    details = details or {}
    _pruefe_details(details)
    letzte = conn.execute("SELECT hash FROM audit ORDER BY id DESC LIMIT 1").fetchone()
    vorher = letzte[0] if letzte else NULL_HASH
    eintrag = {
        "zeitpunkt": uhr.iso(),
        "akteur": akteur,
        "geraet_id": geraet_id,
        "aktion": aktion,
        "objekt_typ": objekt_typ,
        "objekt_id": objekt_id,
        "details": details,
    }
    h = _hash(vorher, eintrag)
    conn.execute(
        "INSERT INTO audit (zeitpunkt, akteur, geraet_id, aktion, objekt_typ, objekt_id, details, hash_vorher, hash)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            eintrag["zeitpunkt"],
            akteur,
            geraet_id,
            aktion,
            objekt_typ,
            objekt_id,
            kanonisch(details),
            vorher,
            h,
        ),
    )
    return h


def pruefe_kette(conn: sqlite3.Connection) -> list[str]:
    """Rechnet die Kette nach. Leere Liste = in Ordnung."""
    fehler = []
    vorher = NULL_HASH
    for z in conn.execute("SELECT * FROM audit ORDER BY id"):
        eintrag = {
            "zeitpunkt": z["zeitpunkt"],
            "akteur": z["akteur"],
            "geraet_id": z["geraet_id"],
            "aktion": z["aktion"],
            "objekt_typ": z["objekt_typ"],
            "objekt_id": z["objekt_id"],
            "details": json.loads(z["details"]),
        }
        if z["hash_vorher"] != vorher:
            fehler.append(f"Eintrag {z['id']}: Verkettung gebrochen (fehlt ein Eintrag davor?)")
        if _hash(z["hash_vorher"], eintrag) != z["hash"]:
            fehler.append(f"Eintrag {z['id']}: Inhalt verändert")
        vorher = z["hash"]
    return fehler


def letzter_hash(conn: sqlite3.Connection) -> str:
    z = conn.execute("SELECT hash FROM audit ORDER BY id DESC LIMIT 1").fetchone()
    return str(z[0]) if z else NULL_HASH
