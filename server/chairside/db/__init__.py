"""SQLite-Datenbank (Plan 3). Schema als nummerierte SQL-Dateien in `migrationen/`.

Bewusst ohne ORM: Das Schema aus dem Plan ist SQL, die Abfragen sind überschaubar, und so sieht man
in jeder Zeile, was in der Datenbank landet. Ein Wechsel auf PostgreSQL bliebe möglich (Standard-SQL,
keine SQLite-Besonderheiten außer Pragmas und Triggern).
"""

from __future__ import annotations

import sqlite3
from importlib import resources
from pathlib import Path

PRAGMAS = (
    "PRAGMA auto_vacuum=INCREMENTAL",  # wirkt nur bei neuer DB; für incremental_vacuum nach Löschung
    "PRAGMA secure_delete=ON",  # gelöschte Inhalte in der DB-Datei mit Nullen überschreiben
    "PRAGMA foreign_keys=ON",
    "PRAGMA journal_mode=WAL",
    "PRAGMA synchronous=NORMAL",
    "PRAGMA busy_timeout=5000",
)


def oeffne(pfad: Path | str) -> sqlite3.Connection:
    conn = sqlite3.connect(str(pfad), isolation_level=None, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    for p in PRAGMAS:
        conn.execute(p)
    return conn


def migrationen() -> list[tuple[int, str, str]]:
    ordner = resources.files(__package__).joinpath("migrationen")
    liste = []
    for datei in ordner.iterdir():
        if datei.name.endswith(".sql"):
            liste.append((int(datei.name.split("_", 1)[0]), datei.name, datei.read_text(encoding="utf-8")))
    return sorted(liste)


def migriere(conn: sqlite3.Connection) -> list[str]:
    """Spielt fehlende Migrationen ein. Jede Migration läuft in einer Transaktion."""
    conn.execute("CREATE TABLE IF NOT EXISTS schema_version (nr INTEGER PRIMARY KEY, name TEXT NOT NULL)")
    vorhanden = {r[0] for r in conn.execute("SELECT nr FROM schema_version")}
    neu = []
    for nr, name, sql in migrationen():
        if nr in vorhanden:
            continue
        conn.execute("BEGIN")
        try:
            # executescript würde die Transaktion beenden; daher Anweisung für Anweisung
            for anweisung in _anweisungen(sql):
                conn.execute(anweisung)
            conn.execute("INSERT INTO schema_version (nr, name) VALUES (?, ?)", (nr, name))
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise
        neu.append(name)
    return neu


def _anweisungen(sql: str) -> list[str]:
    """Teilt ein SQL-Skript an `;` am Zeilenende, Trigger (BEGIN … END;) bleiben ganz."""
    teile: list[str] = []
    puffer: list[str] = []
    in_trigger = False
    for zeile in sql.splitlines():
        ohne_kommentar = zeile.split("--", 1)[0].rstrip()
        if not ohne_kommentar and not puffer:
            continue
        puffer.append(zeile)
        oben = ohne_kommentar.upper()
        if oben.startswith("CREATE TRIGGER"):
            in_trigger = True
        if in_trigger:
            if oben.endswith("END;"):
                in_trigger = False
                teile.append("\n".join(puffer))
                puffer = []
        elif ohne_kommentar.endswith(";"):
            teile.append("\n".join(puffer))
            puffer = []
    if any(x.split("--", 1)[0].strip() for x in puffer):
        teile.append("\n".join(puffer))
    return teile


class Transaktion:
    """`with Transaktion(conn):` – BEGIN IMMEDIATE … COMMIT/ROLLBACK."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def __enter__(self) -> sqlite3.Connection:
        self.conn.execute("BEGIN IMMEDIATE")
        return self.conn

    def __exit__(self, typ: object, wert: object, tb: object) -> None:
        self.conn.execute("COMMIT" if typ is None else "ROLLBACK")
