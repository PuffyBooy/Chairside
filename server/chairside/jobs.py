"""Job-Warteschlange in SQLite mit Lease (Plan 2.1). Kein Redis: ein Rechner, wenige Jobs.

Ein Job wird mit `hole()` für `lease_s` Sekunden reserviert. Stürzt der Prozess ab, läuft die Lease
ab und ein anderer Durchlauf nimmt den Job wieder. Fehler werden mit Backoff wiederholt, nach
`max_versuche` ist der Job `tot` und erscheint im Systemstatus.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import timedelta
from typing import Any

from chairside.zeit import Uhr, ulid


def einreihen(
    conn: sqlite3.Connection, uhr: Uhr, typ: str, nutzlast: dict[str, Any], prioritaet: int = 2,
    prozess: str = "worker", eindeutig: str | None = None, max_versuche: int = 5,
) -> str | None:  # fmt: skip
    """Legt einen Job an. Mit `eindeutig` wird ein doppelter Job still ignoriert."""
    jid = ulid(uhr)
    n = conn.execute(
        "INSERT OR IGNORE INTO job (id, typ, prozess, prioritaet, nutzlast, status, max_versuche, nicht_vor,"
        " erstellt_am, eindeutig) VALUES (?,?,?,?,?,'neu',?,?,?,?)",
        (jid, typ, prozess, prioritaet, json.dumps(nutzlast), max_versuche, uhr.iso(), uhr.iso(), eindeutig),
    ).rowcount
    return jid if n else None


def hole(
    conn: sqlite3.Connection, uhr: Uhr, prozess: str, wer: str, lease_s: int = 300
) -> sqlite3.Row | None:
    jetzt = uhr.iso()
    conn.execute("BEGIN IMMEDIATE")
    try:
        job = conn.execute(
            "SELECT * FROM job WHERE prozess = ? AND nicht_vor <= ? AND"
            " (status = 'neu' OR (status = 'laeuft' AND lease_bis < ?))"
            " ORDER BY prioritaet, nicht_vor LIMIT 1",
            (prozess, jetzt, jetzt),
        ).fetchone()
        if job is not None:
            conn.execute(
                "UPDATE job SET status = 'laeuft', lease_bis = ?, lease_von = ?, versuche = versuche + 1 WHERE id = ?",
                (uhr.iso(timedelta(seconds=lease_s)), wer, job["id"]),
            )
        conn.execute("COMMIT")
    except Exception:
        conn.execute("ROLLBACK")
        raise
    return job  # type: ignore[no-any-return]


def erledigt(conn: sqlite3.Connection, job_id: str) -> None:
    conn.execute("UPDATE job SET status = 'ok', lease_bis = NULL WHERE id = ?", (job_id,))


def fehlgeschlagen(conn: sqlite3.Connection, uhr: Uhr, job: sqlite3.Row, fehler: str) -> str:
    """Fehler ohne Inhalte (nur Typ/Code). Backoff 30 s, 2 min, 8 min, …"""
    versuche = job["versuche"] + 1  # `job` ist der Stand vor `hole()`, das schon hochgezählt hat
    if versuche >= job["max_versuche"]:
        status = "tot"
        nicht_vor = uhr.iso()
    else:
        status = "neu"
        nicht_vor = uhr.iso(timedelta(seconds=30 * 4 ** (versuche - 1)))
    conn.execute(
        "UPDATE job SET status = ?, nicht_vor = ?, lease_bis = NULL, fehler = ? WHERE id = ?",
        (status, nicht_vor, fehler[:200], job["id"]),
    )
    return status
