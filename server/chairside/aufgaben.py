"""Kurzfassung für den nächsten Termin und Aufgaben für die Assistenz (Schema 1.1).

Beides entsteht erst bei der Freigabe aus dem freigegebenen Entwurf. Was die Ärztin / der Arzt nicht
freigegeben hat, wird nie zur Aufgabe.

Wer sieht was:
- Aufgaben: Ärzt:innen, Assistenz, Verwaltung. Nur Art, Text, gesagte Frist, Terminvorschlag,
  Patient:in, Behandler:in und Datum. KEINE Zitate und kein Transkript (die Assistenz sieht nie das
  Transkript, Plan Q8).
- Kurzfassung: Ärzt:innen und Assistenz (wie der Entwurf, Plan 8.6), nicht Verwaltung.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from chairside import audit
from chairside.auth import WIEN, Sitzung
from chairside.db import Transaktion
from chairside.fehler import Problem, nicht_gefunden, rolle_fehlt
from chairside.fristen import termin_zeitraum
from chairside.kern import Kern
from chairside.krypto import SchluesselFehlt
from chairside.zeit import aus_iso, ulid

ARTEN = ("termin", "kostenvoranschlag", "labor", "rezept", "ueberweisung", "rueckruf", "sonstiges")


def behandlungstag(b: Any) -> date:
    return aus_iso(b["aufnahme_start"] or b["erstellt_am"]).astimezone(WIEN).date()


def aus_freigabe(k: Kern, b: Any, inhalt: dict[str, Any]) -> int:
    """In der Transaktion der Freigabe: Kurzfassung ablegen, Aufgaben anlegen. Gibt die Zahl der
    Aufgaben zurück."""
    bid = b["id"]
    tag = behandlungstag(b)
    kf = inhalt.get("kurzfassung")
    if kf and kf.get("text"):
        k.conn.execute(
            "INSERT OR REPLACE INTO kurzfassung (behandlung_id, patient_id, behandler_id, datum, text_enc,"
            " erstellt_am) VALUES (?,?,?,?,?,?)",
            (bid, b["patient_id"], b["behandler_id"], tag.isoformat(),
             k.ver_stamm("kurzfassung", "text_enc", bid, kf["text"]), k.uhr.iso()),
        )  # fmt: skip
    k.conn.execute("DELETE FROM aufgabe WHERE behandlung_id = ? AND status = 'offen'", (bid,))
    anzahl = 0
    for nr, a in enumerate(inhalt.get("aufgaben") or [], 1):
        if a.get("art") not in ARTEN or not a.get("text"):
            continue
        aid = ulid(k.uhr)
        zeitraum = termin_zeitraum(a.get("frist"), tag) if a["art"] == "termin" else None
        k.conn.execute(
            "INSERT INTO aufgabe (id, behandlung_id, patient_id, behandler_id, nr, art, text_enc, frist_enc,"
            " termin_von, termin_bis, erstellt_am) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (aid, bid, b["patient_id"], b["behandler_id"], nr, a["art"],
             k.ver_stamm("aufgabe", "text_enc", aid, a["text"]),
             k.ver_stamm("aufgabe", "frist_enc", aid, a["frist"]) if a.get("frist") else None,
             zeitraum[0].isoformat() if zeitraum else None, zeitraum[1].isoformat() if zeitraum else None,
             k.uhr.iso()),
        )  # fmt: skip
        anzahl += 1
    if anzahl:
        k.ereignis("zentrale", "aufgaben_geaendert", {"behandlung_id": bid})
    return anzahl


def _aufgabe_dict(k: Kern, r: Any) -> dict[str, Any]:
    p = k.conn.execute("SELECT * FROM patient WHERE id = ?", (r["patient_id"],)).fetchone()
    behandler = k.conn.execute("SELECT kuerzel FROM benutzer WHERE id = ?", (r["behandler_id"],)).fetchone()
    erledigt = (
        k.conn.execute("SELECT kuerzel FROM benutzer WHERE id = ?", (r["erledigt_von"],)).fetchone()
        if r["erledigt_von"]
        else None
    )
    b = k.conn.execute("SELECT * FROM behandlung WHERE id = ?", (r["behandlung_id"],)).fetchone()
    return {
        "id": r["id"], "behandlung_id": r["behandlung_id"], "art": r["art"],
        "text": k.ent_stamm("aufgabe", "text_enc", r["id"], r["text_enc"]),
        "frist": k.ent_stamm("aufgabe", "frist_enc", r["id"], r["frist_enc"]),
        "termin_von": r["termin_von"], "termin_bis": r["termin_bis"], "status": r["status"],
        "erledigt_am": r["erledigt_am"], "erledigt_von_kuerzel": erledigt["kuerzel"] if erledigt else None,
        "patient": {"id": p["id"], "externe_id": p["externe_id"],
                    "anzeigename": k.ent_stamm("patient", "anzeigename_enc", p["id"], p["anzeigename_enc"])},
        "behandler_kuerzel": behandler["kuerzel"] if behandler else None,
        "datum": behandlungstag(b).isoformat(), "erstellt_am": r["erstellt_am"],
    }  # fmt: skip


def liste(k: Kern, s: Sitzung, status: str | None = "offen") -> list[dict[str, Any]]:
    if not s.hat("arzt", "assistenz", "verwaltung"):
        raise rolle_fehlt()
    if status not in (None, "offen", "erledigt"):
        raise Problem(422, "status_ungueltig", "status muss offen oder erledigt sein")
    sql = "SELECT * FROM aufgabe"
    args: list[Any] = []
    if status:
        sql += " WHERE status = ?"
        args.append(status)
    # offene: dringendste zuerst (Terminvorschlag, dann Alter); erledigte: zuletzt erledigte zuerst
    sql += (
        " ORDER BY erledigt_am DESC LIMIT 200"
        if status == "erledigt"
        else " ORDER BY termin_von IS NULL, termin_von, erstellt_am, nr"
    )
    return [_aufgabe_dict(k, r) for r in k.conn.execute(sql, args)]


def setzen(k: Kern, s: Sitzung, aid: str, erledigt: bool) -> dict[str, Any]:
    """Abhaken oder wieder öffnen."""
    if not s.hat("arzt", "assistenz", "verwaltung"):
        raise rolle_fehlt()
    with Transaktion(k.conn):
        r = k.conn.execute("SELECT * FROM aufgabe WHERE id = ?", (aid,)).fetchone()
        if r is None:
            raise nicht_gefunden("Aufgabe")
        if erledigt:
            k.conn.execute(
                "UPDATE aufgabe SET status = 'erledigt', erledigt_von = ?, erledigt_am = ? WHERE id = ?",
                (s.benutzer_id, k.uhr.iso(), aid),
            )
        else:
            k.conn.execute(
                "UPDATE aufgabe SET status = 'offen', erledigt_von = NULL, erledigt_am = NULL WHERE id = ?",
                (aid,),
            )
        audit.schreibe(k.conn, k.uhr, s.benutzer_id, "aufgabe_erledigt" if erledigt else "aufgabe_geoeffnet",
                       "aufgabe", aid, {"art": r["art"]}, geraet_id=s.geraet_id)  # fmt: skip
        k.ereignis("zentrale", "aufgaben_geaendert", {"aufgabe_id": aid})
        neu = k.conn.execute("SELECT * FROM aufgabe WHERE id = ?", (aid,)).fetchone()
        return _aufgabe_dict(k, neu)


def letzte_kurzfassung(k: Kern, s: Sitzung, patient_id: str, vor: date) -> dict[str, Any] | None:
    """Kurzfassung der letzten freigegebenen Behandlung VOR diesem Tag (für Tagesplan und Akte)."""
    if not s.hat("arzt", "assistenz"):
        return None
    r = k.conn.execute(
        "SELECT * FROM kurzfassung WHERE patient_id = ? AND datum < ? ORDER BY datum DESC, erstellt_am DESC LIMIT 1",
        (patient_id, vor.isoformat()),
    ).fetchone()
    if r is None:
        return None
    try:
        text = k.ent_stamm("kurzfassung", "text_enc", r["behandlung_id"], r["text_enc"])
    except SchluesselFehlt:
        return None
    behandler = k.conn.execute("SELECT kuerzel FROM benutzer WHERE id = ?", (r["behandler_id"],)).fetchone()
    return {
        "datum": r["datum"],
        "text": text,
        "behandler_kuerzel": behandler["kuerzel"] if behandler else None,
        "behandlung_id": r["behandlung_id"],
    }


def loeschlauf(k: Kern, bericht: dict[str, Any]) -> None:
    """Fristen für Kurzfassungen und erledigte Aufgaben (in der Transaktion des Löschlaufs)."""
    jetzt = k.uhr.jetzt()
    grenze_kf = (
        jetzt.astimezone(WIEN).date() - timedelta(days=k.e.server.frist_kurzfassung_tage)
    ).isoformat()
    n_kf = k.conn.execute("DELETE FROM kurzfassung WHERE datum < ?", (grenze_kf,)).rowcount
    grenze_af = jetzt - timedelta(days=k.e.server.frist_aufgaben_tage)
    alte = [
        r["id"]
        for r in k.conn.execute("SELECT id, erledigt_am FROM aufgabe WHERE status = 'erledigt'").fetchall()
        if aus_iso(r["erledigt_am"]) <= grenze_af
    ]
    for aid in alte:
        k.conn.execute("DELETE FROM aufgabe WHERE id = ?", (aid,))
    bericht["kurzfassungen_geloescht"] = n_kf
    bericht["aufgaben_geloescht"] = len(alte)
