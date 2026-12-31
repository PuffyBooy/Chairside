"""Echter Server mit TLS und freigegebenen Platzhalter-Einträgen für die Tests in windows/Tests.

    uv run python -m tests.windows_testserver ORDNER [ANZAHL]

Legt ORDNER/kopplung-0.json … an (je ein Kopplungstext und ein Eintrag) und läuft, bis man ihn beendet.
"""

from __future__ import annotations

import sys
import threading
import time
from pathlib import Path

import httpx

from chairside import tls
from chairside.extraktion.llm import FakeLlm
from chairside.geraetesim import SimGeraet
from chairside.kern import Kern
from chairside.server import _baue_server, ersteinrichtung, notfall_kopplungscode
from chairside.testmodus import kopplungs_json
from chairside.vorfuehrung import PIN_ARZT, fuehre_durch
from tests.server_hilfen import ADMIN_PIN, BEISPIELE, einst_fuer_tests


def main(ordner: Path, anzahl: int) -> None:
    ordner.mkdir(parents=True, exist_ok=True)
    e = einst_fuer_tests()
    e.server.port = 18443
    antwort = str(BEISPIELE / "rollenspiel-01.modellantwort.json")
    k = Kern.oeffne(e, ordner / "daten", llm_fabrik=lambda: FakeLlm(antwort))
    ersteinrichtung(k, "ADMIN", ADMIN_PIN)
    server, _ = _baue_server(e, k, ohne_tls=False)
    faden = threading.Thread(target=server.run, daemon=True)
    faden.start()
    while not server.started:
        if not faden.is_alive():
            raise SystemExit("Server startet nicht")
        time.sleep(0.05)

    url = f"https://localhost:{e.server.port}"
    ca = k.daten / "tls" / "ca.pem"

    def code() -> str:
        with k.sperre:
            return notfall_kopplungscode(k, "ADMIN")

    with httpx.Client(base_url=url, verify=str(ca), timeout=60, trust_env=False) as c:
        for i in range(anzahl):
            bid = str(fuehre_durch(c, code(), "ADMIN", ADMIN_PIN, offen_lassen=True, sag=lambda _: None,
                                   transkript=BEISPIELE / "rollenspiel-01.transkript.json")["behandlung_id"])  # fmt: skip
            mac = SimGeraet(c)
            mac.koppeln(code())
            mac.anmelden_pin("DR-A", PIN_ARZT)
            for r in mac.get(f"/behandlungen/{bid}/rueckfragen"):
                if not r["beantwortet"]:
                    mac.post(f"/behandlungen/{bid}/rueckfragen/{r['id']}/antwort", {"art": "bestaetigt"}, idempotent=True)  # fmt: skip
            mac.freigeben(bid, pin=PIN_ARZT)
            text = kopplungs_json(url, code(), tls.ca_fingerabdruck(ca))
            (ordner / f"kopplung-{i}.json").write_text(text, encoding="utf-8")
    (ordner / "bereit").touch()
    faden.join()


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve(), int(sys.argv[2]) if len(sys.argv) > 2 else 1)
