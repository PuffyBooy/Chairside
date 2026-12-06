"""Datentypen der Pipeline. Bewusst einfache Dataclasses; die Datenbank kommt in M2."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class Annotation:
    start: int  # Zeichenposition im normalisierten Text
    ende: int
    typ: str  # "zahn" oder "flaechen"
    kandidaten: list[str]
    quelle: str  # der erkannte Wortlaut


@dataclass
class Abschnitt:
    id: str
    start: float  # Sekunden
    ende: float
    kanal: str  # "links" / "rechts" / "-" (bei Transkript-Eingabe)
    sprecher: str  # "arzt" / "patient" / "assistenz" / "unbekannt"
    sprecher_sicherheit: float
    text: str
    text_norm: str = ""
    annotationen: list[Annotation] = field(default_factory=list)
    sprache: str = "de"
    avg_logprob: float | None = None
    no_speech_prob: float | None = None
    ueberlappend: bool = False
    verworfen_grund: str | None = None

    @property
    def dauer(self) -> float:
        return max(0.0, self.ende - self.start)

    def zeit(self) -> str:
        m, s = divmod(int(self.start), 60)
        return f"{m:02d}:{s:02d}"


@dataclass
class Transkript:
    abschnitte: list[Abschnitt]
    dauer_s: float
    asr_modell: str = ""
    asr_sekunden: float = 0.0  # reine Rechenzeit der Spracherkennung

    def gueltige(self) -> list[Abschnitt]:
        return [a for a in self.abschnitte if a.verworfen_grund is None]

    def nach_id(self) -> dict[str, Abschnitt]:
        return {a.id: a for a in self.abschnitte}

    def als_dict(self) -> dict[str, Any]:
        return asdict(self)

    @staticmethod
    def aus_dict(d: dict[str, Any]) -> Transkript:
        abschnitte = []
        for i, a in enumerate(d.get("abschnitte", [])):
            annot = [Annotation(**x) for x in a.get("annotationen", [])]
            abschnitte.append(
                Abschnitt(
                    id=a.get("id") or f"a-{i + 1:04d}",
                    start=float(a.get("start", i * 5.0)),
                    ende=float(a.get("ende", i * 5.0 + 4.0)),
                    kanal=a.get("kanal", "-"),
                    sprecher=a.get("sprecher", "unbekannt"),
                    sprecher_sicherheit=float(a.get("sprecher_sicherheit", 1.0)),
                    text=a["text"],
                    text_norm=a.get("text_norm", ""),
                    annotationen=annot,
                    sprache=a.get("sprache", "de"),
                    avg_logprob=a.get("avg_logprob"),
                    no_speech_prob=a.get("no_speech_prob"),
                    ueberlappend=bool(a.get("ueberlappend", False)),
                    verworfen_grund=a.get("verworfen_grund"),
                )
            )
        dauer = float(d.get("dauer_s") or (max((a.ende for a in abschnitte), default=0.0)))
        return Transkript(abschnitte=abschnitte, dauer_s=dauer, asr_modell=d.get("asr_modell", ""))


@dataclass
class Rueckfrage:
    typ: str
    frage: str
    feld: str  # Pfad im Entwurf, z. B. "befunde[0]"; "" wenn keinem Feld zugeordnet
    zitate: list[dict[str, Any]] = field(default_factory=list)  # {abschnitt, zitat, zeit}
    knoepfe: list[str] = field(default_factory=list)
    regel: str = ""
