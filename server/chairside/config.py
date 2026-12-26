"""Einstellungen. Eine TOML-Datei pro Installation; alles hat einen Standardwert.

Alle Schwellen stehen hier, damit sie in M0/M1 auf echten Aufnahmen eingestellt werden können,
ohne Code zu ändern.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field, fields, is_dataclass
from pathlib import Path
from typing import Any

from chairside.fach import STANDARD, Fach, lade_fach


@dataclass
class VadEinstellungen:
    verfahren: str = "silero"  # "silero" oder "energie"; fällt auf "energie" zurück, wenn silero fehlt
    schwelle: float = 0.5
    min_sprechdauer_ms: int = 250
    min_pause_ms: int = 700
    max_abschnitt_s: float = 25.0
    hochpass_hz: float = 80.0
    # nur Energie-VAD: Sprache, wenn ein Rahmen so viele dB über dem Grundrauschen liegt
    energie_ueber_rauschen_db: float = 12.0


@dataclass
class KanalEinstellungen:
    links: str = "arzt"
    rechts: str = "patient"
    dominanz_db: float = 6.0


@dataclass
class AsrEinstellungen:
    modell: str = "mlx-whisper"
    erlaubte_sprachen: list[str] = field(default_factory=lambda: ["de", "en"])
    standard_sprache: str = "de"
    temperaturen: list[float] = field(default_factory=lambda: [0.0, 0.2, 0.4])
    max_compression_ratio: float = 2.4
    # Halluzinationsfilter (Plan 6.3)
    verwerfen_no_speech_prob: float = 0.6
    verwerfen_avg_logprob: float = -1.0
    floskeln: list[str] = field(
        default_factory=lambda: [
            "Untertitel im Auftrag des ZDF",
            "Untertitel der Amara.org-Community",
            "Vielen Dank fürs Zuschauen",
            "Vielen Dank für's Zuschauen",
            "Bis zum nächsten Mal",
            "Thanks for watching",
            "Copyright WDR",
        ]
    )


@dataclass
class LlmEinstellungen:
    # "ollama:<modell>", "openai:<modell>" (z. B. mlx_lm.server) oder "fake:<datei>"
    modell: str = "ollama:qwen3.5:9b"
    url: str = "http://127.0.0.1:11434"
    timeout_s: float = 180.0
    max_ausgabe_token: int = 4000
    kontext_token: int = 16384
    denkmodus: bool = False


@dataclass
class PruefungEinstellungen:
    zitat_min_woerter: int = 3
    zitat_min_aehnlichkeit: float = 90.0
    belegdeckung_min: float = 0.6
    asr_unsicher_logprob: float = -0.8
    sprecher_sicherheit_min: float = 0.4
    max_vergessen_rueckfragen: int = 3
    # Zahn aus dem Gespräch davor als Vorschlag (nie still übernommen), höchstens so viele Sekunden zurück
    kontext_zahn_s: float = 120.0
    max_sichtbare_rueckfragen: int = 7
    leer_ab_sekunden_arztsprache: float = 120.0
    # V15 Kurzfassung: höchstens so lang, und ihre Wörter stehen zu diesem Anteil auch sonst im Eintrag
    kurzfassung_max_saetze: int = 3
    kurzfassung_max_zeichen: int = 400
    kurzfassung_deckung_min: float = 0.8
    # V8: Pflichtangaben je Therapietyp (Praxis-Einstellung, Platzhalter)
    pflicht_aufklaerung_bei: list[str] = field(
        default_factory=lambda: list(lade_fach().pflicht_aufklaerung_bei)
    )
    pflicht_praeparat_bei_anaesthesie: bool = True
    verbotene_formulierungen: list[str] = field(
        default_factory=lambda: [
            "empfohlen",
            "empfehle",
            "empfehlung",
            "sollte",
            "indiziert",
            "wahrscheinlich",
            "verdacht auf",
            "prognose",
            "vermutlich",
            "ratsam",
        ]
    )


@dataclass
class ServerEinstellungen:
    """Phase 2: Zentralserver (Plan 8, 9). Zeiten in Minuten bzw. Tagen."""

    daten_ordner: str = "../daten/server"  # DB, Hauptschlüssel, Audio, Zertifikate; nie ins Repo
    host: str = "0.0.0.0"
    port: int = 8443
    praxis_name: str = "Praxis Platzhalter"
    sitzung_ipad_min: int = 15
    sitzung_mac_min: int = 60
    pin_laenge: int = 6
    # Argon2id laut Plan 8.3: 64 MiB, 3 Durchläufe, 1 Thread
    pin_argon_speicher_kib: int = 65536
    pin_argon_zeit: int = 3
    pin_sperre_nach: int = 5
    pin_sperre_min: int = 5
    pin_dauerhaft_nach: int = 10
    kopplungscode_min: int = 10
    challenge_s: int = 60
    # Löschfristen (Plan 9.4, Vorschlag, Anwalt prüfen)
    frist_inhalte_tage: int = 30
    frist_abbruch_tage: int = 7
    frist_audio_tage: int = 7
    # Schema 1.1: Kurzfassung für den nächsten Termin (ein Recall liegt oft 6–12 Monate später) und
    # erledigte Aufgaben. Vorschlag, Anwalt prüfen (Plan 9.4).
    frist_kurzfassung_tage: int = 400
    frist_aufgaben_tage: int = 30
    # Live-Aufnahme (Plan 5.3, 11)
    ack_intervall_s: float = 2.0
    pegel_intervall_s: float = 1.0
    unterbrochen_nach_s: int = 60
    auto_stopp_nach_min: int = 45
    max_aufnahme_min: int = 180  # Schutz gegen vergessene Aufnahmen (> 8 h Puffer am iPad)
    # Live-Transkription: ein Abschnitt gilt als abgeschlossen, wenn er so weit vor dem Ende liegt
    asr_rand_s: float = 1.5
    asr_takt_s: float = 1.0
    asr_eingebaut: bool = True  # asr-Prozess als Thread im API-Prozess (Entwicklung)
    # Worker im selben Prozess wie die API (Entwicklung). Auf dem Server eigener Prozess (Plan 2.1).
    worker_eingebaut: bool = True
    worker_takt_s: float = 1.0


@dataclass
class Einstellungen:
    # Fachversion dieses Servers (chairside/fach): "zahnmedizin" oder "urologie"
    fach: str = STANDARD
    vad: VadEinstellungen = field(default_factory=VadEinstellungen)
    kanal: KanalEinstellungen = field(default_factory=KanalEinstellungen)
    asr: AsrEinstellungen = field(default_factory=AsrEinstellungen)
    llm: LlmEinstellungen = field(default_factory=LlmEinstellungen)
    pruefung: PruefungEinstellungen = field(default_factory=PruefungEinstellungen)
    server: ServerEinstellungen = field(default_factory=ServerEinstellungen)
    # Praxis-Glossar: geht in den Whisper-Kontext und in den Prompt (Platzhalter, mit der Praxis ergänzen)
    glossar: list[str] = field(default_factory=lambda: list(lade_fach().glossar))

    @staticmethod
    def fuer(fach: str) -> Einstellungen:
        """Standardwerte einer Fachversion (Glossar, Pflichtangaben)."""
        f = lade_fach(fach)
        e = Einstellungen(fach=f.id, glossar=list(f.glossar))
        e.pruefung.pflicht_aufklaerung_bei = list(f.pflicht_aufklaerung_bei)
        return e

    @property
    def fachversion(self) -> Fach:
        return lade_fach(self.fach)


def _setze(ziel: Any, werte: dict[str, Any], pfad: str = "") -> None:
    namen = {f.name for f in fields(ziel)}
    for schluessel, wert in werte.items():
        if schluessel not in namen:
            raise ValueError(f"Unbekannte Einstellung: {pfad}{schluessel}")
        aktuell = getattr(ziel, schluessel)
        if is_dataclass(aktuell) and isinstance(wert, dict):
            _setze(aktuell, wert, f"{pfad}{schluessel}.")
        else:
            setattr(ziel, schluessel, wert)


def lade_einstellungen(datei: Path | None = None, fach: str | None = None) -> Einstellungen:
    """Lädt Standardwerte und überschreibt sie mit der TOML-Datei, falls angegeben oder vorhanden.

    `fach` (Kommandozeile) geht vor `fach` in der Datei. Nennt die Kommandozeile ein anderes Fach als die
    Datei, gelten Glossar und Pflichtangaben der Datei nicht: Sie gehören zum anderen Fach.
    """
    if datei is None:
        kandidat = Path("chairside.toml")
        datei = kandidat if kandidat.exists() else None
    if datei is not None:
        with open(datei, "rb") as f:
            werte = tomllib.load(f)
        aus_datei = str(werte.get("fach", STANDARD))
        if fach and fach != aus_datei:
            werte.pop("glossar", None)
            if isinstance(werte.get("pruefung"), dict):
                werte["pruefung"].pop("pflicht_aufklaerung_bei", None)
        werte["fach"] = fach or aus_datei
        einst = Einstellungen.fuer(werte["fach"])
        _setze(einst, werte)
        return einst
    return Einstellungen.fuer(fach or STANDARD)
