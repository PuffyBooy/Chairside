"""Gesamter Durchlauf (M1): Aufnahme oder Transkript → Entwurf, Rückfragen, Leistungen, Kartei-Text."""

from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, BinaryIO

from chairside.audio import ist_mono_dupliziert, lade_audio
from chairside.config import Einstellungen
from chairside.extraktion import ExtraktionsErgebnis, extrahiere
from chairside.extraktion.llm import Sprachmodell
from chairside.kartei import kartei_text
from chairside.modelle import Transkript
from chairside.normalisierung import normalisiere_abschnitt
from chairside.pipeline.asr import Spracherkennung
from chairside.pipeline.transkription import transkribiere
from chairside.pipeline.vad import erzeuge_vad
from chairside.pruefung import PruefErgebnis, pruefe
from chairside.regeln import Leistung, berechne_leistungen, lade_regeln

log = logging.getLogger(__name__)


@dataclass
class Durchlauf:
    transkript: Transkript
    extraktion: ExtraktionsErgebnis
    pruefung: PruefErgebnis
    leistungen: list[Leistung]
    kartei: str
    hinweise: list[str]


def transkript_aus_audio(
    pfad: Path | BinaryIO, asr: Spracherkennung, e: Einstellungen
) -> tuple[Transkript, list[str]]:
    audio = lade_audio(pfad, e.vad.hochpass_hz)
    hinweise = []
    if ist_mono_dupliziert(audio):
        hinweise.append("Aufnahme ist Mono: keine Kanaltrennung, alle Abschnitte gelten als links (Ärzt:in).")
    return transkribiere(audio, erzeuge_vad(e.vad), asr, e), hinweise


def transkript_aus_datei(pfad: Path, zaehne: bool = True) -> Transkript:
    t = Transkript.aus_dict(json.loads(pfad.read_text(encoding="utf-8")))
    for a in t.abschnitte:
        if not a.text_norm:
            normalisiere_abschnitt(a, zaehne)
    return t


def verarbeite_transkript(
    transkript: Transkript, llm: Sprachmodell, e: Einstellungen, regel_ordner: Path | None = None
) -> Durchlauf:
    ex = extrahiere(transkript, llm, e)
    pr = pruefe(transkript, ex.entwurf, e, ex.erfolgreich)
    leistungen = berechne_leistungen(pr.entwurf, lade_regeln(regel_ordner, e.fach))
    return Durchlauf(transkript, ex, pr, leistungen, kartei_text(pr.entwurf, len(pr.rueckfragen)), [])


def _json(pfad: Path, daten: Any) -> None:
    pfad.write_text(json.dumps(daten, ensure_ascii=False, indent=2), encoding="utf-8")


def transkript_text(t: Transkript) -> str:
    zeilen = []
    for a in t.abschnitte:
        marke = f" [verworfen: {a.verworfen_grund}]" if a.verworfen_grund else ""
        ueber = " [überlappend]" if a.ueberlappend else ""
        zeilen.append(f"{a.id} {a.zeit()} {a.sprecher.upper():8} {a.text}{marke}{ueber}")
    return "\n".join(zeilen)


def schreibe_ergebnis(d: Durchlauf, ordner: Path, llm_name: str) -> None:
    ordner.mkdir(parents=True, exist_ok=True)
    _json(ordner / "transkript.json", d.transkript.als_dict())
    (ordner / "transkript.txt").write_text(transkript_text(d.transkript), encoding="utf-8")
    _json(ordner / "entwurf_modell.json", d.extraktion.entwurf)
    _json(ordner / "entwurf.json", d.pruefung.entwurf)
    _json(ordner / "rueckfragen.json", [asdict(r) for r in d.pruefung.rueckfragen])
    _json(ordner / "leistungen.json", [asdict(x) for x in d.leistungen])
    (ordner / "kartei.txt").write_text(d.kartei, encoding="utf-8")

    t = d.transkript
    gueltig = t.gueltige()
    z = [
        "# Chairside – Ergebnis",
        "",
        f"- Aufnahme: {t.dauer_s / 60:.1f} min, {len(gueltig)} Abschnitte ({len(t.abschnitte) - len(gueltig)} verworfen)",
        f"- Spracherkennung: {t.asr_modell or '–'}"
        + (
            f", {t.asr_sekunden:.0f} s Rechenzeit (Echtzeitfaktor {t.asr_sekunden / t.dauer_s:.2f})"
            if t.asr_sekunden
            else ""
        ),
        f"- Sprachmodell: {llm_name}, {d.extraktion.sekunden:.0f} s, {d.extraktion.versuche} Versuch(e)"
        + ("" if d.extraktion.erfolgreich else " – **fehlgeschlagen**"),
        f"- Zitate gültig: {d.pruefung.zitate_gueltig} von {d.pruefung.zitate_gesamt}",
        f"- Rückfragen: {len(d.pruefung.rueckfragen)}",
        "",
    ]
    for h in d.hinweise + ([d.pruefung.hinweis] if d.pruefung.hinweis else []):
        z.append(f"> {h}")
    z += ["", "## Kartei-Text", "", "```", d.kartei or "(leer)", "```", "", "## Rückfragen", ""]
    for i, r in enumerate(d.pruefung.rueckfragen, 1):
        z.append(f"{i}. **{r.typ}** ({r.regel}) {r.frage}")
        for q in r.zitate:
            z.append(f"   - {q['zeit']} {q['abschnitt']}: „{q['zitat']}“")
        if r.knoepfe:
            z.append(f"   - Knöpfe: {' · '.join(r.knoepfe)}")
    z += ["", "## Leistungen (Platzhalter-Regeln)", ""]
    z += [f"- {x.position} ×{x.anzahl} {x.hinweis} ({x.regel_id})" for x in d.leistungen] or ["- keine"]
    if not d.extraktion.erfolgreich and d.extraktion.fehler:
        z += ["", "## Fehler der Extraktion", ""] + [f"- {f}" for f in d.extraktion.fehler[:10]]
    (ordner / "ergebnis.md").write_text("\n".join(z) + "\n", encoding="utf-8")
