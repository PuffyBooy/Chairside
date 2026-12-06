"""Zahlwörter → Ziffern.

Umgewandelt werden nur Zahlwörter von 10 bis 99 ("sechsunddreißig" → "36", "elf" → "11").
Einzelne Ziffern ("drei") bleiben Wörter, weil "drei" meist keine Zahnnummer ist; nur ein Paar
wie "drei sechs" bzw. "drei-sechs" wird im Zahn-Kontext zu "36" (siehe fdi.py).
Artikel ("ein", "eine") werden nie umgewandelt.
"""

from __future__ import annotations

import re

EINER = {
    "ein": 1,
    "eins": 1,
    "zwei": 2,
    "drei": 3,
    "vier": 4,
    "fünf": 5,
    "fuenf": 5,
    "sechs": 6,
    "sieben": 7,
    "acht": 8,
    "neun": 9,
}
EINZELN = {k: v for k, v in EINER.items() if k != "ein"}
ZEHNER_SONDER = {
    "zehn": 10,
    "elf": 11,
    "zwölf": 12,
    "zwoelf": 12,
    "dreizehn": 13,
    "vierzehn": 14,
    "fünfzehn": 15,
    "fuenfzehn": 15,
    "sechzehn": 16,
    "siebzehn": 17,
    "achtzehn": 18,
    "neunzehn": 19,
}
ZEHNER = {
    "zwanzig": 20,
    "dreißig": 30,
    "dreissig": 30,
    "vierzig": 40,
    "fünfzig": 50,
    "fuenfzig": 50,
    "sechzig": 60,
    "siebzig": 70,
    "achtzig": 80,
    "neunzig": 90,
}


def _woerterbuch() -> dict[str, int]:
    w: dict[str, int] = dict(ZEHNER_SONDER)
    w.update(ZEHNER)
    for e_wort, e in EINER.items():
        if e_wort == "eins":
            continue
        for z_wort, z in ZEHNER.items():
            w[f"{e_wort}und{z_wort}"] = z + e
    return w


ZAHLWORT = _woerterbuch()
_MUSTER = re.compile(r"\b(" + "|".join(sorted(ZAHLWORT, key=len, reverse=True)) + r")(er)?\b", re.IGNORECASE)
EINZEL_MUSTER = "|".join(sorted(EINZELN, key=len, reverse=True))


def zahlwoerter_zu_ziffern(text: str) -> tuple[str, list[tuple[int, int]]]:
    """Gibt den Text mit Ziffern zurück. Der zweite Wert ist für Erweiterungen reserviert (leer)."""

    def ersetze(m: re.Match[str]) -> str:
        return str(ZAHLWORT[m.group(1).lower()]) + (m.group(2) or "")

    return _MUSTER.sub(ersetze, text), []


def wort_zu_ziffer(wort: str) -> int | None:
    w = wort.lower()
    if w.isdigit():
        return int(w)
    return EINZELN.get(w)
