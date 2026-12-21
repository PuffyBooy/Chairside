"""Lernen nur mit Zustimmung (Plan 7.5): Bausteine statt Nachtrainieren.

Umgesetzt ist der Baustein `vokabular`: Wörter, die Ärzt:innen in Einträgen immer wieder gleich
nachtragen, werden vorgeschlagen; erst nach „Übernehmen“ durch eine Ärztin / einen Arzt wirken sie, und
zwar als Glossar für die Spracherkennung (Whisper-Kontext) und für das Sprachmodell. Ärzt:innen können
Wörter auch direkt eintragen (dann gilt das Eintragen als Zustimmung).

Inhalte sind mit dem Stammdatenschlüssel verschlüsselt. Jeder Baustein hat Versionen; die Behandlung merkt
sich, mit welchen Bausteinen ihr Entwurf entstand (`behandlung.bausteinversionen`).
"""

from __future__ import annotations

import dataclasses
import json
import re
from collections import defaultdict
from typing import Any

from chairside import audit
from chairside.auth import Sitzung
from chairside.config import Einstellungen
from chairside.db import Transaktion
from chairside.fehler import Problem, nicht_gefunden, rolle_fehlt
from chairside.kern import Kern
from chairside.zeit import ulid

TYPEN = ("vokabular",)
MIN_KORREKTUREN = 3  # in so vielen verschiedenen Behandlungen gleich nachgetragen (Plan 7.5)
_WORT = re.compile(r"[A-Za-zÄÖÜäöüß][A-Za-zÄÖÜäöüß\-]{3,}")


def _zeile(bid: str, version: int) -> str:
    return f"{bid}:{version}"


def _lies(k: Kern, r: Any) -> dict[str, Any]:
    inhalt = json.loads(
        k.ent_stamm("lernbaustein", "inhalt_enc", _zeile(r["id"], r["version"]), r["inhalt_enc"]) or "{}"
    )
    return {
        "id": r["id"],
        "version": r["version"],
        "typ": r["typ"],
        "wort": inhalt.get("wort", ""),
        "herkunft": r["herkunft"],
        "status": r["status"],
        "entschieden_am": r["entschieden_am"],
    }


def _aktuelle(k: Kern) -> list[Any]:
    """Je Baustein nur die neueste Version."""
    return k.conn.execute(
        "SELECT l.* FROM lernbaustein l JOIN (SELECT id, MAX(version) AS v FROM lernbaustein GROUP BY id) m"
        " ON l.id = m.id AND l.version = m.v ORDER BY l.id"
    ).fetchall()


def aktive_vokabeln(k: Kern) -> tuple[list[str], dict[str, int]]:
    """Aktive Wörter und ihre Bausteinversionen (für `behandlung.bausteinversionen`)."""
    woerter, versionen = [], {}
    for r in _aktuelle(k):
        if r["typ"] == "vokabular" and r["status"] == "aktiv":
            woerter.append(_lies(k, r)["wort"])
            versionen[r["id"]] = r["version"]
    return woerter, versionen


def einstellungen_mit_bausteinen(k: Kern) -> tuple[Einstellungen, dict[str, int]]:
    """Einstellungen mit dem Glossar aus der Konfiguration plus den aktiven Vokabel-Bausteinen."""
    woerter, versionen = aktive_vokabeln(k)
    if not woerter:
        return k.e, {}
    glossar = list(dict.fromkeys([*k.e.glossar, *woerter]))
    return dataclasses.replace(k.e, glossar=glossar), versionen


def _neu(k: Kern, bid: str, version: int, typ: str, inhalt: dict[str, Any], herkunft: str, status: str,
         von: str | None) -> None:  # fmt: skip
    k.conn.execute(
        "INSERT INTO lernbaustein (id, version, typ, inhalt_enc, herkunft, status, entschieden_von, entschieden_am)"
        " VALUES (?,?,?,?,?,?,?,?)",
        (bid, version, typ, k.ver_stamm("lernbaustein", "inhalt_enc", _zeile(bid, version), inhalt), herkunft,
         status, von, k.uhr.iso() if von else None),
    )  # fmt: skip


def _schon_da(k: Kern) -> set[str]:
    return {_lies(k, r)["wort"].casefold() for r in _aktuelle(k)} | {g.casefold() for g in k.e.glossar}


def liste(k: Kern, s: Sitzung, status: str | None) -> list[dict[str, Any]]:
    if not s.hat("arzt"):
        raise rolle_fehlt()
    with Transaktion(k.conn):
        vorschlaege_berechnen(k)
    return [x for x in (_lies(k, r) for r in _aktuelle(k)) if not status or x["status"] == status]


def anlegen(k: Kern, s: Sitzung, typ: str, wort: str) -> dict[str, Any]:
    if not s.hat("arzt"):
        raise rolle_fehlt()
    if typ not in TYPEN:
        raise Problem(422, "typ_ungueltig", "Bisher gibt es nur Bausteine vom Typ vokabular")
    wort = wort.strip()
    if not 2 <= len(wort) <= 60:
        raise Problem(422, "wort_ungueltig", "Ein Wort oder kurzer Begriff, 2 bis 60 Zeichen")
    with Transaktion(k.conn):
        if wort.casefold() in _schon_da(k):
            raise Problem(409, "schon_vorhanden", "Das Wort gibt es schon (im Glossar oder als Baustein)")
        bid = ulid(k.uhr)
        _neu(k, bid, 1, typ, {"wort": wort}, f"manuell:{s.benutzer_id}", "aktiv", s.benutzer_id)
        audit.schreibe(k.conn, k.uhr, s.benutzer_id, "baustein_angelegt", "lernbaustein", bid, {"typ": typ},
                       geraet_id=s.geraet_id)  # fmt: skip
    return _lies(k, _aktuelle_zeile(k, bid))


def _aktuelle_zeile(k: Kern, bid: str) -> Any:
    r = k.conn.execute(
        "SELECT * FROM lernbaustein WHERE id = ? ORDER BY version DESC LIMIT 1", (bid,)
    ).fetchone()
    if r is None:
        raise nicht_gefunden("Baustein")
    return r


def entscheiden(k: Kern, s: Sitzung, bid: str, aktion: str) -> dict[str, Any]:
    """`uebernehmen` (Vorschlag → aktiv), `ablehnen` (Vorschlag → abgelehnt), `entfernen` (aktiv → abgelöst).
    Jede Entscheidung ist eine neue Version; alte Entwürfe behalten ihre Bausteinversion."""
    if not s.hat("arzt"):
        raise rolle_fehlt()
    ziel = {"uebernehmen": ("vorgeschlagen", "aktiv"), "ablehnen": ("vorgeschlagen", "abgelehnt"),
            "entfernen": ("aktiv", "abgeloest")}.get(aktion)  # fmt: skip
    if ziel is None:
        raise Problem(422, "aktion_ungueltig", "aktion muss uebernehmen, ablehnen oder entfernen sein")
    with Transaktion(k.conn):
        r = _aktuelle_zeile(k, bid)
        if r["status"] != ziel[0]:
            raise Problem(409, "zustand_ungueltig", f"Der Baustein ist {r['status']}, nicht {ziel[0]}")
        inhalt = {"wort": _lies(k, r)["wort"]}
        _neu(k, bid, r["version"] + 1, r["typ"], inhalt, r["herkunft"], ziel[1], s.benutzer_id)
        audit.schreibe(k.conn, k.uhr, s.benutzer_id, f"baustein_{aktion}", "lernbaustein", bid,
                       {"version": r["version"] + 1}, geraet_id=s.geraet_id)  # fmt: skip
    return _lies(k, _aktuelle_zeile(k, bid))


def _wert(doc: Any, pfad: str) -> Any:
    for t in pfad.lstrip("/").split("/"):
        t = t.replace("~1", "/").replace("~0", "~")
        try:
            doc = doc[int(t)] if isinstance(doc, list) else doc[t]
        except (KeyError, IndexError, ValueError, TypeError):
            return None
    return doc


def nachgetragene_woerter(alt: dict[str, Any], ops: list[dict[str, Any]]) -> set[str]:
    """Wörter, die eine Änderung neu in ein Textfeld schreibt (vorher nicht im selben Feld)."""
    neu: set[str] = set()
    for op in ops:
        if op.get("op") != "replace" or not isinstance(op.get("value"), str):
            continue
        vorher = _wert(alt, str(op.get("path", "")))
        vorher_woerter = {w.casefold() for w in _WORT.findall(vorher if isinstance(vorher, str) else "")}
        neu |= {w for w in _WORT.findall(op["value"]) if w.casefold() not in vorher_woerter}
    return neu


def vorschlaege_berechnen(k: Kern) -> int:
    """Wörter, die in mindestens `MIN_KORREKTUREN` Behandlungen von Hand nachgetragen wurden, als Vorschlag.
    Läuft in der Transaktion des Aufrufers. Gelöschte Inhalte (Fristen) fallen von selbst heraus."""
    zaehler: dict[str, set[str]] = defaultdict(set)
    schreibweise: dict[str, str] = {}
    for r in k.conn.execute(
        "SELECT e.*, v.inhalt_enc AS vorher_enc, v.id AS vorher_id FROM entwurf e"
        " JOIN entwurf v ON v.behandlung_id = e.behandlung_id AND v.version = e.version - 1"
        " WHERE e.aenderung_enc IS NOT NULL AND e.inhalt_enc IS NOT NULL AND v.inhalt_enc IS NOT NULL"
    ):
        bid = r["behandlung_id"]
        try:
            ops = k.ent_json(bid, "entwurf", "aenderung_enc", r["id"], r["aenderung_enc"]) or []
            alt = k.ent_json(bid, "entwurf", "inhalt_enc", r["vorher_id"], r["vorher_enc"]) or {}
        except Exception:  # noqa: BLE001 – Schlüssel nach Löschfrist vernichtet
            continue
        for w in nachgetragene_woerter(alt, ops):
            zaehler[w.casefold()].add(bid)
            schreibweise.setdefault(w.casefold(), w)
    vorhanden = _schon_da(k)
    neu = 0
    for schluessel, behandlungen in sorted(zaehler.items()):
        if len(behandlungen) >= MIN_KORREKTUREN and schluessel not in vorhanden:
            _neu(k, ulid(k.uhr), 1, "vokabular", {"wort": schreibweise[schluessel]},
                 f"korrektur:{len(behandlungen)}", "vorgeschlagen", None)  # fmt: skip
            neu += 1
    return neu
