"""Geräte, Anmeldung, Sitzungen (Plan 8).

Zwei Faktoren: Besitz (gekoppeltes Gerät mit Schlüssel in der Secure Enclave) und Person (PIN oder
Touch ID). Die Apps erzeugen ihre Schlüssel mit CryptoKit (P-256) und schicken Signaturen im
DER-Format (`signature.derRepresentation`) und öffentliche Schlüssel als DER/SubjectPublicKeyInfo
(`publicKey.derRepresentation`). Genau das prüft dieses Modul.
"""

from __future__ import annotations

import hashlib
import json
import secrets
import sqlite3
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

from chairside import audit
from chairside.config import ServerEinstellungen
from chairside.fehler import Problem, nicht_gefunden
from chairside.zeit import Uhr, aus_iso, iso, ulid

WIEN = ZoneInfo("Europe/Vienna")
ROLLEN = ("arzt", "assistenz", "verwaltung", "admin")
_CODE_ZEICHEN = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # ohne 0/O, 1/I


def _sha256(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


# ── PIN ─────────────────────────────────────────────────────────────────────
def pin_hasher(e: ServerEinstellungen) -> PasswordHasher:
    return PasswordHasher(
        time_cost=e.pin_argon_zeit, memory_cost=e.pin_argon_speicher_kib, parallelism=1, type=Type.ID
    )


def pruefe_pin_format(pin: str, laenge: int) -> None:
    if len(pin) != laenge or not pin.isdigit():
        raise Problem(422, "pin_ungueltig", f"Die PIN muss genau {laenge} Ziffern haben")
    if len(set(pin)) == 1 or pin in "0123456789" or pin in "9876543210":
        raise Problem(422, "pin_zu_einfach", "Die PIN ist zu einfach (gleiche Ziffern oder Reihe)")


# ── Signaturen ──────────────────────────────────────────────────────────────
def lade_public_key(der: bytes) -> ec.EllipticCurvePublicKey:
    try:
        key = serialization.load_der_public_key(der)
    except ValueError as exc:
        raise Problem(422, "schluessel_ungueltig", "Öffentlicher Schlüssel ist kein gültiges DER") from exc
    if not isinstance(key, ec.EllipticCurvePublicKey) or not isinstance(key.curve, ec.SECP256R1):
        raise Problem(422, "schluessel_ungueltig", "Erwartet wird ein P-256-Schlüssel")
    return key


def signatur_gueltig(public_key_der: bytes, signatur: bytes, nachricht: str) -> bool:
    try:
        lade_public_key(public_key_der).verify(signatur, nachricht.encode("utf-8"), ec.ECDSA(hashes.SHA256()))
    except (InvalidSignature, ValueError, Problem):
        return False
    return True


def anmelde_nachricht(challenge: str) -> str:
    return f"chairside-anmelden|{challenge}"


def freigabe_nachricht(behandlung_id: str, eintrag_sha256: str, challenge: str) -> str:
    return f"chairside-freigabe|{behandlung_id}|{eintrag_sha256}|{challenge}"


# ── Kopplung (Plan 8.2) ────────────────────────────────────────────────────
def erzeuge_kopplungscode(
    conn: sqlite3.Connection, uhr: Uhr, e: ServerEinstellungen, typ: str, raum_id: str | None,
    name: str, erstellt_von: str,
) -> tuple[str, str]:  # fmt: skip
    if typ not in ("ipad", "mac"):
        raise Problem(422, "geraetetyp_ungueltig", "Gerätetyp muss ipad oder mac sein")
    if typ == "ipad" and raum_id is None:
        raise Problem(422, "raum_fehlt", "Ein iPad gehört immer zu einem Raum")
    if raum_id and not conn.execute("SELECT 1 FROM raum WHERE id = ?", (raum_id,)).fetchone():
        raise nicht_gefunden("Raum")
    code = "".join(secrets.choice(_CODE_ZEICHEN) for _ in range(10))
    laeuft_ab = uhr.iso(timedelta(minutes=e.kopplungscode_min))
    conn.execute(
        "INSERT INTO kopplungscode (code_hash, typ, raum_id, name, erstellt_von, laeuft_ab) VALUES (?,?,?,?,?,?)",
        (_sha256(code), typ, raum_id, name, erstellt_von, laeuft_ab),
    )
    return code, laeuft_ab


def koppeln(conn: sqlite3.Connection, uhr: Uhr, code: str, public_key_der: bytes) -> sqlite3.Row:
    lade_public_key(public_key_der)
    k = conn.execute(
        "SELECT * FROM kopplungscode WHERE code_hash = ?", (_sha256(code.strip().upper()),)
    ).fetchone()
    if k is None or k["verwendet_am"] or aus_iso(k["laeuft_ab"]) < uhr.jetzt():
        raise Problem(
            403, "kopplungscode_ungueltig", "Kopplungscode ist ungültig, abgelaufen oder schon verwendet"
        )
    gid = ulid(uhr)
    conn.execute("UPDATE kopplungscode SET verwendet_am = ? WHERE code_hash = ?", (uhr.iso(), k["code_hash"]))
    conn.execute(
        "INSERT INTO geraet (id, typ, raum_id, name, public_key, gekoppelt_am) VALUES (?,?,?,?,?,?)",
        (gid, k["typ"], k["raum_id"], k["name"], public_key_der, uhr.iso()),
    )
    audit.schreibe(conn, uhr, k["erstellt_von"], "geraet_gekoppelt", "geraet", gid,
                   {"geraet_typ": k["typ"], "raum_id": k["raum_id"]}, geraet_id=gid)  # fmt: skip
    row: sqlite3.Row = conn.execute("SELECT * FROM geraet WHERE id = ?", (gid,)).fetchone()
    return row


def aktives_geraet(conn: sqlite3.Connection, geraet_id: str | None) -> sqlite3.Row:
    g = conn.execute("SELECT * FROM geraet WHERE id = ?", (geraet_id or "",)).fetchone()
    if g is None or g["widerrufen_am"]:
        raise Problem(401, "geraet_unbekannt", "Gerät ist nicht gekoppelt oder wurde widerrufen")
    return g  # type: ignore[no-any-return]


# ── Challenges ─────────────────────────────────────────────────────────────
def neue_challenge(
    conn: sqlite3.Connection, uhr: Uhr, e: ServerEinstellungen, geraet_id: str, zweck: str
) -> str:
    wert = secrets.token_urlsafe(32)
    conn.execute(
        "INSERT INTO challenge (wert, geraet_id, zweck, laeuft_ab) VALUES (?,?,?,?)",
        (wert, geraet_id, zweck, uhr.iso(timedelta(seconds=e.challenge_s))),
    )
    return wert


def verbrauche_challenge(conn: sqlite3.Connection, uhr: Uhr, wert: str, geraet_id: str, zweck: str) -> None:
    c = conn.execute("SELECT * FROM challenge WHERE wert = ?", (wert,)).fetchone()
    if (
        c is None or c["verwendet_am"] or c["geraet_id"] != geraet_id or c["zweck"] != zweck
        or aus_iso(c["laeuft_ab"]) < uhr.jetzt()
    ):  # fmt: skip
        raise Problem(401, "challenge_ungueltig", "Anfrage abgelaufen, bitte erneut versuchen")
    conn.execute("UPDATE challenge SET verwendet_am = ? WHERE wert = ?", (uhr.iso(), wert))


# ── Sitzungen ──────────────────────────────────────────────────────────────
@dataclass
class Sitzung:
    id: str
    benutzer_id: str
    kuerzel: str
    rollen: list[str]
    geraet_id: str
    geraet_typ: str
    raum_id: str | None
    methode: str

    def hat(self, *rollen: str) -> bool:
        return any(r in self.rollen for r in rollen)


def _tagesende(t: datetime) -> datetime:
    lokal = t.astimezone(WIEN)
    return datetime.combine(lokal.date(), time(23, 59, 59), tzinfo=WIEN)


def _ablauf(uhr: Uhr, e: ServerEinstellungen, geraet_typ: str) -> str:
    leerlauf = e.sitzung_mac_min if geraet_typ == "mac" else e.sitzung_ipad_min
    jetzt = uhr.jetzt()
    return iso(min(jetzt + timedelta(minutes=leerlauf), _tagesende(jetzt)))


def _neue_sitzung(conn: sqlite3.Connection, uhr: Uhr, e: ServerEinstellungen, benutzer: sqlite3.Row,
                  geraet: sqlite3.Row, methode: str) -> str:  # fmt: skip
    token = secrets.token_urlsafe(32)
    conn.execute(
        "INSERT INTO sitzung (id, benutzer_id, geraet_id, methode, erstellt_am, zuletzt_aktiv, laeuft_ab)"
        " VALUES (?,?,?,?,?,?,?)",
        (
            _sha256(token),
            benutzer["id"],
            geraet["id"],
            methode,
            uhr.iso(),
            uhr.iso(),
            _ablauf(uhr, e, geraet["typ"]),
        ),
    )
    conn.execute("UPDATE geraet SET zuletzt_gesehen = ? WHERE id = ?", (uhr.iso(), geraet["id"]))
    audit.schreibe(conn, uhr, benutzer["id"], "anmeldung_ok", "benutzer", benutzer["id"],
                   {"methode": methode}, geraet_id=geraet["id"])  # fmt: skip
    return token


def _gesperrt(uhr: Uhr, b: sqlite3.Row) -> bool:
    if not b["gesperrt_bis"]:
        return False
    return b["gesperrt_bis"] == "dauerhaft" or aus_iso(b["gesperrt_bis"]) > uhr.jetzt()


def pin_pruefen(conn: sqlite3.Connection, uhr: Uhr, e: ServerEinstellungen, b: sqlite3.Row, pin: str,
                geraet_id: str) -> bool:  # fmt: skip
    """Prüft die PIN, zählt Fehlversuche und sperrt (Plan 8.3). Schreibt Audit ohne PIN."""
    if _gesperrt(uhr, b):
        raise Problem(423, "gesperrt", "Zu viele Fehlversuche, Anmeldung gesperrt",
                      dauerhaft=b["gesperrt_bis"] == "dauerhaft")  # fmt: skip
    try:
        ok = bool(b["pin_hash"]) and pin_hasher(e).verify(b["pin_hash"], pin)
    except (VerificationError, InvalidHashError):
        ok = False
    if ok:
        conn.execute("UPDATE benutzer SET pin_fehlversuche = 0, gesperrt_bis = NULL WHERE id = ?", (b["id"],))
        return True
    n = b["pin_fehlversuche"] + 1
    sperre = None
    if n >= e.pin_dauerhaft_nach:
        sperre = "dauerhaft"
    elif n % e.pin_sperre_nach == 0:
        sperre = uhr.iso(timedelta(minutes=e.pin_sperre_min))
    conn.execute(
        "UPDATE benutzer SET pin_fehlversuche = ?, gesperrt_bis = ? WHERE id = ?", (n, sperre, b["id"])
    )
    audit.schreibe(conn, uhr, b["id"], "anmeldung_fehler", "benutzer", b["id"],
                   {"fehlversuche": n, "gesperrt": sperre is not None}, geraet_id=geraet_id)  # fmt: skip
    return False


def anmelden_pin(conn: sqlite3.Connection, uhr: Uhr, e: ServerEinstellungen, geraet_id: str, kuerzel: str,
                 pin: str, challenge: str, geraete_signatur: bytes) -> str:  # fmt: skip
    g = aktives_geraet(conn, geraet_id)
    verbrauche_challenge(conn, uhr, challenge, g["id"], "anmelden")
    if not signatur_gueltig(g["public_key"], geraete_signatur, anmelde_nachricht(challenge)):
        raise Problem(401, "geraetesignatur_ungueltig", "Gerät konnte sich nicht ausweisen")
    b = conn.execute("SELECT * FROM benutzer WHERE kuerzel = ? AND aktiv = 1", (kuerzel,)).fetchone()
    if b is None:
        raise Problem(401, "anmeldung_fehlgeschlagen", "Kürzel oder PIN falsch")
    if not pin_pruefen(conn, uhr, e, b, pin, g["id"]):
        raise Problem(401, "anmeldung_fehlgeschlagen", "Kürzel oder PIN falsch")
    return _neue_sitzung(conn, uhr, e, b, g, "pin")


def anmelden_touchid(conn: sqlite3.Connection, uhr: Uhr, e: ServerEinstellungen, geraet_id: str,
                     anmeldeschluessel_id: str, challenge: str, signatur: bytes) -> str:  # fmt: skip
    g = aktives_geraet(conn, geraet_id)
    verbrauche_challenge(conn, uhr, challenge, g["id"], "anmelden")
    k = conn.execute(
        "SELECT * FROM anmeldeschluessel WHERE id = ? AND geraet_id = ? AND widerrufen_am IS NULL",
        (anmeldeschluessel_id, g["id"]),
    ).fetchone()
    if k is None or not signatur_gueltig(k["public_key"], signatur, anmelde_nachricht(challenge)):
        raise Problem(401, "anmeldung_fehlgeschlagen", "Touch ID konnte nicht geprüft werden")
    b = conn.execute("SELECT * FROM benutzer WHERE id = ? AND aktiv = 1", (k["benutzer_id"],)).fetchone()
    if b is None or _gesperrt(uhr, b):
        raise Problem(401, "anmeldung_fehlgeschlagen", "Benutzer ist deaktiviert oder gesperrt")
    return _neue_sitzung(conn, uhr, e, b, g, "touchid")


def sitzung_aus_token(conn: sqlite3.Connection, uhr: Uhr, e: ServerEinstellungen, token: str) -> Sitzung:
    z = conn.execute(
        "SELECT s.*, b.kuerzel, b.rollen, b.aktiv, g.typ AS geraet_typ, g.raum_id, g.widerrufen_am"
        " FROM sitzung s JOIN benutzer b ON b.id = s.benutzer_id JOIN geraet g ON g.id = s.geraet_id"
        " WHERE s.id = ?",
        (_sha256(token),),
    ).fetchone()
    if (
        z is None
        or z["beendet_am"]
        or z["widerrufen_am"]
        or not z["aktiv"]
        or aus_iso(z["laeuft_ab"]) < uhr.jetzt()
    ):
        raise Problem(401, "nicht_angemeldet", "Bitte neu anmelden")
    conn.execute(
        "UPDATE sitzung SET zuletzt_aktiv = ?, laeuft_ab = ? WHERE id = ?",
        (uhr.iso(), _ablauf(uhr, e, z["geraet_typ"]), z["id"]),
    )
    return Sitzung(z["id"], z["benutzer_id"], z["kuerzel"], json.loads(z["rollen"]), z["geraet_id"],
                   z["geraet_typ"], z["raum_id"], z["methode"])  # fmt: skip


def abmelden(conn: sqlite3.Connection, uhr: Uhr, s: Sitzung) -> None:
    conn.execute("UPDATE sitzung SET beendet_am = ? WHERE id = ?", (uhr.iso(), s.id))


def geraet_widerrufen(conn: sqlite3.Connection, uhr: Uhr, geraet_id: str, akteur: str) -> None:
    if conn.execute("UPDATE geraet SET widerrufen_am = ? WHERE id = ? AND widerrufen_am IS NULL",
                    (uhr.iso(), geraet_id)).rowcount == 0:  # fmt: skip
        raise nicht_gefunden("Gerät")
    conn.execute(
        "UPDATE sitzung SET beendet_am = ? WHERE geraet_id = ? AND beendet_am IS NULL", (uhr.iso(), geraet_id)
    )
    conn.execute("UPDATE anmeldeschluessel SET widerrufen_am = ? WHERE geraet_id = ? AND widerrufen_am IS NULL",
                 (uhr.iso(), geraet_id))  # fmt: skip
    audit.schreibe(conn, uhr, akteur, "geraet_widerrufen", "geraet", geraet_id)


def registriere_anmeldeschluessel(conn: sqlite3.Connection, uhr: Uhr, e: ServerEinstellungen, s: Sitzung,
                                  public_key_der: bytes, pin: str) -> str:  # fmt: skip
    """Touch-ID-Schlüssel für diese Person an diesem Mac (Plan 8.4). Verlangt die PIN."""
    if s.geraet_typ != "mac":
        raise Problem(422, "nur_mac", "Touch ID gibt es nur am Mac")
    lade_public_key(public_key_der)
    b = conn.execute("SELECT * FROM benutzer WHERE id = ?", (s.benutzer_id,)).fetchone()
    if not pin_pruefen(conn, uhr, e, b, pin, s.geraet_id):
        raise Problem(401, "pin_falsch", "PIN falsch")
    conn.execute(
        "DELETE FROM anmeldeschluessel WHERE benutzer_id = ? AND geraet_id = ?", (s.benutzer_id, s.geraet_id)
    )
    kid = ulid(uhr)
    conn.execute(
        "INSERT INTO anmeldeschluessel (id, benutzer_id, geraet_id, public_key, erstellt_am) VALUES (?,?,?,?,?)",
        (kid, s.benutzer_id, s.geraet_id, public_key_der, uhr.iso()),
    )
    audit.schreibe(conn, uhr, s.benutzer_id, "anmeldeschluessel_registriert", "anmeldeschluessel", kid,
                   geraet_id=s.geraet_id)  # fmt: skip
    return kid


def lege_benutzer_an(conn: sqlite3.Connection, uhr: Uhr, e: ServerEinstellungen, anzeigename: str, kuerzel: str,
                     rollen: list[str], pin: str, akteur: str) -> str:  # fmt: skip
    if not rollen or any(r not in ROLLEN for r in rollen):
        raise Problem(422, "rolle_ungueltig", f"Rollen müssen aus {', '.join(ROLLEN)} sein")
    pruefe_pin_format(pin, e.pin_laenge)
    if conn.execute("SELECT 1 FROM benutzer WHERE kuerzel = ?", (kuerzel,)).fetchone():
        raise Problem(409, "kuerzel_vergeben", "Dieses Kürzel gibt es schon")
    bid = ulid(uhr)
    conn.execute(
        "INSERT INTO benutzer (id, anzeigename, kuerzel, rollen, pin_hash, erstellt_am) VALUES (?,?,?,?,?,?)",
        (bid, anzeigename, kuerzel, json.dumps(sorted(set(rollen))), pin_hasher(e).hash(pin), uhr.iso()),
    )
    audit.schreibe(
        conn,
        uhr,
        akteur,
        "benutzer_angelegt",
        "benutzer",
        bid,
        {"kuerzel": kuerzel, "rollen": sorted(set(rollen))},
    )
    return bid
