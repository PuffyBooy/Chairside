"""Auswertungsläufe für M0 (Spracherkennung vergleichen) und M1 (Extraktion messen)."""

from __future__ import annotations

import json
import platform
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from statistics import median

from chairside.config import Einstellungen
from chairside.eval.golden import lade_set
from chairside.eval.metriken import (
    ExtraktionsZaehlung,
    ZahnZaehlung,
    extraktion_vergleichen,
    fachbegriffe,
    wortfehlerrate,
    zaehne_vergleichen,
)
from chairside.extraktion.llm import erzeuge_llm
from chairside.modelle import Transkript
from chairside.pipeline.asr import erzeuge_asr
from chairside.verarbeitung import (
    schreibe_ergebnis,
    transkript_aus_audio,
    transkript_aus_datei,
    verarbeite_transkript,
)


def _prozent(x: float | None) -> str:
    return "–" if x is None else f"{100 * x:.1f} %"


def _kanaltext(t: Transkript, kanal: str) -> str:
    return " ".join(a.text for a in t.gueltige() if a.kanal == kanal)


@dataclass
class AsrSumme:
    wer_arzt: list[float] = field(default_factory=list)
    wer_patient: list[float] = field(default_factory=list)
    zaehne: ZahnZaehlung = field(default_factory=ZahnZaehlung)
    fach_gefunden: int = 0
    fach_gesamt: int = 0
    audio_s: float = 0.0
    rechen_s: float = 0.0
    zeilen: list[str] = field(default_factory=list)


def eval_asr(set_ordner: Path, modelle: list[str], e: Einstellungen, bericht_ordner: Path) -> Path:
    aufnahmen = [a for a in lade_set(set_ordner) if a.audio]
    if not aufnahmen:
        raise FileNotFoundError(f"Keine Aufnahmen (aufnahme.wav) in {set_ordner}")
    summen: dict[str, AsrSumme] = {}
    for modell in modelle:
        asr = erzeuge_asr(modell, e.asr.temperaturen, e.asr.max_compression_ratio)
        s = summen[modell] = AsrSumme()
        for a in aufnahmen:
            assert a.audio is not None
            t, _ = transkript_aus_audio(a.audio, asr, e)
            ziel = set_ordner / "_ergebnisse" / modell.replace(":", "_").replace("/", "_")
            ziel.mkdir(parents=True, exist_ok=True)
            (ziel / f"{a.name}.transkript.json").write_text(
                json.dumps(t.als_dict(), ensure_ascii=False, indent=2), encoding="utf-8"
            )
            hyp_arzt, hyp_pat = _kanaltext(t, "links"), _kanaltext(t, "rechts")
            ref_arzt, ref_pat = a.referenz("arzt"), a.referenz("patient")
            w_a = wortfehlerrate(ref_arzt, hyp_arzt) if ref_arzt else None
            w_p = wortfehlerrate(ref_pat, hyp_pat) if ref_pat else None
            if w_a is not None:
                s.wer_arzt.append(w_a)
            if w_p is not None:
                s.wer_patient.append(w_p)
            z = zaehne_vergleichen(ref_arzt or "", hyp_arzt)
            s.zaehne += z
            g, n = fachbegriffe(ref_arzt or "", hyp_arzt, e.glossar)
            s.fach_gefunden += g
            s.fach_gesamt += n
            s.audio_s += t.dauer_s
            s.rechen_s += t.asr_sekunden
            rf = a.meta.get("rauschfilter", "–")
            s.zeilen.append(
                f"| {a.name} | {rf} | {_prozent(w_a)} | {_prozent(w_p)} | {z.richtig}+{z.als_rueckfrage}/{z.referenz} "
                f"| {z.falsch_eindeutig} | {t.asr_sekunden / max(t.dauer_s, 1e-6):.2f} |"
            )
    datum = datetime.now().strftime("%Y-%m-%d-%H%M")
    zeilen = [
        f"# M0 Spracherkennung – {set_ordner.name} – {datum}",
        "",
        f"Rechner: {platform.machine()} {platform.system()} {platform.release()} · Aufnahmen: {len(aufnahmen)}",
        "",
        "Nur Zahlen, keine Inhalte. Abnahme M0 (Vorschlag): Wortfehlerrate Arzt-Kanal ≤ 15 %, "
        "Zahnnummern ≥ 95 % richtig oder als Rückfrage erkannt.",
        "",
        "| Modell | WER Arzt (Median) | WER Patient (Median) | Zahnnummern | davon Rückfrage | falsch eindeutig | Fachbegriffe | Echtzeitfaktor |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for modell, s in summen.items():
        wa = median(s.wer_arzt) if s.wer_arzt else None
        wp = median(s.wer_patient) if s.wer_patient else None
        fach = s.fach_gefunden / s.fach_gesamt if s.fach_gesamt else None
        zeilen.append(
            f"| {modell} | {_prozent(wa)} | {_prozent(wp)} | {_prozent(s.zaehne.quote())} "
            f"| {s.zaehne.als_rueckfrage} | {s.zaehne.falsch_eindeutig} | {_prozent(fach)} | {s.rechen_s / max(s.audio_s, 1e-6):.2f} |"
        )
    for modell, s in summen.items():
        zeilen += [
            "",
            f"## {modell} je Aufnahme",
            "",
            "| Aufnahme | DJI-Rauschfilter | WER Arzt | WER Patient | Zähne richtig+Rückfrage/Referenz | falsch eindeutig | Echtzeitfaktor |",
            "|---|---|---|---|---|---|---|",
            *s.zeilen,
        ]
    zeilen += [
        "",
        "Lesehilfe: Echtzeitfaktor 0,10 heißt 10 min Audio in 1 min. „falsch eindeutig“ sind Zahnnummern, "
        "die sicher erkannt wurden, aber nicht gesagt wurden; das sind die gefährlichen Fehler.",
    ]
    bericht_ordner.mkdir(parents=True, exist_ok=True)
    ziel = bericht_ordner / f"{datum}-asr-{set_ordner.name}.md"
    ziel.write_text("\n".join(zeilen) + "\n", encoding="utf-8")
    return ziel


def eval_extraktion(
    set_ordner: Path, llm_angabe: str, quelle: str, e: Einstellungen, bericht_ordner: Path
) -> Path:
    """`quelle`: "referenz" (referenz_transkript.json) oder ein ASR-Modellname (vorher eval asr laufen lassen)."""
    llm = erzeuge_llm(e.llm, llm_angabe)
    summe = ExtraktionsZaehlung()
    rueckfragen_je: list[int] = []
    zeiten: list[float] = []
    zitate = [0, 0]
    zeilen_je: list[str] = []
    for a in lade_set(set_ordner):
        ref_p = a.ordner / "referenz_eintrag.json"
        if not ref_p.exists():
            continue
        if quelle == "referenz":
            t_p = a.ordner / "referenz_transkript.json"
        else:
            t_p = (
                set_ordner
                / "_ergebnisse"
                / quelle.replace(":", "_").replace("/", "_")
                / f"{a.name}.transkript.json"
            )
        if not t_p.exists():
            continue
        t = transkript_aus_datei(t_p)
        d = verarbeite_transkript(t, llm, e)
        schreibe_ergebnis(d, set_ordner / "_ergebnisse" / "extraktion" / a.name, llm.name)
        mit_frage = {r.feld for r in d.pruefung.rueckfragen}
        z = extraktion_vergleichen(
            d.pruefung.entwurf, json.loads(ref_p.read_text(encoding="utf-8")), mit_frage
        )
        z.rueckfragen = len(d.pruefung.rueckfragen)
        summe += z
        rueckfragen_je.append(z.rueckfragen)
        zeiten.append(d.extraktion.sekunden)
        zitate[0] += d.pruefung.zitate_gueltig
        zitate[1] += d.pruefung.zitate_gesamt
        zeilen_je.append(
            f"| {a.name} | {z.richtig}/{z.vorhergesagt} | {z.richtig}/{z.referenz} | {z.still_falsch} | {z.rueckfragen} | {d.extraktion.sekunden:.0f} s |"
        )
    if not zeilen_je:
        raise FileNotFoundError("Keine Aufnahme mit referenz_eintrag.json und passendem Transkript gefunden.")
    p = summe.richtig / summe.vorhergesagt if summe.vorhergesagt else None
    r = summe.richtig / summe.referenz if summe.referenz else None
    still = summe.still_falsch / summe.vorhergesagt if summe.vorhergesagt else None
    datum = datetime.now().strftime("%Y-%m-%d-%H%M")
    zeilen = [
        f"# M1 Extraktion – {set_ordner.name} – {datum}",
        "",
        f"Sprachmodell: {llm.name} · Transkript-Quelle: {quelle} · Rechner: {platform.machine()} {platform.system()}",
        "",
        "Nur Zahlen, keine Inhalte. Abnahme M1 (Vorschlag, auf dem Server mit Zielmodell): stille Fehler ≤ 2 % der Felder, "
        "Median ≤ 3 Rückfragen, Entwurf ≤ 90 s.",
        "",
        "| Kennzahl | Wert |",
        "|---|---|",
        f"| **stille Fehler** (falsches Feld ohne Rückfrage) | **{summe.still_falsch} ({_prozent(still)})** |",
        f"| Precision (Befund/Therapie) | {_prozent(p)} |",
        f"| Recall (Befund/Therapie) | {_prozent(r)} |",
        f"| Rückfragen je Behandlung (Median) | {median(rueckfragen_je):.1f} |",
        f"| Zitate gültig vor Prüfung | {_prozent(zitate[0] / zitate[1] if zitate[1] else None)} |",
        f"| Zeit bis Entwurf (Median) | {median(zeiten):.0f} s |",
        "",
        "| Aufnahme | richtig/vorhergesagt | richtig/Referenz | still falsch | Rückfragen | Zeit |",
        "|---|---|---|---|---|---|",
        *zeilen_je,
        "",
        "Hinweis: Mit einem kleinen Testmodell sagen diese Zahlen wenig über das Zielmodell auf dem Server. "
        "Sie zeigen, dass die Messung funktioniert.",
    ]
    bericht_ordner.mkdir(parents=True, exist_ok=True)
    ziel = bericht_ordner / f"{datum}-extraktion-{set_ordner.name}.md"
    ziel.write_text("\n".join(zeilen) + "\n", encoding="utf-8")
    return ziel
