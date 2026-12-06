"""Löschfristen und Crypto-Shredding (Plan 9.4). Läuft im Worker (stündlich) und per
`chairside server loeschen`. Ergebnis ist ein Löschbericht ohne Inhalte."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from chairside import audit, aufgaben
from chairside.behandlung import loesche_audio
from chairside.db import Transaktion
from chairside.kern import Kern
from chairside.zeit import aus_iso
from chairside.zustand import wechsel

ENC_SPALTEN = {
    "abschnitt": ("text_enc", "text_norm_enc"),
    "entwurf": ("inhalt_enc", "aenderung_enc"),
    "rueckfrage": ("frage_enc", "zitate_enc", "vorschlaege_enc", "antwort_enc"),
}


def loesche_inhalte(k: Kern, bid: str, akteur: str) -> None:
    """(1) DEK vernichten, (2) verschlüsselte Spalten leeren, (3) Audio weg, (5) Audit.
    Schritt (4) `incremental_vacuum` macht `loeschlauf` am Ende einmal."""
    k.tresor.vernichte(bid)
    for tabelle, spalten in ENC_SPALTEN.items():
        k.conn.execute(
            f"UPDATE {tabelle} SET {', '.join(f'{s} = NULL' for s in spalten)} WHERE behandlung_id = ?",
            (bid,),
        )
    loesche_audio(k, bid, akteur, "frist")
    k.conn.execute("UPDATE behandlung SET inhalte_geloescht_am = ? WHERE id = ?", (k.uhr.iso(), bid))
    audit.schreibe(k.conn, k.uhr, akteur, "inhalte_geloescht", "behandlung", bid)


def loeschlauf(k: Kern) -> dict[str, Any]:
    f = k.e.server
    jetzt = k.uhr.jetzt()
    bericht: dict[str, Any] = {"zeitpunkt": k.uhr.iso(), "audio_geloescht": [], "inhalte_geloescht": [],
                               "warnungen": [], "ueberfaellig": []}  # fmt: skip
    akteur = "system:loeschung"
    with Transaktion(k.conn):
        # Audio: nach Übergabe/Abbruch sofort (Sicherheitsnetz), sonst spätestens nach frist_audio_tage
        for b in k.conn.execute(
            "SELECT id, status, aufnahme_start FROM behandlung WHERE audio_geloescht_am IS NULL AND aufnahme_start IS NOT NULL"
        ).fetchall():
            alter = jetzt - aus_iso(b["aufnahme_start"])
            if b["status"] in ("uebertragen", "abgeschlossen", "abgebrochen") or alter >= timedelta(
                days=f.frist_audio_tage
            ):
                loesche_audio(k, b["id"], akteur, "frist")
                bericht["audio_geloescht"].append(b["id"])
            elif alter >= timedelta(days=f.frist_audio_tage - 2):
                bericht["warnungen"].append({"behandlung_id": b["id"], "grund": "audio_wird_bald_geloescht"})
        # Inhalte: 30 Tage nach Übertragung, 7 Tage nach Abbruch
        for b in k.conn.execute(
            "SELECT id, status, status_seit FROM behandlung WHERE inhalte_geloescht_am IS NULL"
            " AND status IN ('uebertragen','abgebrochen')"
        ).fetchall():
            tage = f.frist_inhalte_tage if b["status"] == "uebertragen" else f.frist_abbruch_tage
            if jetzt - aus_iso(b["status_seit"]) >= timedelta(days=tage):
                loesche_inhalte(k, b["id"], akteur)
                if b["status"] == "uebertragen":
                    wechsel(k.conn, k.uhr, b["id"], "abgeschlossen", akteur)
                bericht["inhalte_geloescht"].append(b["id"])
        # Nicht freigegeben nach 5 Tagen: Warnung an Behandler:in (Plan 11)
        for b in k.conn.execute(
            "SELECT id, behandler_id, status_seit FROM behandlung WHERE status IN ('rueckfragen','bereit')"
        ).fetchall():
            if jetzt - aus_iso(b["status_seit"]) >= timedelta(days=5):
                bericht["warnungen"].append({"behandlung_id": b["id"], "grund": "nicht_freigegeben"})
        # Überfällig = hätte gelöscht sein müssen, ist es aber nicht (z. B. Datei nicht löschbar)
        for b in k.conn.execute("SELECT id FROM behandlung WHERE audio_geloescht_am IS NOT NULL").fetchall():
            if k.audio_pfad(b["id"]).exists():
                bericht["ueberfaellig"].append({"behandlung_id": b["id"], "grund": "audio_datei_noch_da"})
        # Kurzfassungen und erledigte Aufgaben (eigene Fristen, Stammdaten-Schlüssel)
        aufgaben.loeschlauf(k, bericht)
        if bericht["audio_geloescht"] or bericht["inhalte_geloescht"]:
            audit.schreibe(k.conn, k.uhr, akteur, "loeschlauf", "system", "loeschung",
                           {"anzahl": len(bericht["audio_geloescht"]) + len(bericht["inhalte_geloescht"])})  # fmt: skip
    k.conn.execute("PRAGMA incremental_vacuum")
    return bericht
