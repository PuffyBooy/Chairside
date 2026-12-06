"""Worker (Plan 2.1): arbeitet die Job-Warteschlange ab und startet stündlich den Löschlauf.

In Phase 2 läuft er als Thread im API-Prozess (`[server] worker_eingebaut = true`) oder eigenständig
mit `chairside server worker`. Auf dem Server wird er ein eigener launchd-Dienst.
"""

from __future__ import annotations

import json
import logging
import os
import threading
from datetime import datetime

from chairside import behandlung, jobs
from chairside.kern import Kern
from chairside.loeschung import loeschlauf

log = logging.getLogger(__name__)


class Worker:
    def __init__(self, k: Kern, name: str | None = None) -> None:
        self.k = k
        self.name = name or f"worker-{os.getpid()}"
        self.stopp = threading.Event()
        self._letzter_loeschlauf: datetime | None = None

    def ein_schritt(self) -> bool:
        """Bearbeitet höchstens einen Job. True, wenn etwas zu tun war."""
        k = self.k
        jetzt = k.uhr.jetzt()
        if self._letzter_loeschlauf is None or (jetzt - self._letzter_loeschlauf).total_seconds() >= 3600:
            self._letzter_loeschlauf = jetzt
            bericht = loeschlauf(k)
            log.info(
                "loeschlauf",
                extra={"anzahl": len(bericht["audio_geloescht"]) + len(bericht["inhalte_geloescht"])},
            )
        job = jobs.hole(k.conn, k.uhr, "worker", self.name)
        if job is None:
            return False
        nutzlast = json.loads(job["nutzlast"])
        try:
            if job["typ"] == "verarbeiten":
                behandlung.verarbeite(k, nutzlast["behandlung_id"], nutzlast["art"])
            else:
                raise RuntimeError(f"unbekannter Jobtyp {job['typ']}")
        except Exception as exc:  # noqa: BLE001 – jeder Fehler wird gezählt, nie still verschluckt
            if k.conn.in_transaction:
                k.conn.execute("ROLLBACK")
            # nur Typ, keine Inhalte (Plan 10.2)
            status = jobs.fehlgeschlagen(k.conn, k.uhr, job, type(exc).__name__)
            log.warning(
                "job_fehler", extra={"job_id": job["id"], "fehler_code": type(exc).__name__, "status": status}
            )
            return True
        jobs.erledigt(k.conn, job["id"])
        return True

    def bis_leer(self, max_schritte: int = 100) -> int:
        n = 0
        while n < max_schritte and self.ein_schritt():
            n += 1
        return n

    def laufe(self) -> None:
        while not self.stopp.is_set():
            try:
                if not self.ein_schritt():
                    self.stopp.wait(self.k.e.server.worker_takt_s)
            except Exception:  # noqa: BLE001
                log.exception("worker_schleife")
                self.stopp.wait(5)

    def starte_thread(self) -> threading.Thread:
        t = threading.Thread(target=self.laufe, name=self.name, daemon=True)
        t.start()
        return t
