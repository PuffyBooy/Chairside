"""asr-Prozess (Plan 2.1, 6.2–6.3): transkribiert laufende Aufnahmen schon während der Behandlung.

Jeder Schritt nimmt das neue Audio einer Behandlung seit `asr_bis_sample`, sucht Sprache (VAD je
Kanal, Kanalwahl), transkribiert nur **abgeschlossene** Abschnitte (Ende liegt mindestens
`asr_rand_s` vor dem aktuellen Ende) und schiebt `asr_bis_sample` an die Schnittstelle. Abschnitte,
die über die Schnittstelle reichen, kommen im nächsten Schritt vollständig dran. Nach dem Stopp
(`nachlauf`) wird der Rest ohne Rand verarbeitet und der Job `verarbeiten` (Extraktion) eingereiht.

Absturz: Der Stand steht in der Datenbank. Nach einem Neustart geht es bei `asr_bis_sample` weiter;
verloren geht nur der Kontext „letzter Satz desselben Sprechers“ für den nächsten Abschnitt.
Räume werden reihum bedient (Round-Robin über `ein_schritt`).
"""

from __future__ import annotations

import json
import logging
import threading
import time
from dataclasses import replace
from typing import Any

import numpy as np
from scipy.signal import butter, sosfilt

from chairside import jobs
from chairside.audio import Audio
from chairside.behandlung import speichere_abschnitt
from chairside.db import Transaktion
from chairside.kern import Kern
from chairside.live import RATE, kanal_belegung, pcm_gesamt, ueberwachen
from chairside.modelle import Abschnitt
from chairside.normalisierung import normalisiere_abschnitt
from chairside.pipeline.asr import Spracherkennung
from chairside.pipeline.halluzination import filtere
from chairside.pipeline.kanal import kanal_abschnitte
from chairside.pipeline.transkription import _kontext, _letzter_satz
from chairside.pipeline.vad import Vad, erzeuge_vad

log = logging.getLogger(__name__)


class AsrLive:
    def __init__(self, k: Kern) -> None:
        self.k = k
        self.stopp = threading.Event()
        self._asr: Spracherkennung | None = None
        self._vad: Vad | None = None
        self._kontext: dict[tuple[str, int], str] = {}
        self._glossare: dict[str, list[str]] = {}
        self._letzte_ueberwachung = 0.0
        self._warten_bis: dict[str, float] = {}  # nach Fehlern: Wartezeit pro Behandlung

    @property
    def asr(self) -> Spracherkennung:
        if self._asr is None:
            self._asr = self.k.asr_fabrik()
        return self._asr

    @property
    def vad(self) -> Vad:
        if self._vad is None:
            self._vad = erzeuge_vad(self.k.e.vad)
        return self._vad

    def _glossar(self, k: Kern, bid: str) -> list[str]:
        """Glossar mit aktiven Vokabel-Bausteinen, einmal pro Aufnahme gelesen."""
        if bid not in self._glossare:
            from chairside.lernen import einstellungen_mit_bausteinen

            self._glossare[bid] = einstellungen_mit_bausteinen(k)[0].glossar
        return self._glossare[bid]

    def ein_schritt(self) -> bool:
        """Ein Durchgang über alle laufenden Aufnahmen. True, wenn etwas transkribiert wurde."""
        jetzt = time.monotonic()
        if jetzt - self._letzte_ueberwachung >= 5:
            self._letzte_ueberwachung = jetzt
            ueberwachen(self.k)
        gearbeitet = False
        offen = self.k.conn.execute(
            "SELECT id FROM behandlung WHERE status IN ('aufnahme','nachlauf') AND asr_fertig = 0 ORDER BY status_seit"
        ).fetchall()
        for z in offen:
            bid = z["id"]
            if self._warten_bis.get(bid, 0.0) > jetzt:
                continue
            try:
                gearbeitet |= self.behandlung(bid)
            except Exception as exc:  # noqa: BLE001 – ein Raum darf die anderen nicht aufhalten
                if self.k.conn.in_transaction:
                    self.k.conn.execute("ROLLBACK")
                self._fehler_merken(bid, type(exc).__name__, jetzt)
            else:
                self._warten_bis.pop(bid, None)
                if self.k.conn.execute("SELECT asr_fehler FROM behandlung WHERE id = ?", (bid,)).fetchone()[
                    0
                ]:
                    with Transaktion(self.k.conn):
                        self.k.conn.execute(
                            "UPDATE behandlung SET asr_fehler = NULL, asr_fehlversuche = 0 WHERE id = ?",
                            (bid,),
                        )
        return gearbeitet

    def _fehler_merken(self, bid: str, code: str, jetzt: float) -> None:
        """Fehlerart (ohne Inhalt) in der DB vermerken und mit wachsender Pause neu versuchen (max. 60 s).
        Nach 3 Fehlversuchen geht ein Ereignis an Zentrale und iPad."""
        with Transaktion(self.k.conn):
            self.k.conn.execute(
                "UPDATE behandlung SET asr_fehler = ?, asr_fehlversuche = asr_fehlversuche + 1 WHERE id = ?",
                (code, bid),
            )
            z = self.k.conn.execute(
                "SELECT asr_fehlversuche, raum_id, behandler_id FROM behandlung WHERE id = ?", (bid,)
            ).fetchone()
            n = int(z["asr_fehlversuche"])
            if n == 3:
                for ziel in (f"raum:{z['raum_id']}", f"benutzer:{z['behandler_id']}"):
                    self.k.ereignis(ziel, "asr_fehler", {"behandlung_id": bid, "code": code})
        self._warten_bis[bid] = jetzt + min(60.0, 2.0 ** min(n, 6))
        log.warning("asr_fehler", extra={"behandlung_id": bid, "fehler_code": code})

    def bis_fertig(self, max_schritte: int = 1000) -> int:
        n = 0
        while n < max_schritte and self.ein_schritt():
            n += 1
        return n

    def behandlung(self, bid: str) -> bool:
        k = self.k
        b = k.conn.execute("SELECT * FROM behandlung WHERE id = ?", (bid,)).fetchone()
        final = b["status"] == "nachlauf"
        pcm, ende = pcm_gesamt(k, bid, mit_luecken=final)
        von = int(b["asr_bis_sample"])
        rand = 0 if final else int(k.e.server.asr_rand_s * RATE)
        if not final and ende - von < rand + RATE:
            return False  # noch zu wenig Neues

        roh = np.frombuffer(pcm[von * 4 : ende * 4], dtype="<i2").reshape(-1, 2).astype(np.float32) / 32768.0
        if k.e.vad.hochpass_hz > 0 and len(roh) > 64:
            sos = butter(4, k.e.vad.hochpass_hz, btype="highpass", fs=RATE, output="sos")
            roh = sosfilt(sos, roh, axis=0).astype(np.float32)
        audio = Audio(np.ascontiguousarray(roh), RATE)
        belegung = kanal_belegung(k, b)
        kanal_e = replace(k.e.kanal, links=belegung.get("L", "arzt"), rechts=belegung.get("R", "patient"))
        bereiche = kanal_abschnitte(audio, self.vad, kanal_e, k.e.vad) if len(roh) else []

        laenge_s = (ende - von) / RATE
        grenze = laenge_s if final else laenge_s - rand / RATE
        # Schnitt so legen, dass kein Abschnitt darüber reicht: offene Abschnitte und alles, was über
        # einen früheren Schnitt hinausragt, schieben ihn nach vorn (bis er stabil ist)
        schnitt = grenze
        while True:
            neu = min([schnitt] + [x.start for x in bereiche if x.ende > schnitt])
            if neu == schnitt:
                break
            schnitt = neu
        fertig = [x for x in bereiche if x.ende <= schnitt]
        neu_bis = ende if final else von + int(schnitt * RATE)

        nr0 = k.conn.execute("SELECT COUNT(*) FROM abschnitt WHERE behandlung_id = ?", (bid,)).fetchone()[0]
        neue: list[Abschnitt] = []
        kanalname = ("links", "rechts")
        rollen = (kanal_e.links, kanal_e.rechts)
        for i, ka in enumerate(fertig, start=nr0 + 1):
            a, e_ = int(ka.start * RATE), int(ka.ende * RATE)
            signal = audio.kanal(ka.kanal_index)[a:e_]
            ktx = _kontext(self._glossar(k, bid), self._kontext.get((bid, ka.kanal_index), ""),
                           k.e.fachversion.praxis_wort)  # fmt: skip
            erg = self.asr.transkribiere(signal, RATE, ktx, None)
            if erg.sprache not in k.e.asr.erlaubte_sprachen:
                erg = self.asr.transkribiere(signal, RATE, ktx, k.e.asr.standard_sprache)
            ab = Abschnitt(
                id=f"a-{i:04d}", start=round(von / RATE + ka.start, 2), ende=round(von / RATE + ka.ende, 2),
                kanal=kanalname[ka.kanal_index], sprecher=rollen[ka.kanal_index],
                sprecher_sicherheit=round(ka.sicherheit(kanal_e.dominanz_db), 2), text=erg.text.strip(),
                sprache=erg.sprache or k.e.asr.standard_sprache, avg_logprob=erg.avg_logprob,
                no_speech_prob=erg.no_speech_prob, ueberlappend=ka.ueberlappend,
            )  # fmt: skip
            filtere(ab, k.e.asr)
            if ab.verworfen_grund is None:
                normalisiere_abschnitt(ab, k.e.fachversion.zaehne)
                self._kontext[(bid, ka.kanal_index)] = _letzter_satz(ab.text)
            neue.append(ab)

        with Transaktion(k.conn):
            aktuell = k.conn.execute(
                "SELECT status, asr_bis_sample FROM behandlung WHERE id = ?", (bid,)
            ).fetchone()
            if aktuell["status"] not in ("aufnahme", "nachlauf") or aktuell["asr_bis_sample"] != von:
                return False  # inzwischen abgebrochen oder ein anderer asr-Prozess war schneller
            if aktuell["status"] == "nachlauf" and not final:
                return True  # gestoppt während dieses Schritts: nächster Schritt macht den Rest
            for i, ab in enumerate(neue, start=nr0 + 1):
                speichere_abschnitt(k, bid, i, ab)
            modelle: dict[str, Any] = json.loads(b["modellversionen"] or "{}")
            modelle["asr"] = getattr(self.asr, "name", "")
            k.conn.execute("UPDATE behandlung SET asr_bis_sample = ?, modellversionen = ? WHERE id = ?",
                           (neu_bis, json.dumps(modelle), bid))  # fmt: skip
            if neue:
                k.ereignis(
                    f"raum:{b['raum_id']}", "abschnitt_neu", {"behandlung_id": bid, "anzahl": nr0 + len(neue)}
                )
            if final:
                k.conn.execute("UPDATE behandlung SET asr_fertig = 1 WHERE id = ?", (bid,))
                jobs.einreihen(k.conn, k.uhr, "verarbeiten", {"behandlung_id": bid, "art": "live"}, prioritaet=1,
                               eindeutig=f"verarbeiten:{bid}", max_versuche=3)  # fmt: skip
                for kanal in (0, 1):
                    self._kontext.pop((bid, kanal), None)
                self._glossare.pop(bid, None)
        log.info("asr_schritt", extra={"behandlung_id": bid, "anzahl": len(neue), "status": b["status"]})
        return bool(neue) or final or neu_bis > von

    def laufe(self) -> None:
        while not self.stopp.is_set():
            try:
                if not self.ein_schritt():
                    self.stopp.wait(self.k.e.server.asr_takt_s)
            except Exception:  # noqa: BLE001
                log.exception("asr_schleife")
                self.stopp.wait(5)

    def starte_thread(self) -> threading.Thread:
        t = threading.Thread(target=self.laufe, name="asr-live", daemon=True)
        t.start()
        return t


def rueckstau_s(k: Kern) -> dict[str, float]:
    """Sekunden Audio je Raum, die noch nicht transkribiert sind (Systemstatus, Plan 6.3)."""
    erg: dict[str, float] = {}
    for b in k.conn.execute(
        "SELECT b.id, b.raum_id, b.asr_bis_sample, (SELECT MAX(start_sample + samples) FROM audio_block a"
        " WHERE a.behandlung_id = b.id) AS ende FROM behandlung b WHERE b.status IN ('aufnahme','nachlauf')"
        " AND b.asr_fertig = 0"
    ):
        erg[b["raum_id"]] = erg.get(b["raum_id"], 0.0) + max(0, (b["ende"] or 0) - b["asr_bis_sample"]) / RATE
    return erg
