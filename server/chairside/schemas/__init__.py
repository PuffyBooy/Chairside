"""JSON-Schemas: Vertrag zwischen Server, Modell und (ab M3) Apps."""

from __future__ import annotations

import json
from functools import cache
from importlib import resources
from typing import Any


@cache
def lade_schema(name: str) -> dict[str, Any]:
    text = resources.files(__package__).joinpath(f"{name}.schema.json").read_text(encoding="utf-8")
    daten: dict[str, Any] = json.loads(text)
    return daten
