"""Audio → Transkript: VAD pro Kanal, Kanalwahl, Spracherkennung, Halluzinationsfilter, Normalisierung."""

from __future__ import annotations

import logging
import time

from chairside.audio import Audio
from chairside.config import Einstellungen
from chairside.modelle import Abschnitt, Transkript
from chairside.normalisierung import normalisiere_abschnitt
from chairside.pipeline.asr import Spracherkennung
from chairside.pipeline.halluzination import filtere
from chairside.pipeline.kanal import kanal_abschnitte
from chairside.pipeline.vad import Vad

log = logging.getLogger(__name__)
MAX_KONTEXT_ZEICHEN = 600  # grob ≤ 220 Token


def _kontext(glossar: list[str], vorher: str, praxis_wort: str = "Zahnarztpraxis") -> str:
    teile = []
    if glossar:
        teile.append(f"{praxis_wort}. Begriffe: " + ", ".join(glossar) + ".")
    if vorher:
        teile.append(vorher)
    return " ".join(teile)[-MAX_KONTEXT_ZEICHEN:]


def _letzter_satz(text: str) -> str:
    saetze = [s for s in text.replace("!", ".").replace("?", ".").split(".") if s.strip()]
    return (saetze[-1].strip() + ".") if saetze else ""


def transkribiere(audio: Audio, vad: Vad, asr: Spracherkennung, e: Einstellungen) -> Transkript:
    rollen = (e.kanal.links, e.kanal.rechts)
    kanalname = ("links", "rechts")
    letzter: dict[int, str] = {0: "", 1: ""}
    abschnitte: list[Abschnitt] = []
    rechenzeit = 0.0
    for nr, ka in enumerate(kanal_abschnitte(audio, vad, e.kanal, e.vad), start=1):
        a, b = int(ka.start * audio.rate), int(ka.ende * audio.rate)
        signal = audio.kanal(ka.kanal_index)[a:b]
        t0 = time.perf_counter()
        kontext = _kontext(e.glossar, letzter[ka.kanal_index], e.fachversion.praxis_wort)
        erg = asr.transkribiere(signal, audio.rate, kontext, None)
        if erg.sprache not in e.asr.erlaubte_sprachen:
            erg = asr.transkribiere(signal, audio.rate, kontext, e.asr.standard_sprache)
        rechenzeit += time.perf_counter() - t0
        abschnitt = Abschnitt(
            id=f"a-{nr:04d}",
            start=round(ka.start, 2),
            ende=round(ka.ende, 2),
            kanal=kanalname[ka.kanal_index],
            sprecher=rollen[ka.kanal_index],
            sprecher_sicherheit=round(ka.sicherheit(e.kanal.dominanz_db), 2),
            text=erg.text.strip(),
            sprache=erg.sprache or e.asr.standard_sprache,
            avg_logprob=erg.avg_logprob,
            no_speech_prob=erg.no_speech_prob,
            ueberlappend=ka.ueberlappend,
        )
        filtere(abschnitt, e.asr)
        if abschnitt.verworfen_grund is None:
            normalisiere_abschnitt(abschnitt, e.fachversion.zaehne)
            letzter[ka.kanal_index] = _letzter_satz(abschnitt.text)
        abschnitte.append(abschnitt)
        log.info(
            "%s %s %s: %s",
            abschnitt.id,
            abschnitt.zeit(),
            abschnitt.sprecher,
            abschnitt.verworfen_grund or "ok",
        )
    return Transkript(abschnitte, audio.dauer_s, getattr(asr, "name", ""), rechenzeit)
