"""FDI-Parser für Zahnnummern (Plan 6.5).

Grundsatz: nie raten. Ist der Quadrant nicht eindeutig gesagt, liefert der Parser alle
möglichen Kandidaten; die Prüfung macht daraus eine Rückfrage mit Knöpfen.

Quadranten aus Sicht der Patient:in: oben rechts 1, oben links 2, unten links 3, unten rechts 4;
Milchzähne 5–8 in derselben Reihenfolge.
"""

from __future__ import annotations

import re

from chairside.modelle import Annotation
from chairside.normalisierung.zahlen import EINZEL_MUSTER, wort_zu_ziffer

EINHEITEN = {
    "grad", "prozent", "%", "minuten", "minute", "min", "sekunden", "euro", "€", "mg", "ml",
    "milligramm", "milliliter", "jahre", "jahren", "jahr", "uhr", "tage", "tagen", "tag", "wochen",
    "woche", "monate", "monaten", "monat", "mal", "stück", "cm", "mm", "kilo", "kg", "ampullen",
    "ampulle", "karpule", "karpulen", "mmhg", "stunden", "stunde", "zigaretten",
}  # fmt: skip

ZAHN_KONTEXT = (
    "zahn", "zähn", "zaehn", "füllung", "fuellung", "karies", "krone", "wurzel", "extrah", "zieh",
    "befund", "mesial", "distal", "okklusal", "bukkal", "lingual", "palatinal", "inzisal", "vital",
    "sensib", "perkussion", "quadrant", "approximal", "inlay", "brücke", "bruecke", "implantat",
    "fissur", "keramik", "komposit", "amalgam", "provisor", "zahnfleisch", "tasche", "röntgen",
    "roentgen", "kälte", "kaelte", "aufbiss", "loch", "abszess", "fistel", "schmerz", "weh",
)  # fmt: skip

POSITION = {
    "einser": 1, "zweier": 2, "dreier": 3, "vierer": 4, "fünfer": 5, "fuenfer": 5,
    "sechser": 6, "siebener": 7, "siebner": 7, "achter": 8, "weisheitszahn": 8,
    "1er": 1, "2er": 2, "3er": 3, "4er": 4, "5er": 5, "6er": 6, "7er": 7, "8er": 8,
}  # fmt: skip

OBEN = re.compile(r"^(oben|obere[nrms]?|oberkiefer|ok)$", re.IGNORECASE)
UNTEN = re.compile(r"^(unten|untere[nrms]?|unterkiefer|uk)$", re.IGNORECASE)
LINKS = re.compile(r"^(links|linke[nrms]?)$", re.IGNORECASE)
RECHTS = re.compile(r"^(rechts|rechte[nrms]?)$", re.IGNORECASE)
MILCH = re.compile(r"^milch", re.IGNORECASE)

_WORT = re.compile(r"[\wäöüÄÖÜß%€]+")
_SATZENDE = re.compile(r"[.!?;]")
_ZWEISTELLIG = re.compile(r"(?<![\d:,.])\b(\d{2})(er)?\b(?![:,.]\d)")
_PAAR = re.compile(
    rf"\b({EINZEL_MUSTER}|[1-8])(\s*[-–]\s*|\s+)({EINZEL_MUSTER}|[1-8])\b(?!\s*[-–]?\s*({EINZEL_MUSTER}|\d))",
    re.IGNORECASE,
)
_POSITION = re.compile(r"\b(" + "|".join(sorted(POSITION, key=len, reverse=True)) + r")\b", re.IGNORECASE)
FENSTER = 5  # Wörter links und rechts einer Positionsangabe


def ist_gueltige_fdi(nummer: str) -> bool:
    return bool(re.fullmatch(r"[1-4][1-8]|[5-8][1-5]", nummer))


def _naechstes_wort(text: str, pos: int) -> str:
    m = _WORT.search(text, pos)
    return m.group(0).lower() if m else ""


def _hat_zahn_kontext(text: str, start: int, ende: int, breite: int = 60) -> bool:
    fenster = text[max(0, start - breite) : ende + breite].lower()
    return any(k in fenster for k in ZAHN_KONTEXT) or bool(_POSITION.search(fenster))


def _ueberschneidet(a: tuple[int, int], belegt: list[tuple[int, int]]) -> bool:
    return any(a[0] < b[1] and b[0] < a[1] for b in belegt)


def _quadranten(woerter: list[str]) -> list[int]:
    oben = any(OBEN.match(w) for w in woerter)
    unten = any(UNTEN.match(w) for w in woerter)
    links = any(LINKS.match(w) for w in woerter)
    rechts = any(RECHTS.match(w) for w in woerter)
    milch = any(MILCH.match(w) for w in woerter)
    vertikal = [v for v, ja in (("o", oben), ("u", unten)) if ja] or ["o", "u"]
    horizontal = [h for h, ja in (("r", rechts), ("l", links)) if ja] or ["r", "l"]
    tabelle = {("o", "r"): 1, ("o", "l"): 2, ("u", "l"): 3, ("u", "r"): 4}
    basis = sorted(tabelle[(v, h)] for v in vertikal for h in horizontal)
    return [q + 4 for q in basis] if milch else basis


def finde_zaehne(text: str, _paare: list[tuple[int, int]] | None = None) -> list[Annotation]:
    """Findet Zahnangaben im (bereits zahlwort-normalisierten) Text."""
    gefunden: list[Annotation] = []
    belegt: list[tuple[int, int]] = []

    # 1) Positionsangaben ("Sechser unten links", "der linke untere Sechser")
    treffer = list(_POSITION.finditer(text))
    for i, m in enumerate(treffer):
        pos = POSITION[m.group(1).lower()]
        # Fenster innerhalb des Satzes und nicht über die nächste/vorige Positionsangabe hinaus
        links_grenze = treffer[i - 1].end() if i > 0 else 0
        rechts_grenze = treffer[i + 1].start() if i + 1 < len(treffer) else len(text)
        satz_start = max((s.end() for s in _SATZENDE.finditer(text, 0, m.start())), default=0)
        satz_ende_m = _SATZENDE.search(text, m.end())
        satz_ende = satz_ende_m.start() if satz_ende_m else len(text)
        vor = _WORT.findall(text[max(links_grenze, satz_start) : m.start()])[-FENSTER:]
        nach = _WORT.findall(text[m.end() : min(rechts_grenze, satz_ende)])[:FENSTER]
        quadranten = _quadranten(vor + nach)
        if all(q >= 5 for q in quadranten) and pos > 5:
            quadranten = _quadranten([w for w in vor + nach if not MILCH.match(w)])
        kandidaten = [f"{q}{pos}" for q in quadranten if ist_gueltige_fdi(f"{q}{pos}")]
        if kandidaten:
            gefunden.append(Annotation(m.start(), m.end(), "zahn", kandidaten, m.group(0)))
            belegt.append((m.start(), m.end()))

    # 2) Ziffernpaare im Zahn-Kontext ("drei sechs", "3-6")
    for m in _PAAR.finditer(text):
        if _ueberschneidet((m.start(), m.end()), belegt):
            continue
        q, n = wort_zu_ziffer(m.group(1)), wort_zu_ziffer(m.group(3))
        if q is None or n is None:
            continue
        nummer = f"{q}{n}"
        if not ist_gueltige_fdi(nummer):
            continue
        if _naechstes_wort(text, m.end()) in EINHEITEN:
            continue
        bindestrich = "-" in m.group(2) or "–" in m.group(2)
        if not (bindestrich or _hat_zahn_kontext(text, m.start(), m.end())):
            continue
        gefunden.append(Annotation(m.start(), m.end(), "zahn", [nummer], m.group(0)))
        belegt.append((m.start(), m.end()))

    # 3) zweistellige Zahlen ("36", "36er")
    for m in _ZWEISTELLIG.finditer(text):
        if _ueberschneidet((m.start(), m.end()), belegt):
            continue
        nummer = m.group(1)
        if not ist_gueltige_fdi(nummer):
            continue
        if _naechstes_wort(text, m.end()) in EINHEITEN:
            continue
        if not (m.group(2) or _hat_zahn_kontext(text, m.start(), m.end())):
            continue
        gefunden.append(Annotation(m.start(), m.end(), "zahn", [nummer], m.group(0)))
        belegt.append((m.start(), m.end()))

    gefunden.sort(key=lambda a: a.start)
    return gefunden
