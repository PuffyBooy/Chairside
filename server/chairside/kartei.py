"""Kartei-Text zum Kopieren in die Ordinationssoftware (Übergabe `zwischenablage`, Plan 7.4).

Format ist ein Vorschlag, bis wir einen typischen Eintrag der Praxis kennen (Plan Q13).
"""

from __future__ import annotations

from typing import Any


def _zahn(d: dict[str, Any]) -> str:
    z = d.get("zahn_fdi") or "?"
    fl = "".join(d.get("flaechen") or [])
    return f"{z} {fl}".strip()


def kartei_text(entwurf: dict[str, Any], offene_rueckfragen: int = 0) -> str:
    zeilen: list[str] = []
    if offene_rueckfragen:
        zeilen.append(f"[ENTWURF – {offene_rueckfragen} Rückfrage(n) offen, nicht übernehmen]")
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
        zeilen.append(f"Therapie {_zahn(t)}: " + ", ".join(teile))
    for a in entwurf.get("aufklaerung") or []:
        reaktion = f" ({a['patient_reaktion']})" if a.get("patient_reaktion") else ""
        zeilen.append(f"Aufklärung {a['thema']}: {a['inhalt']}{reaktion}")
    if entwurf.get("folgetermin"):
        f = entwurf["folgetermin"]
        zeilen.append(f"Folgetermin: {f['wann']}" + (f", {f['zweck']}" if f.get("zweck") else ""))
    return "\n".join(zeilen)
