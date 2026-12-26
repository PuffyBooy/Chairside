"""Prompt-Aufbau (Plan 6.6). Teil A fest je Fach (cachebar, siehe `chairside.fach`), Teil B das Transkript.
Keine Patientennamen."""

from __future__ import annotations

from chairside.fach import Fach, lade_fach
from chairside.modelle import Abschnitt, Transkript


def _zeile(a: Abschnitt) -> str:
    hinweise = [f"zahn: {'|'.join(an.kandidaten)}" for an in a.annotationen if an.typ == "zahn"]
    hinweise += [f"flächen: {''.join(an.kandidaten)}" for an in a.annotationen if an.typ == "flaechen"]
    zusatz = "  {" + ", ".join(hinweise) + "}" if hinweise else ""
    return f"[{a.id} | {a.zeit()} | {a.sprecher.upper()}] {a.text}{zusatz}"


def baue_prompt(transkript: Transkript, glossar: list[str], fach: Fach | None = None) -> tuple[str, str]:
    system = (fach or lade_fach()).prompt
    if glossar:
        system += "\n\nPraxis-Glossar: " + ", ".join(glossar)
    zeilen = [_zeile(a) for a in transkript.gueltige()]
    nutzer = (
        f"Dauer der Aufnahme: {round(transkript.dauer_s / 60)} min.\n"
        "Transkript (eine Zeile pro Abschnitt):\n" + "\n".join(zeilen)
    )
    return system, nutzer
