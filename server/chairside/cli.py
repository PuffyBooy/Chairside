"""Kommandozeile: `uv run chairside …`. Hilfe mit `uv run chairside --help`."""

from __future__ import annotations

import argparse
import importlib.util
import logging
import platform
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import httpx

from chairside.config import lade_einstellungen
from chairside.fach import FAECHER

REPO = Path(__file__).resolve().parents[2]
BERICHTE = REPO / "eval" / "berichte"


def _verarbeite(args: argparse.Namespace) -> int:
    from chairside.extraktion.llm import erzeuge_llm
    from chairside.pipeline.asr import erzeuge_asr
    from chairside.verarbeitung import (
        schreibe_ergebnis,
        transkript_aus_audio,
        transkript_aus_datei,
        verarbeite_transkript,
    )

    e = lade_einstellungen(args.config, args.fach)
    eingabe: Path = args.eingabe
    hinweise: list[str] = []
    if eingabe.suffix == ".json":
        t = transkript_aus_datei(eingabe, e.fachversion.zaehne)
    else:
        asr = erzeuge_asr(args.asr or e.asr.modell, e.asr.temperaturen, e.asr.max_compression_ratio)
        print(f"Spracherkennung mit {asr.name} …", file=sys.stderr)
        t, hinweise = transkript_aus_audio(eingabe, asr, e)
    llm = erzeuge_llm(e.llm, args.llm)
    print(f"Entwurf mit {llm.name} …", file=sys.stderr)
    d = verarbeite_transkript(t, llm, e, args.regeln)
    d.hinweise = hinweise
    ziel = args.aus or Path("ausgabe") / f"{datetime.now():%Y-%m-%d-%H%M%S}-{eingabe.stem}"
    schreibe_ergebnis(d, ziel, llm.name)
    print((ziel / "ergebnis.md").read_text(encoding="utf-8"))
    print(f"Alle Dateien: {ziel}", file=sys.stderr)
    if args.kopieren and shutil.which("pbcopy"):
        subprocess.run(["pbcopy"], input=d.kartei.encode("utf-8"), check=True)
        print("Kartei-Text ist in der Zwischenablage.", file=sys.stderr)
    return 0


def _transkribiere(args: argparse.Namespace) -> int:
    from chairside.pipeline.asr import erzeuge_asr
    from chairside.verarbeitung import transkript_aus_audio, transkript_text

    e = lade_einstellungen(args.config, args.fach)
    asr = erzeuge_asr(args.asr or e.asr.modell, e.asr.temperaturen, e.asr.max_compression_ratio)
    t, hinweise = transkript_aus_audio(args.eingabe, asr, e)
    for h in hinweise:
        print(f"Hinweis: {h}", file=sys.stderr)
    print(transkript_text(t))
    print(f"\n{t.dauer_s:.0f} s Audio, {t.asr_sekunden:.0f} s Rechenzeit ({asr.name})", file=sys.stderr)
    return 0


def _eval(args: argparse.Namespace) -> int:
    from chairside.eval.laeufe import eval_asr, eval_extraktion

    e = lade_einstellungen(args.config, args.fach)
    if args.art == "asr":
        ziel = eval_asr(args.set, [m.strip() for m in args.modelle.split(",")], e, args.berichte)
    else:
        ziel = eval_extraktion(args.set, args.llm or e.llm.modell, args.quelle, e, args.berichte)
    print(ziel.read_text(encoding="utf-8"))
    print(f"Bericht: {ziel}", file=sys.stderr)
    return 0


def _testaudio(args: argparse.Namespace) -> int:
    from chairside.testaudio import erzeuge

    print(f"Geschrieben: {erzeuge(args.drehbuch, args.golden)}")
    return 0


def _kombiniere(args: argparse.Namespace) -> int:
    from chairside.kombinieren import kombiniere

    v = kombiniere(args.arzt, args.patient, args.ziel)
    print(f"Geschrieben: {args.ziel} (Versatz {v:+.3f} s ausgeglichen)")
    return 0


def _regeln(args: argparse.Namespace) -> int:
    from chairside.regeln import fuehre_regeltests_aus, lade_regeln

    # Ohne eigenen Ordner: die Platzhalter-Sätze aller Fächer
    regeln = lade_regeln(args.ordner) if args.ordner else [r for f in FAECHER for r in lade_regeln(fach=f)]
    fehler = fuehre_regeltests_aus(regeln)
    for f in fehler:
        print(f"ROT  {f}")
    print(f"{len(regeln)} Regeln, {sum(len(r.tests) for r in regeln)} Testfälle, {len(fehler)} Fehler")
    return 1 if fehler else 0


def _einrichtung(args: argparse.Namespace) -> int:
    e = lade_einstellungen(args.config, args.fach)
    ok = True

    def zeile(gut: bool, text: str, tipp: str = "") -> None:
        nonlocal ok
        ok &= gut
        print(f"{'✓' if gut else '✗'} {text}" + (f"\n    → {tipp}" if not gut and tipp else ""))

    print(f"Rechner: {platform.system()} {platform.machine()}, Python {platform.python_version()}")
    mac = platform.system() == "Darwin" and platform.machine() == "arm64"
    if mac:
        try:
            ram = (
                int(subprocess.run(["sysctl", "-n", "hw.memsize"], capture_output=True, text=True).stdout)
                / 2**30
            )
            zeile(ram >= 15, f"Arbeitsspeicher {ram:.0f} GB", "unter 16 GB: nur qwen3.5:4b verwenden")
        except ValueError:
            pass
        zeile(
            importlib.util.find_spec("mlx_whisper") is not None,
            "mlx-whisper installiert",
            "uv sync --extra mac",
        )
        zeile(shutil.which("say") is not None, "macOS-Sprachausgabe für Testaudio")
    else:
        zeile(
            importlib.util.find_spec("faster_whisper") is not None,
            "faster-whisper installiert",
            "uv sync --extra nvidia",
        )
    vad_ok = importlib.util.find_spec("silero_vad") is not None
    zeile(
        vad_ok or e.vad.verfahren != "silero",
        "Silero VAD installiert",
        "uv sync --extra silero (sonst einfache Energie-VAD)",
    )
    art, _, modell = e.llm.modell.partition(":")
    if art == "ollama":
        try:
            tags = httpx.get(f"{e.llm.url}/api/tags", timeout=3).json().get("models", [])
            namen = {t["name"] for t in tags}
            zeile(True, f"Ollama läuft ({e.llm.url})")
            zeile(
                modell in namen or f"{modell}:latest" in namen,
                f"Modell {modell} geladen",
                f"ollama pull {modell}",
            )
        except httpx.HTTPError:
            zeile(False, "Ollama läuft", "Ollama-App starten oder `ollama serve`")
    print("\nAlles bereit." if ok else "\nBitte die markierten Punkte erledigen.")
    return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="chairside", description="Chairside: Pipeline (M0/M1) und Server (M2), alles lokal."
    )
    p.add_argument(
        "--config", type=Path, default=None, help="TOML-Datei (Standard: ./chairside.toml, falls vorhanden)"
    )
    p.add_argument("--fach", choices=sorted(FAECHER), help="Fachversion (Standard: fach in der TOML-Datei)")
    p.add_argument("-v", "--ausfuehrlich", action="store_true")
    sub = p.add_subparsers(dest="befehl", required=True)

    s = sub.add_parser("einrichtung", help="prüft, ob alles installiert ist")
    s.set_defaults(f=_einrichtung)

    s = sub.add_parser(
        "verarbeite", help="Aufnahme (.wav) oder Transkript (.json) → Entwurf, Rückfragen, Kartei-Text"
    )
    s.add_argument("eingabe", type=Path)
    s.add_argument("--asr", help="z. B. mlx-whisper, mlx-whisper-german, faster-whisper, voxtral-mini")
    s.add_argument("--llm", help="z. B. ollama:qwen3.5:9b oder fake:datei.json")
    s.add_argument("--aus", type=Path, help="Ausgabeordner (Standard: ausgabe/<zeit>-<name>)")
    s.add_argument("--regeln", type=Path, help="Ordner mit eigenen Leistungsregeln (YAML)")
    s.add_argument("--kopieren", action="store_true", help="Kartei-Text in die Zwischenablage (Mac)")
    s.set_defaults(f=_verarbeite)

    s = sub.add_parser("transkribiere", help="nur Spracherkennung, Ausgabe als Text")
    s.add_argument("eingabe", type=Path)
    s.add_argument("--asr")
    s.set_defaults(f=_transkribiere)

    s = sub.add_parser("eval", help="Golden Set auswerten (M0: asr, M1: extraktion)")
    s.add_argument("art", choices=["asr", "extraktion"])
    s.add_argument("--set", type=Path, required=True, help="Ordner des Golden Sets")
    s.add_argument(
        "--modelle", default="mlx-whisper,mlx-whisper-german", help="ASR-Modelle, mit Komma getrennt"
    )
    s.add_argument("--llm")
    s.add_argument(
        "--quelle", default="referenz", help="Transkript für die Extraktion: referenz oder ASR-Modellname"
    )
    s.add_argument("--berichte", type=Path, default=BERICHTE)
    s.set_defaults(f=_eval)

    s = sub.add_parser("testaudio", help="künstliche Stereo-Aufnahme aus einem Drehbuch (nur Mac)")
    s.add_argument("drehbuch", type=Path)
    s.add_argument("golden", type=Path, help="Zielordner, z. B. ../daten/golden-test/synth-01")
    s.set_defaults(f=_testaudio)

    s = sub.add_parser("kombiniere", help="zwei Mono-Aufnahmen der DJI-Sender zu einer Stereo-Datei")
    s.add_argument("arzt", type=Path, help="Aufnahme von Sender 1 (Ärzt:in)")
    s.add_argument("patient", type=Path, help="Aufnahme von Sender 2 (Patient:in)")
    s.add_argument("ziel", type=Path, help="z. B. ../daten/golden/r01/aufnahme.wav")
    s.set_defaults(f=_kombiniere)

    s = sub.add_parser("regeln", help="Testfälle der Leistungsregeln ausführen")
    s.add_argument("--ordner", type=Path)
    s.set_defaults(f=_regeln)

    from chairside.server import baue_parser

    baue_parser(sub)

    args = p.parse_args(argv)
    logging.basicConfig(
        level=logging.INFO if args.ausfuehrlich else logging.WARNING, format="%(levelname)s %(message)s"
    )
    try:
        rc: int = args.f(args)
    except (RuntimeError, FileNotFoundError, ValueError, httpx.HTTPError) as exc:
        print(f"Fehler: {exc}", file=sys.stderr)
        return 2
    return rc


if __name__ == "__main__":
    sys.exit(main())
