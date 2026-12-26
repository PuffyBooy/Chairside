"""Extraktion (Plan 6.6): Transkript → Entwurf nach festem JSON-Schema, mit Zitatpflicht."""

from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass, field
from typing import Any

from jsonschema import Draft202012Validator

from chairside.config import Einstellungen
from chairside.extraktion.llm import LlmFehler, Sprachmodell
from chairside.extraktion.prompt import baue_prompt
from chairside.fach import STANDARD, Fach, fach_von, lade_fach
from chairside.modelle import Transkript
from chairside.schemas import lade_schema

log = logging.getLogger(__name__)


SCHEMA_VERSION = "1.1"


def leerer_entwurf(fach: str = STANDARD) -> dict[str, Any]:
    if fach == "urologie":
        return {**_leer(), "fach": "urologie", "diagnosen": []}
    return _leer()


def _leer() -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "kurzfassung": None,
        "anlass": None,
        "anamnese_aenderungen": [],
        "befunde": [],
        "therapie": [],
        "aufklaerung": [],
        "folgetermin": None,
        "aufgaben": [],
        "nicht_zuordenbar": [],
    }


def auf_aktuellen_stand(entwurf: dict[str, Any]) -> dict[str, Any]:
    """Hebt einen gespeicherten Entwurf nach Schema 1.0 auf 1.1 (neue Felder leer).

    Aus 1.0 bekannt ist nur `patient_reaktion` als Freitext. Der wird NICHT zu einer Zustimmung
    umgedeutet (das wäre geraten), sondern bleibt als Satz im Inhalt stehen.
    """
    if entwurf.get("schema_version") != "1.0":
        return entwurf
    neu = dict(entwurf)
    neu["schema_version"] = SCHEMA_VERSION
    neu.setdefault("kurzfassung", None)
    neu.setdefault("aufgaben", [])
    aufklaerung = []
    for a in neu.get("aufklaerung") or []:
        a = dict(a)
        reaktion = a.pop("patient_reaktion", None)
        if reaktion:
            a["inhalt"] = f"{a.get('inhalt', '')} (Reaktion: {reaktion})".strip()
        for schluessel in ("risiken", "alternativen", "kosten", "fragen"):
            a.setdefault(schluessel, [])
        a.setdefault("zustimmung", None)
        aufklaerung.append(a)
    neu["aufklaerung"] = aufklaerung
    return neu


@dataclass
class ExtraktionsErgebnis:
    entwurf: dict[str, Any]
    erfolgreich: bool
    versuche: int
    sekunden: float
    fehler: list[str] = field(default_factory=list)


def validiere(entwurf: Any, fach: Fach | None = None) -> list[str]:
    """Prüft gegen das Schema von `fach`; ohne Angabe gegen das Fach, das im Entwurf steht."""
    v = Draft202012Validator(lade_schema((fach or fach_von(entwurf)).schema))
    return [
        f"{'/'.join(str(p) for p in f.absolute_path) or '(oben)'}: {f.message}"
        for f in v.iter_errors(entwurf)
    ]


def extrahiere(transkript: Transkript, llm: Sprachmodell, e: Einstellungen) -> ExtraktionsErgebnis:
    """Ungültig → einmal mit Fehlermeldung wiederholen → noch einmal ungültig → leerer Entwurf."""
    fach = lade_fach(e.fach)
    system, nutzer = baue_prompt(transkript, e.glossar, fach)
    schema = lade_schema(fach.schema)
    fehler: list[str] = []
    t0 = time.perf_counter()
    for versuch in (1, 2):
        zusatz = ""
        if fehler:
            zusatz = (
                "\n\nDeine letzte Antwort war ungültig. Fehler:\n- "
                + "\n- ".join(fehler[-5:])
                + "\nAntworte nur mit gültigem JSON nach dem Schema."
            )
        try:
            roh = llm.erzeuge_json(system, nutzer + zusatz, schema)
            entwurf = json.loads(roh)
        except (LlmFehler, json.JSONDecodeError) as exc:
            fehler = [f"Versuch {versuch}: {exc}"]
            log.warning("Extraktion Versuch %d fehlgeschlagen: %s", versuch, exc)
            continue
        fehler = validiere(entwurf, fach)
        if not fehler:
            return ExtraktionsErgebnis(entwurf, True, versuch, time.perf_counter() - t0)
        log.warning("Extraktion Versuch %d ungültig: %s", versuch, fehler[:3])
    return ExtraktionsErgebnis(leerer_entwurf(e.fach), False, 2, time.perf_counter() - t0, fehler)
