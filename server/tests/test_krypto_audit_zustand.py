"""Unit-Tests Phase 2 (Plan 12.1): Krypto, Audit-Kette, Zustandsmaschine, Jobs, Log-Filter."""

from __future__ import annotations

import json
import logging
import sqlite3
from pathlib import Path

import pytest
from cryptography.exceptions import InvalidTag

from chairside import audit, db, jobs
from chairside.fehler import Problem
from chairside.krypto import SchluesselFehlt, Tresor, lade_oder_erzeuge_kek
from chairside.logfilter import JsonAllowlistFormatter
from chairside.zeit import FesteUhr, ulid
from chairside.zustand import ERLAUBT, wechsel


@pytest.fixture
def conn(tmp_path: Path) -> sqlite3.Connection:
    c = db.oeffne(tmp_path / "t.db")
    db.migriere(c)
    return c


def test_migration_idempotent_und_trigger(conn: sqlite3.Connection) -> None:
    assert db.migriere(conn) == []
    assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1


def test_kek_datei_rechte(tmp_path: Path) -> None:
    pfad = tmp_path / "k" / "kek.bin"
    kek = lade_oder_erzeuge_kek(pfad)
    assert len(kek) == 32 and lade_oder_erzeuge_kek(pfad) == kek
    assert pfad.stat().st_mode & 0o777 == 0o400


def test_ver_und_entschluesseln(conn: sqlite3.Connection, tmp_path: Path) -> None:
    t = Tresor(conn, lade_oder_erzeuge_kek(tmp_path / "kek"))
    t.neuer_dek("b1")
    g = t.ver("b1", "entwurf", "inhalt_enc", "z1", "geheim")
    assert b"geheim" not in g
    assert t.ent_text("b1", "entwurf", "inhalt_enc", "z1", g) == "geheim"
    # vertauschte Associated Data (andere Zeile) schlägt fehl
    with pytest.raises(InvalidTag):
        t.ent("b1", "entwurf", "inhalt_enc", "z2", g)
    # anderer DEK schlägt fehl
    t.neuer_dek("b2")
    with pytest.raises(InvalidTag):
        t.ent("b2", "entwurf", "inhalt_enc", "z1", g)
    # nach Vernichtung des DEK ist nichts mehr lesbar (Crypto-Shredding)
    assert t.vernichte("b1")
    with pytest.raises(SchluesselFehlt):
        t.ent("b1", "entwurf", "inhalt_enc", "z1", g)


def test_falscher_kek_kann_nicht_entpacken(conn: sqlite3.Connection, tmp_path: Path) -> None:
    t = Tresor(conn, lade_oder_erzeuge_kek(tmp_path / "kek"))
    t.neuer_dek("b1")
    andere = Tresor(conn, b"\x01" * 32)
    with pytest.raises(Exception):  # noqa: B017 – InvalidUnwrap
        andere.ver("b1", "a", "b", "c", "x")


def test_audio_container(conn: sqlite3.Connection, tmp_path: Path) -> None:
    t = Tresor(conn, lade_oder_erzeuge_kek(tmp_path / "kek"))
    t.neuer_dek("b1")
    pfad = tmp_path / "a" / "b1.csa"
    t.audio_schreiben(pfad, "b1", [b"eins" * 100, b"zwei" * 100])
    t.audio_schreiben(pfad, "b1", [b"drei"], start_seq=2)  # anhängen
    assert b"eins" not in pfad.read_bytes()
    assert t.audio_lesen(pfad, "b1") == [b"eins" * 100, b"zwei" * 100, b"drei"]


def test_audio_container_abgeschnitten(conn: sqlite3.Connection, tmp_path: Path) -> None:
    t = Tresor(conn, lade_oder_erzeuge_kek(tmp_path / "kek"))
    t.neuer_dek("b1")
    pfad = tmp_path / "b1.csa"
    t.audio_schreiben(pfad, "b1", [b"a" * 1000, b"b" * 1000])
    pfad.write_bytes(pfad.read_bytes()[:-10])  # Absturz mitten im letzten Block
    assert t.audio_lesen(pfad, "b1") == [b"a" * 1000]
    with pytest.raises(ValueError):
        t.audio_lesen(pfad, "anders")


def test_audit_kette(conn: sqlite3.Connection) -> None:
    uhr = FesteUhr()
    for i in range(5):
        audit.schreibe(conn, uhr, "u1", "test", "x", str(i), {"anzahl": i})
    assert audit.pruefe_kette(conn) == []
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("UPDATE audit SET aktion = 'x' WHERE id = 2")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("DELETE FROM audit WHERE id = 2")
    # an den Triggern vorbei manipulieren → wird erkannt
    conn.execute("DROP TRIGGER audit_kein_update")
    conn.execute("DROP TRIGGER audit_kein_delete")
    conn.execute("UPDATE audit SET details = '{\"anzahl\":9}' WHERE id = 3")
    conn.execute("DELETE FROM audit WHERE id = 4")
    fehler = audit.pruefe_kette(conn)
    assert any("Eintrag 3" in f for f in fehler) and any("Eintrag 5" in f for f in fehler)


def test_audit_details_allowlist(conn: sqlite3.Connection) -> None:
    with pytest.raises(ValueError):
        audit.schreibe(conn, FesteUhr(), "u", "a", "b", "c", {"text": "Gesprächsinhalt"})
    with pytest.raises(ValueError):
        audit.schreibe(conn, FesteUhr(), "u", "a", "b", "c", {"anzahl": 1.5})


def _behandlung(conn: sqlite3.Connection, status: str) -> str:
    uhr = FesteUhr()
    for sql in (
        "INSERT OR IGNORE INTO raum (id, name) VALUES ('r', 'R')",
        "INSERT OR IGNORE INTO benutzer (id, anzeigename, kuerzel, rollen, erstellt_am) VALUES ('u','U','U','[\"arzt\"]','x')",
        "INSERT OR IGNORE INTO patient (id, externe_id, anzeigename_enc, erstellt_am) VALUES ('p','p',x'00','x')",
        "INSERT OR IGNORE INTO einwilligung (id, patient_id, textversion, umfang, form, eingeholt_von, eingeholt_am)"
        " VALUES ('e','p','PLATZHALTER-v0','{}','papier_scan','u','x')",
    ):
        conn.execute(sql)
    bid = ulid(uhr)
    conn.execute(
        "INSERT INTO behandlung (id, patient_id, raum_id, behandler_id, einwilligung_id, status, status_seit, erstellt_am)"
        " VALUES (?, 'p', 'r', 'u', 'e', ?, 'x', 'x')",
        (bid, status),
    )
    return bid


ALLE = sorted(ERLAUBT)


@pytest.mark.parametrize("von", ALLE)
@pytest.mark.parametrize("nach", ALLE)
def test_zustandsmaschine(conn: sqlite3.Connection, von: str, nach: str) -> None:
    bid = _behandlung(conn, von)
    vorher = conn.execute("SELECT COUNT(*) FROM audit").fetchone()[0]
    if nach in ERLAUBT[von]:
        assert wechsel(conn, FesteUhr(), bid, nach, "u") == 2
        assert conn.execute("SELECT COUNT(*) FROM audit").fetchone()[0] == vorher + 1
    else:
        with pytest.raises(Problem) as p:
            wechsel(conn, FesteUhr(), bid, nach, "u")
        assert p.value.code == "zustand_ungueltig"
        assert conn.execute("SELECT COUNT(*) FROM audit").fetchone()[0] == vorher


def test_zustand_version(conn: sqlite3.Connection) -> None:
    bid = _behandlung(conn, "angelegt")
    with pytest.raises(Problem) as p:
        wechsel(conn, FesteUhr(), bid, "aufnahme", "u", erwartete_version=7)
    assert p.value.code == "version_veraltet"


def test_jobs_lease_backoff_tot(conn: sqlite3.Connection) -> None:
    uhr = FesteUhr()
    jid = jobs.einreihen(conn, uhr, "t", {"x": 1}, eindeutig="e1", max_versuche=2)
    assert jid and jobs.einreihen(conn, uhr, "t", {"x": 1}, eindeutig="e1") is None
    j = jobs.hole(conn, uhr, "worker", "w1", lease_s=60)
    assert j is not None and jobs.hole(conn, uhr, "worker", "w2") is None
    uhr.vor(seconds=61)  # Absturz: Lease abgelaufen → ein anderer nimmt ihn
    j2 = jobs.hole(conn, uhr, "worker", "w2")
    assert j2 is not None and j2["id"] == jid
    assert jobs.fehlgeschlagen(conn, uhr, j2, "Fehler") == "tot"  # 2 Versuche verbraucht
    jid2 = jobs.einreihen(conn, uhr, "t", {})
    j3 = jobs.hole(conn, uhr, "worker", "w")
    assert j3 is not None and j3["id"] == jid2
    assert jobs.fehlgeschlagen(conn, uhr, j3, "Fehler") == "neu"
    assert jobs.hole(conn, uhr, "worker", "w") is None  # Backoff 30 s
    uhr.vor(seconds=31)
    assert jobs.hole(conn, uhr, "worker", "w") is not None


def test_logfilter_laesst_nur_erlaubtes_durch() -> None:
    r = logging.LogRecord("x", logging.INFO, "f.py", 1, "Text: %s", ("Patient sagt etwas",), None)
    r.behandlung_id = "B1"
    r.text = "Gesprächsinhalt"
    try:
        raise ValueError("Inhalt in Exception")
    except ValueError:
        import sys

        r.exc_info = sys.exc_info()
    aus = JsonAllowlistFormatter().format(r)
    daten = json.loads(aus)
    assert daten["behandlung_id"] == "B1" and daten["text"] == "<entfernt>"
    assert "Patient sagt" not in aus and "Inhalt in Exception" not in aus
    assert daten["fehler"]["typ"] == "ValueError"
