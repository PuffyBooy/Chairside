"""Kartei-Text zum Kopieren in die Ordinationssoftware (Übergabe `zwischenablage`, Plan 7.4).

Format ist ein Vorschlag, bis wir einen typischen Eintrag der Praxis kennen (Plan Q13).
"""

from __future__ import annotations

from typing import Any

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


def kartei_text(entwurf: dict[str, Any], offene_rueckfragen: int = 0) -> str:
    zeilen: list[str] = []
    if offene_rueckfragen:
        zeilen.append(f"[ENTWURF – {offene_rueckfragen} Rückfrage(n) offen, nicht übernehmen]")
    if entwurf.get("kurzfassung"):
        zeilen.append(f"Kurzfassung: {entwurf['kurzfassung']['text']}")
    if entwurf.get("anlass"):
        zeilen.append(f"Anlass: {entwurf['anlass']['text']}")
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
