"""Fachversion Urologie: Schema, Prüfregeln V17 und V19–V22, Kartei-Text, Arztbrief, ganzer Weg über die API."""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from chairside.config import Einstellungen, lade_einstellungen
from chairside.extraktion import leerer_entwurf, validiere
from chairside.extraktion.prompt import baue_prompt
from chairside.fach import FAECHER, fach_von
from chairside.geraetesim import ApiFehler
from chairside.kartei import kartei_text
from chairside.normalisierung import normalisiere
from chairside.pruefung import pruefe
from chairside.pruefung.urologie import (
    einheit_belegt,
    seite_ersetzen,
    sicherheit_belegt,
    verneinung_verloren,
    wert_vertauscht,
    werte_in,
)
from chairside.regeln import fuehre_regeltests_aus, lade_regeln
from chairside.verarbeitung import transkript_aus_datei
from tests.conftest import BEISPIELE, mache_transkript
from tests.server_hilfen import Praxis

TRANSKRIPT = BEISPIELE / "urologie-01.transkript.json"
ANTWORT = BEISPIELE / "urologie-01.modellantwort.json"


@pytest.fixture
def uro() -> Einstellungen:
    return Einstellungen.fuer("urologie")


def beleg(zitat: str, nr: int = 1) -> list[dict[str, str]]:
    return [{"abschnitt": f"a-{nr:04d}", "zitat": zitat}]


def befund(satz: str, **felder: Any) -> dict[str, Any]:
    return {"untersuchung": "ultraschall", "organ": "niere", "seite": None, "beschreibung": "", "messwerte": [],
            "belege": beleg(satz), **felder}  # fmt: skip


def pruefe_satz(satz: str, uro: Einstellungen, liste: str, feld: dict[str, Any]) -> Any:
    e = leerer_entwurf("urologie")
    e[liste] = [feld]
    assert validiere(e) == []
    erg = pruefe(mache_transkript([("arzt", satz)]), e, uro)
    assert validiere(erg.entwurf) == []
    return erg


def typen(erg: Any) -> list[str]:
    return [r.typ for r in erg.rueckfragen]


# ── Bausteine ─────────────────────────────────────────────────────────────
@pytest.mark.parametrize(
    ("text", "werte"),
    [
        ("vier Komma acht", {"4,8"}),
        ("4,8 und 4.80", {"4,8"}),
        ("null Komma zwei fünf Milligramm", {"0,25"}),
        ("ein Komma fünf", {"1,5"}),
        ("fünfundvierzig Milliliter, Restharn achtzig", {"45", "80"}),
        ("1.200 und zweihundertfünfzig", {"1200", "250"}),
        ("dreimal in der Nacht, einmal täglich", {"3", "1"}),
        ("eine Tablette", set()),
        ("vier Komma acht, vor einem Jahr drei Komma zwei", {"4,8", "3,2"}),
    ],
)
def test_werte_in(text: str, werte: set[str]) -> None:
    assert werte_in(text) == werte


def test_wert_vertauscht() -> None:
    namen = ["Prostatavolumen", "Restharn"]
    z = ["Prostatavolumen 45, Restharn 80"]
    assert not wert_vertauscht("Prostatavolumen", "45", namen, z)
    assert not wert_vertauscht("Restharn", "80", namen, z)
    assert wert_vertauscht("Prostatavolumen", "80", namen, z)
    psa = ["PSA", "PSA vor einem Jahr"]
    z = ["Ihr PSA ist vier Komma acht, vor einem Jahr war er drei Komma zwei"]
    assert not wert_vertauscht("PSA", "4,8", psa, z)
    assert wert_vertauscht("PSA", "3,2", psa, z)


def test_einheit() -> None:
    assert einheit_belegt("ml", "achtzig Milliliter")
    assert not einheit_belegt("ng/ml", "PSA ist vier Komma acht")


@pytest.mark.parametrize(
    ("sicherheit", "zitat", "ok"),
    [
        ("gesichert", "Sie haben einen Harnwegsinfekt", True),
        ("gesichert", "das könnte ein Infekt sein", False),
        ("gesichert", "Sie haben keinen Infekt", False),
        ("verdacht", "Verdacht auf einen Stein", True),
        ("verdacht", "das ist ein Stein", False),
        ("ausgeschlossen", "das ist kein Tumor", True),
        ("ausgeschlossen", "das ist ein Tumor", False),
        ("zustand_nach", "Sie hatten eine Steinoperation", True),
    ],
)
def test_sicherheit(sicherheit: str, zitat: str, ok: bool) -> None:
    assert sicherheit_belegt(sicherheit, zitat) is ok


def test_verneinung() -> None:
    assert verneinung_verloren("Blut im Harn", "ich habe kein Blut im Harn gesehen")
    assert verneinung_verloren("kein Blut im Harn", "ich habe Blut im Harn gesehen")
    assert not verneinung_verloren("Harn unauffällig", "da ist kein Blut im Harn")


def test_seite_ersetzen() -> None:
    assert seite_ersetzen("Stein rechts, rechte Niere", "links") == "Stein links, linke Niere"
    assert seite_ersetzen("Stein links", "beidseits") == "Stein beidseits"
    assert seite_ersetzen("rechtzeitig kommen", "links") == "rechtzeitig kommen"


# ── Fachwahl ──────────────────────────────────────────────────────────────
def test_fach_in_toml_und_kommandozeile(tmp_path: Path) -> None:
    datei = tmp_path / "c.toml"
    datei.write_text('glossar = ["Eigenes"]\n[llm]\nmodell = "fake:x"\n', encoding="utf-8")
    assert lade_einstellungen(datei).glossar == ["Eigenes"]
    e = lade_einstellungen(datei, "urologie")
    assert e.fach == "urologie" and "Restharn" in e.glossar and e.llm.modell == "fake:x"
    datei.write_text('fach = "urologie"\nglossar = ["Eigenes"]\n', encoding="utf-8")
    assert lade_einstellungen(datei).glossar == ["Eigenes"]
    datei.write_text('fach = "gibtsnicht"\n', encoding="utf-8")
    with pytest.raises(ValueError, match="Unbekanntes Fach"):
        lade_einstellungen(datei)


@pytest.mark.parametrize("fach", sorted(FAECHER))
def test_jedes_fach_ist_vollstaendig(fach: str) -> None:
    f = FAECHER[fach]
    e = leerer_entwurf(fach)
    assert validiere(e) == [] and fach_von(e) is f
    assert (BEISPIELE / f"{f.beispiel}.transkript.json").is_file()
    regeln = lade_regeln(fach=fach)
    assert regeln and fuehre_regeltests_aus(regeln) == []
    assert all(d["position"].startswith("POS-") for r in regeln for d in r.dann)


def test_keine_zaehne_in_der_urologie(uro: Einstellungen) -> None:
    assert normalisiere("Restharn sechsunddreißig Milliliter", zaehne=False) == (
        "Restharn 36 Milliliter",
        [],
    )
    system, nutzer = baue_prompt(transkript_aus_datei(TRANSKRIPT, False), uro.glossar, uro.fachversion)
    assert "{zahn" not in nutzer and "FDI" not in system and "Zahnarzt" not in system


# ── Prüfregeln ────────────────────────────────────────────────────────────
def test_falsche_seite_wird_nie_still_uebernommen(uro: Einstellungen) -> None:
    satz = "In der linken Niere sehe ich einen Stein."
    erg = pruefe_satz(satz, uro, "befunde", befund(satz, seite="rechts", beschreibung="Stein"))
    assert typen(erg) == ["seite_unklar"] and erg.entwurf["befunde"][0]["seite"] is None
    erg = pruefe_satz(satz, uro, "befunde", befund(satz, seite="links", beschreibung="Stein rechts"))
    assert "seite_unklar" in typen(erg)


def test_seite_eindeutig_gesagt_wird_ergaenzt(uro: Einstellungen) -> None:
    satz = "In der linken Niere sehe ich einen Stein."
    erg = pruefe_satz(satz, uro, "befunde", befund(satz, beschreibung="Stein"))
    assert erg.rueckfragen == [] and erg.entwurf["befunde"][0]["seite"] == "links"


def test_seite_bei_links_und_rechts_im_zitat(uro: Einstellungen) -> None:
    satz = "Die Niere rechts ist unauffällig, links sehe ich einen Stein."
    erg = pruefe_satz(satz, uro, "befunde", befund(satz, seite="links", beschreibung="Stein"))
    assert typen(erg) == ["seite_unklar"] and erg.rueckfragen[0].knoepfe == ["links", "rechts"]


def test_paariges_organ_ohne_seite(uro: Einstellungen) -> None:
    satz = "In der Niere sehe ich einen Stein."
    assert typen(pruefe_satz(satz, uro, "befunde", befund(satz, beschreibung="Stein"))) == ["seite_unklar"]
    satz = "Die Nieren sind beide unauffällig."
    erg = pruefe_satz(satz, uro, "befunde", befund(satz, beschreibung="unauffällig"))
    assert erg.rueckfragen == []


def test_falsche_seite_in_der_ueberweisung(uro: Einstellungen) -> None:
    satz = "Wegen dem Stein links schreibe ich eine Überweisung zum Röntgen."
    aufgabe = {"art": "ueberweisung", "text": "Überweisung Röntgen, Stein rechts", "frist": None,
               "belege": beleg(satz)}  # fmt: skip
    erg = pruefe_satz(satz, uro, "aufgaben", aufgabe)
    assert "V19" in [r.regel for r in erg.rueckfragen]


def test_verdrehte_kommazahl(uro: Einstellungen) -> None:
    satz = "Ihr PSA ist vier Komma acht."
    werte = [{"name": "PSA", "wert": "8,4", "einheit": "ng/ml"}]
    erg = pruefe_satz(satz, uro, "befunde",
                      befund(satz, untersuchung="labor", organ="prostata", messwerte=werte))  # fmt: skip
    r = erg.rueckfragen[0]
    assert (r.typ, r.feld, r.knoepfe) == ("wert_unklar", "befunde[0].messwerte[0]", ["4,8"])
    assert erg.entwurf["befunde"][0]["messwerte"][0]["einheit"] is None  # nicht gesagt


def test_dosierung_falsch(uro: Einstellungen) -> None:
    satz = "Ich verschreibe Ihnen Platzhalter B, null Komma vier Milligramm am Abend."
    t = {"typ": "medikament", "organ": None, "seite": None, "beschreibung": "", "belege": beleg(satz),
         "medikament": {"name": "Platzhalter B", "dosierung": "4 mg am Abend", "dauer": None, "aktion": "neu"}}  # fmt: skip
    assert "zahl_pruefen" in typen(pruefe_satz(satz, uro, "therapie", t))
    t["medikament"]["dosierung"] = "0,4 mg am Abend"  # type: ignore[index]
    assert pruefe_satz(satz, uro, "therapie", t).rueckfragen == []


def test_diagnose_nur_von_der_aerztin(uro: Einstellungen) -> None:
    e = leerer_entwurf("urologie")
    satz = "Ich habe sicher einen Harnwegsinfekt."
    e["diagnosen"] = [
        {"text": "Harnwegsinfekt", "seite": None, "sicherheit": "gesichert", "belege": beleg(satz)}
    ]
    erg = pruefe(mache_transkript([("patient", satz)]), e, uro)
    assert "nur_patient_aussage" in typen(erg)


def test_erfundene_diagnose_faellt_heraus(uro: Einstellungen) -> None:
    d = {"text": "Prostatakarzinom", "seite": None, "sicherheit": "gesichert",
         "belege": beleg("Sie haben ein Prostatakarzinom")}  # fmt: skip
    erg = pruefe_satz("Die Prostata ist weich und glatt.", uro, "diagnosen", d)
    assert erg.entwurf["diagnosen"] == [] and "beleg_fehlt" in typen(erg)


def test_verneinung_im_befund(uro: Einstellungen) -> None:
    satz = "Da sehe ich keinen Harnstau in der rechten Niere."
    erg = pruefe_satz(satz, uro, "befunde", befund(satz, seite="rechts", beschreibung="Harnstau"))
    assert [r.regel for r in erg.rueckfragen] == ["V22"]


# ── Beispielgespräch und API ──────────────────────────────────────────────
def test_beispiel_faengt_genau_die_drei_absichtlichen_fehler(uro: Einstellungen) -> None:
    roh = json.loads(ANTWORT.read_text(encoding="utf-8"))
    assert validiere(roh) == []
    erg = pruefe(transkript_aus_datei(TRANSKRIPT, False), roh, uro)
    assert sorted(typen(erg)) == ["diagnose_unklar", "seite_unklar", "wert_unklar"]
    assert erg.entwurf["kurzfassung"] is not None


@pytest.fixture
def uro_praxis(praxis: Praxis) -> Iterator[Praxis]:
    e = Einstellungen.fuer("urologie")
    for k in (praxis.k, praxis.worker.k, praxis.asr.k):
        k.e.fach, k.e.glossar = e.fach, e.glossar
        k.e.pruefung = e.pruefung
        k._regeln = None
    praxis.llm_antwort.write_text(ANTWORT.read_text(encoding="utf-8"), encoding="utf-8")
    yield praxis


def test_ganzer_weg_bis_arztbrief(uro_praxis: Praxis) -> None:
    p = uro_praxis
    assert p.mac.get("/system/status")["fach"] == "urologie"
    bid = p.behandlung_bis_entwurf(TRANSKRIPT)
    with pytest.raises(ApiFehler) as vorher:
        p.mac.get(f"/behandlungen/{bid}/arztbrief")
    assert vorher.value.code == "nicht_freigegeben"

    antworten = {"seite_unklar": "links", "wert_unklar": "4,8", "diagnose_unklar": "verdacht"}
    offen = p.mac.get(f"/behandlungen/{bid}/rueckfragen")
    assert {r["typ"] for r in offen} == set(antworten)
    for r in offen:
        pfad = f"/behandlungen/{bid}/rueckfragen/{r['id']}/antwort"
        with pytest.raises(ApiFehler):
            p.mac.post(pfad, {"art": "vorschlag", "wert": "Unsinn"}, idempotent=True)
        p.mac.post(pfad, {"art": "vorschlag", "wert": antworten[r["typ"]]}, idempotent=True)

    entwurf = p.mac.get(f"/behandlungen/{bid}/entwurf")
    text = entwurf["kartei_text"]
    assert "Befund Ultraschall Niere links: Stein" in text and "PSA 4,8" in text and "8,4" not in text
    assert "Diagnose: Verdacht auf gutartige Prostatavergrößerung" in text
    assert [x["position"] for x in entwurf["leistungen"]] == ["POS-0100"]

    p.mac.freigeben(bid, kid=p.kid)
    brief = p.mac.get(f"/behandlungen/{bid}/arztbrief")["text"]
    assert "Betrifft: Platzhalter Patient:in (Jahrgang 1975)" in brief and "Niere links: Stein" in brief
    assert "Geplant: Überweisung zum Röntgen, Stein links" in brief and brief.endswith("Dr. A")
    assert "Entscheidung" not in brief and "Frage:" not in brief
    assert {a["art"] for a in p.ipad.get("/aufgaben")} == {"termin", "ueberweisung"}


def test_kein_arztbrief_in_der_zahnmedizin(praxis: Praxis) -> None:
    bid = praxis.behandlung_bis_entwurf()
    with pytest.raises(ApiFehler) as f:
        praxis.mac.get(f"/behandlungen/{bid}/arztbrief")
    assert f.value.status == 404
    with pytest.raises(ApiFehler):
        praxis.admin.get(f"/behandlungen/{bid}/arztbrief")


def test_kartei_text_leer() -> None:
    assert kartei_text(leerer_entwurf("urologie")) == ""
