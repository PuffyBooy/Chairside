"""Sprachmodell hinter einer Schnittstelle. Das kleine Modell zum Testen und das große auf dem
Server (ab M1-Abnahme) sind nur ein anderer Eintrag in der Konfiguration.

- `ollama:<modell>`  Ollama mit strukturierter Ausgabe (`format` = JSON-Schema)
- `openai:<modell>`  OpenAI-kompatibler Server im LAN/localhost, z. B. `mlx_lm.server`
- `fake:<datei>`     liest die Antwort aus einer Datei (Tests, Vorführung ohne Modell)
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Protocol

import httpx

from chairside.config import LlmEinstellungen


class LlmFehler(RuntimeError):
    pass


class Sprachmodell(Protocol):
    name: str

    def erzeuge_json(self, system: str, nutzer: str, schema: dict[str, Any]) -> str: ...


def _nur_lokal(url: str) -> None:
    """Gesundheitsdaten verlassen nie den Rechner bzw. das Praxisnetz."""
    host = httpx.URL(url).host
    lokal = host in {"127.0.0.1", "localhost", "::1"} or host.endswith(".local")
    privat = host.startswith(("10.", "192.168.")) or any(host.startswith(f"172.{i}.") for i in range(16, 32))
    if not (lokal or privat):
        raise LlmFehler(f"Nur lokale Modelle erlaubt, nicht {host}")


def ohne_refs(schema: dict[str, Any]) -> dict[str, Any]:
    """Ersetzt lokale `$ref` durch die Definition. Manche Grammatik-Umsetzer kennen `$ref` nicht."""
    defs = schema.get("$defs", {})

    def ersetze(knoten: Any) -> Any:
        if isinstance(knoten, dict):
            if "$ref" in knoten:
                return ersetze(defs[str(knoten["$ref"]).rsplit("/", 1)[-1]])
            return {k: ersetze(v) for k, v in knoten.items() if k not in ("$defs", "$schema", "$id")}
        if isinstance(knoten, list):
            return [ersetze(x) for x in knoten]
        return knoten

    ergebnis: dict[str, Any] = ersetze(schema)
    return ergebnis


class OllamaLlm:
    def __init__(self, modell: str, e: LlmEinstellungen) -> None:
        _nur_lokal(e.url)
        self.name = f"ollama:{modell}"
        self.modell = modell
        self.e = e

    def erzeuge_json(self, system: str, nutzer: str, schema: dict[str, Any]) -> str:
        nutzlast: dict[str, Any] = {
            "model": self.modell,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": nutzer}],
            "format": ohne_refs(schema),
            "stream": False,
            "think": self.e.denkmodus,
            "options": {
                "temperature": 0,
                "num_ctx": self.e.kontext_token,
                "num_predict": self.e.max_ausgabe_token,
            },
        }
        try:
            antwort = httpx.post(f"{self.e.url}/api/chat", json=nutzlast, timeout=self.e.timeout_s)
            if antwort.status_code == 400 and "think" in antwort.text:
                nutzlast.pop("think")  # Modell ohne Denkmodus
                antwort = httpx.post(f"{self.e.url}/api/chat", json=nutzlast, timeout=self.e.timeout_s)
        except httpx.HTTPError as exc:
            raise LlmFehler(f"Ollama nicht erreichbar unter {self.e.url}: {exc}") from exc
        if antwort.status_code != 200:
            raise LlmFehler(f"Ollama antwortet {antwort.status_code}: {antwort.text[:300]}")
        inhalt = antwort.json().get("message", {}).get("content", "")
        return str(inhalt)


class OpenAiKompatibelLlm:
    def __init__(self, modell: str, e: LlmEinstellungen) -> None:
        _nur_lokal(e.url)
        self.name = f"openai:{modell}"
        self.modell = modell
        self.e = e

    def erzeuge_json(self, system: str, nutzer: str, schema: dict[str, Any]) -> str:
        nutzlast = {
            "model": self.modell,
            "messages": [
                {
                    "role": "system",
                    "content": system
                    + "\n\nJSON-Schema:\n"
                    + json.dumps(ohne_refs(schema), ensure_ascii=False),
                },
                {"role": "user", "content": nutzer},
            ],
            "temperature": 0,
            "max_tokens": self.e.max_ausgabe_token,
        }
        try:
            antwort = httpx.post(f"{self.e.url}/v1/chat/completions", json=nutzlast, timeout=self.e.timeout_s)
        except httpx.HTTPError as exc:
            raise LlmFehler(f"Modellserver nicht erreichbar unter {self.e.url}: {exc}") from exc
        if antwort.status_code != 200:
            raise LlmFehler(f"Modellserver antwortet {antwort.status_code}: {antwort.text[:300]}")
        text = str(antwort.json()["choices"][0]["message"]["content"]).strip()
        if text.startswith("```"):
            text = text.strip("`").removeprefix("json").strip()
        return text


class FakeLlm:
    def __init__(self, datei: str) -> None:
        self.name = f"fake:{Path(datei).name}"
        self.datei = Path(datei)

    def erzeuge_json(self, system: str, nutzer: str, schema: dict[str, Any]) -> str:
        return self.datei.read_text(encoding="utf-8")


def erzeuge_llm(e: LlmEinstellungen, angabe: str | None = None) -> Sprachmodell:
    angabe = angabe or e.modell
    art, _, modell = angabe.partition(":")
    if art == "ollama":
        return OllamaLlm(modell, e)
    if art == "openai":
        return OpenAiKompatibelLlm(modell, e)
    if art == "fake":
        return FakeLlm(modell)
    raise ValueError(f"Unbekanntes Sprachmodell '{angabe}'. Erwartet ollama:…, openai:… oder fake:…")
