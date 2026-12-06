"""Gesagte Fristen in einen Terminvorschlag übersetzen ("in drei, vier Wochen" → Zeitraum).

Deterministisch und bewusst klein: Nur einfache, häufige Formen werden erkannt. Alles andere ergibt
keinen Vorschlag; dann sucht die Assistenz den Termin selbst aus. Ein falscher Vorschlag wäre schlimmer
als keiner, deshalb wird nie geraten.
"""

from __future__ import annotations

import calendar
import re
from datetime import date, timedelta

from chairside.pruefung.zahlen import wort_zu_zahl

_ZAHL = r"(\d+|[a-zäöüß]+)"
_EINHEIT = r"(tag|tage|tagen|woche|wochen|monat|monate|monaten|jahr|jahre|jahren)"
_BEREICH = re.compile(rf"\bin\s+{_ZAHL}\s*(?:bis|–|-|,|oder)\s*{_ZAHL}\s+{_EINHEIT}\b")
_EINFACH = re.compile(rf"\bin\s+{_ZAHL}\s+{_EINHEIT}\b")
_HALB = re.compile(r"\b(?:in\s+)?(?:einem\s+)?halben?\s+jahr\b")


def _zahl(wort: str) -> int | None:
    if wort.isdigit():
        return int(wort)
    if wort in ("einer", "einem", "ein", "eine"):
        return 1
    return wort_zu_zahl(wort)


def _plus(ab: date, anzahl: int, einheit: str) -> date:
    if einheit.startswith("tag"):
        return ab + timedelta(days=anzahl)
    if einheit.startswith("woche"):
        return ab + timedelta(weeks=anzahl)
    monate = anzahl * (12 if einheit.startswith("jahr") else 1)
    jahr, monat = divmod(ab.month - 1 + monate, 12)
    jahr += ab.year
    tag = min(ab.day, calendar.monthrange(jahr, monat + 1)[1])
    return date(jahr, monat + 1, tag)


def termin_zeitraum(frist: str | None, ab: date) -> tuple[date, date] | None:
    """Frühester und spätester Tag für den Termin, oder None, wenn die Frist nicht eindeutig ist."""
    if not frist:
        return None
    t = " ".join(frist.lower().replace("–", " – ").split())
    if re.search(r"\bübermorgen\b", t):
        return ab + timedelta(days=2), ab + timedelta(days=2)
    if re.search(r"\bmorgen\b", t):
        return ab + timedelta(days=1), ab + timedelta(days=1)
    if re.search(r"\bnächste[nr]?\s+woche\b", t):
        montag = ab + timedelta(days=7 - ab.weekday())
        return montag, montag + timedelta(days=4)
    if _HALB.search(t):
        d = _plus(ab, 6, "monat")
        return d, d
    m = _BEREICH.search(t)
    if m:
        von, bis = _zahl(m.group(1)), _zahl(m.group(2))
        if von is None or bis is None or von > bis or bis > 60:
            return None
        return _plus(ab, von, m.group(3)), _plus(ab, bis, m.group(3))
    m = _EINFACH.search(t)
    if m:
        n = _zahl(m.group(1))
        if n is None or n > 60:
            return None
        d = _plus(ab, n, m.group(2))
        return d, d
    return None
