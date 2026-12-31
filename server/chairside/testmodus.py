"""Testmodus: ein Befehl für den ersten Lauf der Apps am eigenen Mac.

`chairside server testmodus` richtet einen eigenen Datenordner ein (Standard `../daten/testmodus`), startet den
Server, legt Platzhalter-Testdaten und freie Termine in Raum 1 an und gibt einen Kopplungscode für die Mac-App
als Raum-Mac aus (als JSON, am Mac gleich in der Zwischenablage). Der Server läuft dann im Vordergrund weiter.
Nur Platzhalterdaten, keine echten Patient:innen.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any

from chairside.config import Einstellungen
from chairside.fach import STANDARD
from chairside.kern import Kern

ADMIN = "ADMIN"
ADMIN_PIN = "907153"  # nur Testmodus; steht auch in der Ausgabe
RAUM = "Raum 1"


def datenordner(e: Einstellungen, gewuenscht: str | None) -> Path:
    if gewuenscht:
        return Path(gewuenscht).resolve()
    # Jedes Fach hat seinen eigenen Ordner, damit sich die Testdaten nicht mischen
    name = "testmodus" if e.fach == STANDARD else f"testmodus-{e.fach}"
    return (Path(e.server.daten_ordner).parent / name).resolve()


def kopplungs_json(server: str, code: str, ca_sha256: str) -> str:
    """Inhalt wie der QR-Code (Plan 8.2); die App nimmt ihn im Feld „Server-Adresse“."""
    return json.dumps({"server": server, "code": code, "ca_sha256": ca_sha256}, separators=(",", ":"))


def in_zwischenablage(text: str) -> bool:
    if sys.platform != "darwin" or not shutil.which("pbcopy"):
        return False
    try:
        subprocess.run(["pbcopy"], input=text.encode(), check=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return False
    return True


def testdaten(k: Kern, url: str, ca: Path, termine: int) -> dict[str, Any]:
    """Testdaten über die echte API anlegen (wie `vorfuehrung --nur-termin`)."""
    import httpx

    from chairside.server import notfall_kopplungscode
    from chairside.vorfuehrung import fuehre_durch

    with k.sperre:
        code = notfall_kopplungscode(k, ADMIN)
    with httpx.Client(base_url=url, verify=str(ca), timeout=120, trust_env=False) as c:
        return fuehre_durch(c, code, ADMIN, ADMIN_PIN, sag=lambda t: print(t, file=sys.stderr),
                            nur_termin=True, termine=termine, termin_min=k.e.fachversion.termin_min)  # fmt: skip


def starte(e: Einstellungen, daten: Path, neu: bool, termine: int) -> int:
    from chairside import tls
    from chairside.server import _baue_server, ersteinrichtung, notfall_kopplungscode
    from chairside.weboberflaeche import kopplungslink

    if neu and daten.exists():
        shutil.rmtree(daten)
    k = Kern.oeffne(e, daten)
    erstes_mal = k.conn.execute("SELECT 1 FROM benutzer").fetchone() is None
    if erstes_mal:
        ersteinrichtung(k, ADMIN, ADMIN_PIN)

    server, adresse = _baue_server(e, k, ohne_tls=False, testmodus=True)
    faden = threading.Thread(target=server.run, name="uvicorn", daemon=True)
    faden.start()
    for _ in range(300):
        if server.started or not faden.is_alive():
            break
        time.sleep(0.1)
    if not server.started:
        print(
            f"Server startet nicht. Läuft schon einer auf Port {e.server.port}? (Strg+C dort)",
            file=sys.stderr,
        )
        return 1

    lokal = f"https://localhost:{e.server.port}"
    ca = k.daten / "tls" / "ca.pem"
    fingerabdruck = tls.ca_fingerabdruck(ca)
    try:
        testdaten(k, lokal, ca, termine)
        with k.sperre:
            code = notfall_kopplungscode(k, ADMIN, mac_raum=RAUM)
            pc_code = notfall_kopplungscode(k, ADMIN, pc_raum=RAUM)
    except Exception:
        server.should_exit = True
        faden.join(timeout=10)
        raise

    kopplung = kopplungs_json(lokal, code, fingerabdruck)
    kopiert = in_zwischenablage(kopplung)
    print(
        "\n"
        "══════════ Chairside Testmodus ══════════\n"
        f"Fach:         {e.fachversion.name}\n"
        f"Datenordner:  {k.daten}\n"
        f"Server:       {adresse} (hier am Mac: {lokal})\n"
        "\n"
        "Mac-App koppeln (nur beim ersten Mal oder nach --neu):\n"
        + (
            "  Das Kopplungs-JSON ist in der Zwischenablage. In der App ins Feld „Server-Adresse“ einfügen (⌘V),\n"
            "  dann „Koppeln“.\n"
            if kopiert
            else "  Diese Zeile ins Feld „Server-Adresse“ der App einfügen, dann „Koppeln“:\n"
        )
        + f"  {kopplung}\n"
        f"  (gilt {e.server.kopplungscode_min} min; neuer Code: Testmodus neu starten)\n"
        "\n"
        "Raum-PC im Browser (Chrome oder Edge; die Zertifikatswarnung hier am eigenen Rechner bestätigen):\n"
        f"  {kopplungslink(lokal, pc_code)}\n"
        "\n"
        "Anmelden:     Dr. Platzhalter A (DR-A), PIN 482916\n"
        "              Assistenz Platzhalter B (AS-B), PIN 735104\n"
        f"              Admin ({ADMIN}), PIN {ADMIN_PIN}\n"
        f"Aufnehmen:    Seitenleiste „Behandlungsraum“, einen freien Termin in {RAUM} anklicken, „Aufnahme starten“.\n"
        "              Jeder Neustart des Testmodus legt neue freie Termine an.\n"
        "Ohne Mikro:   „Kalender“, Termin anklicken, „Beispielgespräch einspielen“ (Rollenspiel statt Aufnahme).\n"
        "In der App:   als ADMIN Räume, Personen und Geräte (iPad: „Gerät koppeln“, QR/Text);\n"
        "              als DR-A oder AS-B Patient:innen, Einwilligung und Termine. Kein Terminal nötig.\n"
        "Beenden:      Strg+C\n"
        "═════════════════════════════════════════\n",
        file=sys.stderr,
    )
    try:
        while faden.is_alive():
            faden.join(timeout=0.5)
    except KeyboardInterrupt:
        server.should_exit = True
        faden.join(timeout=10)
    return 0
