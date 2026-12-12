"""Schema 1.1 über die API: Aufgaben entstehen bei der Freigabe, die Assistenz hakt sie ab, die
Kurzfassung erscheint beim nächsten Termin. Rückfragen auf Teilen des Aufklärungsprotokolls."""

from __future__ import annotations

import json
from typing import Any

import pytest

from chairside.geraetesim import ApiFehler
from chairside.loeschung import loeschlauf
from tests.server_hilfen import ADMIN_PIN, BEISPIELE, VERW_PIN, Praxis

R3 = BEISPIELE / "rollenspiel-03.transkript.json"


def fehler(code: str, f: object, *a: object, **kw: object) -> None:
    with pytest.raises(ApiFehler) as e:
        f(*a, **kw)  # type: ignore[operator]
    assert e.value.code == code, e.value.daten


def modellantwort(praxis: Praxis, aendern: Any = None) -> None:
    d = json.loads((BEISPIELE / "rollenspiel-03.modellantwort.json").read_text(encoding="utf-8"))
    if aendern:
        aendern(d)
    praxis.llm_antwort.write_text(json.dumps(d), encoding="utf-8")


def betrag_korrigieren(praxis: Praxis, bid: str) -> None:
    """Die Ärztin korrigiert den falschen Betrag und bestätigt dann die Rückfragen."""
    v = praxis.mac.get(f"/behandlungen/{bid}/entwurf")["version"]
    praxis.mac.anfrage("PATCH", f"/behandlungen/{bid}/entwurf", kopf={"If-Match": str(v)},
                       json=[{"op": "replace", "path": "/aufklaerung/0/kosten/0/text",
                              "value": "Krone etwa 850 Euro"}])  # fmt: skip
    praxis.alle_beantworten(bid)


def test_aufgaben_und_kurzfassung(praxis: Praxis) -> None:
    modellantwort(praxis)
    pid = praxis.patient()
    bid = praxis.behandlung_bis_entwurf(R3, patient_id=pid)
    entwurf = praxis.mac.get(f"/behandlungen/{bid}/entwurf")
    assert entwurf["inhalt"]["schema_version"] == "1.1"
    assert entwurf["kartei_text"].splitlines()[1].startswith("Kurzfassung: Zahn 47")
    # Die Assistenz sieht den Entwurf (Plan 8.6), aber vor der Freigabe gibt es keine Aufgaben
    assert praxis.ipad.get(f"/behandlungen/{bid}/entwurf")["inhalt"]["aufgaben"]
    assert praxis.ipad.get("/aufgaben") == []

    betrag_korrigieren(praxis, bid)
    erg = praxis.mac.freigeben(bid, kid=praxis.kid)
    assert erg["aufgaben"] == 3

    offen = praxis.ipad.get("/aufgaben")
    assert [a["art"] for a in offen] == ["termin", "kostenvoranschlag", "labor"]  # Termin mit Datum zuerst
    termin = offen[0]
    assert (termin["frist"], termin["termin_von"], termin["termin_bis"]) == (
        "in 2 Wochen",
        "2027-01-25",
        "2027-01-25",
    )
    assert termin["patient"]["anzeigename"] == "Platzhalter Patient:in"
    assert termin["behandler_kuerzel"] == "DR-A" and termin["datum"] == "2027-01-11"
    # Keine Zitate, kein Transkript für die Assistenz
    roh = json.dumps(offen, ensure_ascii=False)
    assert "belege" not in roh and "zitat" not in roh and "überlegen" not in roh

    # Verwaltung sieht Aufgaben, Admin nicht
    verw = praxis.geraet("mac")
    verw.anmelden_pin("VW-V", VERW_PIN)
    assert len(verw.get("/aufgaben")) == 3
    praxis.admin.anmelden_pin("ADMIN", ADMIN_PIN)
    fehler("rolle_fehlt", praxis.admin.get, "/aufgaben")

    # Abhaken und wieder öffnen
    kv = offen[1]
    a = praxis.ipad.post(f"/aufgaben/{kv['id']}/erledigt", {"erledigt": True})
    assert a["status"] == "erledigt" and a["erledigt_von_kuerzel"] == "AS-B"
    assert len(praxis.ipad.get("/aufgaben")) == 2
    assert [x["id"] for x in praxis.ipad.get("/aufgaben?status=erledigt")] == [kv["id"]]
    assert praxis.mac.post(f"/aufgaben/{kv['id']}/erledigt", {"erledigt": False})["status"] == "offen"
    praxis.ipad.post(f"/aufgaben/{kv['id']}/erledigt", {"erledigt": True})
    fehler("nicht_gefunden", praxis.ipad.post, "/aufgaben/gibtsnicht/erledigt", {"erledigt": True})
    aktionen = [
        r["aktion"] for r in praxis.k.conn.execute("SELECT aktion FROM audit WHERE objekt_typ = 'aufgabe'")
    ]
    assert aktionen == ["aufgabe_erledigt", "aufgabe_geoeffnet", "aufgabe_erledigt"]

    # Heute: die Kurzfassung gehört zu diesem Termin, nicht zu einem früheren
    plan = praxis.ipad.get(f"/raeume/{praxis.raum1}/tagesplan")
    assert all(t["letzte_kurzfassung"] is None for t in plan)

    # Nächster Termin derselben Person: „Letztes Mal“ steht im Tagesplan
    praxis.uhr.vor(days=14)
    praxis.mac.anmelden_touchid(praxis.kid)
    praxis.ipad.anmelden_pin("AS-B", "735104")
    praxis.termin(pid)
    plan = praxis.ipad.get(f"/raeume/{praxis.raum1}/tagesplan")
    letzte = plan[0]["letzte_kurzfassung"]
    assert letzte["datum"] == "2027-01-11" and letzte["text"].startswith("Zahn 47 stark zerstört")
    assert letzte["behandler_kuerzel"] == "DR-A"
    assert praxis.mac.get(f"/patienten/{pid}")["letzte_kurzfassung"]["datum"] == "2027-01-11"
    verw.anmelden_pin("VW-V", VERW_PIN)
    assert verw.get(f"/raeume/{praxis.raum1}/tagesplan")[0]["letzte_kurzfassung"] is None

    # Löschfristen: erledigte Aufgaben nach 30 Tagen, Kurzfassung nach 400 Tagen
    praxis.uhr.vor(days=17)
    b = loeschlauf(praxis.k)
    assert b["aufgaben_geloescht"] == 1 and b["kurzfassungen_geloescht"] == 0
    assert praxis.k.conn.execute("SELECT COUNT(*) FROM aufgabe").fetchone()[0] == 2  # offene bleiben
    praxis.uhr.vor(days=370)
    assert loeschlauf(praxis.k)["kurzfassungen_geloescht"] == 1


def test_rueckfragen_im_protokoll(praxis: Praxis) -> None:
    def falsch(d: dict[str, Any]) -> None:
        a = d["aufklaerung"][0]
        a["kosten"][1]["text"] = "Kompositfüllung rund 190 Euro"  # zweiter falscher Betrag
        a["zustimmung"]["belege"] = [
            {"abschnitt": "a-0009", "zitat": "Wir machen Ihnen einen Kostenvoranschlag"}
        ]

    modellantwort(praxis, falsch)
    bid = praxis.behandlung_bis_entwurf(R3)
    rf = praxis.mac.get(f"/behandlungen/{bid}/rueckfragen")
    nach_feld = {r["feld"]: r for r in rf}
    assert {"aufklaerung[0].kosten[0]", "aufklaerung[0].kosten[1]", "aufklaerung[0].zustimmung"} <= set(
        nach_feld
    )

    # Assistenz darf Rückfragen nicht beantworten (Plan Q8)
    z = nach_feld["aufklaerung[0].zustimmung"]
    assert z["typ"] == "zustimmung_unklar" and z["knoepfe"] == ["zugestimmt", "abgelehnt", "bedenkzeit"]
    fehler("rolle_fehlt", praxis.ipad.post, f"/behandlungen/{bid}/rueckfragen/{z['id']}/antwort",
           {"art": "vorschlag", "wert": "abgelehnt"}, idempotent=True)  # fmt: skip
    fehler("zustimmung_ungueltig", praxis.mac.post, f"/behandlungen/{bid}/rueckfragen/{z['id']}/antwort",
           {"art": "freitext", "wert": "vielleicht"}, idempotent=True)  # fmt: skip
    praxis.mac.post(f"/behandlungen/{bid}/rueckfragen/{z['id']}/antwort",
                    {"art": "vorschlag", "wert": "Bedenkzeit"}, idempotent=True)  # fmt: skip
    inhalt = praxis.mac.get(f"/behandlungen/{bid}/entwurf")["inhalt"]
    assert inhalt["aufklaerung"][0]["zustimmung"]["ergebnis"] == "bedenkzeit"

    # „Nicht dokumentieren“ auf dem ersten Kostenpunkt: die Rückfrage zum zweiten rückt nach
    k0 = nach_feld["aufklaerung[0].kosten[0]"]
    praxis.mac.post(f"/behandlungen/{bid}/rueckfragen/{k0['id']}/antwort", {"art": "nicht_dokumentieren"},
                    idempotent=True)  # fmt: skip
    rf = {r["id"]: r for r in praxis.mac.get(f"/behandlungen/{bid}/rueckfragen")}
    assert rf[nach_feld["aufklaerung[0].kosten[1]"]["id"]]["feld"] == "aufklaerung[0].kosten[0]"
    inhalt = praxis.mac.get(f"/behandlungen/{bid}/entwurf")["inhalt"]
    assert [k["text"] for k in inhalt["aufklaerung"][0]["kosten"]] == ["Kompositfüllung rund 190 Euro"]

    # „Nicht dokumentieren“ auf dem ganzen Thema erledigt die Rückfrage zum restlichen Kostenpunkt mit
    def thema_unklar(d: dict[str, Any]) -> None:
        d["aufklaerung"][0]["inhalt"] = "Implantat oder Brücke"  # V3 auf dem Thema

    def beides(d: dict[str, Any]) -> None:
        falsch(d)
        thema_unklar(d)

    modellantwort(praxis, beides)
    bid = praxis.behandlung_bis_entwurf(R3)
    rf = praxis.mac.get(f"/behandlungen/{bid}/rueckfragen")
    thema = next(r for r in rf if r["feld"] == "aufklaerung[0]")
    praxis.mac.post(f"/behandlungen/{bid}/rueckfragen/{thema['id']}/antwort", {"art": "nicht_dokumentieren"},
                    idempotent=True)  # fmt: skip
    rest = [r for r in praxis.mac.get(f"/behandlungen/{bid}/rueckfragen")
            if r["feld"].startswith("aufklaerung") and not r["beantwortet"]]  # fmt: skip
    assert rest == []
    offen_teile = [r for r in praxis.mac.get(f"/behandlungen/{bid}/rueckfragen")
                   if r["feld"].startswith("entfernt:aufklaerung[0].") and r["antwort_art"] == "nicht_dokumentieren"]  # fmt: skip
    assert len(offen_teile) == 3  # zwei Kosten, eine Zustimmung
    assert praxis.mac.get(f"/behandlungen/{bid}/entwurf")["inhalt"]["aufklaerung"] == []


def test_alter_entwurf_1_0_bleibt_bearbeitbar(praxis: Praxis) -> None:
    """Ein vor dem Update gespeicherter Entwurf (Schema 1.0) wird beim Lesen angehoben."""
    alt = json.loads((BEISPIELE / "rollenspiel-01.modellantwort.json").read_text(encoding="utf-8"))
    alt["schema_version"] = "1.0"
    for k in ("kurzfassung", "aufgaben"):
        alt.pop(k)
    alt["aufklaerung"] = [{"thema": "Füllung", "inhalt": "Empfindlichkeit möglich", "patient_reaktion": "einverstanden",
                           "belege": [{"abschnitt": "a-0009", "zitat": "Es kann danach ein paar Tage empfindlich sein"}]}]  # fmt: skip
    bid = praxis.behandlung_bis_entwurf()
    from chairside.behandlung import _speichere_entwurf

    v = praxis.mac.get(f"/behandlungen/{bid}/entwurf")["version"]
    _speichere_entwurf(praxis.k, bid, v + 1, alt, "modell")
    e = praxis.mac.get(f"/behandlungen/{bid}/entwurf")
    assert e["inhalt"]["schema_version"] == "1.1" and e["inhalt"]["aufgaben"] == []
    praxis.mac.anfrage("PATCH", f"/behandlungen/{bid}/entwurf", kopf={"If-Match": str(v + 1)},
                       json=[{"op": "replace", "path": "/folgetermin/wann", "value": "in 4 Wochen"}])  # fmt: skip
