"""Ablauf einer Behandlung am Server (Plan 4, 5.2, 7.2, 8.5): anlegen, Aufnahme annehmen, verarbeiten,
Entwurf und Rückfragen, Freigabe, Übergabe per Kopieren, Abbruch.

Phase 2 nimmt eine fertige Aufnahme (WAV) oder ein Transkript (JSON) als Datei an. Das Live-Protokoll
über WebSocket (Plan 5.3) kommt mit der iPad-App in M3; der Container für Audio ist schon derselbe.
"""

from __future__ import annotations

import io
import json
import logging
import re
from dataclasses import asdict
from typing import Any

import numpy as np

from chairside import audit, auth, jobs
from chairside import aufgaben as aufgaben_
from chairside.audio import lade_audio
from chairside.auth import Sitzung
from chairside.db import Transaktion
from chairside.extraktion import SCHEMA_VERSION, auf_aktuellen_stand, validiere
from chairside.fach import fach_von
from chairside.fehler import Problem, nicht_gefunden, rolle_fehlt
from chairside.jsonpatch import wende_an
from chairside.kartei import arztbrief_text, kartei_text
from chairside.kern import Kern, sha256_json
from chairside.krypto import SchluesselFehlt
from chairside.live import RATE, neues_aufnahme_token
from chairside.modelle import Abschnitt, Annotation, Transkript
from chairside.pruefung.urologie import SEITEN, SICHERHEITEN, seite_ersetzen
from chairside.regeln import berechne_leistungen
from chairside.stammdaten import gueltige_einwilligung
from chairside.zeit import aus_iso, ulid
from chairside.zustand import VOR_FREIGABE, wechsel

log = logging.getLogger(__name__)

AUFNAHME_ARTEN = ("wav", "transkript")
UEBERGABE_ADAPTER = ("zwischenablage", "windows_helfer")
UEBERGABE_ABGLEICH = ("fenstertitel", "nummer", "von_hand")
_FLAECHE = re.compile(r"^[MOIDBL]{1,5}$")
FDI_GUELTIG = re.compile(r"^([1-4][1-8]|[5-8][1-5])$")


# ── Hilfen ────────────────────────────────────────────────────────────────
def _b(k: Kern, bid: str) -> Any:
    b = k.conn.execute("SELECT * FROM behandlung WHERE id = ?", (bid,)).fetchone()
    if b is None:
        raise nicht_gefunden("Behandlung")
    return b


def _darf_sehen(s: Sitzung, b: Any) -> None:
    """A und S sehen Behandlungen. Ein iPad sieht nur Behandlungen seines Raums."""
    if not s.hat("arzt", "assistenz"):
        raise rolle_fehlt()
    if s.geraet_typ == "ipad" and s.raum_id != b["raum_id"]:
        raise Problem(403, "anderer_raum", "Diese Behandlung gehört zu einem anderen Raum")


def _arzt_eigen(s: Sitzung, b: Any) -> None:
    if not s.hat("arzt"):
        raise rolle_fehlt()
    if b["behandler_id"] != s.benutzer_id:
        # Vertretungsregel ist offen (Plan Q7); bis dahin nur die eigene Behandlung
        raise Problem(403, "nicht_eigene_behandlung", "Nur die behandelnde Ärztin / der behandelnde Arzt")


def _entwurf(k: Kern, bid: str) -> tuple[int, dict[str, Any]]:
    z = k.conn.execute(
        "SELECT * FROM entwurf WHERE behandlung_id = ? ORDER BY version DESC LIMIT 1", (bid,)
    ).fetchone()
    if z is None:
        raise Problem(409, "kein_entwurf", "Es gibt noch keinen Entwurf")
    try:
        inhalt = k.ent_json(bid, "entwurf", "inhalt_enc", z["id"], z["inhalt_enc"])
    except SchluesselFehlt as exc:
        raise Problem(410, "inhalte_geloescht", "Die Inhalte dieser Behandlung sind gelöscht") from exc
    if inhalt is None:
        raise Problem(410, "inhalte_geloescht", "Die Inhalte dieser Behandlung sind gelöscht")
    return int(z["version"]), auf_aktuellen_stand(inhalt)


def _speichere_entwurf(k: Kern, bid: str, version: int, inhalt: dict[str, Any], von: str,
                       aenderung: list[dict[str, Any]] | None = None) -> None:  # fmt: skip
    eid = ulid(k.uhr)
    k.conn.execute(
        "INSERT INTO entwurf (id, behandlung_id, version, inhalt_enc, inhalt_sha256, erzeugt_von, aenderung_enc,"
        " erzeugt_am) VALUES (?,?,?,?,?,?,?,?)",
        (eid, bid, version, k.ver(bid, "entwurf", "inhalt_enc", eid, inhalt), sha256_json(inhalt), von,
         k.ver(bid, "entwurf", "aenderung_enc", eid, aenderung) if aenderung else None, k.uhr.iso()),
    )  # fmt: skip


def _leistungen_neu(k: Kern, bid: str, version: int, inhalt: dict[str, Any]) -> None:
    """Vorschläge neu berechnen; von Hand gestrichene bleiben gestrichen (gleiche Position und Zahn)."""
    gestrichen = {(r["position"], r["zahn_fdi"]) for r in k.conn.execute(
        "SELECT position, zahn_fdi FROM leistung_vorschlag WHERE behandlung_id = ? AND status = 'gestrichen'", (bid,))}  # fmt: skip
    k.conn.execute(
        "DELETE FROM leistung_vorschlag WHERE behandlung_id = ? AND status IN ('vorgeschlagen','gestrichen')",
        (bid,),
    )
    for x in berechne_leistungen(inhalt, k.regeln):
        status = "gestrichen" if (x.position, x.zahn_fdi) in gestrichen else "vorgeschlagen"
        k.conn.execute(
            "INSERT INTO leistung_vorschlag (id, behandlung_id, entwurf_version, position, anzahl, zahn_fdi,"
            " regel_id, regel_version, quelle_pfad, status) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (ulid(k.uhr), bid, version, x.position, x.anzahl, x.zahn_fdi, x.regel_id, x.regel_version,
             x.quelle_pfad, status),
        )  # fmt: skip


def _leistungen(k: Kern, bid: str, nur_gueltige: bool = False) -> list[dict[str, Any]]:
    sql = "SELECT * FROM leistung_vorschlag WHERE behandlung_id = ?"
    if nur_gueltige:
        sql += " AND status != 'gestrichen'"
    return [
        {"id": r["id"], "position": r["position"], "anzahl": r["anzahl"], "zahn_fdi": r["zahn_fdi"],
         "regel_id": r["regel_id"], "regel_version": r["regel_version"], "quelle_pfad": r["quelle_pfad"],
         "status": r["status"]}
        for r in k.conn.execute(sql + " ORDER BY quelle_pfad, position", (bid,))
    ]  # fmt: skip


def eintrag_sha256(k: Kern, bid: str) -> tuple[int, str]:
    """Hash über kanonisches JSON von Entwurf + gültigen Leistungen (Plan 8.5)."""
    version, inhalt = _entwurf(k, bid)
    leist = [{x: lv[x] for x in ("position", "anzahl", "zahn_fdi")} for lv in _leistungen(k, bid, True)]
    return version, sha256_json({"entwurf": inhalt, "leistungen": leist})


def _offene_rueckfragen(k: Kern, bid: str) -> int:
    return int(k.conn.execute(
        "SELECT COUNT(*) FROM rueckfrage WHERE behandlung_id = ? AND beantwortet_am IS NULL", (bid,)).fetchone()[0])  # fmt: skip


# ── Audio löschen (Plan 9.4) ──────────────────────────────────────────────
def loesche_audio(k: Kern, bid: str, akteur: str, grund: str) -> bool:
    pfad = k.audio_pfad(bid)
    da = pfad.exists()
    pfad.unlink(missing_ok=True)
    k.conn.execute("DELETE FROM audio_block WHERE behandlung_id = ?", (bid,))
    n = k.conn.execute(
        "UPDATE behandlung SET audio_geloescht_am = ? WHERE id = ? AND audio_geloescht_am IS NULL",
        (k.uhr.iso(), bid),
    ).rowcount
    if n:
        audit.schreibe(k.conn, k.uhr, akteur, "audio_geloescht", "behandlung", bid, {"grund": grund})
    return da


# ── Anlegen ───────────────────────────────────────────────────────────────
def anlegen(k: Kern, s: Sitzung, *, termin_id: str | None, patient_id: str | None, behandler_id: str | None,
            raum_id: str | None) -> dict[str, Any]:  # fmt: skip
    if not s.hat("arzt", "assistenz"):
        raise rolle_fehlt()
    if termin_id:
        t = k.conn.execute("SELECT * FROM termin WHERE id = ? AND storniert = 0", (termin_id,)).fetchone()
        if t is None:
            raise nicht_gefunden("Termin")
        patient_id = patient_id or t["patient_id"]
        behandler_id = behandler_id or t["behandler_id"]
        raum_id = raum_id or t["raum_id"]
    if s.geraet_typ == "ipad":
        if raum_id and raum_id != s.raum_id:
            raise Problem(403, "anderer_raum", "Dieses iPad gehört zu einem anderen Raum")
        raum_id = s.raum_id
    if behandler_id is None and s.hat("arzt"):
        behandler_id = s.benutzer_id
    if not (patient_id and behandler_id and raum_id):
        raise Problem(422, "angaben_fehlen", "Patient:in, Behandler:in und Raum werden gebraucht")
    if not k.conn.execute("SELECT 1 FROM patient WHERE id = ?", (patient_id,)).fetchone():
        raise nicht_gefunden("Patient:in")
    arzt = k.conn.execute(
        "SELECT rollen FROM benutzer WHERE id = ? AND aktiv = 1", (behandler_id,)
    ).fetchone()
    if arzt is None or "arzt" not in json.loads(arzt["rollen"]):
        raise Problem(422, "behandler_kein_arzt", "Behandler:in muss die Rolle Ärztin/Arzt haben")
    bid = ulid(k.uhr)
    with Transaktion(k.conn):
        ew = gueltige_einwilligung(k, patient_id)
        if ew is None:
            raise Problem(409, "einwilligung_fehlt", "Keine gültige Einwilligung zur Aufnahme")
        belegt = k.conn.execute(
            "SELECT 1 FROM behandlung WHERE raum_id = ? AND status IN ('angelegt','aufnahme')", (raum_id,)
        ).fetchone()
        if belegt:
            raise Problem(409, "raum_belegt", "In diesem Raum läuft schon eine Aufnahme")
        k.conn.execute(
            "INSERT INTO behandlung (id, termin_id, patient_id, raum_id, behandler_id, einwilligung_id, status,"
            " status_seit, erstellt_am) VALUES (?,?,?,?,?,?,'angelegt',?,?)",
            (bid, termin_id, patient_id, raum_id, behandler_id, ew["id"], k.uhr.iso(), k.uhr.iso()),
        )
        k.tresor.neuer_dek(bid)
        token = neues_aufnahme_token(k, bid, s.geraet_id)
        audit.schreibe(k.conn, k.uhr, s.benutzer_id, "behandlung_angelegt", "behandlung", bid,
                       {"raum_id": raum_id}, geraet_id=s.geraet_id)  # fmt: skip
        k.ereignis(f"raum:{raum_id}", "aufnahme_status", {"behandlung_id": bid, "status": "angelegt"})
    # Das Token bekommt nur das anlegende Gerät, genau einmal (Aufnahme ohne Sitzung, Plan 8.3)
    return {**status(k, s, bid), "aufnahme_token": token}


def status(k: Kern, s: Sitzung, bid: str) -> dict[str, Any]:
    b = _b(k, bid)
    if s.hat("verwaltung") and not s.hat("arzt", "assistenz"):
        pass  # Verwaltung sieht Status ohne Inhalte (Übersicht)
    else:
        _darf_sehen(s, b)
    return {
        "id": b["id"], "status": b["status"], "status_seit": b["status_seit"], "version": b["version"],
        "patient_id": b["patient_id"], "raum_id": b["raum_id"], "behandler_id": b["behandler_id"],
        "termin_id": b["termin_id"], "erstellt_am": b["erstellt_am"], "dauer_ms": b["dauer_ms"], "offene_rueckfragen": _offene_rueckfragen(k, bid),
        "hinweis": b["pruef_hinweis"], "audio_geloescht": b["audio_geloescht_am"] is not None,
        "inhalte_geloescht": b["inhalte_geloescht_am"] is not None,
        "unterbrochen": b["unterbrochen_seit"] is not None, "fehlende_bloecke": b["fehlende_bloecke"],
        "aufgenommen_s": _aufgenommen_s(k, bid), "transkribiert_s": round(b["asr_bis_sample"] / RATE, 1),
        "asr_fehler": b["asr_fehler"],
    }  # fmt: skip


def _aufgenommen_s(k: Kern, bid: str) -> float:
    ende = k.conn.execute("SELECT MAX(start_sample + samples) FROM audio_block WHERE behandlung_id = ?",
                          (bid,)).fetchone()[0]  # fmt: skip
    return round((ende or 0) / RATE, 1)


def liste(
    k: Kern, s: Sitzung, status_filter: str | None, datum: str | None, behandler: str | None,
    patient: str | None = None,
) -> list[dict[str, Any]]:  # fmt: skip
    if not s.hat("arzt", "assistenz", "verwaltung"):
        raise rolle_fehlt()
    sql, args = "SELECT id FROM behandlung WHERE 1=1", []
    if status_filter:
        sql += " AND status = ?"
        args.append(status_filter)
    if datum:
        sql += " AND substr(erstellt_am, 1, 10) = ?"
        args.append(datum)
    if behandler:
        sql += " AND behandler_id = ?"
        args.append(behandler)
    if patient:
        sql += " AND patient_id = ?"
        args.append(patient)
    if s.geraet_typ == "ipad":
        sql += " AND raum_id = ?"
        args.append(s.raum_id or "")
    return [status(k, s, r["id"]) for r in k.conn.execute(sql + " ORDER BY erstellt_am DESC LIMIT 200", args)]


# ── Aufnahme annehmen ─────────────────────────────────────────────────────
def aufnahme_hochladen(k: Kern, s: Sitzung, bid: str, art: str, daten: bytes) -> dict[str, Any]:
    """Fertige Aufnahme als Datei. `wav` wird in 1-s-PCM-Blöcke wie bei der Live-Aufnahme umgewandelt
    und läuft dann denselben Weg (asr-Prozess, dann Extraktion). `transkript` (JSON) überspringt die
    Spracherkennung, zum Testen ohne Audio."""
    from chairside.live import Block, block_annehmen, stoppen

    if art not in AUFNAHME_ARTEN:
        raise Problem(422, "art_ungueltig", "art muss wav oder transkript sein")
    b = _b(k, bid)
    _darf_sehen(s, b)
    if b["status"] != "angelegt":
        raise Problem(409, "zustand_ungueltig", "Aufnahme nur bei angelegter Behandlung möglich")
    if art == "wav":
        try:
            audio = lade_audio(io.BytesIO(daten), hochpass_hz=0)
        except Exception as exc:  # noqa: BLE001 – soundfile wirft verschiedene Typen
            raise Problem(422, "audio_ungueltig", "Datei ist kein lesbares Audio") from exc
        pcm = (np.clip(audio.kanaele, -1, 1) * 32767).astype("<i2").tobytes()
        for seq, start in enumerate(range(0, audio.kanaele.shape[0], RATE)):
            stueck = pcm[start * 4 : (start + RATE) * 4]
            block_annehmen(k, bid, Block(seq, start, len(stueck) // 4, stueck), s.benutzer_id, s.geraet_id)
        with Transaktion(k.conn):
            stoppen(k, bid, s.benutzer_id, s.geraet_id, "datei")
        return status(k, s, bid)
    try:
        Transkript.aus_dict(json.loads(daten.decode("utf-8")))
    except (ValueError, KeyError, TypeError) as exc:
        raise Problem(422, "transkript_ungueltig", "Transkript-JSON passt nicht zum Format") from exc
    with Transaktion(k.conn):
        wechsel(k.conn, k.uhr, bid, "aufnahme", s.benutzer_id, geraet_id=s.geraet_id)
        off = k.tresor.audio_block_schreiben(k.audio_pfad(bid), bid, 0, daten)
        k.conn.execute(
            "INSERT INTO audio_block (behandlung_id, seq, start_sample, samples, datei_offset, empfangen_am)"
            " VALUES (?,?,?,?,?,?)",
            (bid, 0, 0, 0, off, k.uhr.iso()),
        )
        k.conn.execute("UPDATE behandlung SET aufnahme_start = ?, aufnahme_ende = ?, asr_fertig = 1,"
                       " aufnahme_token_hash = NULL, modellversionen = ? WHERE id = ?",
                       (k.uhr.iso(), k.uhr.iso(), json.dumps({"asr": "transkript"}), bid))  # fmt: skip
        audit.schreibe(k.conn, k.uhr, s.benutzer_id, "aufnahme_start", "behandlung", bid, {"art": art},
                       geraet_id=s.geraet_id)  # fmt: skip
        wechsel(k.conn, k.uhr, bid, "nachlauf", s.benutzer_id, geraet_id=s.geraet_id)
        audit.schreibe(
            k.conn, k.uhr, s.benutzer_id, "aufnahme_stopp", "behandlung", bid, geraet_id=s.geraet_id
        )
        jobs.einreihen(k.conn, k.uhr, "verarbeiten", {"behandlung_id": bid, "art": "transkript"}, prioritaet=1,
                       eindeutig=f"verarbeiten:{bid}", max_versuche=3)  # fmt: skip
    return status(k, s, bid)


# ── Verarbeitung im Worker ────────────────────────────────────────────────
def verarbeite(k: Kern, bid: str, art: str) -> None:
    """Job `verarbeiten`: entschlüsseln → Pipeline aus Phase 1 → Ergebnis verschlüsselt speichern."""
    from chairside.verarbeitung import verarbeite_transkript

    b = _b(k, bid)
    if b["status"] not in ("nachlauf", "extraktion"):  # extraktion: Wiederholung nach Absturz
        log.info("verarbeiten übersprungen", extra={"behandlung_id": bid})
        return
    modelle: dict[str, str] = json.loads(b["modellversionen"] or "{}")
    if art == "live":
        t = lade_transkript(k, bid)  # Abschnitte hat der asr-Prozess schon geschrieben
    else:
        roh = b"".join(k.tresor.audio_lesen(k.audio_pfad(bid), bid))
        t = Transkript.aus_dict(json.loads(roh.decode("utf-8")))
        from chairside.normalisierung import normalisiere_abschnitt

        for a in t.abschnitte:
            if not a.text_norm:
                normalisiere_abschnitt(a, k.e.fachversion.zaehne)
    with Transaktion(k.conn):
        if _b(k, bid)["status"] == "nachlauf":
            wechsel(k.conn, k.uhr, bid, "extraktion", "system:worker")
        if art != "live":
            k.conn.execute("UPDATE behandlung SET dauer_ms = ? WHERE id = ?", (int(t.dauer_s * 1000), bid))
    from chairside.lernen import einstellungen_mit_bausteinen

    llm = k.llm_fabrik()
    e, bausteine = einstellungen_mit_bausteinen(k)
    d = verarbeite_transkript(t, llm, e, k.regel_ordner)
    modelle.update({"llm": llm.name, "schema": f"{k.e.fachversion.schema}-{SCHEMA_VERSION}"})
    with Transaktion(k.conn):
        if _b(k, bid)["status"] != "extraktion":  # inzwischen abgebrochen
            return
        if art != "live":
            _speichere_abschnitte(k, bid, t)
        _speichere_entwurf(k, bid, 1, d.pruefung.entwurf, "modell")
        _leistungen_neu(k, bid, 1, d.pruefung.entwurf)
        for nr, r in enumerate(d.pruefung.rueckfragen, 1):
            rid = ulid(k.uhr)
            k.conn.execute(
                "INSERT INTO rueckfrage (id, behandlung_id, entwurf_version, nr, typ, regel, feld_pfad, frage_enc,"
                " zitate_enc, vorschlaege_enc) VALUES (?,?,?,?,?,?,?,?,?,?)",
                (rid, bid, 1, nr, r.typ, r.regel, r.feld, k.ver(bid, "rueckfrage", "frage_enc", rid, r.frage),
                 k.ver(bid, "rueckfrage", "zitate_enc", rid, r.zitate),
                 k.ver(bid, "rueckfrage", "vorschlaege_enc", rid, r.knoepfe)),
            )  # fmt: skip
        k.conn.execute(
            "UPDATE behandlung SET modellversionen = ?, bausteinversionen = ?, pruef_hinweis = ? WHERE id = ?",
            (json.dumps(modelle), json.dumps(bausteine), d.pruefung.hinweis or None, bid),
        )
        wechsel(k.conn, k.uhr, bid, "pruefung", "system:worker")
        wechsel(k.conn, k.uhr, bid, "rueckfragen" if d.pruefung.rueckfragen else "bereit", "system:worker")
        audit.schreibe(k.conn, k.uhr, "system:worker", "entwurf_erzeugt", "behandlung", bid,
                       {"modelle": modelle, "rueckfragen": len(d.pruefung.rueckfragen),
                        "erfolgreich": d.extraktion.erfolgreich})  # fmt: skip
        gueltig = t.gueltige()
        k.conn.execute(
            "INSERT OR REPLACE INTO qualitaet (behandlung_id, abschnitte, abschnitte_verworfen, sprecher_unsicher,"
            " rueckfragen, zeit_stopp_bis_entwurf_s, pruefregeln_ausgeloest) VALUES (?,?,?,?,?,?,?)",
            (bid, len(t.abschnitte), len(t.abschnitte) - len(gueltig),
             sum(1 for a in gueltig if a.sprecher_sicherheit < k.e.pruefung.sprecher_sicherheit_min),
             len(d.pruefung.rueckfragen),
             (k.uhr.jetzt() - aus_iso(_b(k, bid)["aufnahme_ende"])).total_seconds(),
             json.dumps(dict(d.pruefung.ausgeloest))),
        )  # fmt: skip
        k.ereignis(f"raum:{b['raum_id']}", "entwurf_fertig", {"behandlung_id": bid})
        k.ereignis(f"benutzer:{b['behandler_id']}", "entwurf_fertig", {"behandlung_id": bid})


def speichere_abschnitt(k: Kern, bid: str, nr: int, a: Abschnitt) -> None:
    aid = f"{bid}-{a.id}"
    quelle = "kanal" if a.kanal in ("links", "rechts") else "transkript"
    k.conn.execute(
        "INSERT INTO abschnitt (id, behandlung_id, nr, kanal, start_ms, ende_ms, sprecher, sprecher_quelle,"
        " sprecher_sicherheit, sprache, text_enc, text_norm_enc, asr_logprob, no_speech_prob, ueberlappend,"
        " verworfen_grund) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (aid, bid, nr, a.kanal, int(a.start * 1000), int(a.ende * 1000), a.sprecher, quelle,
         a.sprecher_sicherheit, a.sprache, k.ver(bid, "abschnitt", "text_enc", aid, a.text),
         k.ver(bid, "abschnitt", "text_norm_enc", aid,
               {"id": a.id, "text_norm": a.text_norm, "annotationen": [asdict(x) for x in a.annotationen]}),
         a.avg_logprob, a.no_speech_prob, int(a.ueberlappend), a.verworfen_grund),
    )  # fmt: skip


def _speichere_abschnitte(k: Kern, bid: str, t: Transkript) -> None:
    for nr, a in enumerate(t.abschnitte, 1):
        speichere_abschnitt(k, bid, nr, a)


def lade_transkript(k: Kern, bid: str) -> Transkript:
    """Transkript aus den (verschlüsselten) Abschnitten der Datenbank, z. B. nach Live-Aufnahme."""
    b = _b(k, bid)
    abschnitte = []
    for z in k.conn.execute("SELECT * FROM abschnitt WHERE behandlung_id = ? ORDER BY nr", (bid,)):
        norm = k.ent_json(bid, "abschnitt", "text_norm_enc", z["id"], z["text_norm_enc"])
        abschnitte.append(Abschnitt(
            id=norm["id"], start=z["start_ms"] / 1000, ende=z["ende_ms"] / 1000, kanal=z["kanal"],
            sprecher=z["sprecher"], sprecher_sicherheit=z["sprecher_sicherheit"],
            text=k.ent(bid, "abschnitt", "text_enc", z["id"], z["text_enc"]) or "", text_norm=norm["text_norm"],
            annotationen=[Annotation(**x) for x in norm["annotationen"]], sprache=z["sprache"],
            avg_logprob=z["asr_logprob"], no_speech_prob=z["no_speech_prob"], ueberlappend=bool(z["ueberlappend"]),
            verworfen_grund=z["verworfen_grund"],
        ))  # fmt: skip
    asr = json.loads(b["modellversionen"] or "{}").get("asr", "")
    return Transkript(abschnitte, (b["dauer_ms"] or 0) / 1000, asr)


def transkript(k: Kern, s: Sitzung, bid: str) -> dict[str, Any]:
    b = _b(k, bid)
    _darf_sehen(s, b)
    if not s.hat("arzt"):
        raise rolle_fehlt()  # Assistenz: Plan Q8 offen
    abschnitte = []
    for z in k.conn.execute("SELECT * FROM abschnitt WHERE behandlung_id = ? ORDER BY nr", (bid,)):
        try:
            norm = k.ent_json(bid, "abschnitt", "text_norm_enc", z["id"], z["text_norm_enc"])
            text = k.ent(bid, "abschnitt", "text_enc", z["id"], z["text_enc"])
        except SchluesselFehlt as exc:
            raise Problem(410, "inhalte_geloescht", "Die Inhalte dieser Behandlung sind gelöscht") from exc
        if norm is None:
            raise Problem(410, "inhalte_geloescht", "Die Inhalte dieser Behandlung sind gelöscht")
        abschnitte.append({
            "id": norm["id"], "start_ms": z["start_ms"], "ende_ms": z["ende_ms"], "kanal": z["kanal"],
            "sprecher": z["sprecher"], "sprecher_sicherheit": z["sprecher_sicherheit"], "text": text,
            "text_norm": norm["text_norm"], "verworfen_grund": z["verworfen_grund"],
        })  # fmt: skip
    return {"behandlung_id": bid, "abschnitte": abschnitte}


# ── Entwurf ───────────────────────────────────────────────────────────────
def entwurf_lesen(k: Kern, s: Sitzung, bid: str) -> dict[str, Any]:
    b = _b(k, bid)
    _darf_sehen(s, b)
    version, inhalt = _entwurf(k, bid)
    offen = _offene_rueckfragen(k, bid)
    return {
        "behandlung_id": bid, "version": version, "status": b["status"], "inhalt": inhalt,
        "leistungen": _leistungen(k, bid), "offene_rueckfragen": offen, "hinweis": b["pruef_hinweis"],
        "kartei_text": kartei_text(inhalt, offen),
    }  # fmt: skip


def entwurf_aendern(
    k: Kern, s: Sitzung, bid: str, if_match: int, ops: list[dict[str, Any]]
) -> dict[str, Any]:
    with Transaktion(k.conn):
        b = _b(k, bid)
        _darf_sehen(s, b)
        if not s.hat("arzt"):
            raise rolle_fehlt()
        if b["status"] not in ("rueckfragen", "bereit"):
            raise Problem(409, "zustand_ungueltig", "Der Entwurf ist nicht (mehr) änderbar")
        version, inhalt = _entwurf(k, bid)
        if if_match != version:
            raise Problem(409, "version_veraltet", "Der Entwurf wurde inzwischen geändert, bitte neu laden",
                          aktuelle_version=version)  # fmt: skip
        neu = wende_an(inhalt, ops)
        fehler = validiere(neu)
        if fehler:
            raise Problem(422, "entwurf_ungueltig", "Die Änderung passt nicht zum Schema", fehler=fehler[:5])
        _speichere_entwurf(k, bid, version + 1, neu, s.benutzer_id, ops)
        _leistungen_neu(k, bid, version + 1, neu)
        audit.schreibe(k.conn, k.uhr, s.benutzer_id, "entwurf_geaendert", "behandlung", bid,
                       {"felder": sorted({str(o.get("path")) for o in ops}), "version": version + 1},
                       geraet_id=s.geraet_id)  # fmt: skip
    return entwurf_lesen(k, s, bid)


def leistung_setzen(k: Kern, s: Sitzung, bid: str, leistung_id: str, neuer_status: str) -> dict[str, Any]:
    if neuer_status not in ("bestaetigt", "gestrichen", "vorgeschlagen"):
        raise Problem(422, "status_ungueltig", "Status muss bestaetigt, gestrichen oder vorgeschlagen sein")
    with Transaktion(k.conn):
        b = _b(k, bid)
        _darf_sehen(s, b)
        if not s.hat("arzt"):
            raise rolle_fehlt()
        if b["status"] not in ("rueckfragen", "bereit"):
            raise Problem(409, "zustand_ungueltig", "Leistungen sind nicht (mehr) änderbar")
        n = k.conn.execute("UPDATE leistung_vorschlag SET status = ? WHERE id = ? AND behandlung_id = ?",
                           (neuer_status, leistung_id, bid)).rowcount  # fmt: skip
        if not n:
            raise nicht_gefunden("Leistung")
        audit.schreibe(k.conn, k.uhr, s.benutzer_id, "leistung_geaendert", "leistung_vorschlag", leistung_id,
                       {"status": neuer_status}, geraet_id=s.geraet_id)  # fmt: skip
    return entwurf_lesen(k, s, bid)


# ── Rückfragen (Plan 7.2) ─────────────────────────────────────────────────
def rueckfragen(k: Kern, s: Sitzung, bid: str) -> list[dict[str, Any]]:
    b = _b(k, bid)
    _darf_sehen(s, b)
    erg = []
    for r in k.conn.execute("SELECT * FROM rueckfrage WHERE behandlung_id = ? ORDER BY nr", (bid,)):
        try:
            erg.append({
                "id": r["id"], "nr": r["nr"], "typ": r["typ"], "regel": r["regel"], "feld": r["feld_pfad"],
                "frage": k.ent(bid, "rueckfrage", "frage_enc", r["id"], r["frage_enc"]),
                "zitate": k.ent_json(bid, "rueckfrage", "zitate_enc", r["id"], r["zitate_enc"]) or [],
                "knoepfe": k.ent_json(bid, "rueckfrage", "vorschlaege_enc", r["id"], r["vorschlaege_enc"]) or [],
                "beantwortet": r["beantwortet_am"] is not None, "antwort_art": r["antwort_art"],
                "antwort": k.ent(bid, "rueckfrage", "antwort_enc", r["id"], r["antwort_enc"]),
            })  # fmt: skip
        except SchluesselFehlt as exc:
            raise Problem(410, "inhalte_geloescht", "Die Inhalte dieser Behandlung sind gelöscht") from exc
    return erg


_SEGMENT = re.compile(r"^(\w+)(?:\[(\d+)\])?$")
ZUSTIMMUNGEN = ("zugestimmt", "abgelehnt", "bedenkzeit")


def _feld(inhalt: dict[str, Any], pfad: str) -> tuple[Any, int | str | None, dict[str, Any] | None]:
    """Pfad wie `befunde[0]`, `kurzfassung` oder `aufklaerung[0].risiken[1]` →
    (Behälter, Schlüssel im Behälter, Objekt). Unbekannter Pfad → (None, None, None)."""
    behaelter: Any = None
    schluessel: int | str | None = None
    obj: Any = inhalt
    for teil in pfad.split("."):
        m = _SEGMENT.match(teil)
        if not m or not isinstance(obj, dict):
            return None, None, None
        name, idx = m.group(1), m.group(2)
        if idx is None:
            behaelter, schluessel, obj = obj, name, obj.get(name)
        else:
            liste_ = obj.get(name)
            i = int(idx)
            if not isinstance(liste_, list) or i >= len(liste_):
                return None, None, None
            behaelter, schluessel, obj = liste_, i, liste_[i]
    return behaelter, schluessel, obj if isinstance(obj, dict) else None


def rueckfrage_beantworten(
    k: Kern, s: Sitzung, bid: str, rid: str, art: str, wert: str | None
) -> dict[str, Any]:
    """Antwort → Feld im Entwurf setzen → neue Entwurfsversion → Leistungen neu (Plan 7.2).

    Automatisch übernommen werden Zahn (`zahn_unklar`), Flächen (`flaeche_unklar`), Seite (`seite_unklar`),
    Messwert (`wert_unklar`), Sicherheit einer Diagnose (`diagnose_unklar`) und Zustimmung (`zustimmung_unklar`) sowie
    „Nicht dokumentieren" (Feld wird entfernt). Bei allen anderen Rückfragen gilt die Antwort als
    Bestätigung; eine Textänderung macht die Ärztin über `PATCH …/entwurf`.
    """
    if art not in ("vorschlag", "freitext", "nicht_dokumentieren", "bestaetigt"):
        raise Problem(422, "antwort_ungueltig", "antwort_art ungültig")
    with Transaktion(k.conn):
        b = _b(k, bid)
        _darf_sehen(s, b)
        if not s.hat("arzt"):
            raise rolle_fehlt()  # Assistenz: Plan Q8 offen
        if b["status"] not in ("rueckfragen", "bereit"):
            raise Problem(409, "zustand_ungueltig", "Rückfragen sind nicht (mehr) beantwortbar")
        r = k.conn.execute(
            "SELECT * FROM rueckfrage WHERE id = ? AND behandlung_id = ?", (rid, bid)
        ).fetchone()
        if r is None:
            raise nicht_gefunden("Rückfrage")
        if r["beantwortet_am"]:
            raise Problem(409, "schon_beantwortet", "Diese Rückfrage ist schon beantwortet")
        version, inhalt = _entwurf(k, bid)
        neu = json.loads(json.dumps(inhalt))
        behaelter, schluessel, obj = _feld(neu, r["feld_pfad"])
        geaendert = False
        if art in ("vorschlag", "freitext") and r["typ"] == "zahn_unklar" and obj is not None:
            zahn = (wert or "").strip()
            if not FDI_GUELTIG.match(zahn):
                raise Problem(422, "zahn_ungueltig", "Zahnnummer nach FDI angeben, z. B. 36")
            obj["zahn_fdi"] = zahn
            geaendert = True
        elif art in ("vorschlag", "freitext") and r["typ"] == "flaeche_unklar" and obj is not None:
            fl = (wert or "").strip().upper().replace(" ", "").replace(",", "")
            if fl and not _FLAECHE.match(fl):
                raise Problem(422, "flaechen_ungueltig", "Flächen als Buchstaben M, O, I, D, B, L angeben")
            obj["flaechen"] = list(dict.fromkeys(fl))
            geaendert = True
        elif art in ("vorschlag", "freitext") and r["typ"] == "seite_unklar" and obj is not None:
            seite = (wert or "").strip().lower()
            if seite not in SEITEN:
                raise Problem(422, "seite_ungueltig", "Antwort muss links, rechts oder beidseits sein")
            obj["seite"] = seite
            for textfeld in ("beschreibung", "text"):
                if isinstance(obj.get(textfeld), str):
                    obj[textfeld] = seite_ersetzen(obj[textfeld], seite)
            geaendert = True
        elif art in ("vorschlag", "freitext") and r["typ"] == "wert_unklar" and obj is not None:
            messwert = (wert or "").strip()
            if not re.fullmatch(r"\d+(?:[.,]\d+)?", messwert):
                raise Problem(422, "wert_ungueltig", "Bitte eine Zahl angeben, z. B. 4,8")
            obj["wert"] = messwert.replace(".", ",")
            geaendert = True
        elif art in ("vorschlag", "freitext") and r["typ"] == "diagnose_unklar" and obj is not None:
            sicherheit = (wert or "").strip().lower()
            if sicherheit not in SICHERHEITEN:
                raise Problem(
                    422, "sicherheit_ungueltig", "Antwort muss " + ", ".join(SICHERHEITEN) + " sein"
                )
            obj["sicherheit"] = sicherheit
            geaendert = True
        elif art in ("vorschlag", "freitext") and r["typ"] == "zustimmung_unklar" and obj is not None:
            ergebnis = (wert or "").strip().lower()
            if ergebnis not in ZUSTIMMUNGEN:
                raise Problem(
                    422, "zustimmung_ungueltig", "Antwort muss zugestimmt, abgelehnt oder bedenkzeit sein"
                )
            obj["ergebnis"] = ergebnis
            geaendert = True
        elif art == "nicht_dokumentieren" and obj is not None:
            if isinstance(behaelter, list) and isinstance(schluessel, int):
                del behaelter[schluessel]
            else:
                behaelter[schluessel] = None
            _pfade_nachziehen(k, bid, rid, r["feld_pfad"], isinstance(behaelter, list), s.benutzer_id)
            geaendert = True
        if geaendert:
            fehler = validiere(neu)
            if fehler:
                raise Problem(
                    422, "entwurf_ungueltig", "Die Antwort passt nicht zum Schema", fehler=fehler[:5]
                )
            _speichere_entwurf(k, bid, version + 1, neu, s.benutzer_id)
            _leistungen_neu(k, bid, version + 1, neu)
        k.conn.execute(
            "UPDATE rueckfrage SET antwort_enc = ?, antwort_art = ?, beantwortet_von = ?, beantwortet_am = ?"
            " WHERE id = ?",
            (k.ver(bid, "rueckfrage", "antwort_enc", rid, wert) if wert else None, art, s.benutzer_id,
             k.uhr.iso(), rid),
        )  # fmt: skip
        audit.schreibe(k.conn, k.uhr, s.benutzer_id, "rueckfrage_beantwortet", "rueckfrage", rid,
                       {"typ": r["typ"], "antwort_art": art}, geraet_id=s.geraet_id)  # fmt: skip
        if _offene_rueckfragen(k, bid) == 0 and b["status"] == "rueckfragen":
            wechsel(k.conn, k.uhr, bid, "bereit", s.benutzer_id, geraet_id=s.geraet_id)
    return {"rueckfragen": rueckfragen(k, s, bid), "status": status(k, s, bid)}


def _pfade_nachziehen(k: Kern, bid: str, rid: str, pfad: str, aus_liste: bool, akteur: str) -> None:
    """Nach dem Entfernen von `pfad`: offene Rückfragen auf dasselbe Feld (oder Teile davon) erledigen
    sich; war es ein Listeneintrag, rücken spätere Indizes derselben Liste nach."""
    liste_, _, index = pfad.rpartition("[")
    idx = int(index.rstrip("]")) if aus_liste else -1
    nachfolger = re.compile(re.escape(liste_) + r"\[(\d+)\](.*)$") if aus_liste else None
    for r in k.conn.execute(
        "SELECT id, feld_pfad FROM rueckfrage WHERE behandlung_id = ? AND id != ? AND beantwortet_am IS NULL",
        (bid, rid),
    ).fetchall():
        p = r["feld_pfad"]
        if p == pfad or p.startswith(pfad + "."):
            k.conn.execute(
                "UPDATE rueckfrage SET feld_pfad = ?, antwort_art = 'nicht_dokumentieren', beantwortet_am = ?,"
                " beantwortet_von = ? WHERE id = ?",
                (f"entfernt:{p}", k.uhr.iso(), akteur, r["id"]),
            )
            continue
        m = nachfolger.match(p) if nachfolger else None
        if m and int(m.group(1)) > idx:
            k.conn.execute(
                "UPDATE rueckfrage SET feld_pfad = ? WHERE id = ?",
                (f"{liste_}[{int(m.group(1)) - 1}]{m.group(2)}", r["id"]),
            )


# ── Freigabe (Plan 8.5) ───────────────────────────────────────────────────
def freigabe_challenge(k: Kern, s: Sitzung, bid: str) -> dict[str, Any]:
    with Transaktion(k.conn):
        b = _b(k, bid)
        _arzt_eigen(s, b)
        if b["status"] != "bereit":
            raise Problem(409, "nicht_bereit", "Freigabe erst, wenn alle Rückfragen beantwortet sind")
        version, h = eintrag_sha256(k, bid)
        ch = auth.neue_challenge(k.conn, k.uhr, k.e.server, s.geraet_id, f"freigabe:{bid}")
    _, inhalt = _entwurf(k, bid)
    return {
        "challenge": ch, "entwurf_version": version, "eintrag_sha256": h, "kartei_text": kartei_text(inhalt),
        "zu_signieren": auth.freigabe_nachricht(bid, h, ch),
    }  # fmt: skip


def freigeben(k: Kern, s: Sitzung, bid: str, entwurf_version: int, challenge: str, methode: str,
              signatur: bytes | None, pin: str | None) -> dict[str, Any]:  # fmt: skip
    if methode not in ("touchid", "pin"):
        raise Problem(422, "methode_ungueltig", "methode muss touchid oder pin sein")
    pin_ok = False
    if methode == "pin":
        # eigene Transaktion, damit ein Fehlversuch gezählt bleibt (Sperre nach 5)
        _arzt_eigen(s, _b(k, bid))
        with Transaktion(k.conn):
            nutzer = k.conn.execute("SELECT * FROM benutzer WHERE id = ?", (s.benutzer_id,)).fetchone()
            pin_ok = bool(pin) and auth.pin_pruefen(k.conn, k.uhr, k.e.server, nutzer, pin or "", s.geraet_id)
    with Transaktion(k.conn):
        b = _b(k, bid)
        _arzt_eigen(s, b)
        if b["status"] != "bereit":
            raise Problem(409, "nicht_bereit", "Freigabe erst, wenn alle Rückfragen beantwortet sind")
        if _offene_rueckfragen(k, bid):
            raise Problem(409, "rueckfragen_offen", "Es sind noch Rückfragen offen")
        version, h = eintrag_sha256(k, bid)
        if version != entwurf_version:
            raise Problem(409, "version_veraltet", "Der Entwurf wurde seit dem Öffnen geändert")
        auth.verbrauche_challenge(k.conn, k.uhr, challenge, s.geraet_id, f"freigabe:{bid}")
        nachricht = auth.freigabe_nachricht(bid, h, challenge)
        if methode == "touchid":
            if s.geraet_typ != "mac":
                raise Problem(422, "nur_mac", "Touch ID gibt es nur am Mac")
            key = k.conn.execute(
                "SELECT public_key FROM anmeldeschluessel WHERE benutzer_id = ? AND geraet_id = ? AND widerrufen_am IS NULL",
                (s.benutzer_id, s.geraet_id),
            ).fetchone()
            if (
                key is None
                or signatur is None
                or not auth.signatur_gueltig(key["public_key"], signatur, nachricht)
            ):
                raise Problem(401, "signatur_ungueltig", "Touch-ID-Signatur passt nicht zu diesem Eintrag")
        else:
            if not pin_ok:
                raise Problem(401, "pin_falsch", "PIN falsch")
            signatur = None
        fid = ulid(k.uhr)
        k.conn.execute(
            "INSERT INTO freigabe (id, behandlung_id, entwurf_version, eintrag_sha256, benutzer_id, geraet_id,"
            " methode, challenge, signatur, zeitpunkt) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (fid, bid, version, h, s.benutzer_id, s.geraet_id, methode, challenge, signatur, k.uhr.iso()),
        )
        k.conn.execute(
            "UPDATE leistung_vorschlag SET status = 'bestaetigt' WHERE behandlung_id = ? AND status = 'vorgeschlagen'",
            (bid,),
        )
        wechsel(k.conn, k.uhr, bid, "freigegeben", s.benutzer_id, geraet_id=s.geraet_id)
        _, inhalt = _entwurf(k, bid)
        n_aufgaben = aufgaben_.aus_freigabe(k, b, inhalt)
        audit.schreibe(k.conn, k.uhr, s.benutzer_id, "freigabe", "behandlung", bid,
                       {"methode": methode, "eintrag_sha256": h, "entwurf_version": version,
                        "aufgaben": n_aufgaben}, geraet_id=s.geraet_id)  # fmt: skip
        # Übergabe: im Pilot immer per Kopieren (Adapter `zwischenablage`, Plan 7.4)
        wechsel(k.conn, k.uhr, bid, "uebergabe", "system:api")
        k.conn.execute(
            "INSERT INTO uebergabe (id, behandlung_id, adapter, status, aktualisiert_am) VALUES (?,?,?,?,?)",
            (ulid(k.uhr), bid, "zwischenablage", "wartet", k.uhr.iso()),
        )
        erster = k.conn.execute(
            "SELECT erzeugt_am FROM entwurf WHERE behandlung_id = ? AND version = 1", (bid,)
        ).fetchone()
        geaendert = k.conn.execute(
            "SELECT COUNT(*) FROM entwurf WHERE behandlung_id = ? AND erzeugt_von != 'modell'", (bid,)
        ).fetchone()[0]
        k.conn.execute(
            "UPDATE qualitaet SET zeit_entwurf_bis_freigabe_s = ?, felder_geaendert = ?,"
            " rueckfragen_nicht_dok = (SELECT COUNT(*) FROM rueckfrage WHERE behandlung_id = ? AND antwort_art = 'nicht_dokumentieren'),"
            " leistungen_gestrichen = (SELECT COUNT(*) FROM leistung_vorschlag WHERE behandlung_id = ? AND status = 'gestrichen')"
            " WHERE behandlung_id = ?",
            ((k.uhr.jetzt() - aus_iso(erster["erzeugt_am"])).total_seconds() if erster else None, geaendert, bid, bid, bid),
        )  # fmt: skip
        k.ereignis(f"benutzer:{s.benutzer_id}", "freigabe_ok", {"behandlung_id": bid})
    return {"freigabe_id": fid, "eintrag_sha256": h, "aufgaben": n_aufgaben, "status": status(k, s, bid)}


def kartei(k: Kern, s: Sitzung, bid: str) -> dict[str, Any]:
    b = _b(k, bid)
    _darf_sehen(s, b)
    _, inhalt = _entwurf(k, bid)
    freigegeben = b["status"] in (
        "freigegeben",
        "uebergabe",
        "uebergabe_fehler",
        "uebertragen",
        "abgeschlossen",
    )
    return {"behandlung_id": bid, "freigegeben": freigegeben,
            "text": kartei_text(inhalt, 0 if freigegeben else max(1, _offene_rueckfragen(k, bid)))}  # fmt: skip


def arztbrief(k: Kern, s: Sitzung, bid: str) -> dict[str, Any]:
    """Arztbrief-Entwurf, erst nach der Freigabe: Er enthält nur, was die Ärztin / der Arzt freigegeben hat."""
    b = _b(k, bid)
    _darf_sehen(s, b)
    _, inhalt = _entwurf(k, bid)
    if not fach_von(inhalt).arztbrief:
        raise nicht_gefunden("Arztbrief")
    if b["status"] not in ("freigegeben", "uebergabe", "uebergabe_fehler", "uebertragen", "abgeschlossen"):
        raise Problem(409, "nicht_freigegeben", "Den Arztbrief gibt es erst nach der Freigabe")
    p = k.conn.execute("SELECT * FROM patient WHERE id = ?", (b["patient_id"],)).fetchone()
    geburtsjahr = k.ent_stamm("patient", "geburtsjahr_enc", p["id"], p["geburtsjahr_enc"])
    arzt = k.conn.execute("SELECT anzeigename FROM benutzer WHERE id = ?", (b["behandler_id"],)).fetchone()
    praxis = k.conn.execute("SELECT name FROM praxis WHERE id = 'praxis'").fetchone()
    text = arztbrief_text(
        inhalt,
        patient=k.ent_stamm("patient", "anzeigename_enc", p["id"], p["anzeigename_enc"]) or p["externe_id"],
        geburtsjahr=int(geburtsjahr) if geburtsjahr else None,
        datum=aufgaben_.behandlungstag(b),
        behandler=arzt["anzeigename"] if arzt else "",
        praxis=praxis["name"] if praxis else k.e.server.praxis_name,
    )
    return {"behandlung_id": bid, "text": text}


def uebergabe_bestaetigen(
    k: Kern, s: Sitzung, bid: str, adapter: str = "zwischenablage", abgleich: str | None = None
) -> dict[str, Any]:
    """„In Ordinationssoftware eingefügt" → uebertragen → Audio sofort löschen (Plan 4).

    `abgleich` hält im Audit fest, wie die Windows-Einfügehilfe die richtige Kartei geprüft hat."""
    if adapter not in UEBERGABE_ADAPTER:
        raise Problem(422, "adapter_ungueltig", f"Adapter muss {' oder '.join(UEBERGABE_ADAPTER)} sein")
    if abgleich is not None and abgleich not in UEBERGABE_ABGLEICH:
        raise Problem(422, "abgleich_ungueltig", f"Abgleich muss {', '.join(UEBERGABE_ABGLEICH)} sein")
    if not s.hat("arzt", "assistenz", "verwaltung"):
        raise rolle_fehlt()
    with Transaktion(k.conn):
        b = _b(k, bid)
        if s.geraet_typ == "ipad" and s.raum_id != b["raum_id"]:
            raise Problem(403, "anderer_raum", "Diese Behandlung gehört zu einem anderen Raum")
        if b["status"] not in ("uebergabe", "uebergabe_fehler"):
            raise Problem(409, "zustand_ungueltig", "Nur freigegebene Einträge können bestätigt werden")
        k.conn.execute(
            "UPDATE uebergabe SET status = 'manuell_bestaetigt', adapter = ?, bestaetigt_von = ?, aktualisiert_am = ?"
            " WHERE behandlung_id = ?",
            (adapter, s.benutzer_id, k.uhr.iso(), bid),
        )
        wechsel(k.conn, k.uhr, bid, "uebertragen", s.benutzer_id, geraet_id=s.geraet_id)
        audit.schreibe(k.conn, k.uhr, s.benutzer_id, "uebergabe_bestaetigt", "behandlung", bid,
                       {"adapter": adapter, **({"methode": abgleich} if abgleich else {})}, geraet_id=s.geraet_id)  # fmt: skip
        loesche_audio(k, bid, s.benutzer_id, "uebertragen")
        k.ereignis(
            f"raum:{b['raum_id']}", "uebergabe_status", {"behandlung_id": bid, "status": "uebertragen"}
        )
    return status(k, s, bid)


# ── Abbruch ───────────────────────────────────────────────────────────────
def abbrechen_intern(k: Kern, bid: str, akteur: str, grund: str, geraet_id: str | None = None) -> None:
    """Innerhalb einer laufenden Transaktion aufrufen."""
    wechsel(k.conn, k.uhr, bid, "abgebrochen", akteur, geraet_id=geraet_id, grund=grund)
    loesche_audio(k, bid, akteur, "abgebrochen")
    k.conn.execute("UPDATE job SET status = 'ok' WHERE eindeutig = ? AND status IN ('neu','laeuft')",
                   (f"verarbeiten:{bid}",))  # fmt: skip
    raum = k.conn.execute("SELECT raum_id FROM behandlung WHERE id = ?", (bid,)).fetchone()["raum_id"]
    k.ereignis(f"raum:{raum}", "aufnahme_status", {"behandlung_id": bid, "status": "abgebrochen"})


def abbrechen(k: Kern, s: Sitzung, bid: str, grund: str) -> dict[str, Any]:
    if not grund.strip():
        raise Problem(422, "grund_fehlt", "Bitte einen Grund angeben")
    grund = grund.strip()[:80]
    with Transaktion(k.conn):
        b = _b(k, bid)
        if not s.hat("admin"):
            _arzt_eigen(s, b)
        if b["status"] not in VOR_FREIGABE:
            raise Problem(409, "zustand_ungueltig", "Nach der Freigabe ist kein Abbruch mehr möglich")
        abbrechen_intern(k, bid, s.benutzer_id, grund, s.geraet_id)
    return {"id": bid, "status": "abgebrochen"}


# ── Live-Aufnahme: Stopp, Kanäle, Nachhören ───────────────────────────────
def stopp(k: Kern, s: Sitzung, bid: str) -> dict[str, Any]:
    """Stopp per REST (z. B. wenn die Verbindung weg ist). Fehlende Blöcke zählen als Stille."""
    from chairside.live import stoppen

    with Transaktion(k.conn):
        b = _b(k, bid)
        _darf_sehen(s, b)
        stoppen(k, bid, s.benutzer_id, s.geraet_id)
    return status(k, s, bid)


def kanaele_setzen(k: Kern, s: Sitzung, bid: str, belegung: dict[str, str]) -> dict[str, Any]:
    """Sender vertauscht (Plan 11): Belegung für diese Behandlung umschalten, auch rückwirkend."""
    from chairside.live import ROLLEN_KANAL

    if set(belegung) != {"L", "R"} or any(v not in ROLLEN_KANAL for v in belegung.values()):
        raise Problem(
            422, "belegung_ungueltig", "Belegung braucht L und R mit arzt, patient, assistenz oder unbekannt"
        )
    with Transaktion(k.conn):
        b = _b(k, bid)
        _darf_sehen(s, b)
        if b["status"] not in ("angelegt", "aufnahme", "nachlauf"):
            raise Problem(409, "zustand_ungueltig", "Kanäle nur während der Aufnahme umschaltbar")
        k.conn.execute("UPDATE behandlung SET kanal_belegung = ? WHERE id = ?", (json.dumps(belegung), bid))
        for kanal, rolle in (("links", belegung["L"]), ("rechts", belegung["R"])):
            k.conn.execute("UPDATE abschnitt SET sprecher = ? WHERE behandlung_id = ? AND kanal = ? AND sprecher_quelle = 'kanal'",
                           (rolle, bid, kanal))  # fmt: skip
        audit.schreibe(k.conn, k.uhr, s.benutzer_id, "kanal_umgeschaltet", "behandlung", bid,
                       {"von": json.dumps(json.loads(b["kanal_belegung"] or "{}")), "nach": json.dumps(belegung)},
                       geraet_id=s.geraet_id)  # fmt: skip
    return status(k, s, bid)


def abschnitt_audio(k: Kern, s: Sitzung, bid: str, abschnitt: str) -> bytes:
    """Nachhören (Plan 7.2): 5 s vor bis 2 s nach dem Abschnitt, als WAV. Nur Ärzt:in, nur bis zur Übergabe."""
    from chairside.live import als_wav, pcm_gesamt

    b = _b(k, bid)
    _darf_sehen(s, b)
    if not s.hat("arzt"):
        raise rolle_fehlt()
    if json.loads(b["modellversionen"] or "{}").get("asr") == "transkript":
        raise Problem(409, "kein_audio", "Diese Behandlung wurde als Transkript hochgeladen")
    if b["audio_geloescht_am"] or not k.audio_pfad(bid).exists():
        raise Problem(410, "audio_geloescht", "Das Audio ist schon gelöscht")
    z = k.conn.execute(
        "SELECT start_ms, ende_ms FROM abschnitt WHERE id = ?", (f"{bid}-{abschnitt}",)
    ).fetchone()
    if z is None:
        raise nicht_gefunden("Abschnitt")
    pcm, ende = pcm_gesamt(k, bid, mit_luecken=True)
    von = max(0, (z["start_ms"] - 5000) * RATE // 1000)
    bis = min(ende, (z["ende_ms"] + 2000) * RATE // 1000)
    with Transaktion(k.conn):
        audit.schreibe(
            k.conn, k.uhr, s.benutzer_id, "audio_nachgehoert", "behandlung", bid, geraet_id=s.geraet_id
        )
    return als_wav(pcm[von * 4 : bis * 4])
