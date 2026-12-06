from __future__ import annotations

import json
from typing import Any

import pytest

from chairside.config import Einstellungen, LlmEinstellungen
from chairside.extraktion import extrahiere, leerer_entwurf, validiere
from chairside.extraktion.llm import LlmFehler, OllamaLlm, erzeuge_llm, ohne_refs
from chairside.extraktion.prompt import baue_prompt
from chairside.schemas import lade_schema
from tests.conftest import BEISPIELE, mache_transkript


class FolgeLlm:
    name = "folge"

    def __init__(self, antworten: list[str]) -> None:
        self.antworten = antworten
        self.aufrufe: list[str] = []

    def erzeuge_json(self, system: str, nutzer: str, schema: dict[str, Any]) -> str:
        self.aufrufe.append(nutzer)
        return self.antworten.pop(0)


T = mache_transkript([("arzt", "Die Füllung auf dem Sechser unten links ist undicht.")])


def test_beispielantwort_ist_schemagueltig() -> None:
    assert validiere(json.loads((BEISPIELE / "rollenspiel-01.modellantwort.json").read_text())) == []
    assert validiere(json.loads((BEISPIELE / "rollenspiel-01.referenz_eintrag.json").read_text())) == []


def test_schema_kennt_keine_empfehlung() -> None:
    e = leerer_entwurf()
    e["empfehlung"] = "Krone"
    assert validiere(e)
    e = leerer_entwurf()
    e["befunde"] = [{"zahn_fdi": "19", "flaechen": [], "beschreibung": "x", "belege": []}]
    assert validiere(e)


def test_zweiter_versuch_mit_fehlermeldung(einst: Einstellungen) -> None:
    llm = FolgeLlm(["{kaputt", json.dumps(leerer_entwurf())])
    erg = extrahiere(T, llm, einst)
    assert erg.erfolgreich and erg.versuche == 2
    assert "ungültig" in llm.aufrufe[1]


def test_zweimal_ungueltig_gibt_leeren_entwurf(einst: Einstellungen) -> None:
    llm = FolgeLlm(['{"schema_version": "1.0"}', '{"schema_version": "2.0"}'])
    erg = extrahiere(T, llm, einst)
    assert not erg.erfolgreich
    assert erg.entwurf == leerer_entwurf()


def test_prompt_enthaelt_annotation_und_keine_namen(einst: Einstellungen) -> None:
    system, nutzer = baue_prompt(T, einst.glossar)
    assert "[a-0001 | 00:05 | ARZT]" in nutzer
    assert "{zahn: 36}" in nutzer
    assert "Keine Diagnose" in system


def test_ohne_refs() -> None:
    s = ohne_refs(lade_schema("eintrag"))
    assert "$ref" not in json.dumps(s)
    assert "$defs" not in s


@pytest.mark.parametrize("url", ["https://api.example.com", "http://8.8.8.8:11434"])
def test_nur_lokale_modelle(url: str) -> None:
    with pytest.raises(LlmFehler):
        OllamaLlm("x", LlmEinstellungen(url=url))


def test_lokale_adressen_erlaubt() -> None:
    for url in ("http://127.0.0.1:11434", "http://chairside.local:8080", "http://192.168.1.20:11434"):
        OllamaLlm("x", LlmEinstellungen(url=url))


def test_erzeuge_llm() -> None:
    assert erzeuge_llm(LlmEinstellungen(), "ollama:qwen3.5:9b").name == "ollama:qwen3.5:9b"
    with pytest.raises(ValueError):
        erzeuge_llm(LlmEinstellungen(), "cloud:gpt")


class _Antwort:
    def __init__(self, code: int, daten: dict[str, Any] | None = None, text: str = "") -> None:
        self.status_code = code
        self._daten = daten or {}
        self.text = text

    def json(self) -> dict[str, Any]:
        return self._daten


def test_ollama_anfrage_und_rueckfall_ohne_denkmodus(monkeypatch: pytest.MonkeyPatch) -> None:
    gesendet: list[dict[str, Any]] = []

    def post(url: str, json: dict[str, Any], timeout: float) -> _Antwort:  # noqa: A002
        gesendet.append(dict(json))
        if "think" in json:
            return _Antwort(400, text='"model" does not support thinking')
        return _Antwort(200, {"message": {"content": '{"ok": 1}'}})

    monkeypatch.setattr("chairside.extraktion.llm.httpx.post", post)
    llm = OllamaLlm("qwen3.5:9b", LlmEinstellungen())
    assert llm.erzeuge_json("s", "n", lade_schema("eintrag")) == '{"ok": 1}'
    assert gesendet[0]["think"] is False
    assert gesendet[0]["options"]["temperature"] == 0
    assert "$ref" not in str(gesendet[0]["format"])
    assert "think" not in gesendet[1]
