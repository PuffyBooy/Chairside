# Product

<!-- impeccable:product-schema 1 -->

## Platform

ios

## Stack

Native Apple-Apps in SwiftUI: iPadOS im Behandlungsraum, macOS für Zentrale und Raum-Mac. Lokaler Zentralserver in der Praxis (`server/`), die Apps sprechen ihn per API an. Design: siehe DESIGN.md (Mac „Klar“, iPad „Apple-Standard“).

Ausnahme seit 31.12.2026 (Alex): Die Pilotpraxis hat weder iPads noch Macs. Für den Windows-PC im Behandlungsraum gibt es eine Oberfläche im Browser (`server/chairside/web/`, docs/raum-pc.md) mit Aufnehmen, Prüfen und Freigeben.

## Users

- **Zahnärztin/Zahnarzt im Behandlungsraum:** arbeitet am Patienten, oft mit Handschuhen, und hat kaum Aufmerksamkeit für einen Bildschirm. Nutzt das iPad, um den Tagesplan zu sehen, die Aufnahme zu starten und zu stoppen und die Zusammenfassung freizugeben.
- **Praxisteam an der Zentrale (Mac):** Assistenz und Rezeption verwalten Kalender, Patientenakte, Abrechnung, Lernbausteine und Einstellungen.

Pilot: eine österreichische Zahnarztpraxis, die mit Windows-PCs arbeitet.

## Product Purpose

Chairside ist eine lokale KI-Dokumentation für österreichische Zahnarztpraxen. Aus dem Mitschnitt eines Behandlungsgesprächs entsteht ein strukturierter Karteieintrag: Anlass, Befund (FDI-Schema), Therapie, Aufklärung, Leistungen und Folgetermin. Ziel ist null Nacharbeit: Der Eintrag wird geprüft, freigegeben und an die Ordinationssoftware übergeben.

## Positioning

Alles läuft lokal in der Praxis (Mac mini im LAN), keine Cloud. Das System fragt nach, statt zu raten, und zeigt dabei das Zitat aus dem Gespräch, auf das sich die Rückfrage bezieht.

## Operating Context

- Pro Behandlungsraum zwei Funk-Ansteckmikrofone (Stereo), ein iPad im Raum, ein Mac mini M4 Pro als lokaler Server.
- Ablauf: Aufnahme → Sprechererkennung → Filter → strukturierter Eintrag nach festem Schema → Regel-Engine für Leistungen → Freigabe durch die Ärztin/den Arzt → Übergabe an die Ordinationssoftware. Audio wird nach der Freigabe gelöscht.
- Zwei Bereiche: **Behandlungsraum (iPad):** Tagesplan, Aufnahme, Zusammenfassung. **Zentrale (Mac):** Kalender, Akte, Abrechnung, Lernen, Einstellungen.

## Capabilities and Constraints

- Keine Diagnose- oder Therapievorschläge. Das System dokumentiert nur, was gesagt wurde (MDR höchstens Klasse I, AI Act Transparenz).
- Unklare Stellen werden als Rückfrage mit Zitat markiert, nie stillschweigend ergänzt.
- Lernen nur mit Zustimmung, über Prompt-Bausteine.
- Kassenabrechnung wird nicht nachgebaut; Leistungen werden vorgeschlagen und übergeben.
- Gesundheitsdaten nach DSGVO Art. 9: Einwilligung, DSFA, lokale Verarbeitung.

## Brand Commitments

Name: Chairside. Ton: sachlich, ruhig, übersichtlich, nicht verspielt. Kein „KI-Look“. Aussehen pro Ordination anpassbar (Logo, Name, Akzentfarbe), Statusfarben fest. Sprache der Oberfläche: Deutsch (Österreich).

## Evidence on Hand

Noch keine echten Daten, Kundenstimmen oder Screenshots. Positionsnummern, Tarife und Patientendaten nur als klar erkennbare Platzhalter verwenden; nichts echt Wirkendes erfinden.

## Product Principles

1. Null Nacharbeit: Der Eintrag ist nach der Freigabe fertig.
2. Rückfragen statt Raten, immer mit Zitat.
3. Alles bleibt in der Praxis.
4. Die Ärztin/der Arzt entscheidet; das System schlägt keine Behandlung vor.
5. Bedienbar mit Handschuhen und mit einem Blick.

## Accessibility & Inclusion

Im Behandlungsraum große Bedienflächen, bedienbar mit Handschuhen und aus Armlänge lesbar. Status (Aufnahme, unklar, erledigt) nie nur über Farbe, immer auch über Text oder Symbol.
