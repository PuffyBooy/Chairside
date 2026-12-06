"""Schema 1.1: Kurzfassung, Aufklärungsprotokoll, Aufgaben (Prüfregeln V15–V18, Fristen, Zahlen)."""

from __future__ import annotations

import json
from datetime import date
from typing import Any

import pytest

from chairside.config import Einstellungen
from chairside.eval.metriken import extraktion_vergleichen
from chairside.extraktion import auf_aktuellen_stand, leerer_entwurf, validiere
from chairside.fristen import termin_zeitraum
from chairside.kartei import kartei_text
from chairside.pruefung import pruefe
from chairside.pruefung.zahlen import zahlen_in
from chairside.verarbeitung import transkript_aus_datei
from tests.conftest import BEISPIELE, mache_transkript


def beleg(aid: str, zitat: str) -> list[dict[str, str]]:
    return [{"abschnitt": aid, "zitat": zitat}]


def regeln(erg: Any, ohne_v13: bool = False) -> list[tuple[str, str]]:
    """Ausgelöste Regeln. V13 (möglicherweise vergessen) lässt sich ausblenden, wenn ein Test absichtlich
    nur einen Teil des Transkripts dokumentiert."""
    return sorted((r.regel, r.typ) for r in erg.rueckfragen if not (ohne_v13 and r.regel == "V13"))


# ── Zahlen und Fristen ─────────────────────────────────────────────────────
@pytest.mark.parametrize(
    ("text", "zahlen"),
    [
        ("etwa 850 Euro", {850}),
        ("1.200 €", {1200}),
        ("zwölfhundert Euro", {1200}),
        ("dreihundertfünfzig Euro", {350}),
        ("in drei, vier Wochen", {3, 4}),
        ("in 3–4 Wochen", {3, 4}),
        ("sechsunddreißig", {36}),
        ("eine Karpule, ein Abdruck", set()),
        ("zweitausendfünfhundert", {2500}),
    ],
)
def test_zahlen_in(text: str, zahlen: set[int]) -> None:
    assert zahlen_in(text) == zahlen


@pytest.mark.parametrize(
    ("frist", "von", "bis"),
    [
        ("in 2 Wochen", date(2027, 1, 25), date(2027, 1, 25)),
        ("in drei, vier Wochen", date(2027, 2, 1), date(2027, 2, 8)),
        ("in 3–4 Wochen", date(2027, 2, 1), date(2027, 2, 8)),
        ("in einer Woche", date(2027, 1, 18), date(2027, 1, 18)),
        ("in einem halben Jahr", date(2027, 7, 11), date(2027, 7, 11)),
        ("in sechs Monaten", date(2027, 7, 11), date(2027, 7, 11)),
        ("morgen", date(2027, 1, 12), date(2027, 1, 12)),
        ("nächste Woche", date(2027, 1, 18), date(2027, 1, 22)),
    ],
)
def test_termin_zeitraum(frist: str, von: date, bis: date) -> None:
    assert termin_zeitraum(frist, date(2027, 1, 11)) == (von, bis)  # ein Montag


@pytest.mark.parametrize("frist", [None, "", "bald", "wenn es wieder weh tut", "in den nächsten Wochen"])
def test_termin_zeitraum_unklar_ohne_vorschlag(frist: str | None) -> None:
    assert termin_zeitraum(frist, date(2027, 1, 11)) is None


def test_monatsende() -> None:
    assert termin_zeitraum("in einem Monat", date(2027, 1, 31)) == (date(2027, 2, 28), date(2027, 2, 28))


# ── Rollenspiel 03: Beratung mit Kosten, Fragen, Bedenkzeit, Aufgaben ──────
def test_rollenspiel_03(einst: Einstellungen) -> None:
    t = transkript_aus_datei(BEISPIELE / "rollenspiel-03.transkript.json")
    roh = json.loads((BEISPIELE / "rollenspiel-03.modellantwort.json").read_text(encoding="utf-8"))
    assert validiere(roh) == []
    erg = pruefe(t, roh, einst)
    # absichtliche Fehler: falscher Betrag (800 statt 850), erfundenes Rezept
    assert regeln(erg) == [("V1", "beleg_fehlt"), ("V17", "zahl_pruefen")]
    e = erg.entwurf
    assert [a["art"] for a in e["aufgaben"]] == ["kostenvoranschlag", "labor", "termin"]
    a = e["aufklaerung"][0]
    assert a["zustimmung"]["ergebnis"] == "bedenkzeit"
    assert len(a["fragen"]) == 2 and len(a["kosten"]) == 2
    zahl = next(r for r in erg.rueckfragen if r.regel == "V17")
    assert zahl.feld == "aufklaerung[0].kosten[0]"
    assert "800" in zahl.frage and zahl.zitate[0]["zitat"] == "Die Krone kommt auf etwa 850 Euro"
    assert e["kurzfassung"] is not None
    text = kartei_text(e)
    assert text.startswith("Kurzfassung: Zahn 47")
    assert "Entscheidung Patient:in: Bedenkzeit erbeten" in text
    assert "Therapie: Abdruck" in text  # Abdruck braucht keinen Zahn, kein „?“
    assert "Rezept" not in text


# ── V15 Kurzfassung ────────────────────────────────────────────────────────
T = mache_transkript(
    [
        ("arzt", "Die Füllung auf dem Sechser unten links ist undicht."),
        ("arzt", "Ich mache eine Kompositfüllung auf sechsunddreißig mesial-okklusal."),
        ("arzt", "Kommen Sie bitte in drei Wochen zur Kontrolle."),
        ("patient", "Mach ich, danke."),
    ]
)


def grund(**felder: Any) -> dict[str, Any]:
    e = leerer_entwurf()
    e["therapie"] = [
        {"typ": "fuellung", "zahn_fdi": "36", "flaechen": ["M", "O"], "material": "Komposit",
         "anaesthesie": None, "beschreibung": "Kompositfüllung",
         "belege": beleg("a-0002", "Kompositfüllung auf sechsunddreißig mesial-okklusal")}
    ]  # fmt: skip
    e["folgetermin"] = {"wann": "in 3 Wochen", "zweck": "Kontrolle",
                        "belege": beleg("a-0003", "in drei Wochen zur Kontrolle")}  # fmt: skip
    e.update(felder)
    return e


def kurz(text: str) -> dict[str, Any]:
    return {"text": text, "belege": beleg("a-0002", "Kompositfüllung auf sechsunddreißig mesial-okklusal")}


def test_v15_saubere_kurzfassung(einst: Einstellungen) -> None:
    erg = pruefe(T, grund(kurzfassung=kurz("Kompositfüllung 36 MO. Kontrolle in 3 Wochen.")), einst)
    assert regeln(erg) == []
    assert erg.entwurf["kurzfassung"]["text"].startswith("Kompositfüllung 36")


def test_v15_falscher_zahn_in_kurzfassung(einst: Einstellungen) -> None:
    erg = pruefe(T, grund(kurzfassung=kurz("Kompositfüllung 46 MO. Kontrolle in 3 Wochen.")), einst)
    assert regeln(erg) == [("V15", "kurzfassung_pruefen")]
    assert "46" in erg.rueckfragen[0].frage and erg.rueckfragen[0].feld == "kurzfassung"


def test_v15_hinzugedichtet(einst: Einstellungen) -> None:
    erg = pruefe(
        T,
        grund(kurzfassung=kurz("Kompositfüllung 36. Patientin sehr ängstlich, Zahnfleisch entzündet.")),
        einst,
    )
    assert regeln(erg) == [("V15", "kurzfassung_pruefen")]


def test_v15_kurzfassung_zu_entferntem_feld(einst: Einstellungen) -> None:
    """Wird ein Feld wegen erfundenem Zitat entfernt, darf die Kurzfassung es nicht still weitertragen."""
    e = grund(kurzfassung=kurz("Kompositfüllung 36. Extraktion 48."))
    e["therapie"].append({"typ": "extraktion", "zahn_fdi": "48", "flaechen": [], "material": None,
                          "anaesthesie": None, "beschreibung": "Extraktion",
                          "belege": beleg("a-0002", "der Weisheitszahn kommt heute raus")})  # fmt: skip
    erg = pruefe(T, e, einst)
    assert ("V15", "kurzfassung_pruefen") in regeln(erg)
    assert ("V1", "beleg_fehlt") in regeln(erg)


def test_v15_zu_lang(einst: Einstellungen) -> None:
    text = "Kompositfüllung 36. Kontrolle in 3 Wochen. Kompositfüllung. Kontrolle."
    erg = pruefe(T, grund(kurzfassung=kurz(text)), einst)
    assert regeln(erg) == [("V15", "kurzfassung_pruefen")]
    assert "länger" in erg.rueckfragen[0].frage


def test_v15_kurzfassung_allein_wird_entfernt(einst: Einstellungen) -> None:
    e = leerer_entwurf()
    e["kurzfassung"] = kurz("Kompositfüllung 36.")
    erg = pruefe(T, e, einst)
    assert erg.entwurf["kurzfassung"] is None
    assert ("V15", "kurzfassung_pruefen") in regeln(erg)


def test_v9_gilt_auch_fuer_kurzfassung(einst: Einstellungen) -> None:
    erg = pruefe(T, grund(kurzfassung=kurz("Kompositfüllung 36, Kontrolle empfohlen.")), einst)
    assert erg.entwurf["kurzfassung"] is None
    assert ("V9", "formulierung_pruefen") in regeln(erg)


# ── V16 Sprecherrollen, V17 Zahlen im Aufklärungsprotokoll ─────────────────
A = mache_transkript(
    [
        ("arzt", "Bei der Extraktion kann es danach nachbluten und ein paar Tage schwellen."),
        ("patient", "Muss ich danach etwas beachten?"),
        ("arzt", "Zwei Stunden nichts essen und heute keinen Sport."),
        ("patient", "Gut, dann machen wir das so."),
        ("assistenz", "Die Extraktion kostet 120 Euro."),
        ("arzt", "Frau Platzhalter, dann ziehen wir ihn heute."),
    ]
)


def protokoll(**teile: Any) -> dict[str, Any]:
    a = {"thema": "Extraktion", "inhalt": "Nachbluten und Schwellung möglich", "risiken": [],
         "alternativen": [], "kosten": [], "fragen": [], "zustimmung": None,
         "belege": beleg("a-0001", "kann es danach nachbluten und ein paar Tage schwellen")}  # fmt: skip
    a.update(teile)
    e = leerer_entwurf()
    e["aufklaerung"] = [a]
    return e


def test_v16_v17_sauberes_protokoll(einst: Einstellungen) -> None:
    e = protokoll(
        risiken=[{"text": "Nachbluten", "belege": beleg("a-0001", "kann es danach nachbluten")},
                 {"text": "ein paar Tage Schwellung", "belege": beleg("a-0001", "ein paar Tage schwellen")}],
        kosten=[{"text": "Extraktion 120 Euro", "belege": beleg("a-0005", "Die Extraktion kostet 120 Euro")}],
        fragen=[{"frage": "Was ist danach zu beachten?",
                 "antwort": "zwei Stunden nichts essen, heute kein Sport",
                 "belege": beleg("a-0002", "Muss ich danach etwas beachten?")
                 + beleg("a-0003", "Zwei Stunden nichts essen und heute keinen Sport")}],
        zustimmung={"ergebnis": "zugestimmt", "belege": beleg("a-0004", "Gut, dann machen wir das so.")},
    )  # fmt: skip
    erg = pruefe(A, e, einst)
    assert regeln(erg) == []
    assert erg.entwurf["aufklaerung"][0]["zustimmung"]["ergebnis"] == "zugestimmt"


def test_v16_zustimmung_von_der_aerztin_ist_keine(einst: Einstellungen) -> None:
    e = protokoll(
        zustimmung={"ergebnis": "zugestimmt", "belege": beleg("a-0006", "dann ziehen wir ihn heute")}
    )
    erg = pruefe(A, e, einst)
    assert regeln(erg) == [("V16", "zustimmung_unklar")]
    r = erg.rueckfragen[0]
    assert r.feld == "aufklaerung[0].zustimmung" and r.knoepfe == ["zugestimmt", "abgelehnt", "bedenkzeit"]


def test_v16_zustimmung_sprecher_unsicher(einst: Einstellungen) -> None:
    t = mache_transkript([(s, a.text) for s, a in zip(
        ["arzt", "patient", "arzt", "patient", "assistenz", "arzt"], A.abschnitte, strict=True)],
        **{"a-0004": {"sprecher_sicherheit": 0.2}})  # fmt: skip
    e = protokoll(
        zustimmung={"ergebnis": "zugestimmt", "belege": beleg("a-0004", "Gut, dann machen wir das so.")}
    )
    assert regeln(pruefe(t, e, einst)) == [("V16", "zustimmung_unklar")]


def test_v16_frage_muss_von_patientin_sein(einst: Einstellungen) -> None:
    e = protokoll(fragen=[{"frage": "Nachbluten möglich?", "antwort": None,
                           "belege": beleg("a-0001", "kann es danach nachbluten")}])  # fmt: skip
    assert regeln(pruefe(A, e, einst)) == [("V16", "sprecher_unklar")]


def test_v16_risiko_von_patientin_ist_kein_aufgeklaertes_risiko(einst: Einstellungen) -> None:
    e = protokoll(
        risiken=[
            {"text": "danach etwas beachten", "belege": beleg("a-0002", "Muss ich danach etwas beachten?")}
        ]
    )
    assert regeln(pruefe(A, e, einst)) == [("V16", "sprecher_unklar")]


def test_v17_betrag_muss_stimmen(einst: Einstellungen) -> None:
    e = protokoll(
        kosten=[{"text": "Extraktion 210 Euro", "belege": beleg("a-0005", "Die Extraktion kostet 120 Euro")}]
    )
    erg = pruefe(A, e, einst)
    assert regeln(erg) == [("V17", "zahl_pruefen")]
    assert erg.rueckfragen[0].feld == "aufklaerung[0].kosten[0]"


def test_entfernter_punkt_verschiebt_pfade(einst: Einstellungen) -> None:
    """Ein erfundenes Risiko fällt weg; die Rückfrage zum zweiten Kostenpunkt zeigt auf den neuen Platz."""
    e = protokoll(
        risiken=[{"text": "Kieferbruch", "belege": beleg("a-0001", "es kann der Kiefer brechen")},
                 {"text": "Nachbluten", "belege": beleg("a-0001", "kann es danach nachbluten")}],
        kosten=[{"text": "Extraktion 120 Euro", "belege": beleg("a-0005", "Die Extraktion kostet 120 Euro")},
                {"text": "Röntgen 40 Euro", "belege": beleg("a-0005", "Die Extraktion kostet 120 Euro")}],
    )  # fmt: skip
    erg = pruefe(A, e, einst)
    assert [x["text"] for x in erg.entwurf["aufklaerung"][0]["risiken"]] == ["Nachbluten"]
    pfade = {r.regel: r.feld for r in erg.rueckfragen}
    assert pfade["V1"] == "entfernt:aufklaerung[0].risiken[0]"
    assert any(r.feld == "aufklaerung[0].kosten[1]" for r in erg.rueckfragen if r.regel == "V17")


def test_thema_ohne_eigenen_beleg_traegt_ueber_teile(einst: Einstellungen) -> None:
    e = protokoll(
        belege=beleg("a-0001", "das hat so niemand gesagt"),
        risiken=[{"text": "Nachbluten", "belege": beleg("a-0001", "kann es danach nachbluten")}],
    )
    erg = pruefe(A, e, einst)
    assert len(erg.entwurf["aufklaerung"]) == 1
    assert ("V1", "beleg_fehlt") not in regeln(erg)


def test_ohne_gueltigen_beleg_faellt_das_ganze_protokoll(einst: Einstellungen) -> None:
    e = protokoll(belege=beleg("a-0001", "das hat so niemand gesagt"))
    erg = pruefe(A, e, einst)
    assert erg.entwurf["aufklaerung"] == []
    assert regeln(erg, ohne_v13=True) == [("V1", "beleg_fehlt")]


# ── Aufgaben (V16, V17, V18) ──────────────────────────────────────────────
B = mache_transkript(
    [
        ("patient", "Können Sie mir einen Kostenvoranschlag schicken?"),
        ("arzt", "Der Abdruck geht heute noch ins Labor."),
        ("arzt", "Kommen Sie bitte in drei Wochen zur Kontrolle."),
    ]
)


def aufgabe(art: str, text: str, aid: str, zitat: str, frist: str | None = None) -> dict[str, Any]:
    return {"art": art, "text": text, "frist": frist, "belege": beleg(aid, zitat)}


def test_aufgaben_sauber(einst: Einstellungen) -> None:
    e = leerer_entwurf()
    e["aufgaben"] = [
        aufgabe("labor", "Abdruck ins Labor schicken", "a-0002", "Der Abdruck geht heute noch ins Labor"),
        aufgabe("termin", "Kontrolle", "a-0003", "in drei Wochen zur Kontrolle", "in 3 Wochen"),
    ]
    assert regeln(pruefe(B, e, einst)) == []


def test_aufgabe_nur_von_patientin(einst: Einstellungen) -> None:
    e = leerer_entwurf()
    e["aufgaben"] = [aufgabe("kostenvoranschlag", "Kostenvoranschlag schicken", "a-0001",
                             "Können Sie mir einen Kostenvoranschlag schicken?")]  # fmt: skip
    assert regeln(pruefe(B, e, einst), ohne_v13=True) == [("V16", "nur_patient_aussage")]


def test_aufgabe_falsche_frist(einst: Einstellungen) -> None:
    e = leerer_entwurf()
    e["aufgaben"] = [aufgabe("termin", "Kontrolle", "a-0003", "in drei Wochen zur Kontrolle", "in 6 Wochen")]
    assert regeln(pruefe(B, e, einst), ohne_v13=True) == [("V17", "zahl_pruefen")]


def test_v18_folgetermin_wird_aufgabe(einst: Einstellungen) -> None:
    e = leerer_entwurf()
    e["folgetermin"] = {
        "wann": "in 3 Wochen",
        "zweck": "Kontrolle",
        "belege": beleg("a-0003", "in drei Wochen zur Kontrolle"),
    }
    erg = pruefe(B, e, einst)
    assert regeln(erg, ohne_v13=True) == []
    assert erg.ausgeloest["V18"] == 1
    assert erg.entwurf["aufgaben"] == [{"art": "termin", "text": "Termin vereinbaren: Kontrolle", "frist": "in 3 Wochen",
                                        "belege": beleg("a-0003", "in drei Wochen zur Kontrolle")}]  # fmt: skip
    assert validiere(erg.entwurf) == []


def test_v18_nicht_doppelt(einst: Einstellungen) -> None:
    e = leerer_entwurf()
    e["folgetermin"] = {
        "wann": "in 3 Wochen",
        "zweck": None,
        "belege": beleg("a-0003", "in drei Wochen zur Kontrolle"),
    }
    e["aufgaben"] = [aufgabe("termin", "Kontrolle", "a-0003", "in drei Wochen zur Kontrolle", "in 3 Wochen")]
    assert len(pruefe(B, e, einst).entwurf["aufgaben"]) == 1


# ── Altbestand und Auswertung ──────────────────────────────────────────────
def test_entwurf_1_0_wird_angehoben() -> None:
    alt = {
        "schema_version": "1.0", "anlass": None, "anamnese_aenderungen": [], "befunde": [], "therapie": [],
        "aufklaerung": [{"thema": "Füllung", "inhalt": "Empfindlichkeit", "patient_reaktion": "einverstanden",
                         "belege": []}],
        "folgetermin": None, "nicht_zuordenbar": [],
    }  # fmt: skip
    neu = auf_aktuellen_stand(alt)
    assert validiere(neu) == []
    # aus "einverstanden" wird KEINE Zustimmung geraten
    assert neu["aufklaerung"][0]["zustimmung"] is None
    assert "einverstanden" in neu["aufklaerung"][0]["inhalt"]
    assert alt["schema_version"] == "1.0"  # Original unverändert


def test_eval_zaehlt_aufgaben_und_zustimmung() -> None:
    ref = leerer_entwurf()
    ref["aufgaben"] = [aufgabe("labor", "x", "a-0001", "x")]
    ent = leerer_entwurf()
    ent["aufgaben"] = [aufgabe("labor", "y", "a-0001", "y"), aufgabe("rezept", "z", "a-0001", "z")]
    ent["aufklaerung"] = [{"thema": "t", "inhalt": "", "risiken": [], "alternativen": [], "kosten": [],
                           "fragen": [], "zustimmung": {"ergebnis": "zugestimmt", "belege": []}, "belege": []}]  # fmt: skip
    z = extraktion_vergleichen(ent, ref, {"aufgaben[1]"})
    assert (z.vorhergesagt, z.richtig, z.still_falsch) == (3, 1, 1)  # Zustimmung ohne Rückfrage = still
