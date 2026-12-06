"""Ganzer Durchlauf über die echte API, wie ihn später iPad und Mac machen (Plan 12.2).

`chairside server vorfuehrung` läuft ohne Server im selben Prozess (Fake-Modell, Platzhalterdaten).
Mit `--url` läuft dasselbe gegen einen gestarteten Server.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta
from pathlib import Path
from typing import Any

import httpx

from chairside.auth import WIEN
from chairside.geraetesim import ApiFehler, SimGeraet
from chairside.zeit import Uhr, iso

BEISPIELE = Path(__file__).resolve().parents[2] / "beispiele"
PIN_ARZT = "482916"
PIN_ASSISTENZ = "735104"


def _benutzer(admin: SimGeraet, anzeigename: str, kuerzel: str, rollen: list[str], pin: str) -> str:
    try:
        return str(
            admin.post(
                "/benutzer", {"anzeigename": anzeigename, "kuerzel": kuerzel, "rollen": rollen, "pin": pin}
            )["id"]
        )
    except ApiFehler as fe:
        if fe.code != "kuerzel_vergeben":
            raise
        return next(str(b["id"]) for b in admin.get("/benutzer") if b["kuerzel"] == kuerzel)


def fuehre_durch(
    client: httpx.Client,
    admin_code: str,
    admin_kuerzel: str,
    admin_pin: str,
    sag: Callable[[str], None] = print,
    worker: Callable[[], Any] | None = None,
    uhr: Uhr | None = None,
    transkript: Path = BEISPIELE / "rollenspiel-01.transkript.json",
) -> dict[str, Any]:
    uhr = uhr or Uhr()
    sag("1. Admin koppelt den Mac in der Zentrale und meldet sich mit PIN an")
    mac = SimGeraet(client, "Mac Zentrale")
    mac.koppeln(admin_code)
    mac.anmelden_pin(admin_kuerzel, admin_pin)

    sag("2. Admin legt Raum, Ärztin, Assistenz an und koppelt das iPad in Raum 1")
    raeume = {r["name"]: r["id"] for r in mac.get("/raeume")}
    raum = raeume.get("Raum 1") or mac.post("/raeume", {"name": "Raum 1"})["id"]
    arzt_id = _benutzer(mac, "Dr. Platzhalter A", "DR-A", ["arzt"], PIN_ARZT)
    _benutzer(mac, "Assistenz Platzhalter B", "AS-B", ["assistenz"], PIN_ASSISTENZ)
    code = mac.post("/geraete/kopplungscode", {"typ": "ipad", "name": "iPad Raum 1", "raum_id": raum})["code"]
    ipad = SimGeraet(client, "iPad Raum 1")
    ipad.koppeln(code)
    try:
        mac.get("/behandlungen")
        raise AssertionError("Admin darf keine Behandlungen sehen")
    except ApiFehler as f:
        sag(f"   Admin sieht keine Inhalte: {f.status} {f.code}")
    mac.abmelden()

    sag("3. Ärztin meldet sich am Mac an und richtet Touch ID ein")
    mac.anmelden_pin("DR-A", PIN_ARZT)
    kid = mac.touchid_einrichten(PIN_ARZT)
    mac.anmelden_touchid(kid)

    sag("4. Patient:in (Platzhalter), Einwilligung und Termin im manuellen Kalender")
    nr = uhr.jetzt().strftime("%H%M%S%f")
    p = mac.post(
        "/patienten",
        {"externe_id": f"PLATZHALTER-{nr}", "anzeigename": "Platzhalter Patient:in", "geburtsjahr": 1980},
    )
    mac.post(f"/patienten/{p['id']}/einwilligungen", {"umfang": {"aufnahme": True, "stilbeispiele": False},
                                                       "form": "papier_scan"})  # fmt: skip
    beginn = uhr.jetzt().astimezone(WIEN).replace(second=0, microsecond=0) + timedelta(minutes=5)
    termin = mac.post("/termine", {"patient_id": p["id"], "raum_id": raum, "behandler_id": arzt_id,
                                   "beginn": iso(beginn), "ende": iso(beginn + timedelta(minutes=30)),
                                   "titel": "Kontrolle (Platzhalter)"})  # fmt: skip

    sag("5. Assistenz meldet sich am iPad an, sieht den Tagesplan und startet die Behandlung")
    ipad.anmelden_pin("AS-B", PIN_ASSISTENZ)
    plan = ipad.get(f"/raeume/{raum}/tagesplan", params={"datum": beginn.date().isoformat()})
    sag(
        f"   Tagesplan: {len(plan)} Termin(e), Einwilligung: {'ja' if plan[-1]['patient']['einwilligung'] else 'nein'}"
    )
    b = ipad.post("/behandlungen", {"termin_id": termin["id"]})
    bid = b["id"]
    with open(transkript, "rb") as datei:
        ipad.anfrage("POST", f"/behandlungen/{bid}/aufnahme", files={"datei": ("t.json", datei, "application/json")},
                     data={"art": "transkript"})  # fmt: skip
    sag("   Aufnahme (hier ein Transkript) ist verschlüsselt am Server, Verarbeitung läuft …")

    if worker:
        worker()
    status = mac.warte_auf_status(bid, ("rueckfragen", "bereit", "abgebrochen"))
    sag(f"6. Entwurf fertig, Status: {status}")
    rf = mac.get(f"/behandlungen/{bid}/rueckfragen")
    for r in rf:
        sag(
            f"   Rückfrage {r['typ']} ({r['regel']}): {r['frage']}"
            + (f"  Knöpfe: {r['knoepfe']}" if r["knoepfe"] else "")
        )

    sag("7. Ärztin beantwortet die Rückfragen")
    for r in rf:
        if r["beantwortet"]:
            continue
        if r["typ"] == "zahn_unklar" and r["knoepfe"]:
            antwort = {"art": "vorschlag", "wert": r["knoepfe"][-1]}
        else:
            antwort = {"art": "bestaetigt"}
        mac.post(f"/behandlungen/{bid}/rueckfragen/{r['id']}/antwort", antwort, idempotent=True)
        sag(f"   {r['typ']}: {antwort}")

    entwurf = mac.get(f"/behandlungen/{bid}/entwurf")
    sag(f"   Leistungen (Platzhalter): {[(x['position'], x['zahn_fdi']) for x in entwurf['leistungen']]}")

    sag("8. Freigabe mit Touch ID (Signatur über den Hash des Eintrags)")
    fg = mac.freigeben(bid, kid=kid)
    sag(f"   freigegeben, Hash {fg['eintrag_sha256'][:16]}…")
    text = mac.get(f"/behandlungen/{bid}/kartei-text")["text"]
    sag("   Kartei-Text zum Kopieren:\n" + "\n".join(f"     | {z}" for z in text.splitlines()))

    sag("9. Assistenz bestätigt am iPad „in Ordinationssoftware eingefügt“, Audio wird sofort gelöscht")
    st = ipad.post(f"/behandlungen/{bid}/uebergabe/bestaetigen", idempotent=True)
    sag(f"   Status {st['status']}, Audio gelöscht: {st['audio_geloescht']}")

    mac.abmelden()
    mac.anmelden_pin(admin_kuerzel, admin_pin)
    pruefung = mac.get("/audit/pruefen")
    sag(
        f"10. Audit-Kette: {'in Ordnung' if pruefung['ok'] else pruefung['fehler']}, letzter Hash {pruefung['letzter_hash'][:16]}…"
    )
    return {"behandlung_id": bid, "status": st["status"], "audit_ok": pruefung["ok"], "kartei_text": text}
