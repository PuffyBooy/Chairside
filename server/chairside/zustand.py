"""Zustände einer Behandlung (Plan 4). Alle Übergänge laufen durch `wechsel()`:
erlaubte Übergangstabelle, optimistische Sperre über `version`, Audit in derselben Transaktion."""

from __future__ import annotations

import sqlite3

from chairside import audit
from chairside.fehler import Problem, nicht_gefunden
from chairside.zeit import Uhr

VOR_FREIGABE = ("angelegt", "aufnahme", "nachlauf", "extraktion", "pruefung", "rueckfragen", "bereit")

ERLAUBT: dict[str, set[str]] = {
    "angelegt": {"aufnahme", "abgebrochen"},
    "aufnahme": {"nachlauf", "abgebrochen"},
    "nachlauf": {"extraktion", "abgebrochen"},
    "extraktion": {"pruefung", "abgebrochen"},
    "pruefung": {"rueckfragen", "bereit", "abgebrochen"},
    "rueckfragen": {"bereit", "abgebrochen"},
    # Plan 7.2: Eine Änderung durch die Ärztin kann neue Rückfragen nicht erzeugen, aber eine
    # Behandlung in "bereit" darf zurück, wenn die Patient:in gewechselt wird (Plan 11).
    "bereit": {"freigegeben", "rueckfragen", "abgebrochen"},
    "freigegeben": {"uebergabe"},
    "uebergabe": {"uebertragen", "uebergabe_fehler"},
    "uebergabe_fehler": {"uebergabe", "uebertragen"},
    "uebertragen": {"abgeschlossen"},
    "abgebrochen": set(),
    "abgeschlossen": set(),
}


def wechsel(
    conn: sqlite3.Connection,
    uhr: Uhr,
    behandlung_id: str,
    nach: str,
    akteur: str,
    erwartete_version: int | None = None,
    geraet_id: str | None = None,
    grund: str | None = None,
) -> int:
    """Führt den Übergang aus und gibt die neue Version zurück. Muss in einer Transaktion laufen."""
    b = conn.execute("SELECT status, version FROM behandlung WHERE id = ?", (behandlung_id,)).fetchone()
    if b is None:
        raise nicht_gefunden("Behandlung")
    von = b["status"]
    if nach not in ERLAUBT.get(von, set()):
        raise Problem(
            409, "zustand_ungueltig", f"Übergang {von} → {nach} ist nicht erlaubt", von=von, nach=nach
        )
    if erwartete_version is not None and erwartete_version != b["version"]:
        raise Problem(409, "version_veraltet", "Die Behandlung wurde inzwischen geändert, bitte neu laden")
    n = conn.execute(
        "UPDATE behandlung SET status = ?, status_seit = ?, version = version + 1,"
        " abbruch_grund = COALESCE(?, abbruch_grund) WHERE id = ? AND version = ?",
        (nach, uhr.iso(), grund, behandlung_id, b["version"]),
    ).rowcount
    if n != 1:
        raise Problem(409, "version_veraltet", "Die Behandlung wurde inzwischen geändert, bitte neu laden")
    details: dict[str, object] = {"von": von, "nach": nach}
    if grund:
        details["grund"] = grund
    audit.schreibe(conn, uhr, akteur, "zustand", "behandlung", behandlung_id, details, geraet_id=geraet_id)
    return int(b["version"]) + 1
