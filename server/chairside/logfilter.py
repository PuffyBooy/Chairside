"""Technische Logs mit Allowlist (Plan 10.2): Nur bekannte Felder kommen ins Log, Exceptions ohne
Argumente. Grund: Der häufigste Datenschutzunfall ist ein `log.debug(text)` beim Fehlersuchen."""

from __future__ import annotations

import json
import logging
from typing import Any

ERLAUBT = frozenset(
    {"behandlung_id", "job_id", "dauer_ms", "fehler_code", "modell", "status", "anzahl", "methode", "pfad",
     "status_code", "prozess"}
)  # fmt: skip
_STANDARD = frozenset(logging.LogRecord("", 0, "", 0, "", (), None).__dict__) | {
    "message",
    "asctime",
    "taskName",
}


class JsonAllowlistFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        daten: dict[str, Any] = {
            "zeit": self.formatTime(record, "%Y-%m-%dT%H:%M:%S"),
            "stufe": record.levelname,
            "quelle": record.name,
            # Nur die Meldungsvorlage, nie die eingesetzten Argumente
            "meldung": str(record.msg) if isinstance(record.msg, str) else type(record.msg).__name__,
        }
        for k, v in record.__dict__.items():
            if k in _STANDARD:
                continue
            daten[k] = (
                v if k in ERLAUBT and isinstance(v, (int, float, str, bool, type(None))) else "<entfernt>"
            )
        if record.exc_info and record.exc_info[0] is not None:
            tb = record.exc_info[2]
            while tb is not None and tb.tb_next is not None:
                tb = tb.tb_next
            daten["fehler"] = {
                "typ": record.exc_info[0].__name__,
                "datei": tb.tb_frame.f_code.co_filename.rsplit("/", 1)[-1] if tb else None,
                "zeile": tb.tb_lineno if tb else None,
            }
        return json.dumps(daten, ensure_ascii=False)


def richte_ein(datei: str | None = None, stufe: int = logging.INFO) -> None:
    handler: logging.Handler = (
        logging.FileHandler(datei, encoding="utf-8") if datei else logging.StreamHandler()
    )
    handler.setFormatter(JsonAllowlistFormatter())
    wurzel = logging.getLogger()
    wurzel.handlers = [handler]
    wurzel.setLevel(stufe)
