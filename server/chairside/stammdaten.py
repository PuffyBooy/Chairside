"""Räume, Patient:innen, Einwilligungen, Termine (manueller Kalender).

Namen von Patient:innen und Terminarten sind mit dem Stammdatenschlüssel verschlüsselt. Die Suche
entschlüsselt im Speicher (Plan 5.2); bei einer Praxis mit einigen tausend Patient:innen ist das schnell
genug.
"""

from __future__ import annotations

import json
from datetime import date, datetime, time, timedelta
from typing import Any

from chairside import audit
from chairside.aufgaben import letzte_kurzfassung
from chairside.auth import WIEN, Sitzung
from chairside.db import Transaktion
from chairside.fehler import Problem, nicht_gefunden, rolle_fehlt
from chairside.kern import Kern
from chairside.zeit import aus_iso, iso, ulid

FORMEN = ("ipad_unterschrift", "papier_scan", "ordinationssoftware")


def _rolle(s: Sitzung, *rollen: str) -> None:
    if not s.hat(*rollen):
        raise rolle_fehlt()


# ── Räume ─────────────────────────────────────────────────────────────────
def raum_anlegen(k: Kern, s: Sitzung, name: str) -> dict[str, Any]:
    _rolle(s, "admin")
    rid = ulid(k.uhr)
    with Transaktion(k.conn):
        if k.conn.execute("SELECT 1 FROM raum WHERE name = ?", (name,)).fetchone():
            raise Problem(409, "raum_vorhanden", "Einen Raum mit diesem Namen gibt es schon")
        k.conn.execute("INSERT INTO raum (id, name) VALUES (?, ?)", (rid, name))
        audit.schreibe(k.conn, k.uhr, s.benutzer_id, "raum_angelegt", "raum", rid, geraet_id=s.geraet_id)
    return {"id": rid, "name": name}


def raeume(k: Kern) -> list[dict[str, Any]]:
    return [{"id": r["id"], "name": r["name"], "kanal_belegung": json.loads(r["kanal_belegung"])}
            for r in k.conn.execute("SELECT * FROM raum ORDER BY name")]  # fmt: skip


# ── Patient:innen ─────────────────────────────────────────────────────────
def gueltige_einwilligung(k: Kern, patient_id: str) -> Any:
    for e in k.conn.execute(
        "SELECT * FROM einwilligung WHERE patient_id = ? AND widerrufen_am IS NULL ORDER BY eingeholt_am DESC",
        (patient_id,),
    ):
        text = k.conn.execute(
            "SELECT * FROM einwilligungstext WHERE version = ?", (e["textversion"],)
        ).fetchone()
        neuere_wesentlich = k.conn.execute(
            "SELECT 1 FROM einwilligungstext WHERE gueltig_ab > ? AND wesentlich_geaendert = 1",
            (text["gueltig_ab"],),
        ).fetchone()
        if json.loads(e["umfang"]).get("aufnahme") and not neuere_wesentlich:
            return e
    return None


def _patient_dict(k: Kern, p: Any) -> dict[str, Any]:
    ew = gueltige_einwilligung(k, p["id"])
    gj = k.ent_stamm("patient", "geburtsjahr_enc", p["id"], p["geburtsjahr_enc"])
    return {
        "id": p["id"],
        "externe_id": p["externe_id"],
        "anzeigename": k.ent_stamm("patient", "anzeigename_enc", p["id"], p["anzeigename_enc"]),
        "geburtsjahr": int(gj) if gj else None,
        "einwilligung": {"id": ew["id"], "umfang": json.loads(ew["umfang"])} if ew else None,
    }


def patient_anlegen(
    k: Kern, s: Sitzung, externe_id: str, anzeigename: str, geburtsjahr: int | None
) -> dict[str, Any]:
    _rolle(s, "arzt", "assistenz", "verwaltung")
    pid = ulid(k.uhr)
    with Transaktion(k.conn):
        if k.conn.execute("SELECT 1 FROM patient WHERE externe_id = ?", (externe_id,)).fetchone():
            raise Problem(409, "patient_vorhanden", "Diese externe ID gibt es schon")
        k.conn.execute(
            "INSERT INTO patient (id, externe_id, anzeigename_enc, geburtsjahr_enc, erstellt_am) VALUES (?,?,?,?,?)",
            (pid, externe_id, k.ver_stamm("patient", "anzeigename_enc", pid, anzeigename),
             k.ver_stamm("patient", "geburtsjahr_enc", pid, str(geburtsjahr)) if geburtsjahr else None, k.uhr.iso()),
        )  # fmt: skip
        audit.schreibe(
            k.conn, k.uhr, s.benutzer_id, "patient_angelegt", "patient", pid, geraet_id=s.geraet_id
        )
    return patient(k, s, pid)


def patient(k: Kern, s: Sitzung, pid: str) -> dict[str, Any]:
    _rolle(s, "arzt", "assistenz", "verwaltung")
    p = k.conn.execute("SELECT * FROM patient WHERE id = ?", (pid,)).fetchone()
    if p is None:
        raise nicht_gefunden("Patient:in")
    d = _patient_dict(k, p)
    morgen = k.uhr.jetzt().astimezone(WIEN).date() + timedelta(days=1)
    d["letzte_kurzfassung"] = letzte_kurzfassung(k, s, pid, morgen)
    return d


def patienten_suchen(k: Kern, s: Sitzung, suche: str) -> list[dict[str, Any]]:
    _rolle(s, "arzt", "assistenz", "verwaltung")
    suche = suche.strip().casefold()
    treffer = []
    for p in k.conn.execute("SELECT * FROM patient ORDER BY erstellt_am"):
        d = _patient_dict(k, p)
        if not suche or suche in d["externe_id"].casefold() or suche in (d["anzeigename"] or "").casefold():
            treffer.append(d)
        if len(treffer) >= 50:
            break
    return treffer


# ── Einwilligung (Plan 9.5, 15) ───────────────────────────────────────────
def einwilligung_erfassen(k: Kern, s: Sitzung, patient_id: str, umfang: dict[str, bool], form: str,
                          textversion: str | None = None) -> dict[str, Any]:  # fmt: skip
    _rolle(s, "arzt", "assistenz", "verwaltung")
    if form not in FORMEN:
        raise Problem(422, "form_ungueltig", f"Form muss eine von {', '.join(FORMEN)} sein")
    if "aufnahme" not in umfang:
        raise Problem(422, "umfang_ungueltig", "Umfang muss mindestens 'aufnahme' enthalten")
    if textversion is None:
        z = k.conn.execute(
            "SELECT version FROM einwilligungstext ORDER BY gueltig_ab DESC LIMIT 1"
        ).fetchone()
        textversion = z["version"]
    if not k.conn.execute("SELECT 1 FROM einwilligungstext WHERE version = ?", (textversion,)).fetchone():
        raise nicht_gefunden("Einwilligungstext")
    if not k.conn.execute("SELECT 1 FROM patient WHERE id = ?", (patient_id,)).fetchone():
        raise nicht_gefunden("Patient:in")
    eid = ulid(k.uhr)
    umfang_sauber = {str(x): bool(y) for x, y in umfang.items()}
    with Transaktion(k.conn):
        k.conn.execute(
            "INSERT INTO einwilligung (id, patient_id, textversion, umfang, form, eingeholt_von, eingeholt_am)"
            " VALUES (?,?,?,?,?,?,?)",
            (eid, patient_id, textversion, json.dumps(umfang_sauber), form, s.benutzer_id, k.uhr.iso()),
        )
        audit.schreibe(k.conn, k.uhr, s.benutzer_id, "einwilligung_erteilt", "einwilligung", eid,
                       {"textversion": textversion, "umfang": umfang_sauber, "form": form}, geraet_id=s.geraet_id)  # fmt: skip
    return {
        "id": eid,
        "patient_id": patient_id,
        "textversion": textversion,
        "umfang": umfang_sauber,
        "form": form,
    }


def einwilligung_widerrufen(k: Kern, s: Sitzung, eid: str) -> dict[str, Any]:
    """Stoppt und bricht alle nicht freigegebenen Behandlungen der Person ab, Audio sofort weg."""
    from chairside.behandlung import abbrechen_intern
    from chairside.zustand import VOR_FREIGABE

    _rolle(s, "arzt", "assistenz", "verwaltung")
    with Transaktion(k.conn):
        e = k.conn.execute("SELECT * FROM einwilligung WHERE id = ?", (eid,)).fetchone()
        if e is None:
            raise nicht_gefunden("Einwilligung")
        if e["widerrufen_am"]:
            raise Problem(409, "schon_widerrufen", "Die Einwilligung ist schon widerrufen")
        k.conn.execute("UPDATE einwilligung SET widerrufen_am = ?, widerruf_erfasst_von = ? WHERE id = ?",
                       (k.uhr.iso(), s.benutzer_id, eid))  # fmt: skip
        offen = [r["id"] for r in k.conn.execute(
            f"SELECT id FROM behandlung WHERE patient_id = ? AND status IN ({','.join('?' * len(VOR_FREIGABE))})",
            (e["patient_id"], *VOR_FREIGABE))]  # fmt: skip
        for bid in offen:
            abbrechen_intern(k, bid, s.benutzer_id, "einwilligung_widerrufen", s.geraet_id)
        audit.schreibe(k.conn, k.uhr, s.benutzer_id, "einwilligung_widerrufen", "einwilligung", eid,
                       {"behandlungen": len(offen)}, geraet_id=s.geraet_id)  # fmt: skip
    return {"id": eid, "abgebrochene_behandlungen": offen}


# ── Termine: manueller Kalender (Plan 7.4, Adapter `manuell`) ─────────────
def termin_anlegen(k: Kern, s: Sitzung, patient_id: str, raum_id: str, behandler_id: str, beginn: str,
                   ende: str, titel: str | None) -> dict[str, Any]:  # fmt: skip
    _rolle(s, "arzt", "assistenz", "verwaltung")
    try:
        b, en = aus_iso(beginn), aus_iso(ende)
    except ValueError as exc:
        raise Problem(422, "zeit_ungueltig", "Beginn/Ende als ISO-8601 mit Zeitzone angeben") from exc
    if b.tzinfo is None or en <= b:
        raise Problem(422, "zeit_ungueltig", "Ende muss nach Beginn liegen, Zeiten mit Zeitzone")
    for tabelle, wert, was in (("patient", patient_id, "Patient:in"), ("raum", raum_id, "Raum"),
                               ("benutzer", behandler_id, "Behandler:in")):  # fmt: skip
        if not k.conn.execute(f"SELECT 1 FROM {tabelle} WHERE id = ?", (wert,)).fetchone():
            raise nicht_gefunden(was)
    tid = ulid(k.uhr)
    with Transaktion(k.conn):
        k.conn.execute(
            "INSERT INTO termin (id, externe_id, quelle, patient_id, raum_id, behandler_id, beginn, ende, titel_enc,"
            " synchronisiert_am) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (tid, tid, "manuell", patient_id, raum_id, behandler_id, iso(b), iso(en),
             k.ver_stamm("termin", "titel_enc", tid, titel) if titel else None, k.uhr.iso()),
        )  # fmt: skip
        audit.schreibe(k.conn, k.uhr, s.benutzer_id, "termin_angelegt", "termin", tid, {"quelle": "manuell"},
                       geraet_id=s.geraet_id)  # fmt: skip
        k.ereignis(f"raum:{raum_id}", "tagesplan_geaendert", {"raum_id": raum_id})
    return {"id": tid}


def termin_stornieren(k: Kern, s: Sitzung, tid: str) -> None:
    _rolle(s, "arzt", "assistenz", "verwaltung")
    with Transaktion(k.conn):
        t = k.conn.execute("SELECT * FROM termin WHERE id = ?", (tid,)).fetchone()
        if t is None:
            raise nicht_gefunden("Termin")
        k.conn.execute("UPDATE termin SET storniert = 1 WHERE id = ?", (tid,))
        audit.schreibe(k.conn, k.uhr, s.benutzer_id, "termin_storniert", "termin", tid, geraet_id=s.geraet_id)
        k.ereignis(f"raum:{t['raum_id']}", "tagesplan_geaendert", {"raum_id": t["raum_id"]})


def tagesplan(k: Kern, s: Sitzung, raum_id: str, tag: date) -> list[dict[str, Any]]:
    _rolle(s, "arzt", "assistenz", "verwaltung")
    von = datetime.combine(tag, time(0, 0), tzinfo=WIEN)
    bis = von + timedelta(days=1)
    plan = []
    for t in k.conn.execute(
        "SELECT * FROM termin WHERE raum_id = ? AND beginn >= ? AND beginn < ? AND storniert = 0 ORDER BY beginn",
        (raum_id, iso(von), iso(bis)),
    ):
        p = k.conn.execute("SELECT * FROM patient WHERE id = ?", (t["patient_id"],)).fetchone()
        b = k.conn.execute(
            "SELECT id, status FROM behandlung WHERE termin_id = ? ORDER BY erstellt_am DESC LIMIT 1",
            (t["id"],),
        ).fetchone()
        behandler = k.conn.execute(
            "SELECT kuerzel FROM benutzer WHERE id = ?", (t["behandler_id"],)
        ).fetchone()
        plan.append({
            "termin_id": t["id"],
            "raum_id": t["raum_id"],
            "beginn": t["beginn"],
            "ende": t["ende"],
            "titel": k.ent_stamm("termin", "titel_enc", t["id"], t["titel_enc"]),
            "behandler_id": t["behandler_id"],
            "behandler_kuerzel": behandler["kuerzel"] if behandler else None,
            "patient": _patient_dict(k, p) if p else None,
            "behandlung": {"id": b["id"], "status": b["status"]} if b else None,
            # Was beim letzten Mal war (nur Ärzt:innen und Assistenz, sonst null)
            "letzte_kurzfassung": letzte_kurzfassung(k, s, p["id"], tag) if p else None,
        })  # fmt: skip
    return plan
