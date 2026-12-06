"""Zahlen in Feldtext und Zitat vergleichen (Prüfregel V17).

Erkannt werden Ziffern ("350", "1.200", "3–4") und deutsche Zahlwörter bis 9999
("drei", "sechsunddreißig", "zwölfhundert", "dreihundertfünfzig"). Das reicht für Beträge,
Fristen und Mengen, wie sie in der Praxis gesagt werden. Was der Parser nicht kennt, zählt nicht
als Zahl; dadurch entsteht höchstens eine Rückfrage zu viel, nie ein stiller Fehler.
"""

from __future__ import annotations

import re

_EINER = {
    "eins": 1, "ein": 1, "eine": 1, "zwei": 2, "zwo": 2, "drei": 3, "vier": 4, "fünf": 5, "fuenf": 5,
    "sechs": 6, "sieben": 7, "acht": 8, "neun": 9,
}  # fmt: skip
_SONDER = {
    "null": 0, "zehn": 10, "elf": 11, "zwölf": 12, "zwoelf": 12, "dreizehn": 13, "vierzehn": 14,
    "fünfzehn": 15, "fuenfzehn": 15, "sechzehn": 16, "siebzehn": 17, "achtzehn": 18, "neunzehn": 19,
}  # fmt: skip
_ZEHNER = {
    "zwanzig": 20, "dreißig": 30, "dreissig": 30, "vierzig": 40, "fünfzig": 50, "fuenfzig": 50,
    "sechzig": 60, "siebzig": 70, "achtzig": 80, "neunzig": 90,
}  # fmt: skip
# Artikel sind keine Zahlen, wenn sie allein stehen ("eine Woche", "ein Abdruck").
_ALLEIN_KEINE_ZAHL = {"ein", "eine"}
_ZIFFERN = re.compile(r"\d{1,3}(?:\.\d{3})+|\d+")
_WORT = re.compile(r"[a-zäöüß]+")


def _unter_hundert(w: str) -> int | None:
    if not w:
        return 0
    if w in _SONDER:
        return _SONDER[w]
    if w in _ZEHNER:
        return _ZEHNER[w]
    if w in _EINER:
        return _EINER[w]
    if "und" in w:
        einer, _, zehner = w.partition("und")
        e = _EINER.get(einer)
        z = _ZEHNER.get(zehner)
        if e is not None and z is not None:
            return z + e
    return None


def _unter_tausend(w: str) -> int | None:
    if "hundert" in w:
        vor, _, nach = w.partition("hundert")
        faktor = 1 if vor in ("", "ein") else (_unter_hundert(vor) if vor else None)
        rest = _unter_hundert(nach)
        if faktor is None or rest is None:
            return None
        return faktor * 100 + rest
    return _unter_hundert(w)


def wort_zu_zahl(wort: str) -> int | None:
    w = wort.lower()
    if "tausend" in w:
        vor, _, nach = w.partition("tausend")
        faktor = 1 if vor in ("", "ein") else _unter_tausend(vor)
        rest = _unter_tausend(nach) if nach else 0
        if faktor is None or rest is None:
            return None
        return faktor * 1000 + rest
    return _unter_tausend(w)


def zahlen_in(text: str) -> set[int]:
    """Alle Zahlen eines Textes als ganze Zahlen."""
    erg = {int(z.replace(".", "")) for z in _ZIFFERN.findall(text)}
    for w in _WORT.findall(text.lower()):
        if w in _ALLEIN_KEINE_ZAHL:
            continue
        z = wort_zu_zahl(w)
        if z is not None:
            erg.add(z)
    return erg
