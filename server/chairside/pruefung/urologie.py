"""Bausteine der urologischen Prüfregeln V19–V22: Seite, Messwerte, Sicherheit einer Diagnose, Verneinung.

Reine Textfunktionen, damit sie einzeln testbar sind. Angewendet werden sie in `pruefung/regeln.py`.
"""

from __future__ import annotations

import re

from chairside.pruefung.texte import STOPPWOERTER
from chairside.pruefung.zahlen import wort_zu_zahl

SEITEN = ("links", "rechts", "beidseits")
SICHERHEITEN = ("gesichert", "verdacht", "ausgeschlossen", "zustand_nach")
PAARIG = {"niere", "harnleiter", "hoden", "nebenhoden"}

_SEITE = {
    "links": re.compile(r"\b(links\w*|linke[nmrs]?)\b", re.IGNORECASE),
    "rechts": re.compile(r"\b(rechts(?!anwalt)\w*|rechte[nmrs]?)\b", re.IGNORECASE),
    "beidseits": re.compile(r"\b(beidseit\w*|beidseits|beide[nr]?|bilateral\w*)\b", re.IGNORECASE),
}
# Paariges Organ ohne Seite ist in Ordnung, wenn beide gemeint oder nichts auffällig ist
_OHNE_SEITE_OK = re.compile(
    r"\b(nieren|harnleitern|unauffällig\w*|normal\w*|frei|in ordnung|passt)\b", re.IGNORECASE
)

_UNSICHER = re.compile(
    r"verdacht|könnt|möglich|vielleicht|eventuell|wahrscheinlich|vermut|abklär|ausschließ|spricht für|"
    r"schaut (?:\w+ ){0,2}aus wie|schaut nach|sieht (?:\w+ ){0,2}aus wie|sieht nach|glaub|denk",
    re.IGNORECASE,
)
_ZUSTAND_NACH = re.compile(r"zustand nach|gehabt|hatten|hatte|früher|damals|operiert", re.IGNORECASE)
_VERNEINT = re.compile(r"\b(kein(?:e[nmrs]?|erlei)?|nie|niemals|ohne|ausgeschlossen|nicht)\b", re.IGNORECASE)
# "nicht" allein ist zu unscharf ("kann nicht durchschlafen" → "Schlafstörung"), zählt nur bei Diagnosen
_KEIN = re.compile(r"\b(kein(?:e[nmrs]?|erlei)?|nie|niemals|ohne)\b", re.IGNORECASE)
_NEGATIV = re.compile(
    r"\b(kein\w*|nie|niemals|ohne|nicht|negativ\w*|unauffällig\w*|frei|verneint|ausgeschlossen|\w+los\w*|\w+frei\w*)\b",
    re.IGNORECASE,
)


# ── Seite ─────────────────────────────────────────────────────────────────
def seiten_in(text: str) -> set[str]:
    return {name for name, muster in _SEITE.items() if muster.search(text)}


def seite_belegt(seite: str, zitate: str) -> bool:
    """Genau diese Seite wurde gesagt. Stehen links UND rechts im Zitat, ist nicht klar, welche zu diesem
    Befund gehört; „links und rechts“ belegt aber beidseits."""
    gesagt = seiten_in(zitate)
    if seite == "beidseits":
        return "beidseits" in gesagt or {"links", "rechts"} <= gesagt
    return gesagt == {seite}


def braucht_seite(organ: str | None, text: str) -> bool:
    return organ in PAARIG and not _OHNE_SEITE_OK.search(text)


def seite_ersetzen(text: str, seite: str) -> str:
    """Nach der Antwort auf „Welche Seite?“: eine andere Seite im Feldtext angleichen."""
    if seite == "beidseits":
        return re.sub(r"\b(links|rechts)\b", "beidseits", text)
    falsch, richtig = ("recht", "link") if seite == "links" else ("link", "recht")
    text = re.sub(rf"\b{falsch}(?=(?:s|sseitig\w*|e|en|er|es|em)\b)", richtig, text)
    text = re.sub(rf"\b{falsch.capitalize()}(?=(?:s|sseitig\w*|e|en|er|es|em)\b)", richtig.capitalize(), text)
    return re.sub(r"\bbeidseits\b", seite, text)


# ── Messwerte ─────────────────────────────────────────────────────────────
_TOKEN = re.compile(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?|[a-zäöüß]+")
_WENDUNG = {"eineinhalb": "1,5", "anderthalb": "1,5", "zweieinhalb": "2,5", "dreieinhalb": "3,5"}
_ARTIKEL = {"ein", "eine"}


def _kanonisch(zahl: str) -> str:
    """„4.8“ und „4,80“ → „4,8“; „1.200“ → „1200“."""
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?", zahl):
        zahl = zahl.replace(".", "")
    ganz, _, rest = zahl.replace(".", ",").partition(",")
    ganz = ganz.lstrip("0") or "0"
    rest = rest.rstrip("0")
    return f"{ganz},{rest}" if rest else ganz


def _zahl(token: str) -> str | None:
    if token[0].isdigit():
        return _kanonisch(token)
    if token in _WENDUNG:
        return _WENDUNG[token]
    if token.endswith("mal") and len(token) > 3:
        token = token.removesuffix("mal")
    elif token in _ARTIKEL:
        return None
    z = wort_zu_zahl(token) if token else None
    return None if z is None else str(z)


def werte_mit_position(text: str) -> list[tuple[int, str]]:
    """Alle Zahlen eines Textes mit ihrer Stelle, Kommazahlen bleiben zusammen („vier Komma acht“ → „4,8“)."""
    treffer = list(_TOKEN.finditer(text.lower()))
    tokens = [m.group(0) for m in treffer]
    werte: list[tuple[int, str]] = []
    i = 0
    while i < len(tokens):
        z = _zahl(tokens[i])
        if z is None:
            # „ein Komma fünf“: der Artikel ist hier eine Zahl
            if not (tokens[i] in _ARTIKEL and i + 2 < len(tokens) and tokens[i + 1] == "komma"):
                i += 1
                continue
            z = "1"
        stelle = treffer[i].start()
        i += 1
        if "," not in z and i + 1 < len(tokens) and tokens[i] == "komma" and _zahl(tokens[i + 1]) is not None:
            i += 1
            stellen = ""
            while i < len(tokens):
                s = _zahl(tokens[i])
                # nach der ersten Stelle nur einzelne Ziffern anhängen („null Komma zwei fünf“)
                if s is None or "," in s or (stellen and (len(s) > 1 or len(stellen) > 2)):
                    break
                stellen += s
                i += 1
            z = _kanonisch(f"{z},{stellen}")
        werte.append((stelle, z))
    return werte


def werte_in(text: str) -> set[str]:
    """Anders als bei `zahlen_in` fällt hier eine Verwechslung 4,8 / 8,4 oder 48 / 4,8 auf."""
    return {w for _, w in werte_mit_position(text)}


def _stelle(name: str, zitat: str) -> int:
    """Stelle des letzten Worts eines Messwertnamens im Zitat („PSA vor einem Jahr“ → „jahr“), sonst -1."""
    woerter = [w for w in re.findall(r"[a-zäöüß]{3,}", name.lower()) if w not in STOPPWOERTER]
    return max((zitat.find(w) for w in woerter), default=-1)


def wert_vertauscht(name: str, wert: str, andere: list[str], zitate: list[str]) -> bool:
    """„Prostata 45, Restharn 80“: Steht zwischen dem Namen und seinem Wert der Name eines anderen
    Messwerts, könnten die Werte vertauscht sein. Erkennt nur die übliche Reihenfolge Name vor Wert."""
    gesucht = werte_in(wert)
    for zitat in (z.lower() for z in zitate):
        von = _stelle(name, zitat)
        stellen = [p for p, w in werte_mit_position(zitat) if w in gesucht]
        if von < 0 or not stellen or any(p < von for p in stellen):
            continue
        if all(any(von < _stelle(a, zitat) < p for a in andere if a != name) for p in stellen):
            return True
    return False


_EINHEITEN: dict[str, tuple[str, ...]] = {
    "ml": ("milliliter", "mililiter"),
    "ml/s": ("milliliter pro sekunde", "milliliter in der sekunde"),
    "ng/ml": ("nanogramm",),
    "mg": ("milligramm",),
    "g": ("gramm",),
    "mm": ("millimeter",),
    "cm": ("zentimeter",),
    "ccm": ("kubikzentimeter", "kubik"),
    "cm³": ("ccm", "kubikzentimeter", "kubik"),
    "%": ("prozent",),
    "°c": ("grad",),
    "l": ("liter",),
}


def einheit_belegt(einheit: str, zitate: str) -> bool:
    e = einheit.strip().lower()
    z = zitate.lower()
    varianten = (e, *_EINHEITEN.get(e, ()))
    return any(re.search(rf"(?<![a-zäöüß]){re.escape(v)}(?![a-zäöüß])", z) for v in varianten)


# ── Diagnose und Verneinung ───────────────────────────────────────────────
def sicherheit_belegt(sicherheit: str, zitate: str) -> bool:
    """Passt die Sicherheit der Diagnose zum Wortlaut? Im Zweifel nein, dann kommt eine Rückfrage."""
    unsicher = bool(_UNSICHER.search(zitate))
    verneint = bool(_VERNEINT.search(zitate))
    if sicherheit == "gesichert":
        return not unsicher and not verneint and not re.search(r"zustand nach", zitate, re.IGNORECASE)
    if sicherheit == "verdacht":
        return unsicher
    if sicherheit == "ausgeschlossen":
        return verneint
    return bool(_ZUSTAND_NACH.search(zitate))


def verneinung_verloren(text: str, zitate: str) -> bool:
    """„kein Blut im Harn“ → „Blut im Harn“ oder umgekehrt."""
    if _KEIN.search(zitate) and not _NEGATIV.search(text):
        return True
    return bool(_KEIN.search(text)) and not _NEGATIV.search(zitate)
