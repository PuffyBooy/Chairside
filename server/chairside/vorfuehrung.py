"""Ganzer Durchlauf über die echte API, wie ihn später iPad und Mac machen (Plan 12.2).

`chairside server vorfuehrung` läuft ohne Server im selben Prozess (Fake-Modell, Platzhalterdaten).
Mit `--url` läuft dasselbe gegen einen gestarteten Server. Mit `--wav` wird statt des Transkripts eine
Aufnahme live über den WebSocket gestreamt (wie später das iPad) und während der Aufnahme transkribiert.
"""

from __future__ import annotations

from collections.abc import Callable
from contextlib import AbstractContextManager
from datetime import timedelta
from pathlib import Path
from typing import Any

import httpx

from chairside.auth import WIEN
from chairside.geraetesim import ApiFehler, SimAufnahme, SimGeraet
from chairside.zeit import Uhr, iso

BEISPIELE = Path(__file__).resolve().parents[2] / "beispiele"
PIN_ARZT = "482916"
PIN_ASSISTENZ = "735104"
# Welcher Antwortknopf in der Vorführung gedrückt wird (passend zu den Beispielgesprächen)
VORFUEHR_KNOPF = {"zahn_unklar": -1, "seite_unklar": 0, "diagnose_unklar": 1, "wert_unklar": 0}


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
    wav: Path | None = None,
    ws_fabrik: Callable[[str], AbstractContextManager[Any]] | None = None,
    asr_schritt: Callable[[], Any] | None = None,
    offen_lassen: bool = False,
    nur_termin: bool = False,
    termine: int = 1,
    termin_min: int = 20,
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
    beginn = uhr.jetzt().astimezone(WIEN).replace(second=0, microsecond=0)
    if not nur_termin:
        beginn += timedelta(minutes=5)
    termin = mac.post("/termine", {"patient_id": p["id"], "raum_id": raum, "behandler_id": arzt_id,
                                   "beginn": iso(beginn), "ende": iso(beginn + timedelta(minutes=min(30, termin_min + 10))),
                                   "titel": "Kontrolle (Platzhalter)"})  # fmt: skip
    if nur_termin:
        # Für eigene Aufnahmen in der App: freie Termine ab jetzt, alle `termin_min` Minuten, noch ohne Behandlung
        ids = [termin["id"]]
        for i in range(1, termine):
            weiterer = beginn + timedelta(minutes=termin_min * i)
            ids.append(mac.post("/termine", {"patient_id": p["id"], "raum_id": raum, "behandler_id": arzt_id,
                                             "beginn": iso(weiterer), "ende": iso(weiterer + timedelta(minutes=termin_min)),
                                             "titel": "Kontrolle (Platzhalter)"})["id"])  # fmt: skip
        sag(f"   {len(ids)} freie(r) Termin(e) in Raum 1 ab {beginn:%H:%M}, bereit für die Aufnahme")
        mac.abmelden()
        return {"termin_id": ids[0], "termin_ids": ids, "raum_id": raum}

    sag("5. Assistenz meldet sich am iPad an, sieht den Tagesplan und startet die Behandlung")
    ipad.anmelden_pin("AS-B", PIN_ASSISTENZ)
    plan = ipad.get(f"/raeume/{raum}/tagesplan", params={"datum": beginn.date().isoformat()})
    sag(
        f"   Tagesplan: {len(plan)} Termin(e), Einwilligung: {'ja' if plan[-1]['patient']['einwilligung'] else 'nein'}"
    )
    b = ipad.post("/behandlungen", {"termin_id": termin["id"]})
    bid = b["id"]
    if wav is not None:
        if ws_fabrik is None:
            raise ValueError("Live-Aufnahme braucht eine WebSocket-Verbindung")
        _live_streamen(ipad, bid, str(b["aufnahme_token"]), wav, ws_fabrik, asr_schritt, sag)
    else:
        with open(transkript, "rb") as datei:
            ipad.anfrage("POST", f"/behandlungen/{bid}/aufnahme",
                         files={"datei": ("t.json", datei, "application/json")}, data={"art": "transkript"})  # fmt: skip
        sag("   Aufnahme (hier ein Transkript) ist verschlüsselt am Server, Verarbeitung läuft …")
    if asr_schritt:
        asr_schritt()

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

    if offen_lassen:
        sag("   Eintrag bleibt offen: Rückfragen und Freigabe jetzt in der Mac-App (als DR-A)")
        mac.abmelden()
        ipad.abmelden()
        return {"behandlung_id": bid, "status": status}

    sag("7. Ärztin beantwortet die Rückfragen")
    for r in rf:
        if r["beantwortet"]:
            continue
        if r["typ"] in VORFUEHR_KNOPF and r["knoepfe"]:
            antwort = {"art": "vorschlag", "wert": r["knoepfe"][VORFUEHR_KNOPF[r["typ"]]]}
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
    if entwurf["inhalt"].get("fach") == "urologie":
        brief = mac.get(f"/behandlungen/{bid}/arztbrief")["text"]
        sag("   Arztbrief-Entwurf:\n" + "\n".join(f"     | {z}" for z in brief.splitlines()))
    aufgaben = ipad.get("/aufgaben")
    sag(f"   Aufgaben für die Assistenz (ohne Zitate): {len(aufgaben)}")
    for x in aufgaben:
        vorschlag = f", Vorschlag {x['termin_von']} bis {x['termin_bis']}" if x["termin_von"] else ""
        sag(f"     ☐ {x['art']}: {x['text']}" + (f" ({x['frist']}{vorschlag})" if x["frist"] else ""))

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


def _live_streamen(
    ipad: SimGeraet,
    bid: str,
    token: str,
    wav: Path,
    ws_fabrik: Callable[[str], AbstractContextManager[Any]],
    asr_schritt: Callable[[], Any] | None,
    sag: Callable[[str], None],
) -> None:
    """Streamt die Datei in 1-s-Blöcken (so schnell es geht, nicht in Echtzeit) und zeigt den Fortschritt."""
    import numpy as np

    from chairside.audio import lade_audio

    audio = lade_audio(wav, hochpass_hz=0)
    pcm = (np.clip(audio.kanaele, -1, 1) * 32767).astype("<i2").tobytes()
    sim = SimAufnahme(pcm)
    n = len(sim.bloecke)
    sag(f"   Live-Aufnahme: {wav.name}, {n} s, wird in 1-s-Blöcken gestreamt")
    with ws_fabrik(f"/ws/aufnahme/{bid}?aufnahme_token={token}") as verbindung:
        sim.verbinden(verbindung)
        for von in range(0, n, 30):
            sim.sende(list(range(von, min(von + 30, n))))
            sim.abgleichen()
            if asr_schritt:
                asr_schritt()
            st = ipad.get(f"/behandlungen/{bid}")
            pegel = [m for m in sim.nachrichten if m["typ"] == "pegel"]
            letzter = pegel[-1] if pegel else {}
            sag(f"   {st['aufgenommen_s']:.0f} s aufgenommen, {st['transkribiert_s']:.0f} s transkribiert, "
                f"Pegel L {letzter.get('L', 0):.0f} / R {letzter.get('R', 0):.0f} dBFS")  # fmt: skip
        sim.stoppen()
    sag(
        "   gestoppt, alle Blöcke bestätigt"
        if not sim.unbestaetigt
        else f"   unbestätigt: {sorted(sim.unbestaetigt)}"
    )
