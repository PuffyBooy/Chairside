"""Regel-Engine Leistungen (Plan 7.3).

Kleine, feste Operatoren, kein beliebiger Code in Regeln. Alle Positionsnummern sind Platzhalter
(POS-0000 …), bis der Regelsatz in M6 mit der Praxis erstellt wird. Keine Kassenlogik.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from importlib import resources
from pathlib import Path
from typing import Any

import yaml

from chairside.fach import STANDARD, lade_fach

_ANZAHL = re.compile(r"^anzahl\((therapie\.\w+)\)$")
_VORHANDEN = re.compile(r"^vorhanden\((therapie\.\w+)\)$")


@dataclass
class Leistung:
    position: str
    anzahl: int
    zahn_fdi: str | None
    regel_id: str
    regel_version: int
    quelle_pfad: str
    hinweis: str


@dataclass
class Regel:
    id: str
    version: int
    beschreibung: str
    wenn: dict[str, Any]
    dann: list[dict[str, Any]]
    ausschluesse: list[str]
    hinweis: str
    tests: list[dict[str, Any]]
    quelle: str = "therapie"  # Liste im Eintrag, auf die die Regel schaut: therapie oder befunde


def _wert(therapie: dict[str, Any], pfad: str) -> Any:
    return therapie.get(pfad.split(".", 1)[1])


def _bedingung(therapie: dict[str, Any], schluessel: str, soll: Any) -> bool:
    if m := _ANZAHL.match(schluessel):
        return bool(len(_wert(therapie, m.group(1)) or []) == soll)
    if m := _VORHANDEN.match(schluessel):
        return bool(_wert(therapie, m.group(1))) == bool(soll)
    if schluessel == "oder":
        return any(_passt(therapie, teil) for teil in soll)
    if schluessel == "und":
        return all(_passt(therapie, teil) for teil in soll)
    ist = _wert(therapie, schluessel)
    if isinstance(soll, list):
        return ist in soll
    return bool(ist == soll)


def _passt(therapie: dict[str, Any], wenn: dict[str, Any]) -> bool:
    return all(_bedingung(therapie, k, v) for k, v in wenn.items())


def lade_regeln(ordner: Path | None = None, fach: str = STANDARD) -> list[Regel]:
    """Regeln aus `ordner`, sonst der mitgelieferte Platzhalter-Satz des Fachs."""
    if ordner is None:
        quelle = resources.files(__package__).joinpath(lade_fach(fach).regel_ordner)
        texte = [p.read_text(encoding="utf-8") for p in quelle.iterdir() if p.name.endswith(".yaml")]
    else:
        texte = [p.read_text(encoding="utf-8") for p in sorted(ordner.glob("*.yaml"))]
    regeln = []
    for text in texte:
        for d in yaml.safe_load_all(text):
            if not d:
                continue
            regeln.append(
                Regel(
                    id=d["id"],
                    version=int(d.get("version", 1)),
                    beschreibung=d.get("beschreibung", ""),
                    wenn=d["wenn"],
                    dann=d["dann"],
                    ausschluesse=d.get("ausschluesse", []),
                    hinweis=d.get("hinweis_fuer_freigabe", ""),
                    tests=d.get("tests", []),
                    quelle=d.get("quelle", "therapie"),
                )
            )
    return sorted(regeln, key=lambda r: r.id)


def berechne_leistungen(entwurf: dict[str, Any], regeln: list[Regel]) -> list[Leistung]:
    ergebnis: list[Leistung] = []
    gesehen: set[tuple[str, str | None]] = set()
    eintraege = [(q, i, t) for q in ("therapie", "befunde") for i, t in enumerate(entwurf.get(q) or [])]
    for quelle, i, t in eintraege:
        for r in regeln:
            if r.quelle != quelle or not _passt(t, r.wenn):
                continue
            for d in r.dann:
                zahn = t.get("zahn_fdi") if d.get("je", "zahn") == "zahn" else None
                schluessel = (d["position"], zahn)
                if "gleiche_position_gleicher_zahn_gleicher_tag" in r.ausschluesse and schluessel in gesehen:
                    continue
                gesehen.add(schluessel)
                hinweis = r.hinweis.format(zahn_fdi=zahn or "?", flaechen="".join(t.get("flaechen") or []))
                ergebnis.append(
                    Leistung(
                        d["position"],
                        int(d.get("anzahl", 1)),
                        zahn,
                        r.id,
                        r.version,
                        f"{quelle}[{i}]",
                        hinweis,
                    )
                )
    return ergebnis


def fuehre_regeltests_aus(regeln: list[Regel]) -> list[str]:
    """Führt die Testfälle aller Regeln aus. Leere Liste = alles grün."""
    fehler = []
    for r in regeln:
        for n, fall in enumerate(r.tests, start=1):
            ist = sorted(leistung.position for leistung in berechne_leistungen(fall["eingabe"], [r]))
            soll = sorted(fall["erwartet"])
            if ist != soll:
                fehler.append(f"{r.id} Test {n}: erwartet {soll}, bekommen {ist}")
    return fehler
