# Chairside

Lokale Dokumentationshilfe für Zahnarztpraxen. Aus dem Behandlungsgespräch entsteht ein strukturierter Karteieintrag (Anlass, Befund nach FDI, Therapie, Aufklärung, Leistungen, Folgetermin). Die Ärztin oder der Arzt prüft und gibt frei. Alles läuft in der Praxis, nichts geht in eine Cloud.

**Klickbare Vorschau:** https://puffybooy.github.io/Chairside/
Nur eine Vorschau mit erfundenen Daten. Es wird nichts aufgenommen, keine KI läuft im Browser.

> **Stand:** Prototyp in Entwicklung. Nicht im Einsatz, kein Medizinprodukt, nicht für echte Patientendaten bestimmt.

Entwickelt wird zuerst für die Zahnmedizin. Eine zweite Fachversion für **Urologie** (kurze Kassentermine) läuft auf demselben Kern: [docs/urologie.md](docs/urologie.md).

## Grundsätze

- **Alles bleibt in der Praxis.** Ein Rechner im Praxisnetz übernimmt Spracherkennung und Auswertung. Das Audio wird nach der Freigabe gelöscht.
- **Rückfragen statt Raten.** Unklare Stellen werden nicht ergänzt, sondern als Rückfrage mit wörtlichem Zitat gezeigt.
- **Die Ärztin entscheidet.** Das System schreibt auf, was gesagt wurde. Es schlägt keine Diagnose und keine Behandlung vor.
- **Null Nacharbeit.** Nach der Freigabe ist der Eintrag fertig und geht an die Ordinationssoftware.
- **Lernen nur mit Zustimmung.** Korrekturen werden nur auf Wunsch zu Textbausteinen.

## Aufbau

| Ordner | Inhalt |
|---|---|
| `server/` | Praxisserver in Python: Aufnahme, Transkription, Eintrag nach festem Schema, Regeln für Leistungen, API |
| `server/chairside/web/` | Oberfläche für den Windows-PC im Behandlungsraum (Browser): [docs/raum-pc.md](docs/raum-pc.md) |
| `apps/` | Native Apps in SwiftUI: iPad im Behandlungsraum, Mac für die Zentrale |
| `windows/` | Einfügehilfe für Windows-PCs: bringt freigegebene Einträge in die Ordinationssoftware ([Anleitung](docs/windows-einfuegehilfe.md)) |
| `demo/` | Klickbare Vorschau für GitHub Pages (reines HTML/CSS/JS, ohne Abhängigkeiten) |
| `docs/` | Plan, Anleitungen, Arbeitsablauf |
| `schemas/` | API-Beschreibung (OpenAPI) |
| `beispiele/` | Erfundene Beispielgespräche und Einträge für Tests |
| `eval/` | Auswertung (nur Berichte mit Zahlen, nie Aufnahmen) |
| `scripts/` | Einrichtung am Mac |

Design: [DESIGN.md](DESIGN.md). Produkt: [PRODUCT.md](PRODUCT.md). Arbeitsablauf und Branches: [docs/entwicklung.md](docs/entwicklung.md).

## Datenschutz im Repo

Aufnahmen, Transkripte und andere Gesundheitsdaten kommen nie ins Repository. Ein Commit-Check blockiert Audiodateien und Datenordner. Alle Beispiele verwenden erfundene Namen und Platzhalter wie `POS-0000`.

## Rechtliches

© 2026 PuffyBooy. **Alle Rechte vorbehalten.** Der Quelltext ist öffentlich einsehbar, aber nicht Open Source: Ohne schriftliche Zustimmung darf nichts davon kopiert, verändert, weitergegeben oder verwendet werden. Details: [LICENSE](LICENSE).

Beiträge von außen werden derzeit nicht angenommen. Anfragen bitte über ein GitHub-Issue.
