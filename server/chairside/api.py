"""REST-API (Plan 5) mit FastAPI. Pfade unter /api/v1, Fehler als application/problem+json.

Jeder Aufruf außer Kopplung und Anmeldung braucht `Authorization: Bearer <token>`. Aufrufe, die etwas
auslösen (Freigabe, Antwort, Übergabe bestätigen), brauchen `Idempotency-Key`. Änderungen am Entwurf
brauchen `If-Match: <version>`.

SQLite und mehrere Threads: Alle Anfragen eines Prozesses teilen eine Verbindung und laufen nacheinander
(Sperre). Bei einer Praxis mit drei Räumen ist das schnell genug; der Worker hat eine eigene Verbindung.
"""

import asyncio
import base64
import binascii
import json
import shutil
from collections.abc import Callable, Iterator
from datetime import date
from typing import Annotated, Any

from fastapi import (
    Depends,
    FastAPI,
    File,
    Form,
    Header,
    Query,
    Request,
    UploadFile,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field

from chairside import __version__, audit, aufgaben, auth, behandlung, leistungsliste, lernen, live, stammdaten
from chairside.auth import Sitzung
from chairside.db import Transaktion
from chairside.fehler import Problem, nicht_gefunden, rolle_fehlt
from chairside.kern import Kern
from chairside.weboberflaeche import einbinden
from chairside.zeit import aus_iso

PREFIX = "/api/v1"


def _b64(wert: str, was: str) -> bytes:
    try:
        return base64.b64decode(wert, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise Problem(422, "base64_ungueltig", f"{was} ist kein gültiges Base64") from exc


# ── Anfrage-Modelle ──────────────────────────────────────────────────────
class KoppelnAnfrage(BaseModel):
    code: str
    public_key: str = Field(description="P-256, DER (SubjectPublicKeyInfo), Base64")


class ChallengeAnfrage(BaseModel):
    geraet_id: str


class PinAnmeldung(BaseModel):
    geraet_id: str
    kuerzel: str
    pin: str
    challenge: str
    geraete_signatur: str = Field(
        description="ECDSA-P256-SHA256 über 'chairside-anmelden|<challenge>', DER, Base64"
    )


class TouchIdAnmeldung(BaseModel):
    geraet_id: str
    anmeldeschluessel_id: str
    challenge: str
    signatur: str


class AnmeldeschluesselAnfrage(BaseModel):
    public_key: str
    pin: str


class BenutzerAnfrage(BaseModel):
    anzeigename: str
    kuerzel: str = Field(min_length=1, max_length=12)
    rollen: list[str]
    pin: str


class EinstellungenAnfrage(BaseModel):
    nach_aufnahme: str = Field(description="sofort | spaeter")


class PinAnfrage(BaseModel):
    pin: str


class RaumAnfrage(BaseModel):
    name: str = Field(min_length=1, max_length=40)


class KopplungscodeAnfrage(BaseModel):
    typ: str
    name: str = Field(min_length=1, max_length=40)
    raum_id: str | None = None


class PatientAnfrage(BaseModel):
    externe_id: str = Field(min_length=1, max_length=40)
    anzeigename: str = Field(min_length=1, max_length=120)
    geburtsjahr: int | None = Field(default=None, ge=1900, le=2100)


class EinwilligungAnfrage(BaseModel):
    umfang: dict[str, bool]
    form: str
    textversion: str | None = None


class TerminAnfrage(BaseModel):
    patient_id: str
    raum_id: str
    behandler_id: str
    beginn: str
    ende: str
    titel: str | None = None


class BehandlungAnfrage(BaseModel):
    termin_id: str | None = None
    patient_id: str | None = None
    behandler_id: str | None = None
    raum_id: str | None = None


class BeispielAnfrage(BaseModel):
    termin_id: str
    beispiel: str | None = Field(default=None, pattern=r"^(rollenspiel|urologie)-\d{2}$")


class BausteinAnfrage(BaseModel):
    typ: str = "vokabular"
    wort: str


class EntscheidungAnfrage(BaseModel):
    aktion: str = Field(description="uebernehmen | ablehnen | entfernen")


class GoldenAnfrage(BaseModel):
    szenario: int | None = Field(default=None, ge=1, le=99)
    notizen: str = Field(default="", max_length=500)


class GrundAnfrage(BaseModel):
    grund: str


class LeistungAnfrage(BaseModel):
    status: str


class AufgabeAnfrage(BaseModel):
    erledigt: bool


class AntwortAnfrage(BaseModel):
    art: str = Field(description="vorschlag | freitext | nicht_dokumentieren | bestaetigt")
    wert: str | None = None


class UebergabeAnfrage(BaseModel):
    adapter: str = Field(default="zwischenablage", description="zwischenablage | windows_helfer")
    abgleich: str | None = Field(
        default=None, description="Wie die Kartei geprüft wurde: fenstertitel | nummer | von_hand"
    )


class KanalAnfrage(BaseModel):
    L: str
    R: str


class FreigabeAnfrage(BaseModel):
    entwurf_version: int
    challenge: str
    methode: str = Field(description="touchid | pin")
    signatur: str | None = None
    pin: str | None = None


# ── App ──────────────────────────────────────────────────────────────────
def erzeuge_app(
    k: Kern, ca_fingerabdruck: str | None = None, server_adresse: str | None = None, testmodus: bool = False
) -> FastAPI:
    """`testmodus` schaltet `POST /test/beispielgespraech` frei (nur `chairside server testmodus`)."""
    app = FastAPI(
        title="Chairside API",
        version=__version__,
        description="Zentralserver einer Ordination. Nur im Praxis-LAN, nur gekoppelte Geräte.",
    )
    app.state.kern = k

    @app.exception_handler(Problem)
    async def _problem(_: Request, p: Problem) -> JSONResponse:
        return JSONResponse(
            {"type": f"https://chairside.local/fehler/{p.code}", "title": p.titel, "status": p.status, "code": p.code,
             **p.extra},
            status_code=p.status, media_type="application/problem+json",
        )  # fmt: skip

    def kern() -> Iterator[Kern]:
        with k.sperre:
            yield k

    def sitzung(
        kk: Annotated[Kern, Depends(kern)], authorization: Annotated[str | None, Header()] = None
    ) -> Sitzung:
        if not authorization or not authorization.startswith("Bearer "):
            raise Problem(401, "nicht_angemeldet", "Bitte anmelden")
        return auth.sitzung_aus_token(kk.conn, kk.uhr, kk.e.server, authorization[7:])

    K = Annotated[Kern, Depends(kern)]
    S = Annotated[Sitzung, Depends(sitzung)]

    def admin(s: Sitzung) -> None:
        if not s.hat("admin"):
            raise rolle_fehlt()

    def idempotent(kk: Kern, s: Sitzung, schluessel: str | None, pfad: str, tun: Callable[[], dict[str, Any]],
                   lesen: Callable[[], dict[str, Any]]) -> dict[str, Any]:  # fmt: skip
        """Zweiter Aufruf mit gleichem Schlüssel löst nichts aus und liefert den aktuellen Stand."""
        if not schluessel:
            raise Problem(400, "idempotency_key_fehlt", "Header Idempotency-Key fehlt")
        alt = kk.conn.execute("SELECT * FROM idempotenz WHERE schluessel = ? AND benutzer_id = ?",
                              (schluessel, s.benutzer_id)).fetchone()  # fmt: skip
        if alt is not None:
            if alt["pfad"] != pfad:
                raise Problem(
                    422, "idempotency_key_wiederverwendet", "Idempotency-Key gehört zu einem anderen Aufruf"
                )
            return lesen()
        ergebnis = tun()
        kk.conn.execute(
            "INSERT INTO idempotenz (schluessel, benutzer_id, pfad, status_code, antwort, erstellt_am) VALUES (?,?,?,?,?,?)",
            (schluessel, s.benutzer_id, pfad, 200, "{}", kk.uhr.iso()),
        )
        return ergebnis

    IK = Annotated[str | None, Header(alias="Idempotency-Key")]

    # ── Geräte und Anmeldung ─────────────────────────────────────────────
    @app.post(PREFIX + "/geraete/koppeln", tags=["Anmeldung"])
    def koppeln(a: KoppelnAnfrage, kk: K) -> dict[str, Any]:
        with Transaktion(kk.conn):
            g = auth.koppeln(kk.conn, kk.uhr, a.code, _b64(a.public_key, "public_key"))
        return {"geraet_id": g["id"], "typ": g["typ"], "raum_id": g["raum_id"], "name": g["name"]}

    @app.post(PREFIX + "/anmelden/challenge", tags=["Anmeldung"])
    def anmelden_challenge(a: ChallengeAnfrage, kk: K) -> dict[str, Any]:
        with Transaktion(kk.conn):
            g = auth.aktives_geraet(kk.conn, a.geraet_id)
            return {"challenge": auth.neue_challenge(kk.conn, kk.uhr, kk.e.server, g["id"], "anmelden")}

    @app.get(PREFIX + "/anmelden/kacheln", tags=["Anmeldung"])
    def kacheln(kk: K, geraet_id: str) -> list[dict[str, Any]]:
        """Kacheln für den Anmeldebildschirm: nur Mitarbeitende, nur für gekoppelte Geräte."""
        auth.aktives_geraet(kk.conn, geraet_id)
        return [{"kuerzel": r["kuerzel"], "anzeigename": r["anzeigename"]} for r in
                kk.conn.execute("SELECT kuerzel, anzeigename FROM benutzer WHERE aktiv = 1 ORDER BY kuerzel")]  # fmt: skip

    @app.post(PREFIX + "/anmelden/pin", tags=["Anmeldung"])
    def anmelden_pin(a: PinAnmeldung, kk: K) -> dict[str, Any]:
        # Fehlversuche müssen gezählt bleiben, auch wenn die Anmeldung scheitert: eigene Transaktion
        # und COMMIT, dann erst den Fehler werfen.
        kk.conn.execute("BEGIN IMMEDIATE")
        try:
            token = auth.anmelden_pin(kk.conn, kk.uhr, kk.e.server, a.geraet_id, a.kuerzel, a.pin, a.challenge,
                                      _b64(a.geraete_signatur, "geraete_signatur"))  # fmt: skip
        except Problem:
            kk.conn.execute("COMMIT")
            raise
        except Exception:
            kk.conn.execute("ROLLBACK")
            raise
        kk.conn.execute("COMMIT")
        return {"token": token, **ich(kk, auth.sitzung_aus_token(kk.conn, kk.uhr, kk.e.server, token))}

    @app.post(PREFIX + "/anmelden/touchid", tags=["Anmeldung"])
    def anmelden_touchid(a: TouchIdAnmeldung, kk: K) -> dict[str, Any]:
        with Transaktion(kk.conn):
            token = auth.anmelden_touchid(kk.conn, kk.uhr, kk.e.server, a.geraet_id, a.anmeldeschluessel_id,
                                          a.challenge, _b64(a.signatur, "signatur"))  # fmt: skip
        return {"token": token, **ich(kk, auth.sitzung_aus_token(kk.conn, kk.uhr, kk.e.server, token))}

    @app.post(PREFIX + "/abmelden", tags=["Anmeldung"])
    def abmelden(kk: K, s: S) -> dict[str, str]:
        auth.abmelden(kk.conn, kk.uhr, s)
        return {"status": "abgemeldet"}

    @app.post(PREFIX + "/anmeldeschluessel", tags=["Anmeldung"])
    def anmeldeschluessel(a: AnmeldeschluesselAnfrage, kk: K, s: S) -> dict[str, str]:
        kk.conn.execute("BEGIN IMMEDIATE")
        try:
            kid = auth.registriere_anmeldeschluessel(
                kk.conn, kk.uhr, kk.e.server, s, _b64(a.public_key, "public_key"), a.pin
            )
        except Problem:
            kk.conn.execute("COMMIT")  # Fehlversuch zählt
            raise
        except Exception:
            kk.conn.execute("ROLLBACK")
            raise
        kk.conn.execute("COMMIT")
        return {"anmeldeschluessel_id": kid}

    @app.get(PREFIX + "/ich", tags=["Anmeldung"])
    def ich(kk: K, s: S) -> dict[str, Any]:
        b = kk.conn.execute(
            "SELECT anzeigename, nach_aufnahme FROM benutzer WHERE id = ?", (s.benutzer_id,)
        ).fetchone()
        return {"benutzer_id": s.benutzer_id, "kuerzel": s.kuerzel, "anzeigename": b["anzeigename"],
                "rollen": s.rollen, "geraet_id": s.geraet_id, "geraet_typ": s.geraet_typ, "raum_id": s.raum_id,
                "methode": s.methode, "einstellungen": {"nach_aufnahme": b["nach_aufnahme"]}}  # fmt: skip

    @app.put(PREFIX + "/ich/einstellungen", tags=["Anmeldung"])
    def einstellungen(a: EinstellungenAnfrage, kk: K, s: S) -> dict[str, Any]:
        """Eigene Einstellungen. `nach_aufnahme`: gleich im Raum freigeben (`sofort`) oder später am Mac."""
        if a.nach_aufnahme not in ("sofort", "spaeter"):
            raise Problem(422, "einstellung_ungueltig", "nach_aufnahme muss sofort oder spaeter sein")
        with Transaktion(kk.conn):
            kk.conn.execute(
                "UPDATE benutzer SET nach_aufnahme = ? WHERE id = ?", (a.nach_aufnahme, s.benutzer_id)
            )
            audit.schreibe(kk.conn, kk.uhr, s.benutzer_id, "einstellung_geaendert", "benutzer", s.benutzer_id,
                           {"nach": a.nach_aufnahme}, geraet_id=s.geraet_id)  # fmt: skip
        return ich(kk, s)

    # ── Verwaltung (Admin) ───────────────────────────────────────────────
    @app.get(PREFIX + "/benutzer", tags=["Admin"])
    def benutzer_liste(kk: K, s: S) -> list[dict[str, Any]]:
        if not s.hat("admin", "arzt", "assistenz", "verwaltung"):
            raise rolle_fehlt()
        return [{"id": r["id"], "kuerzel": r["kuerzel"], "anzeigename": r["anzeigename"],
                 "rollen": json.loads(r["rollen"]), "aktiv": bool(r["aktiv"]),
                 "gesperrt": bool(r["gesperrt_bis"]) and (r["gesperrt_bis"] == "dauerhaft" or aus_iso(r["gesperrt_bis"]) > kk.uhr.jetzt())}
                for r in kk.conn.execute("SELECT * FROM benutzer ORDER BY kuerzel")]  # fmt: skip

    @app.post(PREFIX + "/benutzer", tags=["Admin"])
    def benutzer_anlegen(a: BenutzerAnfrage, kk: K, s: S) -> dict[str, str]:
        admin(s)
        with Transaktion(kk.conn):
            bid = auth.lege_benutzer_an(
                kk.conn, kk.uhr, kk.e.server, a.anzeigename, a.kuerzel, a.rollen, a.pin, s.benutzer_id
            )
        return {"id": bid}

    @app.post(PREFIX + "/benutzer/{bid}/pin-zuruecksetzen", tags=["Admin"])
    def pin_zuruecksetzen(bid: str, a: PinAnfrage, kk: K, s: S) -> dict[str, str]:
        admin(s)
        auth.pruefe_pin_format(a.pin, kk.e.server.pin_laenge)
        with Transaktion(kk.conn):
            n = kk.conn.execute("UPDATE benutzer SET pin_hash = ?, pin_fehlversuche = 0, gesperrt_bis = NULL WHERE id = ?",
                                (auth.pin_hasher(kk.e.server).hash(a.pin), bid)).rowcount  # fmt: skip
            if not n:
                raise nicht_gefunden("Benutzer")
            audit.schreibe(
                kk.conn,
                kk.uhr,
                s.benutzer_id,
                "benutzer_pin_zurueckgesetzt",
                "benutzer",
                bid,
                geraet_id=s.geraet_id,
            )
        return {"status": "ok"}

    @app.post(PREFIX + "/benutzer/{bid}/entsperren", tags=["Admin"])
    def entsperren(bid: str, kk: K, s: S) -> dict[str, str]:
        admin(s)
        with Transaktion(kk.conn):
            if not kk.conn.execute(
                "UPDATE benutzer SET pin_fehlversuche = 0, gesperrt_bis = NULL WHERE id = ?", (bid,)
            ).rowcount:
                raise nicht_gefunden("Benutzer")
            audit.schreibe(
                kk.conn, kk.uhr, s.benutzer_id, "benutzer_entsperrt", "benutzer", bid, geraet_id=s.geraet_id
            )
        return {"status": "ok"}

    @app.post(PREFIX + "/benutzer/{bid}/deaktivieren", tags=["Admin"])
    def deaktivieren(bid: str, kk: K, s: S) -> dict[str, str]:
        admin(s)
        if bid == s.benutzer_id:
            raise Problem(409, "nicht_sich_selbst", "Man kann sich nicht selbst deaktivieren")
        with Transaktion(kk.conn):
            if not kk.conn.execute("UPDATE benutzer SET aktiv = 0 WHERE id = ?", (bid,)).rowcount:
                raise nicht_gefunden("Benutzer")
            kk.conn.execute(
                "UPDATE sitzung SET beendet_am = ? WHERE benutzer_id = ? AND beendet_am IS NULL",
                (kk.uhr.iso(), bid),
            )
            audit.schreibe(
                kk.conn, kk.uhr, s.benutzer_id, "benutzer_deaktiviert", "benutzer", bid, geraet_id=s.geraet_id
            )
        return {"status": "ok"}

    @app.get(PREFIX + "/raeume", tags=["Admin"])
    def raeume(kk: K, s: S) -> list[dict[str, Any]]:
        return stammdaten.raeume(kk)

    @app.post(PREFIX + "/raeume", tags=["Admin"])
    def raum_anlegen(a: RaumAnfrage, kk: K, s: S) -> dict[str, Any]:
        return stammdaten.raum_anlegen(kk, s, a.name)

    @app.get(PREFIX + "/geraete", tags=["Admin"])
    def geraete(kk: K, s: S) -> list[dict[str, Any]]:
        admin(s)
        return [{"id": g["id"], "typ": g["typ"], "name": g["name"], "raum_id": g["raum_id"],
                 "gekoppelt_am": g["gekoppelt_am"], "zuletzt_gesehen": g["zuletzt_gesehen"],
                 "widerrufen": g["widerrufen_am"] is not None}
                for g in kk.conn.execute("SELECT * FROM geraet ORDER BY gekoppelt_am")]  # fmt: skip

    @app.post(PREFIX + "/geraete/kopplungscode", tags=["Admin"])
    def kopplungscode(a: KopplungscodeAnfrage, kk: K, s: S) -> dict[str, Any]:
        admin(s)
        with Transaktion(kk.conn):
            code, ablauf = auth.erzeuge_kopplungscode(
                kk.conn, kk.uhr, kk.e.server, a.typ, a.raum_id, a.name, s.benutzer_id
            )
        # Inhalt des QR-Codes (Plan 8.2): Server, Code, Fingerabdruck der Praxis-CA zum Pinnen
        return {"code": code, "laeuft_ab": ablauf,
                "qr": {"server": server_adresse, "code": code, "ca_sha256": ca_fingerabdruck}}  # fmt: skip

    @app.post(PREFIX + "/geraete/{gid}/widerrufen", tags=["Admin"])
    def geraet_widerrufen(gid: str, kk: K, s: S) -> dict[str, str]:
        admin(s)
        with Transaktion(kk.conn):
            auth.geraet_widerrufen(kk.conn, kk.uhr, gid, s.benutzer_id)
        return {"status": "widerrufen"}

    @app.get(PREFIX + "/audit", tags=["Admin"])
    def audit_liste(kk: K, s: S, von: str | None = None, bis: str | None = None, aktion: str | None = None,
                    limit: int = Query(200, le=1000)) -> list[dict[str, Any]]:  # fmt: skip
        admin(s)
        sql, args = "SELECT * FROM audit WHERE 1=1", []
        for bed, wert in (("zeitpunkt >= ?", von), ("zeitpunkt < ?", bis), ("aktion = ?", aktion)):
            if wert:
                sql += f" AND {bed}"
                args.append(wert)
        return [{**dict(r), "details": json.loads(r["details"])}
                for r in kk.conn.execute(sql + " ORDER BY id DESC LIMIT ?", (*args, limit))]  # fmt: skip

    @app.get(PREFIX + "/audit/pruefen", tags=["Admin"])
    def audit_pruefen(kk: K, s: S) -> dict[str, Any]:
        admin(s)
        fehler = audit.pruefe_kette(kk.conn)
        return {"ok": not fehler, "fehler": fehler, "letzter_hash": audit.letzter_hash(kk.conn)}

    @app.get(PREFIX + "/system/status", tags=["Admin"])
    def system_status(kk: K, s: S) -> dict[str, Any]:
        from chairside.asr_live import rueckstau_s
        from chairside.tls import zertifikat_ablauf

        kurz = {"version": __version__, "zeit": kk.uhr.iso(), "testmodus": testmodus, "fach": kk.e.fach}
        if not s.hat("admin"):
            return kurz  # Kurzfassung für alle (Plan 5.2)
        platte = shutil.disk_usage(kk.daten)
        warteschlange = {f"{r['status']}": r["n"] for r in kk.conn.execute(
            "SELECT status, COUNT(*) AS n FROM job GROUP BY status")}  # fmt: skip
        ablauf = zertifikat_ablauf(kk.daten / "tls" / "server.pem")
        ueberfaellig = [r["id"] for r in kk.conn.execute("SELECT id FROM behandlung WHERE audio_geloescht_am IS NOT NULL")
                        if kk.audio_pfad(r["id"]).exists()]  # fmt: skip
        return {
            **kurz,
            "warteschlange": warteschlange,
            "tote_jobs": warteschlange.get("tot", 0),
            "platte_frei_prozent": round(100 * platte.free / platte.total, 1),
            "zertifikat_laeuft_ab": ablauf.isoformat() if ablauf else None,
            "audit_letzter_hash": audit.letzter_hash(kk.conn),
            "ueberfaellige_loeschungen": len(ueberfaellig),
            "modelle": {"llm": kk.e.llm.modell, "asr": kk.e.asr.modell},
            "asr_rueckstau_s": rueckstau_s(kk),
            "behandlungen": {
                r["status"]: r["n"]
                for r in kk.conn.execute("SELECT status, COUNT(*) AS n FROM behandlung GROUP BY status")
            },  # fmt: skip
        }

    @app.get(PREFIX + "/system/loeschbericht", tags=["Admin"])
    def loeschbericht(kk: K, s: S, datum: date | None = None) -> dict[str, Any]:
        admin(s)
        tag = (datum or kk.uhr.jetzt().date()).isoformat()
        geloescht = [{"zeitpunkt": r["zeitpunkt"], "aktion": r["aktion"], "behandlung_id": r["objekt_id"]}
                     for r in kk.conn.execute("SELECT * FROM audit WHERE aktion IN ('audio_geloescht','inhalte_geloescht')"
                                              " AND substr(zeitpunkt, 1, 10) = ? ORDER BY id", (tag,))]  # fmt: skip
        ueberfaellig = [r["id"] for r in kk.conn.execute("SELECT id FROM behandlung WHERE audio_geloescht_am IS NOT NULL")
                        if kk.audio_pfad(r["id"]).exists()]  # fmt: skip
        return {"datum": tag, "geloescht": geloescht, "ueberfaellig": ueberfaellig}

    # ── Patient:innen, Einwilligung, Kalender ────────────────────────────
    @app.get(PREFIX + "/patienten", tags=["Zentrale"])
    def patienten(kk: K, s: S, suche: str = "") -> list[dict[str, Any]]:
        return stammdaten.patienten_suchen(kk, s, suche)

    @app.post(PREFIX + "/patienten", tags=["Zentrale"])
    def patient_anlegen(a: PatientAnfrage, kk: K, s: S) -> dict[str, Any]:
        return stammdaten.patient_anlegen(kk, s, a.externe_id, a.anzeigename, a.geburtsjahr)

    @app.get(PREFIX + "/patienten/{pid}", tags=["Zentrale"])
    def patient(pid: str, kk: K, s: S) -> dict[str, Any]:
        return stammdaten.patient(kk, s, pid)

    @app.post(PREFIX + "/patienten/{pid}/einwilligungen", tags=["Zentrale"])
    def einwilligung(pid: str, a: EinwilligungAnfrage, kk: K, s: S) -> dict[str, Any]:
        return stammdaten.einwilligung_erfassen(kk, s, pid, a.umfang, a.form, a.textversion)

    @app.post(PREFIX + "/einwilligungen/{eid}/widerruf", tags=["Zentrale"])
    def widerruf(eid: str, kk: K, s: S) -> dict[str, Any]:
        return stammdaten.einwilligung_widerrufen(kk, s, eid)

    @app.post(PREFIX + "/termine", tags=["Kalender"])
    def termin(a: TerminAnfrage, kk: K, s: S) -> dict[str, Any]:
        return stammdaten.termin_anlegen(
            kk, s, a.patient_id, a.raum_id, a.behandler_id, a.beginn, a.ende, a.titel
        )

    @app.post(PREFIX + "/termine/{tid}/stornieren", tags=["Kalender"])
    def termin_stornieren(tid: str, kk: K, s: S) -> dict[str, str]:
        stammdaten.termin_stornieren(kk, s, tid)
        return {"status": "storniert"}

    @app.get(PREFIX + "/raeume/{rid}/tagesplan", tags=["Kalender"])
    def tagesplan(rid: str, kk: K, s: S, datum: date | None = None) -> list[dict[str, Any]]:
        return stammdaten.tagesplan(kk, s, rid, datum or kk.uhr.jetzt().astimezone(auth.WIEN).date())

    # ── Aufgaben für die Assistenz (entstehen bei der Freigabe) ──────────
    @app.get(PREFIX + "/aufgaben", tags=["Zentrale"])
    def aufgaben_liste(kk: K, s: S, status: str | None = "offen") -> list[dict[str, Any]]:
        """Offene (Standard) oder erledigte Aufgaben. Ohne Zitate und ohne Transkript."""
        return aufgaben.liste(kk, s, status or None)

    @app.post(PREFIX + "/aufgaben/{aid}/erledigt", tags=["Zentrale"])
    def aufgabe_erledigt(aid: str, a: AufgabeAnfrage, kk: K, s: S) -> dict[str, Any]:
        return aufgaben.setzen(kk, s, aid, a.erledigt)

    # ── Leistungen freigegebener Einträge (nur Liste, Abrechnung macht die Ordinationssoftware) ──
    @app.get(PREFIX + "/leistungen", tags=["Zentrale"])
    def leistungen_liste(kk: K, s: S, von: date, bis: date) -> list[dict[str, Any]]:
        return leistungsliste.liste(kk, s, von, bis)

    # ── Lernen nur mit Zustimmung (Plan 7.5) ─────────────────────────────
    @app.get(PREFIX + "/lernbausteine", tags=["Lernen"])
    def lernbausteine(kk: K, s: S, status: str | None = None) -> list[dict[str, Any]]:
        """Bausteine (neueste Version). Rechnet vorher neue Vorschläge aus den Korrekturen."""
        return lernen.liste(kk, s, status)

    @app.post(PREFIX + "/lernbausteine", tags=["Lernen"])
    def baustein_anlegen(a: BausteinAnfrage, kk: K, s: S) -> dict[str, Any]:
        """Wort direkt eintragen (Ärzt:in). Wirkt sofort, das Eintragen gilt als Zustimmung."""
        return lernen.anlegen(kk, s, a.typ, a.wort)

    @app.post(PREFIX + "/lernbausteine/{lid}/entscheiden", tags=["Lernen"])
    def baustein_entscheiden(lid: str, a: EntscheidungAnfrage, kk: K, s: S) -> dict[str, Any]:
        return lernen.entscheiden(kk, s, lid, a.aktion)

    # ── Behandlung ───────────────────────────────────────────────────────
    @app.post(PREFIX + "/behandlungen", tags=["Behandlung"])
    def behandlung_anlegen(a: BehandlungAnfrage, kk: K, s: S) -> dict[str, Any]:
        return behandlung.anlegen(kk, s, termin_id=a.termin_id, patient_id=a.patient_id,
                                  behandler_id=a.behandler_id, raum_id=a.raum_id)  # fmt: skip

    @app.get(PREFIX + "/behandlungen", tags=["Behandlung"])
    def behandlungen(kk: K, s: S, status: str | None = None, datum: str | None = None,
                     behandler: str | None = None, patient: str | None = None) -> list[dict[str, Any]]:  # fmt: skip
        """`patient` filtert auf eine Person (Akte in der Zentrale)."""
        return behandlung.liste(kk, s, status, datum, behandler, patient)

    @app.post(PREFIX + "/test/behandlungen/{bid}/golden", tags=["Testmodus"])
    def golden(bid: str, a: GoldenAnfrage, kk: K, s: S) -> dict[str, Any]:
        """Nur im Testmodus: aufgenommenes Rollenspiel samt freigegebenem Eintrag als Golden-Set-Ordner unter
        `daten/golden-v1/` ablegen (eval/README.md). Nur die behandelnde Ärztin, vor „Eingefügt“."""
        if not testmodus:
            raise nicht_gefunden("Testmodus")
        from chairside.golden_export import exportieren

        return exportieren(kk, s, bid, a.szenario, a.notizen)

    @app.post(PREFIX + "/test/beispielgespraech", tags=["Testmodus"])
    def beispielgespraech(a: BeispielAnfrage, kk: K, s: S) -> dict[str, Any]:
        """Nur im Testmodus: Behandlung zum Termin anlegen und ein Beispiel-Transkript (Rollenspiel, nur
        Platzhalter) statt einer Aufnahme einspielen. Danach läuft derselbe Weg wie nach einer echten Aufnahme."""
        if not testmodus:
            raise nicht_gefunden("Testmodus")
        from chairside.vorfuehrung import BEISPIELE

        datei = BEISPIELE / f"{a.beispiel or kk.e.fachversion.beispiel}.transkript.json"
        if not datei.is_file():
            raise nicht_gefunden("Beispiel")
        b = behandlung.anlegen(kk, s, termin_id=a.termin_id, patient_id=None, behandler_id=None, raum_id=None)
        return behandlung.aufnahme_hochladen(kk, s, b["id"], "transkript", datei.read_bytes())

    @app.get(PREFIX + "/behandlungen/{bid}", tags=["Behandlung"])
    def behandlung_status(bid: str, kk: K, s: S) -> dict[str, Any]:
        return behandlung.status(kk, s, bid)

    @app.post(PREFIX + "/behandlungen/{bid}/aufnahme", tags=["Behandlung"])
    def aufnahme(bid: str, kk: K, s: S, datei: Annotated[UploadFile, File()],
                 art: Annotated[str, Form()] = "wav") -> dict[str, Any]:  # fmt: skip
        """Phase 2: fertige Aufnahme (WAV) oder Transkript (JSON) hochladen. Live per WebSocket ab M3."""
        return behandlung.aufnahme_hochladen(kk, s, bid, art, datei.file.read())

    @app.post(PREFIX + "/behandlungen/{bid}/stopp", tags=["Aufnahme"])
    def stopp(bid: str, kk: K, s: S, key: IK = None) -> dict[str, Any]:
        """Aufnahme beenden, falls die WebSocket-Verbindung weg ist. Fehlende Blöcke zählen als Stille."""
        return idempotent(kk, s, key, f"stopp:{bid}", lambda: behandlung.stopp(kk, s, bid),
                          lambda: behandlung.status(kk, s, bid))  # fmt: skip

    @app.put(PREFIX + "/behandlungen/{bid}/kanaele", tags=["Aufnahme"])
    def kanaele(bid: str, a: KanalAnfrage, kk: K, s: S) -> dict[str, Any]:
        return behandlung.kanaele_setzen(kk, s, bid, {"L": a.L, "R": a.R})

    @app.get(PREFIX + "/behandlungen/{bid}/abschnitte/{aid}/audio", tags=["Behandlung"],
             response_class=Response, responses={200: {"content": {"audio/wav": {}}}})  # fmt: skip
    def abschnitt_audio(bid: str, aid: str, kk: K, s: S) -> Response:
        return Response(behandlung.abschnitt_audio(kk, s, bid, aid), media_type="audio/wav",
                        headers={"Cache-Control": "no-store"})  # fmt: skip

    @app.post(PREFIX + "/behandlungen/{bid}/abbrechen", tags=["Behandlung"])
    def abbrechen(bid: str, a: GrundAnfrage, kk: K, s: S) -> dict[str, Any]:
        return behandlung.abbrechen(kk, s, bid, a.grund)

    @app.get(PREFIX + "/behandlungen/{bid}/entwurf", tags=["Behandlung"])
    def entwurf(bid: str, kk: K, s: S) -> dict[str, Any]:
        return behandlung.entwurf_lesen(kk, s, bid)

    @app.patch(PREFIX + "/behandlungen/{bid}/entwurf", tags=["Behandlung"])
    def entwurf_aendern(bid: str, ops: list[dict[str, Any]], kk: K, s: S,
                        if_match: Annotated[str | None, Header(alias="If-Match")] = None) -> dict[str, Any]:  # fmt: skip
        if if_match is None or not if_match.strip('"').isdigit():
            raise Problem(428, "if_match_fehlt", "Header If-Match mit der Entwurfsversion fehlt")
        return behandlung.entwurf_aendern(kk, s, bid, int(if_match.strip('"')), ops)

    @app.patch(PREFIX + "/behandlungen/{bid}/leistungen/{lid}", tags=["Behandlung"])
    def leistung(bid: str, lid: str, a: LeistungAnfrage, kk: K, s: S) -> dict[str, Any]:
        return behandlung.leistung_setzen(kk, s, bid, lid, a.status)

    @app.get(PREFIX + "/behandlungen/{bid}/transkript", tags=["Behandlung"])
    def transkript(bid: str, kk: K, s: S) -> dict[str, Any]:
        return behandlung.transkript(kk, s, bid)

    @app.get(PREFIX + "/behandlungen/{bid}/rueckfragen", tags=["Behandlung"])
    def rueckfragen(bid: str, kk: K, s: S) -> list[dict[str, Any]]:
        return behandlung.rueckfragen(kk, s, bid)

    @app.post(PREFIX + "/behandlungen/{bid}/rueckfragen/{rid}/antwort", tags=["Behandlung"])
    def antwort(bid: str, rid: str, a: AntwortAnfrage, kk: K, s: S, key: IK = None) -> dict[str, Any]:
        return idempotent(kk, s, key, f"antwort:{rid}",
                          lambda: behandlung.rueckfrage_beantworten(kk, s, bid, rid, a.art, a.wert),
                          lambda: {"rueckfragen": behandlung.rueckfragen(kk, s, bid),
                                   "status": behandlung.status(kk, s, bid)})  # fmt: skip

    @app.post(PREFIX + "/behandlungen/{bid}/freigabe/challenge", tags=["Freigabe"])
    def freigabe_challenge(bid: str, kk: K, s: S) -> dict[str, Any]:
        return behandlung.freigabe_challenge(kk, s, bid)

    @app.post(PREFIX + "/behandlungen/{bid}/freigabe", tags=["Freigabe"])
    def freigabe(bid: str, a: FreigabeAnfrage, kk: K, s: S, key: IK = None) -> dict[str, Any]:
        def tun() -> dict[str, Any]:
            sig = _b64(a.signatur, "signatur") if a.signatur else None
            return behandlung.freigeben(kk, s, bid, a.entwurf_version, a.challenge, a.methode, sig, a.pin)

        def lesen() -> dict[str, Any]:
            f = kk.conn.execute(
                "SELECT id, eintrag_sha256 FROM freigabe WHERE behandlung_id = ?", (bid,)
            ).fetchone()
            if f is None:
                raise Problem(409, "freigabe_laeuft", "Freigabe mit diesem Schlüssel war nicht erfolgreich")
            return {
                "freigabe_id": f["id"],
                "eintrag_sha256": f["eintrag_sha256"],
                "status": behandlung.status(kk, s, bid),
            }

        return idempotent(kk, s, key, f"freigabe:{bid}", tun, lesen)

    @app.get(PREFIX + "/behandlungen/{bid}/kartei-text", tags=["Freigabe"])
    def kartei_text(bid: str, kk: K, s: S) -> dict[str, Any]:
        return behandlung.kartei(kk, s, bid)

    @app.get(PREFIX + "/behandlungen/{bid}/arztbrief", tags=["Freigabe"])
    def arztbrief(bid: str, kk: K, s: S) -> dict[str, Any]:
        """Briefentwurf an die Zuweiser:in aus dem freigegebenen Eintrag (nur Fächer mit Arztbrief)."""
        return behandlung.arztbrief(kk, s, bid)

    @app.post(PREFIX + "/behandlungen/{bid}/uebergabe/bestaetigen", tags=["Freigabe"])
    def uebergabe_bestaetigen(bid: str, kk: K, s: S, a: UebergabeAnfrage | None = None,
                              key: IK = None) -> dict[str, Any]:  # fmt: skip
        a = a or UebergabeAnfrage()
        return idempotent(kk, s, key, f"uebergabe:{bid}",
                          lambda: behandlung.uebergabe_bestaetigen(kk, s, bid, a.adapter, a.abgleich),
                          lambda: behandlung.status(kk, s, bid))  # fmt: skip

    # ── Live-Aufnahme (Plan 5.3) ─────────────────────────────────────────
    @app.websocket("/ws/aufnahme/{bid}")
    async def aufnahme_ws(ws: WebSocket, bid: str) -> None:
        """Siehe chairside/live.py. Anmeldung mit `aufnahme_token` (Query oder Header X-Aufnahme-Token,
        gilt ohne Sitzung) oder mit Sitzungstoken (Rolle Ärzt:in/Assistenz, Raum passt)."""
        import time

        token = ws.query_params.get("aufnahme_token") or ws.headers.get("x-aufnahme-token")
        sitzungstoken = (ws.headers.get("authorization") or "").removeprefix(
            "Bearer "
        ) or ws.query_params.get("token")

        def anmelden() -> tuple[str, str | None, set[int]]:
            with k.sperre:
                if token:
                    b = live.pruefe_aufnahme_token(k, bid, token)
                    return (
                        f"geraet:{b['aufnahme_geraet_id']}",
                        b["aufnahme_geraet_id"],
                        live.vorhandene_seqs(k, bid),
                    )
                if not sitzungstoken:
                    raise Problem(401, "nicht_angemeldet", "Bitte anmelden")
                s = auth.sitzung_aus_token(k.conn, k.uhr, k.e.server, sitzungstoken)
                behandlung.status(k, s, bid)  # prüft Rolle und Raum
                return s.benutzer_id, s.geraet_id, live.vorhandene_seqs(k, bid)

        try:
            akteur, geraet_id, seqs = await asyncio.to_thread(anmelden)
        except Problem as p:
            await ws.close(code=4401 if p.status == 401 else 4403, reason=p.code)
            return
        await ws.accept()
        await ws.send_json({"typ": "hallo", "naechste_seq": live.naechste_seq(seqs), "format": live.FORMAT,
                            "fehlt": live.fehlende(seqs)[:500]})  # fmt: skip
        letzter_ack = letzter_pegel = 0.0
        gemeldet = -1

        def annehmen(daten: bytes) -> live.Block:
            blk = live.lies_block(daten)
            with k.sperre:
                live.block_annehmen(k, bid, blk, akteur, geraet_id)
            return blk

        def stopp_versuch() -> list[int]:
            with k.sperre:
                aktuell = live.vorhandene_seqs(k, bid)
                fehlt = live.fehlende(aktuell)
                if not fehlt:
                    with Transaktion(k.conn):
                        live.stoppen(k, bid, akteur, geraet_id)
                return fehlt

        try:
            while True:
                nachricht = await ws.receive()
                if nachricht["type"] == "websocket.disconnect":
                    return
                if nachricht.get("bytes") is not None:
                    try:
                        blk = await asyncio.to_thread(annehmen, nachricht["bytes"])
                    except Problem as p:
                        await ws.send_json({"typ": "fehler", "code": p.code, "seq": p.extra.get("seq")})
                        if p.code == "aufnahme_beendet":
                            await ws.close(code=4409, reason=p.code)
                            return
                        continue
                    seqs.add(blk.seq)
                    jetzt = time.monotonic()
                    bis = live.naechste_seq(seqs) - 1
                    if bis != gemeldet and jetzt - letzter_ack >= k.e.server.ack_intervall_s:
                        await ws.send_json({"typ": "ack", "bis_seq": bis})
                        letzter_ack, gemeldet = jetzt, bis
                    if jetzt - letzter_pegel >= k.e.server.pegel_intervall_s:
                        await ws.send_json(live.pegel(blk.pcm))
                        letzter_pegel = jetzt
                    continue
                try:
                    befehl = json.loads(nachricht.get("text") or "{}").get("typ")
                except ValueError:
                    befehl = None
                if befehl == "ping":
                    await ws.send_json({"typ": "pong"})
                elif befehl == "stopp":
                    try:
                        fehlt = await asyncio.to_thread(stopp_versuch)
                    except Problem as p:
                        await ws.send_json({"typ": "fehler", "code": p.code, "seq": None})
                        continue
                    bis = live.naechste_seq(seqs) - 1
                    await ws.send_json({"typ": "ack", "bis_seq": bis})
                    if fehlt:
                        await ws.send_json({"typ": "fehlt", "seq": fehlt[:500]})
                    else:
                        await ws.send_json({"typ": "gestoppt"})
                        await ws.close()
                        return
                else:
                    await ws.send_json({"typ": "fehler", "code": "befehl_unbekannt", "seq": None})
        except WebSocketDisconnect:
            return

    # ── Ereignisse (Plan 5.4): nur IDs und Status ─────────────────────────
    @app.websocket("/ws/ereignisse")
    async def ereignisse(ws: WebSocket) -> None:
        token = (ws.headers.get("authorization") or "").removeprefix("Bearer ") or ws.query_params.get(
            "token", ""
        )

        def anmelden() -> tuple[Sitzung, int]:
            with k.sperre:
                s = auth.sitzung_aus_token(k.conn, k.uhr, k.e.server, token)
                return s, k.conn.execute("SELECT COALESCE(MAX(id), 0) FROM ereignis").fetchone()[0]

        try:
            s, letzte = await asyncio.to_thread(anmelden)
        except Problem:
            await ws.close(code=4401)
            return
        # Macs (auch der Raum-Mac) zeigen Zentrale-Bereiche und hören deshalb immer „zentrale“ mit
        ziele = [f"benutzer:{s.benutzer_id}"] + ([f"raum:{s.raum_id}"] if s.raum_id else [])
        if s.geraet_typ != "ipad":
            ziele.append("zentrale")

        def neue_ereignisse(ab: int) -> list[Any]:
            # Im Thread, nie in der Ereignisschleife: Sonst blockiert sie, während eine Anfrage die Sperre hält
            with k.sperre:
                return k.conn.execute(
                    f"SELECT * FROM ereignis WHERE id > ? AND ziel IN ({','.join('?' * len(ziele))}) ORDER BY id",
                    (ab, *ziele),
                ).fetchall()

        await ws.accept()
        try:
            while True:
                neu = await asyncio.to_thread(neue_ereignisse, letzte)
                for e in neu:
                    await ws.send_json({"id": e["id"], "typ": e["typ"], **json.loads(e["nutzlast"])})
                    letzte = e["id"]
                await asyncio.sleep(1.0)
        except WebSocketDisconnect:
            return

    einbinden(app, k.daten / "tls" / "ca.pem")
    return app
