"""Gemeinsamer Zustand eines Server-Prozesses: Datenbank, Uhr, Tresor, Einstellungen, Modelle."""

from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from chairside import audit, db
from chairside.config import Einstellungen
from chairside.extraktion.llm import Sprachmodell
from chairside.krypto import STAMMDATEN, Tresor, lade_oder_erzeuge_kek
from chairside.pipeline.asr import Spracherkennung
from chairside.regeln import Regel, lade_regeln
from chairside.zeit import Uhr


def sha256_json(daten: Any) -> str:
    return hashlib.sha256(audit.kanonisch(daten).encode("utf-8")).hexdigest()


@dataclass
class Kern:
    conn: sqlite3.Connection
    uhr: Uhr
    e: Einstellungen
    tresor: Tresor
    daten: Path
    llm_fabrik: Callable[[], Sprachmodell]
    asr_fabrik: Callable[[], Spracherkennung]
    regel_ordner: Path | None = None
    # Bewusst Lock statt RLock: FastAPI nimmt die Sperre in der Abhängigkeit `kern` in einem Thread und gibt sie
    # nach der Antwort oft in einem anderen frei. Ein RLock wirft dann RuntimeError und bleibt für immer belegt.
    # Nicht verschachteln (nicht wiedereintrittsfähig).
    sperre: threading.Lock = field(default_factory=threading.Lock)
    _regeln: list[Regel] | None = None

    @staticmethod
    def oeffne(
        e: Einstellungen,
        daten: Path | None = None,
        uhr: Uhr | None = None,
        llm_fabrik: Callable[[], Sprachmodell] | None = None,
        asr_fabrik: Callable[[], Spracherkennung] | None = None,
    ) -> Kern:
        from chairside.extraktion.llm import erzeuge_llm
        from chairside.pipeline.asr import erzeuge_asr

        daten = (daten or Path(e.server.daten_ordner)).resolve()
        daten.mkdir(parents=True, exist_ok=True)
        daten.chmod(0o700)  # nur der Server-Benutzer
        (daten / "audio").mkdir(mode=0o700, exist_ok=True)
        uhr = uhr or Uhr()
        conn = db.oeffne(daten / "chairside.db")
        db.migriere(conn)
        kek = lade_oder_erzeuge_kek(daten / "hauptschluessel.bin")
        return Kern(
            conn=conn,
            uhr=uhr,
            e=e,
            tresor=Tresor(conn, kek, uhr),
            daten=daten,
            llm_fabrik=llm_fabrik or (lambda: erzeuge_llm(e.llm)),
            asr_fabrik=asr_fabrik
            or (lambda: erzeuge_asr(e.asr.modell, e.asr.temperaturen, e.asr.max_compression_ratio)),
        )

    def zweitverbindung(self) -> Kern:
        """Eigene DB-Verbindung für einen anderen Thread (Worker), sonst gleich."""
        conn = db.oeffne(self.daten / "chairside.db")
        return Kern(conn, self.uhr, self.e, Tresor(conn, self.tresor.kek, self.uhr), self.daten,
                    self.llm_fabrik, self.asr_fabrik, self.regel_ordner)  # fmt: skip

    @property
    def regeln(self) -> list[Regel]:
        if self._regeln is None:
            self._regeln = lade_regeln(self.regel_ordner, self.e.fach)
        return self._regeln

    def audio_pfad(self, behandlung_id: str) -> Path:
        return self.daten / "audio" / f"{behandlung_id}.csa"

    # Verschlüsselte Felder: Schlüssel = Behandlung bzw. Stammdaten, AD = Tabelle|Spalte|Zeile
    def ver(self, schluessel: str, tabelle: str, spalte: str, zeile: str, wert: Any) -> bytes:
        text = wert if isinstance(wert, str) else json.dumps(wert, ensure_ascii=False)
        return self.tresor.ver(schluessel, tabelle, spalte, zeile, text)

    def ent(self, schluessel: str, tabelle: str, spalte: str, zeile: str, geheim: bytes | None) -> str | None:
        if geheim is None:
            return None
        return self.tresor.ent_text(schluessel, tabelle, spalte, zeile, geheim)

    def ent_json(self, schluessel: str, tabelle: str, spalte: str, zeile: str, geheim: bytes | None) -> Any:
        text = self.ent(schluessel, tabelle, spalte, zeile, geheim)
        return None if text is None else json.loads(text)

    def ver_stamm(self, tabelle: str, spalte: str, zeile: str, wert: Any) -> bytes:
        return self.ver(STAMMDATEN, tabelle, spalte, zeile, wert)

    def ent_stamm(self, tabelle: str, spalte: str, zeile: str, geheim: bytes | None) -> str | None:
        return self.ent(STAMMDATEN, tabelle, spalte, zeile, geheim)

    def ereignis(self, ziel: str, typ: str, nutzlast: dict[str, Any]) -> None:
        """Nur IDs und Status (Plan 5.4). Was einen Raum betrifft (Tagesplan, Aufnahme), sieht auch die
        Zentrale (Kalender, Freigaben)."""
        ziele = [ziel, "zentrale"] if ziel.startswith("raum:") else [ziel]
        for z in ziele:
            self.conn.execute(
                "INSERT INTO ereignis (ziel, typ, nutzlast, erstellt_am) VALUES (?,?,?,?)",
                (z, typ, json.dumps(nutzlast), self.uhr.iso()),
            )
