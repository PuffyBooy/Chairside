"""Zahnflächen: "mesial-okklusal", "MO", "M O D", "mesial und okklusal" → ["M", "O"].

Kürzel: M mesial, D distal, O okklusal (Seitenzähne), I inzisal (Frontzähne),
B bukkal/vestibulär/labial, L lingual/palatinal.
"""

from __future__ import annotations

import re

from chairside.modelle import Annotation

_STAEMME = [
    (r"mesi(?:al|o)", "M"),
    (r"dist(?:al|o)", "D"),
    (r"okklus(?:al|o)", "O"),
    (r"inzis(?:al|o)", "I"),
    (r"bukk(?:al|o)", "B"),
    (r"vestibul(?:är|aer|o)", "B"),
    (r"labi(?:al|o)", "B"),
    (r"lingu(?:al|o)", "L"),
    (r"palatin(?:al|o)", "L"),
]
_WORT = re.compile("|".join(f"(?P<g{i}>{s})" for i, (s, _) in enumerate(_STAEMME)), re.IGNORECASE)
_KUERZEL = re.compile(r"\b([MODBVLPI](?:[ \-]?[MODBVLPI]){1,4})\b")
_LUECKE = re.compile(r"^(\s*(-|,|und|\s)\s*)*$", re.IGNORECASE)
_REIHENFOLGE = "MOIDBL"
_ABBILD = {"V": "B", "P": "L"}


def _sortiert(buchstaben: list[str]) -> list[str]:
    return sorted(set(buchstaben), key=_REIHENFOLGE.index)


def finde_flaechen(text: str) -> list[Annotation]:
    ergebnis: list[Annotation] = []
    # ausgeschriebene Flächen, zu Läufen zusammengefasst
    lauf: list[tuple[int, int, str]] = []

    def abschliessen() -> None:
        if lauf:
            s, e = lauf[0][0], lauf[-1][1]
            ergebnis.append(Annotation(s, e, "flaechen", _sortiert([b for _, _, b in lauf]), text[s:e]))
            lauf.clear()

    for m in _WORT.finditer(text):
        name = m.lastgroup or ""
        buchstabe = _STAEMME[int(name[1:])][1]
        if lauf and not _LUECKE.match(text[lauf[-1][1] : m.start()]):
            abschliessen()
        lauf.append((m.start(), m.end(), buchstabe))
    abschliessen()

    # Kürzel ("MO", "M-O-D"); nur Großbuchstaben, damit normale Wörter nicht treffen
    for m in _KUERZEL.finditer(text):
        buchstaben = [_ABBILD.get(b, b) for b in re.sub(r"[ \-]", "", m.group(1))]
        if len(set(buchstaben)) != len(buchstaben):
            continue
        ergebnis.append(Annotation(m.start(), m.end(), "flaechen", _sortiert(buchstaben), m.group(0)))
    ergebnis.sort(key=lambda a: a.start)
    return ergebnis


def ist_frontzahn(zahn_fdi: str) -> bool:
    return int(zahn_fdi[1]) <= 3


def flaechen_passen(zahn_fdi: str, flaechen: list[str]) -> bool:
    """O nur an Seitenzähnen, I nur an Frontzähnen; nur bekannte Kürzel; keine Dopplungen."""
    if len(set(flaechen)) != len(flaechen):
        return False
    if any(f not in _REIHENFOLGE for f in flaechen):
        return False
    front = ist_frontzahn(zahn_fdi)
    if front and "O" in flaechen:
        return False
    return not (not front and "I" in flaechen)
