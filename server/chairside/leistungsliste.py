"""Leistungen freigegebener Einträge für die Zentrale (Bereich „Leistungen“).

Chairside schlägt Leistungen nur vor und übergibt sie; die Abrechnung selbst macht die Ordinationssoftware
(Kassenabrechnung nicht nachbauen). Die Liste zeigt keine Zitate und keine Inhalte des Eintrags.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from typing import Any

from chairside.auth import WIEN, Sitzung
from chairside.fehler import Problem, rolle_fehlt
from chairside.kern import Kern
from chairside.zeit import iso

NACH_FREIGABE = ("freigegeben", "uebergabe", "uebergabe_fehler", "uebertragen", "abgeschlossen")


def liste(k: Kern, s: Sitzung, von: date, bis: date) -> list[dict[str, Any]]:
    """Gültige Leistungen (vorgeschlagen, bestätigt, manuell) aller freigegebenen Behandlungen von `von` bis
    einschließlich `bis` (Tag der Freigabe, Wiener Zeit). Gestrichene stehen mit Status dabei."""
    if not s.hat("arzt", "verwaltung"):
        raise rolle_fehlt()
    if bis < von or (bis - von).days > 92:
        raise Problem(422, "zeitraum_ungueltig", "Zeitraum: bis nach von, höchstens 3 Monate")
    a = iso(datetime.combine(von, time(0, 0), tzinfo=WIEN))
    e = iso(datetime.combine(bis + timedelta(days=1), time(0, 0), tzinfo=WIEN))
    zeilen = k.conn.execute(
        "SELECT l.*, b.patient_id, b.behandler_id, f.zeitpunkt AS freigegeben_am FROM leistung_vorschlag l"
        " JOIN behandlung b ON b.id = l.behandlung_id JOIN freigabe f ON f.behandlung_id = b.id"
        f" WHERE b.status IN ({','.join('?' * len(NACH_FREIGABE))}) AND f.zeitpunkt >= ? AND f.zeitpunkt < ?"
        " ORDER BY f.zeitpunkt, l.position",
        (*NACH_FREIGABE, a, e),
    ).fetchall()
    patienten: dict[str, dict[str, Any]] = {}
    kuerzel: dict[str, str] = {}
    aus = []
    for r in zeilen:
        pid = r["patient_id"]
        if pid not in patienten:
            p = k.conn.execute("SELECT * FROM patient WHERE id = ?", (pid,)).fetchone()
            patienten[pid] = {"id": pid, "externe_id": p["externe_id"],
                              "anzeigename": k.ent_stamm("patient", "anzeigename_enc", pid, p["anzeigename_enc"])}  # fmt: skip
        if r["behandler_id"] not in kuerzel:
            b = k.conn.execute("SELECT kuerzel FROM benutzer WHERE id = ?", (r["behandler_id"],)).fetchone()
            kuerzel[r["behandler_id"]] = b["kuerzel"] if b else ""
        aus.append({
            "id": r["id"],
            "behandlung_id": r["behandlung_id"],
            "position": r["position"],
            "anzahl": r["anzahl"],
            "zahn_fdi": r["zahn_fdi"],
            "status": r["status"],
            "regel_id": r["regel_id"],
            "freigegeben_am": r["freigegeben_am"],
            "patient": patienten[pid],
            "behandler_kuerzel": kuerzel[r["behandler_id"]],
        })  # fmt: skip
    return aus
