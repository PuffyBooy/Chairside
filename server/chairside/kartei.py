"""Kartei-Text zum Kopieren in die Ordinationssoftware (Übergabe `zwischenablage`, Plan 7.4).

Format ist ein Vorschlag, bis wir einen typischen Eintrag der Praxis kennen (Plan Q13).
"""

from __future__ import annotations

from datetime import date
from typing import Any

from chairside.fach import fach_von

# Therapien, die nicht an einem Zahn hängen müssen (Abdruck, PZR …), bekommen kein „?“.
OHNE_ZAHN_OK = {"pzr", "abdruck", "kontrolle", "roentgen", "anaesthesie", "provisorium", "sonstiges"}


def _zahn(d: dict[str, Any]) -> str:
    fl = "".join(d.get("flaechen") or [])
    if not d.get("zahn_fdi") and not fl and d.get("typ") in OHNE_ZAHN_OK:
        return ""
    z = d.get("zahn_fdi") or "?"
    return f"{z} {fl}".strip()


ZUSTIMMUNG_TEXT = {"zugestimmt": "zugestimmt", "abgelehnt": "abgelehnt", "bedenkzeit": "Bedenkzeit erbeten"}


def _aufklaerung(a: dict[str, Any]) -> list[str]:
    """Aufklärungsprotokoll: was besprochen wurde, Fragen, Entscheidung. Zitate bleiben in Chairside."""
    zeilen = [f"Aufklärung {a['thema']}: {a['inhalt']}".rstrip(": ")]
    for schluessel, titel in (("risiken", "Risiken"), ("alternativen", "Alternativen"), ("kosten", "Kosten")):
        punkte = [p["text"] for p in a.get(schluessel) or []]
        if punkte:
            zeilen.append(f"  {titel}: " + "; ".join(punkte))
    for f in a.get("fragen") or []:
        antwort = f" – {f['antwort']}" if f.get("antwort") else ""
        zeilen.append(f"  Frage: {f['frage']}{antwort}")
    z = a.get("zustimmung")
    if z:
        zeilen.append(f"  Entscheidung Patient:in: {ZUSTIMMUNG_TEXT.get(z['ergebnis'], z['ergebnis'])}")
    if a.get("patient_reaktion"):  # Schema 1.0
        zeilen.append(f"  Reaktion: {a['patient_reaktion']}")
    return zeilen


# ── Urologie ──────────────────────────────────────────────────────────────
ANAMNESE_TITEL = {"beschwerden": "Beschwerden", "medikament": "Medikament", "allergie": "Allergie",
                  "vorerkrankung": "Vorerkrankung", "sonstiges": "Anamnese"}  # fmt: skip
UNTERSUCHUNG_TITEL = {
    "klinisch": "klinisch", "tastbefund": "Tastbefund", "ultraschall": "Ultraschall",
    "harnbefund": "Harn", "labor": "Labor", "harnflussmessung": "Harnflussmessung",
    "zystoskopie": "Zystoskopie", "bildgebung": "Bildgebung", "histologie": "Histologie", "sonstiges": "",
}  # fmt: skip
ORGAN_TITEL = {"niere": "Niere", "harnleiter": "Harnleiter", "blase": "Blase", "prostata": "Prostata",
               "harnroehre": "Harnröhre", "penis": "Penis", "hoden": "Hoden", "nebenhoden": "Nebenhoden"}  # fmt: skip
SICHERHEIT_TEXT = {"gesichert": "{}", "verdacht": "Verdacht auf {}", "ausgeschlossen": "{} ausgeschlossen",
                   "zustand_nach": "Zustand nach: {}"}  # fmt: skip
AKTION_TEXT = {"neu": "neu", "weiter": "weiter", "geaendert": "geändert", "abgesetzt": "abgesetzt"}


def _ort(d: dict[str, Any]) -> str:
    return " ".join(x for x in (ORGAN_TITEL.get(d.get("organ") or "", ""), d.get("seite") or "") if x)


def _uro_befund(b: dict[str, Any]) -> str:
    kopf = " ".join(x for x in (UNTERSUCHUNG_TITEL.get(b["untersuchung"], ""), _ort(b)) if x)
    werte = [" ".join(x for x in (m["name"], m["wert"], m.get("einheit")) if x) for m in b["messwerte"]]
    inhalt = ", ".join(x for x in (b["beschreibung"], *werte) if x)
    return f"{kopf}: {inhalt}" if kopf else inhalt


def _uro_diagnose(d: dict[str, Any]) -> str:
    return " ".join(x for x in (SICHERHEIT_TEXT[d["sicherheit"]].format(d["text"]), d.get("seite")) if x)


def _uro_therapie(t: dict[str, Any]) -> str:
    m = t.get("medikament")
    teile = [" ".join(x for x in (t["beschreibung"], _ort(t)) if x)]
    if m:
        angaben = [m["name"], m.get("dosierung"), m.get("dauer")]
        mittel = " ".join(x for x in angaben if x)
        aktion = AKTION_TEXT.get(m.get("aktion") or "")
        teile.append(f"{mittel} ({aktion})" if aktion else mittel)
    return ", ".join(x for x in teile if x)


def _uro_kern(entwurf: dict[str, Any]) -> list[str]:
    """Medizinischer Teil, gleich für Kartei und Arztbrief."""
    zeilen = [f"{ANAMNESE_TITEL[a['art']]}: {a['text']}" for a in entwurf.get("anamnese_aenderungen") or []]
    zeilen += [f"Befund {_uro_befund(b)}" for b in entwurf.get("befunde") or []]
    zeilen += [f"Diagnose: {_uro_diagnose(d)}" for d in entwurf.get("diagnosen") or []]
    zeilen += [f"Therapie: {_uro_therapie(t)}" for t in entwurf.get("therapie") or []]
    return zeilen


def _folgetermin(entwurf: dict[str, Any], titel: str) -> list[str]:
    f = entwurf.get("folgetermin")
    return [f"{titel}: {f['wann']}" + (f", {f['zweck']}" if f.get("zweck") else "")] if f else []


def arztbrief_text(
    entwurf: dict[str, Any],
    *,
    patient: str,
    geburtsjahr: int | None,
    datum: date,
    behandler: str,
    praxis: str,
) -> str:
    """Briefentwurf an die Zuweiser:in, fest zusammengesetzt aus dem freigegebenen Eintrag (kein Sprachmodell,
    also nichts Neues). Kosten, Fragen und Entscheidungen aus der Aufklärung bleiben draußen."""
    person = patient + (f" (Jahrgang {geburtsjahr})" if geburtsjahr else "")
    geplant = [a["text"] for a in entwurf.get("aufgaben") or [] if a["art"] in ("ueberweisung", "labor")]
    zeilen = [
        praxis,
        "",
        f"Betrifft: {person}, Termin am {datum:%d.%m.%Y}",
        "",
        "Sehr geehrte Kollegin, sehr geehrter Kollege,",
        "",
        "wir berichten über den oben genannten Termin.",
        "",
    ]
    if entwurf.get("anlass"):
        zeilen.append(f"Anlass: {entwurf['anlass']['text']}")
    zeilen += _uro_kern(entwurf)
    zeilen += [f"Geplant: {t}" for t in geplant]
    zeilen += _folgetermin(entwurf, "Kontrolle")
    return "\n".join([*zeilen, "", "Mit freundlichen Grüßen", behandler])


def kartei_text(entwurf: dict[str, Any], offene_rueckfragen: int = 0) -> str:
    zeilen: list[str] = []
    if offene_rueckfragen:
        zeilen.append(f"[ENTWURF – {offene_rueckfragen} Rückfrage(n) offen, nicht übernehmen]")
    if entwurf.get("kurzfassung"):
        zeilen.append(f"Kurzfassung: {entwurf['kurzfassung']['text']}")
    if entwurf.get("anlass"):
        zeilen.append(f"Anlass: {entwurf['anlass']['text']}")
    if fach_von(entwurf).id == "urologie":
        zeilen += _uro_kern(entwurf)
        for a in entwurf.get("aufklaerung") or []:
            zeilen += _aufklaerung(a)
        return "\n".join(zeilen + _folgetermin(entwurf, "Folgetermin"))
    for a in entwurf.get("anamnese_aenderungen") or []:
        zeilen.append(f"Anamnese: {a['text']}")
    for b in entwurf.get("befunde") or []:
        zeilen.append(f"Befund {_zahn(b)}: {b['beschreibung']}")
    for t in entwurf.get("therapie") or []:
        teile = [t["beschreibung"]]
        if t.get("material"):
            teile.append(t["material"])
        an = t.get("anaesthesie")
        if an:
            teile.append(
                "Anästhesie "
                + " ".join(str(x) for x in (an.get("art"), an.get("praeparat"), an.get("menge")) if x)
            )
        zeilen.append(f"Therapie {_zahn(t)}".rstrip() + ": " + ", ".join(teile))
    for a in entwurf.get("aufklaerung") or []:
        zeilen += _aufklaerung(a)
    if entwurf.get("folgetermin"):
        f = entwurf["folgetermin"]
        zeilen.append(f"Folgetermin: {f['wann']}" + (f", {f['zweck']}" if f.get("zweck") else ""))
    return "\n".join(zeilen)
