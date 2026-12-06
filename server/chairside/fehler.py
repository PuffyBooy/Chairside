"""Fachliche Fehler mit festem Code (Plan 5.1). Die API macht daraus `application/problem+json`;
die Apps zeigen pro Code einen festen deutschen Text. Meldungen enthalten nie Gesprächsinhalte."""

from __future__ import annotations


class Problem(Exception):
    def __init__(self, status: int, code: str, titel: str, **extra: object) -> None:
        super().__init__(f"{code}: {titel}")
        self.status = status
        self.code = code
        self.titel = titel
        self.extra = extra


def nicht_gefunden(was: str) -> Problem:
    return Problem(404, "nicht_gefunden", f"{was} nicht gefunden")


def rolle_fehlt() -> Problem:
    return Problem(403, "rolle_fehlt", "Für diese Aktion fehlt die Berechtigung")
