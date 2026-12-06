"""Prüfregeln V1–V14. Jede Regel ist eine kleine Funktion; Schwellen in config.toml."""

from __future__ import annotations

import copy
import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

from rapidfuzz import fuzz

from chairside.config import Einstellungen
from chairside.modelle import Abschnitt, Rueckfrage, Transkript
from chairside.normalisierung import flaechen_passen, ist_gueltige_fdi
from chairside.pruefung.texte import STOPPWOERTER, SYNONYME, ZIFFERN_WORT

ZAHN_PFLICHT = {"fuellung", "extraktion", "wurzelbehandlung", "krone_praep"}
_WORT = re.compile(r"[\wäöüÄÖÜß]+")


@dataclass
class Feld:
    pfad: str
    art: str  # anlass, anamnese, befund, therapie, aufklaerung, folgetermin
    daten: dict[str, Any]
    entfernt: bool = False

    def text(self) -> str:
        d = self.daten
        teile = {
            "anlass": [d.get("text")],
            "anamnese": [d.get("text")],
            "befund": [d.get("beschreibung")],
            "therapie": [d.get("beschreibung"), d.get("material")],
            "aufklaerung": [d.get("thema"), d.get("inhalt")],
            "folgetermin": [d.get("wann"), d.get("zweck")],
        }[self.art]
        return " ".join(str(t) for t in teile if t)


@dataclass
class PruefErgebnis:
    entwurf: dict[str, Any]
    rueckfragen: list[Rueckfrage]
    ausgeloest: Counter[str] = field(default_factory=Counter)
    zitate_gesamt: int = 0
    zitate_gueltig: int = 0
    hinweis: str = ""
    felder: list[Feld] = field(default_factory=list)

    @property
    def sichtbare_rueckfragen(self) -> list[Rueckfrage]:
        return self.rueckfragen[:7]


def _felder(entwurf: dict[str, Any]) -> list[Feld]:
    felder: list[Feld] = []
    if entwurf.get("anlass"):
        felder.append(Feld("anlass", "anlass", entwurf["anlass"]))
    for schluessel, art in (
        ("anamnese_aenderungen", "anamnese"),
        ("befunde", "befund"),
        ("therapie", "therapie"),
        ("aufklaerung", "aufklaerung"),
    ):
        for i, d in enumerate(entwurf.get(schluessel) or []):
            felder.append(Feld(f"{schluessel}[{i}]", art, d))
    if entwurf.get("folgetermin"):
        felder.append(Feld("folgetermin", "folgetermin", entwurf["folgetermin"]))
    return felder


def _vergleichstext(t: str) -> str:
    return " ".join(_WORT.findall(t.lower()))


class Pruefer:
    def __init__(self, transkript: Transkript, e: Einstellungen) -> None:
        self.t = transkript
        self.e = e.pruefung
        self.glossar = [g.lower() for g in e.glossar]
        self.abschnitte = transkript.gueltige()
        self.index = {a.id: i for i, a in enumerate(self.abschnitte)}
        self.rueckfragen: list[Rueckfrage] = []
        self.ausgeloest: Counter[str] = Counter()
        self.zitate_gesamt = 0
        self.zitate_gueltig = 0

    # --- Hilfen -------------------------------------------------------------------------
    def abschnitt(self, aid: str) -> Abschnitt | None:
        i = self.index.get(aid)
        return self.abschnitte[i] if i is not None else None

    def zitat_info(self, aid: str, zitat: str) -> dict[str, Any]:
        a = self.abschnitt(aid)
        return {"abschnitt": aid, "zitat": zitat, "zeit": a.zeit() if a else ""}

    def frage(
        self,
        regel: str,
        typ: str,
        text: str,
        feld: str,
        belege: list[dict[str, Any]],
        knoepfe: list[str] | None = None,
    ) -> None:
        self.ausgeloest[regel] += 1
        zitate = [self.zitat_info(b["abschnitt"], b["zitat"]) for b in belege]
        self.rueckfragen.append(Rueckfrage(typ, text, feld, zitate, list(knoepfe or []), regel))

    def beleg_abschnitt(self, beleg: dict[str, Any]) -> Abschnitt | None:
        """V2: Zitat steht im genannten Abschnitt (± 1 Nachbar). Gibt den passenden Abschnitt zurück."""
        zitat = _vergleichstext(beleg.get("zitat", ""))
        if len(zitat.split()) < self.e.zitat_min_woerter:
            return None
        i = self.index.get(beleg.get("abschnitt", ""))
        if i is None:
            return None
        for j in (i, i - 1, i + 1):
            if 0 <= j < len(self.abschnitte):
                a = self.abschnitte[j]
                for quelle in (a.text, a.text_norm):
                    if (
                        quelle
                        and fuzz.partial_ratio(zitat, _vergleichstext(quelle))
                        >= self.e.zitat_min_aehnlichkeit
                    ):
                        return a
        return None

    # --- Regeln je Feld --------------------------------------------------------------
    def pruefe_feld(self, f: Feld) -> None:
        belege_roh = list(f.daten.get("belege") or [])
        gueltig: list[dict[str, Any]] = []
        quellen: list[Abschnitt] = []
        for b in belege_roh:
            self.zitate_gesamt += 1
            a = self.beleg_abschnitt(b)
            if a is None:
                self.ausgeloest["V2"] += 1
                continue
            self.zitate_gueltig += 1
            gueltig.append({"abschnitt": a.id, "zitat": b["zitat"]})
            quellen.append(a)
        f.daten["belege"] = gueltig

        # V1 Zitatpflicht
        if not gueltig:
            f.entfernt = True
            self.frage(
                "V1",
                "beleg_fehlt",
                f"Ohne Beleg im Gespräch: „{f.text()}“. Dokumentieren?",
                f.pfad,
                belege_roh,
            )
            return

        # V9 verbotene Formulierungen ohne wörtlichen Beleg
        text_klein = f.text().lower()
        zitate_klein = " ".join(b["zitat"].lower() for b in gueltig)
        for wort in self.e.verbotene_formulierungen:
            if wort in text_klein and wort not in zitate_klein:
                f.entfernt = True
                self.frage(
                    "V9", "formulierung_pruefen",
                    f"Formulierung „{wort}“ wurde so nicht gesagt. Feld entfernt: „{f.text()}“.",
                    f.pfad, gueltig,
                )  # fmt: skip
                return

        # V3 Belegdeckung (bei Aufklärung nur der Inhalt; das Thema ist eine Überschrift)
        pruef_text = str(f.daten.get("inhalt", "")) if f.art == "aufklaerung" else f.text()
        if self.belegdeckung(pruef_text, gueltig, quellen) < self.e.belegdeckung_min:
            self.frage(
                "V3", "formulierung_pruefen", f"Stimmt die Formulierung „{f.text()}“?", f.pfad, gueltig
            )

        if f.art in ("befund", "therapie"):
            self.pruefe_zahn(f, gueltig, quellen)
            # V6 Befund/Therapie braucht Beleg der Ärztin / des Arztes
            if not any(a.sprecher == "arzt" for a in quellen):
                self.frage(
                    "V6", "nur_patient_aussage",
                    f"Nur von der Patientin / vom Patienten gesagt: „{f.text()}“. Als Befund übernehmen?",
                    f.pfad, gueltig,
                )  # fmt: skip
            # V11 Sprecher unsicher
            elif any(a.sprecher_sicherheit < self.e.sprecher_sicherheit_min for a in quellen):
                self.frage(
                    "V11",
                    "sprecher_unklar",
                    "Wer hat das gesagt?",
                    f.pfad,
                    gueltig,
                    ["Ärztin/Arzt", "Patient:in", "Assistenz"],
                )

        # V10 niedrige ASR-Sicherheit bei Zahn, Material, Präparat
        kritisch = (
            f.daten.get("zahn_fdi")
            or f.daten.get("material")
            or (f.daten.get("anaesthesie") or {}).get("praeparat")
        )
        if kritisch and any(
            a.avg_logprob is not None and a.avg_logprob < self.e.asr_unsicher_logprob for a in quellen
        ):
            self.frage("V10", "asr_unsicher", "Schlecht verständlich. Bitte nachhören.", f.pfad, gueltig)

    def belegdeckung(self, text: str, belege: list[dict[str, Any]], quellen: list[Abschnitt]) -> float:
        woerter = [
            w for w in _WORT.findall(text.lower()) if w not in STOPPWOERTER and (len(w) >= 3 or w.isdigit())
        ]
        if not woerter:
            return 1.0
        zitate = " ".join(_vergleichstext(b["zitat"]) for b in belege)
        zitate += " " + " ".join(_vergleichstext(a.text_norm) for a in quellen)
        kandidaten = {k for a in quellen for an in a.annotationen for k in an.kandidaten}
        gedeckt = 0
        for w in woerter:
            varianten = {w, *SYNONYME.get(w, ())}
            if w.isdigit() and int(w) in ZIFFERN_WORT:
                varianten.add(ZIFFERN_WORT[int(w)])
            if (w.isdigit() and w in kandidaten) or any(
                v in zitate or (len(v) >= 4 and fuzz.partial_ratio(v, zitate) >= 85) for v in varianten
            ):
                gedeckt += 1
        return gedeckt / len(woerter)

    def pruefe_zahn(self, f: Feld, belege: list[dict[str, Any]], quellen: list[Abschnitt]) -> None:
        zahn = f.daten.get("zahn_fdi")
        kandidaten: list[str] = []
        eindeutig: set[str] = set()
        for a in quellen:
            for an in a.annotationen:
                if an.typ == "zahn":
                    kandidaten += [k for k in an.kandidaten if k not in kandidaten]
                    if len(an.kandidaten) == 1:
                        eindeutig.add(an.kandidaten[0])
        braucht_zahn = f.art == "befund" or f.daten.get("typ") in ZAHN_PFLICHT
        if zahn is None:
            if braucht_zahn:
                self.frage("V4", "zahn_unklar", f"Welcher Zahn? „{f.text()}“", f.pfad, belege, kandidaten)
            return
        # V4 Zahn gültig und eindeutig belegt. Ein Kandidat aus einer mehrdeutigen Angabe
        # ("oben der Sechser" → 16|26) reicht NICHT: das wäre geraten.
        belegt = any(re.search(rf"(?<!\d){zahn}(?!\d)", b["zitat"]) for b in belege) or zahn in eindeutig
        if not ist_gueltige_fdi(str(zahn)) or not belegt:
            f.daten["zahn_fdi"] = None
            text = f"Welcher Zahn? „{f.text()}“ (Vorschlag {zahn} ist nicht eindeutig gesagt worden)"
            self.frage("V4", "zahn_unklar", text, f.pfad, belege, kandidaten)
            return
        # V5 Flächen passen zur Zahngruppe
        fl = list(f.daten.get("flaechen") or [])
        if fl and not flaechen_passen(str(zahn), fl):
            f.daten["flaechen"] = []
            self.frage(
                "V5",
                "flaeche_unklar",
                f"Flächen {''.join(fl)} passen nicht zu Zahn {zahn}. Welche Flächen?",
                f.pfad,
                belege,
            )

    # --- Regeln über den ganzen Entwurf ------------------------------------------------
    def pruefe_gesamt(self, entwurf: dict[str, Any], felder: list[Feld]) -> None:
        therapie = [f for f in felder if f.art == "therapie" and not f.entfernt]
        # V7 Widersprüche
        for a in therapie:
            for b in therapie:
                if a is b or a.pfad > b.pfad:
                    continue
                gleiches_zitat = {x["zitat"] for x in a.daten["belege"]} & {
                    x["zitat"] for x in b.daten["belege"]
                }
                if (
                    a.daten.get("typ") == b.daten.get("typ")
                    and a.daten.get("zahn_fdi") != b.daten.get("zahn_fdi")
                    and gleiches_zitat
                ):
                    self.frage(
                        "V7",
                        "widerspruch",
                        "Zwei verschiedene Zähne aus demselben Satz. Welcher stimmt?",
                        a.pfad,
                        a.daten["belege"],
                    )
                typen = {a.daten.get("typ"), b.daten.get("typ")}
                if (
                    typen == {"extraktion", "fuellung"}
                    and a.daten.get("zahn_fdi")
                    and a.daten.get("zahn_fdi") == b.daten.get("zahn_fdi")
                ):
                    self.frage(
                        "V7", "widerspruch",
                        f"Zahn {a.daten['zahn_fdi']}: Füllung und Extraktion im selben Eintrag?",
                        a.pfad, a.daten["belege"] + b.daten["belege"],
                    )  # fmt: skip
        # V8 Pflichtangaben
        aufklaerung = [f for f in felder if f.art == "aufklaerung" and not f.entfernt]
        for t in therapie:
            if t.daten.get("typ") in self.e.pflicht_aufklaerung_bei and not aufklaerung:
                self.frage(
                    "V8",
                    "pflichtangabe_fehlt",
                    f"Aufklärung zu „{t.text()}“ nicht gefunden. Erfolgt?",
                    t.pfad,
                    t.daten["belege"],
                )
            an = t.daten.get("anaesthesie")
            if (
                self.e.pflicht_praeparat_bei_anaesthesie
                and (t.daten.get("typ") == "anaesthesie" or an)
                and not (an or {}).get("praeparat")
            ):
                self.frage(
                    "V8",
                    "pflichtangabe_fehlt",
                    "Welches Präparat wurde für die Anästhesie verwendet?",
                    t.pfad,
                    t.daten["belege"],
                )
        # V12 nicht zuordenbar
        for i, n in enumerate(entwurf.get("nicht_zuordenbar") or []):
            self.frage(
                "V12",
                "nicht_zuordenbar",
                f"Unklar ({n.get('grund', '')}). Was ist gemeint?",
                f"nicht_zuordenbar[{i}]",
                [n],
            )
        # V13 möglicherweise vergessen
        benutzt = {b["abschnitt"] for fe in felder for b in fe.daten.get("belege") or []}
        benutzt |= {n.get("abschnitt") for n in entwurf.get("nicht_zuordenbar") or []}
        vergessen = 0
        aktiv = [fe for fe in felder if not fe.entfernt]
        dokumentierte_zaehne = {str(fe.daten.get("zahn_fdi")) for fe in aktiv if fe.daten.get("zahn_fdi")}
        entwurf_text = " ".join(fe.text().lower() for fe in aktiv)
        for ab in self.abschnitte:
            if vergessen >= self.e.max_vergessen_rueckfragen:
                break
            if ab.id in benutzt or ab.sprecher != "arzt":
                continue
            zaehne_offen = [
                an.kandidaten[0]
                for an in ab.annotationen
                if an.typ == "zahn"
                and len(an.kandidaten) == 1
                and an.kandidaten[0] not in dokumentierte_zaehne
            ]
            begriffe_offen = [g for g in self.glossar if g in ab.text.lower() and g not in entwurf_text]
            if zaehne_offen or begriffe_offen:
                vergessen += 1
                self.frage(
                    "V13",
                    "moeglicherweise_vergessen",
                    "Nicht im Entwurf. Dokumentieren?",
                    "",
                    [{"abschnitt": ab.id, "zitat": ab.text}],
                )

    def pruefe_leer(self, entwurf: dict[str, Any], felder: list[Feld], extraktion_ok: bool) -> None:
        arzt_s = sum(a.dauer for a in self.abschnitte if a.sprecher == "arzt")
        leer = not [f for f in felder if not f.entfernt]
        if not extraktion_ok or (leer and arzt_s > self.e.leer_ab_sekunden_arztsprache):
            self.frage(
                "V14",
                "extraktion_fehlgeschlagen",
                "Kein Entwurf möglich. Bitte selbst dokumentieren oder Transkript prüfen.",
                "",
                [],
            )


_RANG_TYP = {"extraktion_fehlgeschlagen": -1}


def _rang(r: Rueckfrage) -> tuple[int, int]:
    if r.typ in _RANG_TYP:
        return (_RANG_TYP[r.typ], 0)
    if r.feld.startswith(("therapie", "befunde")) or r.typ in ("zahn_unklar", "flaeche_unklar"):
        bereich = 0
    elif r.feld.startswith("aufklaerung") or r.typ == "pflichtangabe_fehlt":
        bereich = 1
    else:
        bereich = 2
    return (bereich, 0 if r.typ in ("zahn_unklar", "widerspruch") else 1)


def pruefe(
    transkript: Transkript, entwurf_roh: dict[str, Any], e: Einstellungen, extraktion_ok: bool = True
) -> PruefErgebnis:
    entwurf = copy.deepcopy(entwurf_roh)
    p = Pruefer(transkript, e)
    felder = _felder(entwurf)
    for f in felder:
        p.pruefe_feld(f)
    p.pruefe_gesamt(entwurf, felder)
    p.pruefe_leer(entwurf, felder, extraktion_ok)
    # entfernte Felder herausnehmen
    entfernt = {id(f.daten) for f in felder if f.entfernt}
    for schluessel in ("anamnese_aenderungen", "befunde", "therapie", "aufklaerung"):
        entwurf[schluessel] = [d for d in entwurf.get(schluessel) or [] if id(d) not in entfernt]
    for schluessel in ("anlass", "folgetermin"):
        if entwurf.get(schluessel) is not None and id(entwurf[schluessel]) in entfernt:
            entwurf[schluessel] = None
    # Pfade in Rückfragen auf die neuen Positionen umschreiben
    neu: dict[str, str] = {}
    zaehler: Counter[str] = Counter()
    for f in felder:
        basis = f.pfad.split("[")[0]
        if f.entfernt:
            neu[f.pfad] = f"entfernt:{f.pfad}"
        elif "[" in f.pfad:
            neu[f.pfad] = f"{basis}[{zaehler[basis]}]"
            zaehler[basis] += 1
    for r in p.rueckfragen:
        r.feld = neu.get(r.feld, r.feld)
    for f in felder:
        f.pfad = neu.get(f.pfad, f.pfad)
    rueckfragen = sorted(p.rueckfragen, key=_rang)
    hinweis = ""
    if len(rueckfragen) > e.pruefung.max_sichtbare_rueckfragen:
        hinweis = "Entwurf unsicher, bitte Transkript prüfen."
    return PruefErgebnis(
        entwurf, rueckfragen, p.ausgeloest, p.zitate_gesamt, p.zitate_gueltig, hinweis, felder
    )
