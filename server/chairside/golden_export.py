"""Golden Set aus Rollenspielen, die mit den Apps aufgenommen wurden (nur Testmodus).

Statt mit Audacity aufzunehmen und Dateien von Hand anzulegen: Rollenspiel im Testmodus mit iPad oder
Raum-Mac aufnehmen, Eintrag prüfen und freigeben, dann „Ins Golden Set“. Der Server schreibt einen Ordner
im Format von `eval/README.md` nach `<daten>/../golden-v1/` (liegt unter `daten/`, nie im Repo):

    rNN/aufnahme.wav                 Stereo wie aufgenommen (links Ärzt:in, rechts Patient:in)
    rNN/entwurf_referenz_arzt.txt    Transkript der Spracherkennung, Arzt-Kanal: VON HAND KORRIGIEREN und als
    rNN/entwurf_referenz_patient.txt referenz_arzt.txt / referenz_patient.txt speichern (erst dann zählt es)
    rNN/referenz_transkript.json     Abschnitte mit Sprecher (aus der Erkennung, ebenfalls prüfen)
    rNN/referenz_eintrag.json        der freigegebene Eintrag, also so, wie die Ärztin ihn haben will
    rNN/meta.toml                    behandler, szenario, notizen, quelle

Nur vor dem „Eingefügt“, weil danach das Audio gelöscht ist.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from chairside import audit
from chairside.auth import Sitzung
from chairside.behandlung import _arzt_eigen, _b, _entwurf, lade_transkript
from chairside.db import Transaktion
from chairside.fehler import Problem
from chairside.kern import Kern

FREIGEGEBEN = ("freigegeben", "uebergabe", "uebergabe_fehler")


def ziel_ordner(k: Kern) -> Path:
    return k.daten.parent / "golden-v1"


def _naechster(ordner: Path) -> Path:
    ordner.mkdir(parents=True, exist_ok=True)
    nummern = [
        int(p.name[1:]) for p in ordner.iterdir() if p.is_dir() and p.name[:1] == "r" and p.name[1:].isdigit()
    ]
    return ordner / f"r{(max(nummern) + 1) if nummern else 1:02d}"


def _toml_text(wert: str) -> str:
    return json.dumps(wert, ensure_ascii=False)  # JSON-Strings sind gültige TOML-Basic-Strings


def exportieren(k: Kern, s: Sitzung, bid: str, szenario: int | None, notizen: str) -> dict[str, Any]:
    import numpy as np

    from chairside.live import als_wav, kanal_belegung, pcm_gesamt

    with Transaktion(k.conn):
        b = _b(k, bid)
        _arzt_eigen(s, b)
        if b["status"] not in FREIGEGEBEN:
            raise Problem(409, "nicht_freigegeben", "Erst freigeben (der freigegebene Eintrag ist die Referenz), "
                          "und vor „Eingefügt“, solange das Audio noch da ist")  # fmt: skip
        if json.loads(b["modellversionen"] or "{}").get("asr") == "transkript":
            raise Problem(
                409, "kein_audio", "Diese Behandlung hat kein Audio (Beispielgespräch oder Transkript)"
            )
        if b["audio_geloescht_am"] or not k.audio_pfad(bid).exists():
            raise Problem(410, "audio_geloescht", "Das Audio ist schon gelöscht")
        pcm, _ = pcm_gesamt(k, bid, mit_luecken=True)
        transkript = lade_transkript(k, bid)
        _, eintrag = _entwurf(k, bid)
        kuerzel = k.conn.execute("SELECT kuerzel FROM benutzer WHERE id = ?", (b["behandler_id"],)).fetchone()

        # Golden Set: links immer Ärzt:in. War „Sender vertauscht“ gedrückt, Kanäle in der Datei tauschen.
        belegung = kanal_belegung(k, b)
        getauscht = belegung.get("L") != "arzt" and belegung.get("R") == "arzt"
        if getauscht:
            pcm = np.frombuffer(pcm, dtype="<i2").reshape(-1, 2)[:, ::-1].tobytes()
        kanal_von = {
            "arzt": "rechts" if getauscht else "links",
            "patient": "links" if getauscht else "rechts",
        }

        ordner = _naechster(ziel_ordner(k))
        ordner.mkdir()
        (ordner / "aufnahme.wav").write_bytes(als_wav(pcm))
        for name, kanal in kanal_von.items():
            text = "\n".join(
                a.text for a in transkript.abschnitte if a.kanal == kanal and not a.verworfen_grund
            )
            (ordner / f"entwurf_referenz_{name}.txt").write_text(text + "\n", encoding="utf-8")
        abschnitte = [{"sprecher": a.sprecher, "text": a.text, "start": a.start, "ende": a.ende}
                      for a in transkript.abschnitte if not a.verworfen_grund]  # fmt: skip
        (ordner / "referenz_transkript.json").write_text(
            json.dumps({"hinweis": "Aus der Spracherkennung, bitte prüfen.", "abschnitte": abschnitte},
                       ensure_ascii=False, indent=2), encoding="utf-8")  # fmt: skip
        (ordner / "referenz_eintrag.json").write_text(
            json.dumps(eintrag, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        meta = [f"behandler = {_toml_text(kuerzel['kuerzel'] if kuerzel else '')}",
                f"notizen = {_toml_text(notizen.strip())}", 'quelle = "app-testmodus"',
                f"kanaele_getauscht = {'true' if getauscht else 'false'}"]  # fmt: skip
        if szenario is not None:
            meta.insert(1, f"szenario = {int(szenario)}")
        (ordner / "meta.toml").write_text("\n".join(meta) + "\n", encoding="utf-8")
        audit.schreibe(k.conn, k.uhr, s.benutzer_id, "golden_export", "behandlung", bid, {"nach": ordner.name},
                       geraet_id=s.geraet_id)  # fmt: skip
    return {"ordner": str(ordner), "name": ordner.name}
