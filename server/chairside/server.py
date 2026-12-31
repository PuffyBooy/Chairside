"""Server einrichten und starten (Phase 2). Aufruf über `uv run chairside server …`."""

from __future__ import annotations

import argparse
import contextlib
import getpass
import json
import socket
import sys
import tempfile
from pathlib import Path
from typing import Any

from chairside import audit, auth
from chairside.config import Einstellungen, lade_einstellungen
from chairside.db import Transaktion
from chairside.kern import Kern


def ersteinrichtung(k: Kern, kuerzel: str, pin: str, anzeigename: str = "Admin") -> str:
    """Legt den ersten Admin an und gibt einen Kopplungscode für den ersten Mac zurück."""
    with Transaktion(k.conn):
        if k.conn.execute("SELECT 1 FROM benutzer").fetchone():
            raise RuntimeError("Es gibt schon Benutzer. Neue Codes erzeugt der Admin in der Zentrale.")
        k.conn.execute(
            "INSERT OR IGNORE INTO praxis (id, name) VALUES ('praxis', ?)", (k.e.server.praxis_name,)
        )
        bid = auth.lege_benutzer_an(
            k.conn, k.uhr, k.e.server, anzeigename, kuerzel, ["admin"], pin, "system:init"
        )
        code, _ = auth.erzeuge_kopplungscode(k.conn, k.uhr, k.e.server, "mac", None, "Mac Zentrale", bid)
        audit.schreibe(k.conn, k.uhr, "system:init", "system_eingerichtet", "praxis", "praxis")
    return code


def notfall_kopplungscode(
    k: Kern,
    kuerzel: str,
    ipad_raum: str | None = None,
    mac_raum: str | None = None,
    pc_raum: str | None = None,
) -> str:
    """Neuer Mac-Kopplungscode für einen Admin, falls kein gekoppeltes Gerät mehr da ist.
    Mit `ipad_raum` bzw. `mac_raum` (Raumname) ein Code für ein Raumgerät (iPad oder iMac im Behandlungsraum),
    z. B. zum Ausprobieren der App. `pc_raum`: Windows-PC mit der Oberfläche im Browser; für den Server zählt er
    wie ein Raum-Mac (Gerätetyp `mac` mit Raum)."""
    with Transaktion(k.conn):
        b = k.conn.execute("SELECT * FROM benutzer WHERE kuerzel = ? AND aktiv = 1", (kuerzel,)).fetchone()
        if b is None or "admin" not in json.loads(b["rollen"]):
            raise RuntimeError(f"Kein aktiver Admin mit Kürzel {kuerzel}")
        raumname = ipad_raum or mac_raum or pc_raum
        if raumname:
            r = k.conn.execute("SELECT id FROM raum WHERE name = ?", (raumname,)).fetchone()
            if r is None:
                raise RuntimeError(f"Kein Raum mit Namen {raumname}")
            typ = "ipad" if ipad_raum else "mac"
            name = f"{'iPad' if ipad_raum else 'iMac' if mac_raum else 'PC'} {raumname}"
            code, _ = auth.erzeuge_kopplungscode(k.conn, k.uhr, k.e.server, typ, r["id"], name, b["id"])
        else:
            code, _ = auth.erzeuge_kopplungscode(
                k.conn, k.uhr, k.e.server, "mac", None, "Mac Zentrale", b["id"]
            )
        audit.schreibe(k.conn, k.uhr, "system:cli", "kopplungscode_notfall", "benutzer", b["id"])
    return code


def _pin(args: argparse.Namespace, frage: str) -> str:
    if args.pin:
        return str(args.pin)
    pin = getpass.getpass(frage)
    if pin != getpass.getpass("PIN wiederholen: "):
        raise ValueError("PINs stimmen nicht überein")
    return pin


def _hostnamen() -> list[str]:
    namen = ["localhost", "127.0.0.1"]
    host = socket.gethostname()
    for n in (host, host if host.endswith(".local") else f"{host}.local"):
        if n not in namen:
            namen.append(n)
    with contextlib.suppress(OSError):
        namen.append(socket.gethostbyname(host))
    return list(dict.fromkeys(namen))


def befehl(args: argparse.Namespace) -> int:
    e = lade_einstellungen(args.config, getattr(args, "fach", None))
    daten = Path(args.daten).resolve() if getattr(args, "daten", None) else None
    was = args.was

    if was == "vorfuehrung":
        return _vorfuehrung(args, e)

    if was == "testmodus":
        from chairside import testmodus

        return testmodus.starte(
            e, testmodus.datenordner(e, getattr(args, "daten", None)), args.neu, args.termine
        )

    if was == "openapi":
        from chairside.api import erzeuge_app

        with tempfile.TemporaryDirectory() as tmp:
            k = Kern.oeffne(e, Path(tmp))
            schema = erzeuge_app(k).openapi()
        text = json.dumps(schema, ensure_ascii=False, indent=2) + "\n"
        if args.aus:
            Path(args.aus).write_text(text, encoding="utf-8")
            print(f"Geschrieben: {args.aus}")
        else:
            print(text)
        return 0

    k = Kern.oeffne(e, daten)
    tls_ordner = k.daten / "tls"

    if was == "init":
        from chairside import tls

        pin = _pin(args, f"PIN für Admin {args.kuerzel} ({e.server.pin_laenge} Ziffern): ")
        code = ersteinrichtung(k, args.kuerzel, pin)
        if not (tls_ordner / "server.pem").exists():
            tls.erzeuge(tls_ordner, _hostnamen())
        print(f"Datenordner: {k.daten}")
        print("Hauptschlüssel: hauptschluessel.bin (Kopie offline sichern, z. B. USB-Stick im Tresor)")
        print(f"Fingerabdruck Praxis-CA: {tls.ca_fingerabdruck(tls_ordner / 'ca.pem')}")
        print(f"\nKopplungscode für den ersten Mac (gilt {e.server.kopplungscode_min} min): {code}")
        return 0

    if was == "zertifikat":
        from chairside import tls

        namen = args.namen.split(",") if args.namen else _hostnamen()
        pfade = tls.erzeuge(tls_ordner, namen)
        print(f"Server-Zertifikat für {', '.join(namen)}: {pfade['zertifikat']}")
        print(f"Fingerabdruck Praxis-CA: {tls.ca_fingerabdruck(pfade['ca'])}")
        return 0

    if was == "kopplungscode":
        from chairside import tls

        code = notfall_kopplungscode(k, args.kuerzel, args.ipad_raum, args.mac_raum, args.pc_raum)
        print(f"Kopplungscode: {code}")
        if args.pc_raum:
            from chairside.weboberflaeche import kopplungslink

            print(f"Am PC öffnen:  {kopplungslink(f'https://{socket.gethostname()}:{e.server.port}', code)}")
        if (tls_ordner / "ca.pem").exists():
            print(f"Fingerabdruck Praxis-CA: {tls.ca_fingerabdruck(tls_ordner / 'ca.pem')}")
        return 0

    if was == "loeschen":
        from chairside.loeschung import loeschlauf

        bericht = loeschlauf(k)
        print(json.dumps(bericht, ensure_ascii=False, indent=2))
        return 0

    if was == "audit":
        fehler = audit.pruefe_kette(k.conn)
        for f in fehler:
            print(f"FEHLER {f}")
        print(
            f"Audit-Kette {'in Ordnung' if not fehler else 'GEBROCHEN'}, letzter Hash {audit.letzter_hash(k.conn)}"
        )
        return 1 if fehler else 0

    if was == "worker":
        from chairside.logfilter import richte_ein
        from chairside.worker import Worker

        richte_ein()
        print("Worker läuft (Strg+C beendet) …", file=sys.stderr)
        with contextlib.suppress(KeyboardInterrupt):
            Worker(k).laufe()
        return 0

    if was == "asr":
        from chairside.asr_live import AsrLive
        from chairside.logfilter import richte_ein

        richte_ein()
        print("asr-Prozess läuft (Strg+C beendet) …", file=sys.stderr)
        with contextlib.suppress(KeyboardInterrupt):
            AsrLive(k).laufe()
        return 0

    if was == "start":
        return _start(args, e, k)
    raise ValueError(f"unbekannt: {was}")


def _baue_server(e: Einstellungen, k: Kern, ohne_tls: bool, testmodus: bool = False) -> tuple[Any, str]:
    """uvicorn-Server mit App, eingebautem Worker und ASR; gestartet wird er vom Aufrufer."""
    import uvicorn

    from chairside import tls
    from chairside.api import erzeuge_app
    from chairside.logfilter import richte_ein
    from chairside.worker import Worker

    tls_ordner = k.daten / "tls"
    if not ohne_tls and not (tls_ordner / "server.pem").exists():
        tls.erzeuge(tls_ordner, _hostnamen())
    fingerabdruck = None if ohne_tls else tls.ca_fingerabdruck(tls_ordner / "ca.pem")
    schema = "http" if ohne_tls else "https"
    adresse = f"{schema}://{socket.gethostname()}:{e.server.port}"
    app = erzeuge_app(k, fingerabdruck, adresse, testmodus=testmodus)
    if e.server.worker_eingebaut:
        Worker(k.zweitverbindung(), "worker-eingebaut").starte_thread()
    if e.server.asr_eingebaut:
        from chairside.asr_live import AsrLive

        AsrLive(k.zweitverbindung()).starte_thread()
    richte_ein()
    konfig = uvicorn.Config(
        app,
        host="127.0.0.1" if ohne_tls else e.server.host,
        port=e.server.port,
        ssl_certfile=None if ohne_tls else str(tls_ordner / "server.pem"),
        ssl_keyfile=None if ohne_tls else str(tls_ordner / "server.key"),
        log_config=None,
        access_log=False,  # Pfade enthalten IDs; Zugriffe stehen im Audit
    )
    return uvicorn.Server(konfig), adresse


def _start(args: argparse.Namespace, e: Einstellungen, k: Kern) -> int:
    server, adresse = _baue_server(e, k, args.ohne_tls)
    print(f"Chairside-Server auf {adresse} (API-Doku: {adresse}/docs)", file=sys.stderr)
    if args.ohne_tls:
        print("WARNUNG: ohne TLS. Nur zum Entwickeln auf diesem Rechner (127.0.0.1)!", file=sys.stderr)
    server.run()
    return 0


def _vorfuehrung(args: argparse.Namespace, e: Einstellungen) -> int:
    import httpx

    from chairside.vorfuehrung import fuehre_durch

    if args.url:
        if not (args.code and args.kuerzel):
            raise ValueError("Mit --url bitte --code (Kopplungscode) und --kuerzel des Admins angeben")
        pin = _pin(args, f"PIN von {args.kuerzel}: ")
        ca = Path(args.daten or e.server.daten_ordner) / "tls" / "ca.pem"
        wav = Path(args.wav) if args.wav else None

        def ws_fabrik(pfad: str) -> Any:
            import ssl

            from chairside.geraetesim import WebsocketsAdapter

            kontext = None
            if args.url.startswith("https"):
                kontext = ssl.create_default_context(cafile=str(ca) if ca.exists() else None)
            basis = args.url.replace("https://", "wss://").replace("http://", "ws://").rstrip("/")
            return WebsocketsAdapter(basis + pfad, kontext)

        with httpx.Client(base_url=args.url, verify=str(ca) if ca.exists() and args.url.startswith("https") else True,
                          timeout=600, trust_env=False) as c:  # fmt: skip
            fuehre_durch(
                c,
                args.code,
                args.kuerzel,
                pin,
                wav=wav,
                ws_fabrik=ws_fabrik,
                offen_lassen=args.offen_lassen,
                nur_termin=args.nur_termin,
            )
        return 0

    from fastapi.testclient import TestClient

    from chairside.api import erzeuge_app
    from chairside.asr_live import AsrLive
    from chairside.extraktion.llm import FakeLlm, erzeuge_llm
    from chairside.vorfuehrung import BEISPIELE
    from chairside.worker import Worker

    beispiel = e.fachversion.beispiel
    antwort = BEISPIELE / f"{beispiel}.modellantwort.json"
    llm_fabrik = (lambda: erzeuge_llm(e.llm)) if args.echtes_modell else (lambda: FakeLlm(str(antwort)))
    e.server.pin_argon_speicher_kib = 8192  # Vorführung: schneller, gleiche Logik
    with tempfile.TemporaryDirectory() as tmp:
        k = Kern.oeffne(e, Path(tmp), llm_fabrik=llm_fabrik)
        code = ersteinrichtung(k, "ADMIN", "907153")
        w = Worker(k.zweitverbindung())
        asr = AsrLive(k.zweitverbindung())
        print("Vorführung mit Platzhalterdaten in einem Wegwerf-Ordner"
              + (" (echtes Sprachmodell)" if args.echtes_modell else " (Fake-Modell, absichtlich fehlerhafte Antwort)"))  # fmt: skip
        with TestClient(erzeuge_app(k)) as c:
            fuehre_durch(c, code, "ADMIN", "907153", worker=w.bis_leer,
                         wav=Path(args.wav) if args.wav else None, ws_fabrik=c.websocket_connect,
                         asr_schritt=asr.bis_fertig, transkript=BEISPIELE / f"{beispiel}.transkript.json")  # fmt: skip
    return 0


def baue_parser(sub: argparse._SubParsersAction) -> None:  # type: ignore[type-arg]
    s = sub.add_parser("server", help="Phase 2: Zentralserver einrichten, starten, prüfen")
    s.add_argument("--daten", help="Datenordner (Standard: [server] daten_ordner, ../daten/server)")
    w = s.add_subparsers(dest="was", required=True)
    x = w.add_parser("init", help="Datenbank, Hauptschlüssel, Zertifikat und ersten Admin anlegen")
    x.add_argument("--kuerzel", default="ADMIN")
    x.add_argument("--pin", help="nur für Skripte; sonst wird gefragt")
    x = w.add_parser("start", help="API (und eingebauten Worker) starten")
    x.add_argument("--ohne-tls", action="store_true", help="nur lokal zum Entwickeln, bindet an 127.0.0.1")
    x = w.add_parser(
        "testmodus",
        help="alles in einem: Server, Testdaten, freie Termine, Kopplungscode (eigener Ordner ../daten/testmodus)",
    )
    x.add_argument("--neu", action="store_true", help="Testmodus-Ordner vorher löschen (App neu koppeln)")
    x.add_argument("--termine", type=int, default=4, help="Anzahl freier Termine ab jetzt (Standard 4)")
    w.add_parser("worker", help="Worker als eigenen Prozess starten")
    w.add_parser("asr", help="Live-Spracherkennung als eigenen Prozess starten")
    x = w.add_parser("zertifikat", help="Server-Zertifikat neu ausstellen")
    x.add_argument("--namen", help="Hostnamen/IPs, mit Komma getrennt")
    x = w.add_parser("kopplungscode", help="Notfall: neuer Kopplungscode für einen Admin-Mac (oder ein iPad)")
    x.add_argument("--kuerzel", required=True)
    g = x.add_mutually_exclusive_group()
    g.add_argument("--ipad-raum", help="Code für ein iPad in diesem Raum (Raumname, z. B. 'Raum 1')")
    g.add_argument("--mac-raum", help="Code für einen iMac in diesem Raum (statt iPad)")
    g.add_argument("--pc-raum", help="Code und Link für einen Windows-PC in diesem Raum (Browser)")
    w.add_parser("loeschen", help="Löschlauf jetzt ausführen und Bericht zeigen")
    w.add_parser("audit", help="Audit-Kette nachrechnen")
    x = w.add_parser("openapi", help="OpenAPI-Beschreibung ausgeben (Vertrag für die Apps)")
    x.add_argument("--aus", help="Datei")
    x = w.add_parser("vorfuehrung", help="ganzer Durchlauf über die API mit Platzhalterdaten")
    x.add_argument("--echtes-modell", action="store_true", help="konfiguriertes Sprachmodell statt Fake")
    x.add_argument("--url", help="gegen laufenden Server, z. B. https://localhost:8443")
    x.add_argument("--wav", help="Aufnahme (WAV, 2 Kanäle) live über den WebSocket streamen statt Transkript")
    x.add_argument("--code", help="Kopplungscode für den Admin-Mac (mit --url)")
    x.add_argument("--kuerzel", help="Admin-Kürzel (mit --url)")
    x.add_argument("--pin", help="Admin-PIN (mit --url; sonst wird gefragt)")
    x.add_argument(
        "--offen-lassen",
        action="store_true",
        help="nach dem Entwurf aufhören (Rückfragen und Freigabe in der App)",
    )
    x.add_argument(
        "--nur-termin",
        action="store_true",
        help="nur Testdaten und einen Termin ab jetzt anlegen (für eine Aufnahme in der App, mit --url)",
    )
    s.set_defaults(f=befehl)
