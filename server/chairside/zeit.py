"""Uhr und IDs. Die Uhr ist austauschbar, damit Tests Löschfristen „vorspulen" können (Plan 12.3)."""

from __future__ import annotations

import os
import time
from datetime import UTC, datetime, timedelta

_ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"  # Crockford Base32


class Uhr:
    """Echte Uhr. `jetzt()` liefert UTC."""

    def jetzt(self) -> datetime:
        return datetime.now(UTC)

    def iso(self, plus: timedelta | None = None) -> str:
        return iso(self.jetzt() + (plus or timedelta()))


class FesteUhr(Uhr):
    def __init__(self, start: datetime | None = None) -> None:
        self.t = start or datetime(2027, 1, 11, 8, 0, tzinfo=UTC)

    def jetzt(self) -> datetime:
        return self.t

    def vor(self, **delta: float) -> None:
        self.t += timedelta(**delta)


def iso(t: datetime) -> str:
    return t.astimezone(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def aus_iso(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def ulid(uhr: Uhr | None = None) -> str:
    """ULID: 48 Bit Millisekunden + 80 Bit Zufall, 26 Zeichen, zeitlich sortierbar."""
    ms = int((uhr.jetzt().timestamp() if uhr else time.time()) * 1000)
    zahl = (ms << 80) | int.from_bytes(os.urandom(10), "big")
    zeichen = []
    for _ in range(26):
        zeichen.append(_ALPHABET[zahl & 31])
        zahl >>= 5
    return "".join(reversed(zeichen))
