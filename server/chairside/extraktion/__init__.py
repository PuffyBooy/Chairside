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
from chairside.modelle import Transkript
from chairside.schemas import lade_schema

log = logging.getLogger(__name__)


def leerer_entwurf() -> dict[str, Any]:
    return {
        "schema_version": "1.0",
        "anlass": None,
        "anamnese_aenderungen": [],
        "befunde": [],
        "therapie": [],
        "aufklaerung": [],
        "folgetermin": None,
        "nicht_zuordenbar": [],
    }


@dataclass
class ExtraktionsErgebnis:
    entwurf: dict[str, Any]
    erfolgreich: bool
    versuche: int
    sekunden: float
    fehler: list[str] = field(default_factory=list)


def validiere(entwurf: Any) -> list[str]:
    v = Draft202012Validator(lade_schema("eintrag"))
    return [
        f"{'/'.join(str(p) for p in f.absolute_path) or '(oben)'}: {f.message}"
        for f in v.iter_errors(entwurf)
    ]


def extrahiere(transkript: Transkript, llm: Sprachmodell, e: Einstellungen) -> ExtraktionsErgebnis:
    """Ungültig → einmal mit Fehlermeldung wiederholen → noch einmal ungültig → leerer Entwurf."""
    system, nutzer = baue_prompt(transkript, e.glossar)
    schema = lade_schema("eintrag")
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
        fehler = validiere(entwurf)
        if not fehler:
            return ExtraktionsErgebnis(entwurf, True, versuch, time.perf_counter() - t0)
        log.warning("Extraktion Versuch %d ungültig: %s", versuch, fehler[:3])
    return ExtraktionsErgebnis(leerer_entwurf(), False, 2, time.perf_counter() - t0, fehler)
