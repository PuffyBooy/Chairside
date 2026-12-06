"""Kleines JSON-Patch (RFC 6902) für Änderungen am Entwurf: nur add, remove, replace."""

from __future__ import annotations

import copy
from typing import Any

from chairside.fehler import Problem


def _teile(pfad: str) -> list[str]:
    if not pfad.startswith("/"):
        raise Problem(422, "patch_ungueltig", f"Pfad muss mit / beginnen: {pfad}")
    return [t.replace("~1", "/").replace("~0", "~") for t in pfad[1:].split("/")]


def _eltern(doc: Any, teile: list[str]) -> Any:
    for t in teile[:-1]:
        if isinstance(doc, list):
            doc = doc[int(t)]
        elif isinstance(doc, dict):
            doc = doc[t]
        else:
            raise KeyError(t)
    return doc


def wende_an(dokument: dict[str, Any], ops: list[dict[str, Any]]) -> dict[str, Any]:
    doc = copy.deepcopy(dokument)
    for op in ops:
        art, pfad = op.get("op"), str(op.get("path", ""))
        teile = _teile(pfad)
        try:
            eltern = _eltern(doc, teile)
            letzter = teile[-1]
            if art == "replace":
                if isinstance(eltern, list):
                    eltern[int(letzter)] = op["value"]
                else:
                    if letzter not in eltern:
                        raise KeyError(letzter)
                    eltern[letzter] = op["value"]
            elif art == "add":
                if isinstance(eltern, list):
                    eltern.insert(len(eltern) if letzter == "-" else int(letzter), op["value"])
                else:
                    eltern[letzter] = op["value"]
            elif art == "remove":
                if isinstance(eltern, list):
                    del eltern[int(letzter)]
                else:
                    del eltern[letzter]
            else:
                raise Problem(422, "patch_ungueltig", f"Nur add, remove, replace erlaubt, nicht {art}")
        except (KeyError, IndexError, ValueError, TypeError) as exc:
            raise Problem(422, "patch_ungueltig", f"Pfad {pfad} passt nicht zum Entwurf") from exc
    return doc
