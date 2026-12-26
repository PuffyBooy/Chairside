"""Prüfregeln V1–V18. Jede Regel ist eine kleine Funktion; Schwellen in config.toml.

V1–V14 stehen im Plan 7.1. Mit Schema 1.1 (Kurzfassung, Aufklärungsprotokoll, Aufgaben) kommen dazu:
V15 Kurzfassung enthält nur, was auch sonst im Eintrag steht (Länge, Wörter, Zahlen),
V16 Sprecherrollen im Aufklärungsprotokoll (Risiken/Alternativen von der Ärztin, Fragen und Zustimmung
    von der Patientin, Aufträge nicht nur von der Patientin),
V17 jede Zahl in Kosten, Fristen, Fragen, Anamnese steht so im Zitat,
V18 ein Folgetermin ohne Termin-Aufgabe bekommt eine (abgeleitet, keine Rückfrage).

Nur Urologie (Bausteine in `pruefung/urologie.py`):
V19 Seite (links/rechts/beidseits) steht so im Zitat, paarige Organe haben eine Seite,
V20 Messwerte: Wert steht im Zitat und gehört dort zu diesem Namen, Einheit nur wenn gesagt,
V21 Sicherheit einer Diagnose (gesichert, Verdacht, ausgeschlossen) passt zum Wortlaut,
V22 eine Verneinung ging nicht verloren. V17 prüft hier zusätzlich alle Felder und Kommazahlen genau.
"""

from __future__ import annotations

import copy
import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

from rapidfuzz import fuzz

from chairside.config import Einstellungen
from chairside.fach import lade_fach
from chairside.modelle import Abschnitt, Annotation, Rueckfrage, Transkript
from chairside.normalisierung import flaechen_passen, ist_gueltige_fdi
from chairside.pruefung import urologie as uro
from chairside.pruefung.texte import (
    AUFTRAGSVERBEN,
    KURZFASSUNG_META,
    STOPPWOERTER,
    SYNONYME,
    ZIFFERN_WORT,
)
from chairside.pruefung.zahlen import zahlen_in

ZAHN_PFLICHT = {"fuellung", "extraktion", "wurzelbehandlung", "krone_praep"}
_WORT = re.compile(r"[\wäöüÄÖÜß]+")
_SATZENDE = re.compile(r"[.!?]+(?:\s|$)")
# Felder, deren Zahlen wörtlich im Zitat stehen müssen (V17)
ZAHL_PFLICHT = {"anamnese", "kosten", "risiko", "alternative", "frage", "aufgabe", "folgetermin"}
# Sprecher, von denen mindestens ein Beleg stammen muss (V16; V6 für Befund/Therapie bleibt eigen)
SPRECHER_PFLICHT = {
    "risiko": ({"arzt"}, "Ärztin/Arzt"),
    "alternative": ({"arzt"}, "Ärztin/Arzt"),
    "kosten": ({"arzt", "assistenz"}, "Ärztin/Arzt oder Assistenz"),
    "frage": ({"patient"}, "Patient:in"),
    "aufgabe": ({"arzt", "assistenz"}, "Ärztin/Arzt oder Assistenz"),
}
# Felder mit Zitat- und Zahlenpflicht, die es nur in der Urologie gibt bzw. die dort auch zählen
ZAHL_PFLICHT_URO = ZAHL_PFLICHT | {"anlass", "befund", "therapie", "diagnose", "aufklaerung"}
ZUSTIMMUNG_KNOEPFE = ["zugestimmt", "abgelehnt", "bedenkzeit"]


def _messwerte(d: dict[str, Any]) -> list[str]:
    return [
        " ".join(str(x) for x in (m.get("name"), m.get("wert"), m.get("einheit")) if x)
        for m in d.get("messwerte") or []
    ]


def _medikament(d: dict[str, Any]) -> list[Any]:
    m = d.get("medikament") or {}
    return [m.get("name"), m.get("dosierung"), m.get("dauer")]


@dataclass
class Feld:
    pfad: str
    # anlass, anamnese, befund, diagnose, therapie, aufklaerung, folgetermin, kurzfassung, aufgabe,
    # und im Aufklärungsprotokoll: risiko, alternative, kosten, frage, zustimmung
    art: str
    daten: dict[str, Any]
    entfernt: bool = False
    eltern: Feld | None = None

    def text(self) -> str:
        d = self.daten
        ueberschrift: Any = ": ".join(str(t) for t in [d.get("thema"), d.get("inhalt")] if t)
        teile = {
            "anlass": [d.get("text")],
            "kurzfassung": [d.get("text")],
            "anamnese": [d.get("text")],
            "befund": [d.get("beschreibung"), *_messwerte(d)],
            "diagnose": [d.get("text")],
            "therapie": [d.get("beschreibung"), d.get("material"), *_medikament(d)],
            "aufklaerung": [ueberschrift],
            "risiko": [d.get("text")],
            "alternative": [d.get("text")],
            "kosten": [d.get("text")],
            "frage": [d.get("frage"), d.get("antwort")],
            "zustimmung": [d.get("ergebnis")],
            "folgetermin": [d.get("wann"), d.get("zweck")],
            "aufgabe": [d.get("text"), d.get("frist")],
        }[self.art]
        return " ".join(str(t) for t in teile if t)

    @property
    def aktiv(self) -> bool:
        return not self.entfernt and (self.eltern is None or self.eltern.aktiv)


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


_PROTOKOLL = (
    ("risiken", "risiko"),
    ("alternativen", "alternative"),
    ("kosten", "kosten"),
    ("fragen", "frage"),
)


def _felder(entwurf: dict[str, Any]) -> list[Feld]:
    """Alle prüfbaren Felder. Teile des Aufklärungsprotokolls kommen VOR ihrem Thema, damit das Thema
    ihre gültigen Belege mitbenutzen kann."""
    felder: list[Feld] = []
    if entwurf.get("anlass"):
        felder.append(Feld("anlass", "anlass", entwurf["anlass"]))
    for schluessel, art in (
        ("anamnese_aenderungen", "anamnese"),
        ("befunde", "befund"),
        ("diagnosen", "diagnose"),
        ("therapie", "therapie"),
    ):
        for i, d in enumerate(entwurf.get(schluessel) or []):
            felder.append(Feld(f"{schluessel}[{i}]", art, d))
    for i, d in enumerate(entwurf.get("aufklaerung") or []):
        thema = Feld(f"aufklaerung[{i}]", "aufklaerung", d)
        for schluessel, art in _PROTOKOLL:
            for j, x in enumerate(d.get(schluessel) or []):
                felder.append(Feld(f"aufklaerung[{i}].{schluessel}[{j}]", art, x, eltern=thema))
        if d.get("zustimmung"):
            felder.append(Feld(f"aufklaerung[{i}].zustimmung", "zustimmung", d["zustimmung"], eltern=thema))
        felder.append(thema)
    if entwurf.get("folgetermin"):
        felder.append(Feld("folgetermin", "folgetermin", entwurf["folgetermin"]))
    for i, d in enumerate(entwurf.get("aufgaben") or []):
        felder.append(Feld(f"aufgaben[{i}]", "aufgabe", d))
    # Kurzfassung zuletzt: V15 vergleicht sie mit dem, was von den anderen Feldern übrig bleibt
    if entwurf.get("kurzfassung"):
        felder.append(Feld("kurzfassung", "kurzfassung", entwurf["kurzfassung"]))
    return felder


# Verbotene Wörter gelten als belegt, wenn ein Wort derselben Familie gesagt wurde
# ("nicht empfehlen" deckt "nicht empfohlen")
_WORTFAMILIEN = (
    re.compile(r"empf(?:e|ie|o)hl"),
    re.compile(r"\bsoll"),
)


def _wortfamilie_belegt(wort: str, zitate: str) -> bool:
    if wort in zitate:
        return True
    return any(m.search(wort) and m.search(zitate) for m in _WORTFAMILIEN)


def _vergleichstext(t: str) -> str:
    return " ".join(_WORT.findall(t.lower()))


class Pruefer:
    def __init__(self, transkript: Transkript, e: Einstellungen) -> None:
        self.t = transkript
        self.e = e.pruefung
        self.fach = lade_fach(e.fach)
        self.uro = self.fach.id == "urologie"
        self.synonyme = {**SYNONYME, **self.fach.synonyme}
        self.glossar = [g.lower() for g in e.glossar]
        self.abschnitte = transkript.gueltige()
        self.index = {a.id: i for i, a in enumerate(self.abschnitte)}
        self.rueckfragen: list[Rueckfrage] = []
        self.ausgeloest: Counter[str] = Counter()
        self.zitate_gesamt = 0
        self.zitate_gueltig = 0
        self.felder: list[Feld] = []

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
        if not gueltig and f.art == "aufklaerung":
            # Thema ohne eigenen gültigen Beleg: trägt, wenn Teile des Protokolls belegt sind
            for kind in self.felder:
                if kind.eltern is f and not kind.entfernt:
                    for b in kind.daten.get("belege") or []:
                        a = self.abschnitt(b["abschnitt"])
                        if a is not None and b not in gueltig:
                            gueltig.append(dict(b))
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
        for wort in self.e.verbotene_formulierungen if f.art != "zustimmung" else []:
            if wort in text_klein and not _wortfamilie_belegt(wort, zitate_klein):
                f.entfernt = True
                self.frage(
                    "V9", "formulierung_pruefen",
                    f"Formulierung „{wort}“ wurde so nicht gesagt. Feld entfernt: „{f.text()}“.",
                    f.pfad, gueltig,
                )  # fmt: skip
                return

        # V3 Belegdeckung (bei Aufklärung nur der Inhalt; das Thema ist eine Überschrift).
        # Nicht bei Zustimmung (fester Wert, V16) und Kurzfassung (V15 prüft gegen den ganzen Eintrag).
        pruef_text = str(f.daten.get("inhalt", "")) if f.art == "aufklaerung" else f.text()
        ohne = AUFTRAGSVERBEN if f.art == "aufgabe" else frozenset()
        deck_belege, deck_quellen = gueltig, quellen
        if f.art == "aufklaerung":
            # Der Inhalt fasst das Protokoll zusammen: dessen geprüfte Belege zählen mit
            for kind in self.felder:
                if kind.eltern is f and not kind.entfernt:
                    for b in kind.daten.get("belege") or []:
                        a = self.abschnitt(b["abschnitt"])
                        if a is not None:
                            deck_belege, deck_quellen = [*deck_belege, b], [*deck_quellen, a]
        if f.art not in ("zustimmung", "kurzfassung") and (
            self.belegdeckung(pruef_text, deck_belege, deck_quellen, ohne) < self.e.belegdeckung_min
        ):
            self.frage(
                "V3", "formulierung_pruefen", f"Stimmt die Formulierung „{f.text()}“?", f.pfad, gueltig
            )

        if f.art in ("befund", "therapie", "diagnose"):
            if self.fach.zaehne:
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

        self.pruefe_sprecher_und_zahlen(f, gueltig, quellen, deck_belege)
        if self.uro:
            self.pruefe_urologie(f, gueltig)

        # V10 niedrige ASR-Sicherheit bei Zahn, Material, Präparat
        kritisch = (
            f.daten.get("zahn_fdi")
            or f.daten.get("material")
            or (f.daten.get("anaesthesie") or {}).get("praeparat")
            or f.daten.get("messwerte")
            or f.daten.get("medikament")
            or f.daten.get("seite")
        )
        if kritisch and any(
            a.avg_logprob is not None and a.avg_logprob < self.e.asr_unsicher_logprob for a in quellen
        ):
            self.frage("V10", "asr_unsicher", "Schlecht verständlich. Bitte nachhören.", f.pfad, gueltig)

    def pruefe_urologie(self, f: Feld, gueltig: list[dict[str, Any]]) -> None:
        d = f.daten
        zitate = [str(b["zitat"]) for b in gueltig]
        zitat = " ".join(zitate)
        # V19 Seite. Eine falsche Seite ist der gefährlichste stille Fehler, darum streng: nicht eindeutig
        # gesagt → keine Seite und eine Rückfrage. Gibt es kein eigenes Feld, wird der Text geprüft.
        im_text = uro.seiten_in(f.text())
        if "seite" in d:
            seite = d.get("seite")
            gesagt = uro.seiten_in(zitat)
            if seite is None and len(gesagt) == 1 and d.get("organ") in uro.PAARIG:
                seite = d["seite"] = next(iter(gesagt))
                self.ausgeloest["V19_uebernommen"] += 1
            falsch = seite is not None and not uro.seite_belegt(seite, zitat)
            widerspruch = bool(im_text) and im_text != {seite}
            fehlt = seite is None and uro.braucht_seite(d.get("organ"), f"{f.text()} {zitat}")
            if falsch or widerspruch or fehlt:
                d["seite"] = None
                knoepfe = [x for x in uro.SEITEN if x in gesagt] if len(gesagt) > 1 else list(uro.SEITEN)
                self.frage("V19", "seite_unklar", f"Welche Seite? „{f.text()}“", f.pfad, gueltig, knoepfe)
        elif f.art not in ("zustimmung", "kurzfassung") and not all(
            uro.seite_belegt(x, zitat) for x in im_text
        ):
            self.frage(
                "V19", "formulierung_pruefen",
                f"{' / '.join(sorted(im_text))} ist im Zitat nicht eindeutig: „{f.text()}“. Stimmt die Seite?",
                f.pfad, gueltig,
            )  # fmt: skip
        # V20 Messwerte
        namen = [
            str(m.get("name"))
            for x in self.felder
            if x.art == "befund"
            for m in x.daten.get("messwerte") or []
        ]
        messwerte = d.get("messwerte") or []
        for nr, m in enumerate(messwerte):
            if m.get("einheit") and not uro.einheit_belegt(m["einheit"], zitat):
                m["einheit"] = None  # nicht gesagt, also nicht dokumentieren
                self.ausgeloest["V20_einheit"] += 1
            name, wert = str(m["name"]), str(m["wert"])
            werte = [w for z in zitate for _, w in uro.werte_mit_position(z)]
            pfad = f"{f.pfad}.messwerte[{nr}]"
            andere = {w for x in messwerte if x is not m for w in uro.werte_in(str(x["wert"]))}
            if not uro.werte_in(wert) <= set(werte):
                # Knöpfe: Werte aus dem Zitat, die nicht schon zu einem anderen Messwert gehören
                knoepfe = [w for w in dict.fromkeys(werte) if w not in andere]
                self.frage(
                    "V20", "wert_unklar",
                    f"{name}: {wert} steht so nicht im Zitat. Welcher Wert stimmt?", pfad, gueltig, knoepfe,
                )  # fmt: skip
            elif self.deckung(name, _vergleichstext(zitat), set()) < 0.5 or uro.wert_vertauscht(
                name, wert, namen, zitate
            ):
                self.frage(
                    "V20", "wert_unklar", f"Gehört {wert} zu „{name}“? Welcher Wert stimmt?",
                    pfad, gueltig, list(dict.fromkeys(werte)),
                )  # fmt: skip
        # V21 Sicherheit der Diagnose
        if f.art == "diagnose" and not uro.sicherheit_belegt(d["sicherheit"], zitat):
            self.frage(
                "V21", "diagnose_unklar",
                f"„{f.text()}“ steht als {d['sicherheit'].replace('_', ' ')} im Entwurf. Wie war es gemeint?",
                f.pfad, gueltig, list(uro.SICHERHEITEN),
            )  # fmt: skip
        # V22 Verneinung (bei Diagnosen macht das V21)
        elif f.art in ("anamnese", "befund") and uro.verneinung_verloren(f.text(), zitat):
            self.frage(
                "V22", "formulierung_pruefen",
                f"Verneinung prüfen: „{f.text()}“. Stimmt das so?", f.pfad, gueltig,
            )  # fmt: skip

    def pruefe_sprecher_und_zahlen(
        self,
        f: Feld,
        gueltig: list[dict[str, Any]],
        quellen: list[Abschnitt],
        deck_belege: list[dict[str, Any]],
    ) -> None:
        # V16 Sprecherrollen im Aufklärungsprotokoll und bei Aufgaben
        if f.art in SPRECHER_PFLICHT:
            erlaubt, wer = SPRECHER_PFLICHT[f.art]
            if not any(a.sprecher in erlaubt for a in quellen):
                self.frage(
                    "V16", "nur_patient_aussage" if f.art == "aufgabe" else "sprecher_unklar",
                    f"Laut Transkript nicht von {wer} gesagt: „{f.text()}“. Stimmt das so?",
                    f.pfad, gueltig,
                )  # fmt: skip
        if f.art == "zustimmung":
            von_patient = [a for a in quellen if a.sprecher == "patient"]
            if not von_patient or any(
                a.sprecher_sicherheit < self.e.sprecher_sicherheit_min for a in von_patient
            ):
                self.frage(
                    "V16", "zustimmung_unklar",
                    f"Hat die Patientin / der Patient selbst so entschieden? Im Entwurf: „{f.text()}“.",
                    f.pfad, gueltig, ZUSTIMMUNG_KNOEPFE,
                )  # fmt: skip
        # V17 jede Zahl steht so im Zitat (Beträge, Fristen, Mengen)
        if self.uro:
            if f.art in ZAHL_PFLICHT_URO:
                gesagt = set().union(*(uro.werte_in(b["zitat"]) for b in deck_belege))
                # Messwerte prüft V20 einzeln, mit den gesagten Werten als Knöpfen
                text = str(f.daten.get("beschreibung")) if f.art == "befund" else f.text()
                offen = sorted(uro.werte_in(text) - gesagt)
                if offen:
                    self.frage(
                        "V17", "zahl_pruefen",
                        f"{'; '.join(offen)} steht so nicht im Zitat: „{f.text()}“. Stimmt die Zahl?",
                        f.pfad, gueltig,
                    )  # fmt: skip
        elif f.art in ZAHL_PFLICHT:
            im_zitat: set[int] = set()
            for b in gueltig:
                im_zitat |= zahlen_in(b["zitat"])
            for a in quellen:
                for an in a.annotationen:
                    if an.typ == "zahn" and len(an.kandidaten) == 1:
                        im_zitat.add(int(an.kandidaten[0]))
            fehlen = sorted(zahlen_in(f.text()) - im_zitat)
            if fehlen:
                self.frage(
                    "V17", "zahl_pruefen",
                    f"{', '.join(str(z) for z in fehlen)} steht so nicht im Zitat: „{f.text()}“. Stimmt die Zahl?",
                    f.pfad, gueltig,
                )  # fmt: skip

    def belegdeckung(
        self,
        text: str,
        belege: list[dict[str, Any]],
        quellen: list[Abschnitt],
        ohne: frozenset[str] = frozenset(),
    ) -> float:
        zitate = " ".join(_vergleichstext(b["zitat"]) for b in belege)
        zitate += " " + " ".join(_vergleichstext(a.text_norm) for a in quellen)
        kandidaten = {k for a in quellen for an in a.annotationen for k in an.kandidaten}
        return self.deckung(text, zitate, kandidaten, ohne)

    def deckung(
        self, text: str, zitate: str, kandidaten: set[str], ohne: frozenset[str] = frozenset()
    ) -> float:
        woerter = [
            w
            for w in _WORT.findall(text.lower())
            if w not in STOPPWOERTER
            and w not in ohne
            and (len(w) >= 3 or w.isdigit())
            and not (self.uro and w.isdigit())  # Zahlen prüft dort V17, genauer als die Worte hier
        ]
        if not woerter:
            return 1.0
        gedeckt = 0
        for w in woerter:
            varianten = {w, *self.synonyme.get(w, ())}
            if w.isdigit() and int(w) in ZIFFERN_WORT:
                varianten.add(ZIFFERN_WORT[int(w)])
            if (w.isdigit() and w in kandidaten) or any(
                v in zitate or (len(v) >= 4 and fuzz.partial_ratio(v, zitate) >= 85) for v in varianten
            ):
                gedeckt += 1
        return gedeckt / len(woerter)

    def zahn_angaben(
        self, belege: list[dict[str, Any]], quellen: list[Abschnitt]
    ) -> list[tuple[Abschnitt, Annotation]]:
        """Zahnangaben der Belegabschnitte. Nennt ein Abschnitt mehrere Zähne, zählen nur die, deren
        Wortlaut im Zitat steht ("Beim Fünfer …" → nur der Fünfer, nicht der Sechser davor)."""
        alle = [(a, an) for a in quellen for an in a.annotationen if an.typ == "zahn"]
        zitate = " ".join(_vergleichstext(b["zitat"]) for b in belege)
        passend = [(a, an) for a, an in alle if _vergleichstext(an.quelle) in zitate]
        return passend or alle

    def kontext_zahn(self, a: Abschnitt, vor_zeichen: int | None = None) -> str | None:
        """Letzter eindeutig genannter Zahn kurz davor (gleicher Abschnitt weiter vorne oder davor,
        höchstens `kontext_zahn_s` Sekunden). Nur für einen Vorschlag mit Rückfrage, nie still übernommen."""
        i = self.index.get(a.id)
        if i is None:
            return None
        for j in range(i, -1, -1):
            b = self.abschnitte[j]
            if a.start - b.ende > self.e.kontext_zahn_s:
                break
            eindeutige = [
                an.kandidaten[0]
                for an in b.annotationen
                if an.typ == "zahn"
                and len(an.kandidaten) == 1
                and (j != i or vor_zeichen is None or an.start < vor_zeichen)
            ]
            if eindeutige:
                return eindeutige[-1]
        return None

    def zahn_vorschlag(
        self, angaben: list[tuple[Abschnitt, Annotation]], quellen: list[Abschnitt]
    ) -> str | None:
        """Vorschlag aus dem Zusammenhang: "Sechser unten links … beim Fünfer" → 35 (gleicher Quadrant),
        Therapie ohne Zahnangabe → der Zahn, über den gerade gesprochen wurde."""
        if angaben:
            a, an = angaben[0]
            kontext = self.kontext_zahn(a, an.start)
            if kontext is None:
                return None
            gleich = [k for _, x in angaben for k in x.kandidaten if k[0] == kontext[0]]
            return gleich[0] if len(set(gleich)) == 1 else None
        if quellen:
            return self.kontext_zahn(quellen[0])
        return None

    def frage_zahn(
        self,
        f: Feld,
        belege: list[dict[str, Any]],
        kandidaten: list[str],
        vorschlag: str | None,
        zusatz: str = "",
    ) -> bool:
        """Zahn aus dem Zusammenhang übernehmen (markiert als angenommen, ohne Rückfrage; die App zeigt
        ihn farbig mit „Ändern“) oder, wenn es keinen gibt, nachfragen. True = übernommen."""
        if vorschlag:
            f.daten["zahn_fdi"] = vorschlag
            f.daten["zahn_angenommen"] = True
            self.ausgeloest["V4_angenommen"] += 1
            return True
        self.frage("V4", "zahn_unklar", f"Welcher Zahn? „{f.text()}“{zusatz}", f.pfad, belege, kandidaten)
        return False

    def pruefe_zahn(self, f: Feld, belege: list[dict[str, Any]], quellen: list[Abschnitt]) -> None:
        f.daten.pop("zahn_angenommen", None)  # setzt nur die Prüfung, nie das Modell
        zahn = f.daten.get("zahn_fdi")
        angaben = self.zahn_angaben(belege, quellen)
        kandidaten: list[str] = []
        for _, an in angaben:
            kandidaten += [k for k in an.kandidaten if k not in kandidaten]
        eindeutig = {
            an.kandidaten[0]
            for a in quellen
            for an in a.annotationen
            if an.typ == "zahn" and len(an.kandidaten) == 1
        }
        braucht_zahn = f.art == "befund" or f.daten.get("typ") in ZAHN_PFLICHT
        if zahn is None:
            if len(kandidaten) == 1 and all(len(an.kandidaten) == 1 for _, an in angaben):
                # Wörtlich und eindeutig gesagt ("Sechser unten links" → 36), das Modell hat es nur
                # nicht übernommen: kein Raten, also ohne Rückfrage und ohne Markierung eintragen
                zahn = f.daten["zahn_fdi"] = kandidaten[0]
                self.ausgeloest["V4_uebernommen"] += 1
            elif not braucht_zahn or not self.frage_zahn(
                f, belege, kandidaten, self.zahn_vorschlag(angaben, quellen)
            ):
                return
            else:
                zahn = f.daten["zahn_fdi"]
        else:
            # V4 Zahn gültig und eindeutig belegt. Ein Kandidat aus einer mehrdeutigen Angabe
            # ("oben der Sechser" → 16|26) reicht NICHT: das wäre geraten.
            belegt = any(re.search(rf"(?<!\d){zahn}(?!\d)", b["zitat"]) for b in belege) or zahn in eindeutig
            if not ist_gueltige_fdi(str(zahn)) or not belegt:
                f.daten["zahn_fdi"] = None
                if not self.frage_zahn(
                    f, belege, kandidaten, self.zahn_vorschlag(angaben, quellen),
                    f" (Vorschlag {zahn} ist nicht eindeutig gesagt worden)",
                ):  # fmt: skip
                    return
                zahn = f.daten["zahn_fdi"]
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
        self.leite_terminaufgabe_ab(entwurf, felder)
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
                    "Präparat für die Anästhesie nicht genannt. Ohne Präparat übernehmen?",
                    t.pfad,
                    t.daten["belege"],
                )
        # V12 nicht zuordenbar. Ohne Doppel: Ist die Stelle schon Thema einer Rückfrage, fragt die schon.
        # Ein Zitat, das so nicht im Transkript steht (z. B. der Hinweis "{zahn: 36}"), wird durch den
        # Abschnitt ersetzt; ohne gültigen Abschnitt fällt der Punkt weg.
        schon_gefragt = {z["abschnitt"] for r in self.rueckfragen for z in r.zitate}
        # Abschnitte, deren Zahn schon feststeht (gesagt oder aus dem Zusammenhang angenommen)
        zahn_geklaert = {
            b["abschnitt"]
            for fe in felder
            if fe.art in ("befund", "therapie") and fe.aktiv and fe.daten.get("zahn_fdi")
            for b in fe.daten.get("belege") or []
        }
        for i, n in enumerate(entwurf.get("nicht_zuordenbar") or []):
            ueber_zahn = "{" in str(n.get("zitat", "")) or bool(
                re.search(r"zahn|quadrant|fdi", str(n.get("grund", "")), re.IGNORECASE)
            )
            ort = self.beleg_abschnitt(n)
            if ort is None:
                ort = self.abschnitt(str(n.get("abschnitt", "")))
                if ort is None:
                    self.ausgeloest["V12_verworfen"] += 1
                    continue
                n = {**n, "zitat": ort.text}
            if ueber_zahn and ort.id in zahn_geklaert:
                self.ausgeloest["V12_zahn_geklaert"] += 1
                continue
            if ort.id in schon_gefragt:
                self.ausgeloest["V12_doppelt"] += 1
                continue
            schon_gefragt.add(ort.id)
            self.frage(
                "V12",
                "nicht_zuordenbar",
                f"Unklar ({n.get('grund', '')}). Was ist gemeint?",
                f"nicht_zuordenbar[{i}]",
                [{**n, "abschnitt": ort.id}],
            )
        # V13 möglicherweise vergessen
        benutzt = {b["abschnitt"] for fe in felder for b in fe.daten.get("belege") or []}
        benutzt |= {n.get("abschnitt") for n in entwurf.get("nicht_zuordenbar") or []}
        vergessen = 0
        aktiv = [fe for fe in felder if fe.aktiv]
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

    def leite_terminaufgabe_ab(self, entwurf: dict[str, Any], felder: list[Feld]) -> None:
        """V18: Ein belegter Folgetermin wird zur Aufgabe für die Assistenz, auch wenn das Modell
        sie vergessen hat. Abgeleitet, nicht erfunden: Text fest, Frist und Belege vom Folgetermin."""
        ft = next((f for f in felder if f.art == "folgetermin" and f.aktiv), None)
        if ft is None or any(
            f.art == "aufgabe" and f.aktiv and f.daten.get("art") == "termin" for f in felder
        ):
            return
        zweck = ft.daten.get("zweck")
        neu = {
            "art": "termin",
            "text": f"Termin vereinbaren: {zweck}" if zweck else "Folgetermin vereinbaren",
            "frist": ft.daten.get("wann"),
            "belege": copy.deepcopy(ft.daten.get("belege") or []),
        }
        aufgaben = entwurf.setdefault("aufgaben", [])
        aufgaben.append(neu)
        felder.append(Feld(f"aufgaben[{len(aufgaben) - 1}]", "aufgabe", neu))
        self.ausgeloest["V18"] += 1

    def pruefe_kurzfassung(self, felder: list[Feld]) -> None:
        """V15: Die Kurzfassung ist kurz und enthält nur, was auch sonst im (geprüften) Eintrag steht."""
        kf = next((f for f in felder if f.art == "kurzfassung" and f.aktiv), None)
        if kf is None:
            return
        text = kf.text()
        andere = [f for f in felder if f.aktiv and f.art != "kurzfassung"]
        if not andere:
            kf.entfernt = True
            self.frage(
                "V15", "kurzfassung_pruefen",
                f"Kurzfassung ohne geprüfte Felder im Eintrag, entfernt: „{text}“.",
                kf.pfad, kf.daten.get("belege") or [],
            )  # fmt: skip
            return
        saetze = [x for x in _SATZENDE.split(text.strip()) if x.strip()]
        if len(saetze) > self.e.kurzfassung_max_saetze or len(text) > self.e.kurzfassung_max_zeichen:
            self.frage(
                "V15", "kurzfassung_pruefen",
                f"Die Kurzfassung ist länger als {self.e.kurzfassung_max_saetze} Sätze. So übernehmen?",
                kf.pfad, kf.daten.get("belege") or [],
            )  # fmt: skip
            return
        vergleich = " ".join(_vergleichstext(f.text()) for f in andere)
        vergleich += " " + " ".join(
            _vergleichstext(b["zitat"]) for f in andere for b in f.daten.get("belege") or []
        )
        zaehne = {str(f.daten["zahn_fdi"]) for f in andere if f.daten.get("zahn_fdi")}
        bekannt = zahlen_in(vergleich) | {int(z) for z in zaehne}
        fehlen = sorted(zahlen_in(text) - bekannt)
        fehlt_text = ", ".join(str(z) for z in fehlen)
        if self.uro:
            quellen = [
                t for f in andere for t in (f.text(), *(b["zitat"] for b in f.daten.get("belege") or []))
            ]
            fehlt_text = "; ".join(sorted(uro.werte_in(text) - set().union(*map(uro.werte_in, quellen))))
            # Seite nur, wenn sie in einem geprüften Feld steht (eine offene Rückfrage zählt nicht)
            seiten = {f.daten["seite"] for f in andere if f.daten.get("seite")}
            for f in andere:
                if "seite" not in f.daten:
                    seiten |= uro.seiten_in(f.text())
            fehlt_text = fehlt_text or ", ".join(sorted(uro.seiten_in(text) - seiten))
        deckung = self.deckung(text, vergleich, zaehne, KURZFASSUNG_META)
        if fehlt_text or deckung < self.e.kurzfassung_deckung_min:
            grund = (
                f"{fehlt_text} kommt sonst im Eintrag nicht vor"
                if fehlt_text
                else "enthält Aussagen, die sonst im Eintrag nicht stehen"
            )
            self.frage(
                "V15", "kurzfassung_pruefen", f"Kurzfassung {grund}: „{text}“. Stimmt sie?",
                kf.pfad, kf.daten.get("belege") or [],
            )  # fmt: skip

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


_LISTEN = ("anamnese_aenderungen", "befunde", "therapie", "aufklaerung", "aufgaben")
_EINZELN = ("kurzfassung", "anlass", "folgetermin")


def _entferne(entwurf: dict[str, Any], weg: set[int]) -> None:
    if "diagnosen" in entwurf:  # nur Urologie
        entwurf["diagnosen"] = [d for d in entwurf["diagnosen"] if id(d) not in weg]
    for schluessel in _LISTEN:
        entwurf[schluessel] = [d for d in entwurf.get(schluessel) or [] if id(d) not in weg]
    for a in entwurf["aufklaerung"]:
        for schluessel, _ in _PROTOKOLL:
            a[schluessel] = [d for d in a.get(schluessel) or [] if id(d) not in weg]
        if a.get("zustimmung") is not None and id(a["zustimmung"]) in weg:
            a["zustimmung"] = None
    for schluessel in _EINZELN:
        if entwurf.get(schluessel) is not None and id(entwurf[schluessel]) in weg:
            entwurf[schluessel] = None


def _pfade(entwurf: dict[str, Any]) -> dict[int, str]:
    """Objekt → Pfad im (bereinigten) Entwurf."""
    p: dict[int, str] = {}
    for schluessel in _EINZELN:
        if entwurf.get(schluessel):
            p[id(entwurf[schluessel])] = schluessel
    for schluessel in (*_LISTEN, "diagnosen"):
        for i, d in enumerate(entwurf.get(schluessel) or []):
            p[id(d)] = f"{schluessel}[{i}]"
    for i, a in enumerate(entwurf.get("aufklaerung") or []):
        for schluessel, _ in _PROTOKOLL:
            for j, d in enumerate(a.get(schluessel) or []):
                p[id(d)] = f"aufklaerung[{i}].{schluessel}[{j}]"
        if a.get("zustimmung"):
            p[id(a["zustimmung"])] = f"aufklaerung[{i}].zustimmung"
    return p


_RANG_TYP = {"extraktion_fehlgeschlagen": -1}


def _rang(r: Rueckfrage) -> tuple[int, int]:
    if r.typ in _RANG_TYP:
        return (_RANG_TYP[r.typ], 0)
    if r.feld.startswith(("therapie", "befunde", "diagnosen")) or r.typ in ("zahn_unklar", "flaeche_unklar"):
        bereich = 0
    elif r.feld.startswith("aufklaerung") or r.typ in ("pflichtangabe_fehlt", "zustimmung_unklar"):
        bereich = 1
    else:
        bereich = 2
    return (bereich, 0 if r.typ in ("zahn_unklar", "seite_unklar", "widerspruch") else 1)


def pruefe(
    transkript: Transkript, entwurf_roh: dict[str, Any], e: Einstellungen, extraktion_ok: bool = True
) -> PruefErgebnis:
    entwurf = copy.deepcopy(entwurf_roh)
    p = Pruefer(transkript, e)
    felder = _felder(entwurf)
    p.felder = felder
    for f in felder:
        if f.art != "kurzfassung":
            p.pruefe_feld(f)
    p.pruefe_gesamt(entwurf, felder)
    for f in felder:
        if f.art == "kurzfassung":
            p.pruefe_feld(f)
    p.pruefe_kurzfassung(felder)
    p.pruefe_leer(entwurf, felder, extraktion_ok)
    _entferne(entwurf, {id(f.daten) for f in felder if not f.aktiv})
    # Pfade in Rückfragen auf die neuen Positionen umschreiben
    pfade = _pfade(entwurf)
    neu = {f.pfad: pfade.get(id(f.daten), f"entfernt:{f.pfad}") for f in felder}
    for r in p.rueckfragen:
        if r.feld in neu:
            r.feld = neu[r.feld]
        else:  # Teil eines Feldes, z. B. befunde[1].messwerte[0]
            kopf, punkt, rest = r.feld.partition(".")
            r.feld = neu.get(kopf, kopf) + punkt + rest
    for f in felder:
        f.pfad = neu[f.pfad]
    rueckfragen = sorted(p.rueckfragen, key=_rang)
    hinweis = ""
    if len(rueckfragen) > e.pruefung.max_sichtbare_rueckfragen:
        hinweis = "Entwurf unsicher, bitte Transkript prüfen."
    return PruefErgebnis(
        entwurf, rueckfragen, p.ausgeloest, p.zitate_gesamt, p.zitate_gueltig, hinweis, felder
    )
