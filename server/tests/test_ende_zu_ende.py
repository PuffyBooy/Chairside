"""Kompletter Durchlauf mit Fake-ASR und Fake-LLM (Plan 12.2), plus Kanarienwort-Test (12.3)."""

from __future__ import annotations

import json
import logging
from pathlib import Path

import pytest

from chairside.cli import main
from chairside.config import Einstellungen
from chairside.eval.laeufe import eval_asr, eval_extraktion
from chairside.extraktion.llm import FakeLlm
from chairside.pipeline.asr.fake import FakeAsr
from chairside.verarbeitung import schreibe_ergebnis, transkript_aus_audio, verarbeite_transkript
from tests.conftest import BEISPIELE
from tests.test_audio_kanal import schreibe

KANARIE = "Zwetschkenröster"


def test_audio_bis_kartei(tmp_path: Path, einst: Einstellungen, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    wav = schreibe(tmp_path / "a.wav", [("arzt", 2.0), ("patient", 1.5), ("arzt", 2.0)])
    asr = FakeAsr(
        [
            "Die Füllung auf dem Sechser unten links ist undicht.",
            f"Mir tut es weh, {KANARIE}.",
            "Ich mache eine Kompositfüllung auf sechsunddreißig mesial-okklusal.",
        ]
    )
    t, hinweise = transkript_aus_audio(wav, asr, einst)
    assert hinweise == []
    assert [a.sprecher for a in t.gueltige()] == ["arzt", "patient", "arzt"]
    antwort = {
        "schema_version": "1.1", "kurzfassung": None, "anlass": None, "anamnese_aenderungen": [],
        "aufklaerung": [], "aufgaben": [],
        "folgetermin": None, "nicht_zuordenbar": [],
        "befunde": [{"zahn_fdi": "36", "flaechen": [], "beschreibung": "Füllung undicht",
                     "belege": [{"abschnitt": "a-0001", "zitat": "Füllung auf dem Sechser unten links ist undicht"}]}],
        "therapie": [{"typ": "fuellung", "zahn_fdi": "36", "flaechen": ["M", "O"], "material": "Komposit",
                      "anaesthesie": None, "beschreibung": "Kompositfüllung",
                      "belege": [{"abschnitt": "a-0003", "zitat": "Kompositfüllung auf sechsunddreißig mesial-okklusal"}]}],
    }  # fmt: skip
    (tmp_path / "antwort.json").write_text(json.dumps(antwort), encoding="utf-8")
    d = verarbeite_transkript(t, FakeLlm(str(tmp_path / "antwort.json")), einst)
    assert d.extraktion.erfolgreich
    assert d.pruefung.rueckfragen == []
    assert "Therapie 36 MO: Kompositfüllung, Komposit" in d.kartei
    assert [x.position for x in d.leistungen] == ["POS-0002"]
    schreibe_ergebnis(d, tmp_path / "aus", "fake")
    for datei in (
        "transkript.json",
        "entwurf.json",
        "rueckfragen.json",
        "leistungen.json",
        "kartei.txt",
        "ergebnis.md",
    ):
        assert (tmp_path / "aus" / datei).exists()
    # Datenschutz: Inhalte tauchen in keinem Log auf
    assert KANARIE not in caplog.text
    assert "undicht" not in caplog.text


def test_cli_beispiel_ohne_modell(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    rc = main(
        [
            "verarbeite",
            str(BEISPIELE / "rollenspiel-01.transkript.json"),
            "--llm", f"fake:{BEISPIELE / 'rollenspiel-01.modellantwort.json'}",
            "--aus", str(tmp_path / "aus"),
        ]
    )  # fmt: skip
    assert rc == 0
    aus = capsys.readouterr().out
    assert "zahn_unklar" in aus  # "Oben der Sechser" darf nicht still zu 26 werden
    assert "Befund ?:" in aus
    assert "Wurzelbehandlung empfohlen" not in (tmp_path / "aus" / "kartei.txt").read_text()


def test_cli_regeln() -> None:
    assert main(["regeln"]) == 0


def test_eval_laeufe(tmp_path: Path, einst: Einstellungen, monkeypatch: pytest.MonkeyPatch) -> None:
    golden = tmp_path / "golden"
    a = golden / "synth-01"
    a.mkdir(parents=True)
    schreibe(a / "aufnahme.wav", [("arzt", 2.0), ("patient", 1.5)])
    (a / "referenz_arzt.txt").write_text("Die Füllung auf sechsunddreißig ist undicht.", encoding="utf-8")
    (a / "referenz_patient.txt").write_text("Es tut weh.", encoding="utf-8")
    texte = ["Die Füllung auf 36 ist undicht.", "Es tut weh."]
    monkeypatch.setattr("chairside.eval.laeufe.erzeuge_asr", lambda *a, **k: FakeAsr(list(texte)))
    bericht = eval_asr(golden, ["fake"], einst, tmp_path / "berichte")
    inhalt = bericht.read_text(encoding="utf-8")
    assert "| fake | 0.0 % | 0.0 % | 100.0 %" in inhalt
    assert "undicht" not in inhalt  # Bericht nur mit Zahlen

    (a / "referenz_eintrag.json").write_text(
        (BEISPIELE / "rollenspiel-01.referenz_eintrag.json").read_text(), encoding="utf-8"
    )
    (a / "referenz_transkript.json").write_text(
        (BEISPIELE / "rollenspiel-01.transkript.json").read_text(), encoding="utf-8"
    )
    bericht = eval_extraktion(
        golden,
        f"fake:{BEISPIELE / 'rollenspiel-01.modellantwort.json'}",
        "referenz",
        einst,
        tmp_path / "berichte",
    )
    inhalt = bericht.read_text(encoding="utf-8")
    assert "stille Fehler" in inhalt
    assert "**0 (0.0 %)**" in inhalt
