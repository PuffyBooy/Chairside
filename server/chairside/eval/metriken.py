"""Kennzahlen für Spracherkennung (M0) und Extraktion (M1)."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from typing import Any

import jiwer

from chairside.normalisierung import normalisiere

_SATZZEICHEN = re.compile(r"[^\wäöüß ]")


def fuer_wer(text: str) -> str:
    """Kleinschreibung, Zahlwörter als Ziffern, ohne Satzzeichen. So zählt "sechsunddreißig" vs. "36" nicht als Fehler."""
    norm, _ = normalisiere(text)
    norm = norm.lower().replace("-", " ")
    return " ".join(_SATZZEICHEN.sub(" ", norm).split())


def wortfehlerrate(referenz: str, hypothese: str) -> float | None:
    r, h = fuer_wer(referenz), fuer_wer(hypothese)
    if not r:
        return None
    return float(jiwer.wer(r, h)) if h else 1.0


@dataclass
class ZahnZaehlung:
    referenz: int = 0
    richtig: int = 0
    als_rueckfrage: int = 0  # mehrdeutig erkannt, richtige Nummer unter den Kandidaten
    falsch_eindeutig: int = 0  # eindeutige Nummer, die in der Referenz nicht vorkommt (gefährlich)

    def quote(self) -> float | None:
        return (self.richtig + self.als_rueckfrage) / self.referenz if self.referenz else None

    def __iadd__(self, o: ZahnZaehlung) -> ZahnZaehlung:
        self.referenz += o.referenz
        self.richtig += o.richtig
        self.als_rueckfrage += o.als_rueckfrage
        self.falsch_eindeutig += o.falsch_eindeutig
        return self


def zaehne_vergleichen(referenz: str, hypothese: str) -> ZahnZaehlung:
    _, ref_an = normalisiere(referenz)
    _, hyp_an = normalisiere(hypothese)
    ref = Counter(a.kandidaten[0] for a in ref_an if a.typ == "zahn" and len(a.kandidaten) == 1)
    eindeutig = Counter(a.kandidaten[0] for a in hyp_an if a.typ == "zahn" and len(a.kandidaten) == 1)
    mehrdeutig = [set(a.kandidaten) for a in hyp_an if a.typ == "zahn" and len(a.kandidaten) > 1]
    z = ZahnZaehlung(referenz=sum(ref.values()))
    rest = ref.copy()
    for nummer, n in eindeutig.items():
        treffer = min(n, rest[nummer])
        z.richtig += treffer
        rest[nummer] -= treffer
        z.falsch_eindeutig += n - treffer
    for kandidaten in mehrdeutig:
        for nummer in kandidaten:
            if rest[nummer] > 0:
                rest[nummer] -= 1
                z.als_rueckfrage += 1
                break
    return z


def fachbegriffe(referenz: str, hypothese: str, glossar: list[str]) -> tuple[int, int]:
    """(gefunden, in Referenz) über alle Glossar-Begriffe."""
    r, h = referenz.lower(), hypothese.lower()
    gesamt = gefunden = 0
    for g in glossar:
        n = r.count(g.lower())
        gesamt += n
        gefunden += min(n, h.count(g.lower()))
    return gefunden, gesamt


# --- Extraktion --------------------------------------------------------------------


def _schluessel(art: str, d: dict[str, Any]) -> tuple[str, str, str]:
    if art == "therapie":
        return ("therapie", str(d.get("typ")), str(d.get("zahn_fdi")))
    if art == "aufgabe":
        return ("aufgabe", str(d.get("art")), "")
    if art == "zustimmung":
        return ("zustimmung", str(d.get("ergebnis")), "")
    return ("befund", "", str(d.get("zahn_fdi")))


def _vergleichsfelder(e: dict[str, Any]) -> list[tuple[str, str, dict[str, Any]]]:
    """(Art, Pfad, Feld) für alles, was der Abgleich zählt: Befunde, Therapie, Aufgaben, Zustimmungen."""
    felder = [("befund", f"befunde[{i}]", d) for i, d in enumerate(e.get("befunde") or [])]
    felder += [("therapie", f"therapie[{i}]", d) for i, d in enumerate(e.get("therapie") or [])]
    felder += [("aufgabe", f"aufgaben[{i}]", d) for i, d in enumerate(e.get("aufgaben") or [])]
    for i, a in enumerate(e.get("aufklaerung") or []):
        if a.get("zustimmung"):
            felder.append(("zustimmung", f"aufklaerung[{i}].zustimmung", a["zustimmung"]))
    return felder


@dataclass
class ExtraktionsZaehlung:
    vorhergesagt: int = 0
    richtig: int = 0
    referenz: int = 0
    still_falsch: int = 0
    rueckfragen: int = 0

    def __iadd__(self, o: ExtraktionsZaehlung) -> ExtraktionsZaehlung:
        for k in ("vorhergesagt", "richtig", "referenz", "still_falsch", "rueckfragen"):
            setattr(self, k, getattr(self, k) + getattr(o, k))
        return self


def extraktion_vergleichen(
    entwurf: dict[str, Any], referenz: dict[str, Any], felder_mit_rueckfrage: set[str]
) -> ExtraktionsZaehlung:
    """Abgleich über (Typ, Zahn) für Therapie und Zahn für Befunde; bei Therapie zählen auch die Flächen.
    Aufgaben zählen nach Art, Zustimmungen nach Ergebnis (Schema 1.1).

    Ein falsches Feld ohne Rückfrage ist ein stiller Fehler.
    """
    ref: Counter[tuple[str, str, str]] = Counter()
    ref_flaechen: dict[tuple[str, str, str], list[set[str]]] = {}
    for art, _, d in _vergleichsfelder(referenz):
        k = _schluessel(art, d)
        ref[k] += 1
        ref_flaechen.setdefault(k, []).append(set(d.get("flaechen") or []))
    z = ExtraktionsZaehlung(referenz=sum(ref.values()))
    for art, pfad, d in _vergleichsfelder(entwurf):
        z.vorhergesagt += 1
        k = _schluessel(art, d)
        ok = ref[k] > 0
        if ok and art == "therapie" and d.get("flaechen"):
            ok = set(d["flaechen"]) in ref_flaechen.get(k, [])
        if ok:
            ref[k] -= 1
            z.richtig += 1
        elif pfad not in felder_mit_rueckfrage:
            z.still_falsch += 1
    return z
