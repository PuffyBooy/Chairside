---
name: Chairside
description: Lokale KI-Dokumentation für Zahnarztpraxen, im Stil klassischer Praxissoftware
colors:
  primary: "#1F3A5F"
  background: "#EEF1F4"
  surface: "#FFFFFF"
  line-strong: "#C8D0D9"
  line-subtle: "#E1E6EB"
  text: "#1A1A1A"
  text-muted: "#4F5B66"
  unclear-bg: "#FFF3C4"
  unclear-text: "#5A4300"
  done-bg: "#E3F1E6"
  done-text: "#1E5B2E"
  recording: "#B42318"
typography:
  body:
    fontFamily: "Source Sans 3, system-ui, sans-serif"
rounded:
  sm: "3px"
  md: "4px"
components:
  button-primary:
    backgroundColor: "{colors.primary}"
    textColor: "{colors.surface}"
    rounded: "{rounded.md}"
  button-record:
    backgroundColor: "{colors.recording}"
    textColor: "{colors.surface}"
    rounded: "{rounded.md}"
  card:
    backgroundColor: "{colors.surface}"
    rounded: "{rounded.md}"
  badge-unclear:
    backgroundColor: "{colors.unclear-bg}"
    textColor: "{colors.unclear-text}"
    rounded: "{rounded.sm}"
  badge-done:
    backgroundColor: "{colors.done-bg}"
    textColor: "{colors.done-text}"
    rounded: "{rounded.sm}"
---

# Design System: Chairside

## Overview

**Creative North Star: "Die Karteikarte"**

Chairside soll aussehen wie seriöse, klassische Praxissoftware: ruhig, dicht genug für die Arbeit an der Zentrale, klar und groß im Behandlungsraum. Vertrauen entsteht durch Ordnung und Zurückhaltung, nicht durch Effekte. Die Software dokumentiert medizinische Gespräche; sie darf nie verspielt oder nach „KI-Produkt“ aussehen.

**Key Characteristics:**
- Weiße Flächen auf kühlgrauem Hintergrund, getrennt durch feine Linien.
- Ein einziger dunkelblauer Akzent für Handlungen und Navigation.
- Statusfarben nur für Bedeutung: unklar, erledigt, Aufnahme.
- Kleine Radien (3–4 px), keine Verläufe, keine Pillenformen, keine Emojis.

## Colors

Kühle, gedeckte Palette mit einem dunkelblauen Akzent und drei Statusfarben.

### Primary
- **Praxisblau** (#1F3A5F): Primärknöpfe, aktive Navigation, Links, Fokus.

### Neutral
- **Hintergrund** (#EEF1F4): Seitenhintergrund hinter den Flächen.
- **Fläche** (#FFFFFF): Karten, Tabellen, Formulare, Dialoge.
- **Linie kräftig** (#C8D0D9): Eingabefeld-Rahmen, Tabellenköpfe, Trennlinien mit Gewicht.
- **Linie fein** (#E1E6EB): Zeilentrenner, Kartenränder.
- **Text** (#1A1A1A): Fließtext und Werte.
- **Text gedämpft** (#4F5B66): Beschriftungen, Metadaten, Hilfetexte.

### Status
- **Unklar** (Hintergrund #FFF3C4, Text #5A4300): Rückfragen und unsichere Stellen, immer mit Zitat.
- **Erledigt** (Hintergrund #E3F1E6, Text #1E5B2E): freigegebene oder abgeschlossene Einträge.
- **Aufnahme** (#B42318): ausschließlich für laufende Aufnahme und den Aufnahmeknopf.

### Named Rules
**The Status-Is-Meaning Rule.** Gelb, Grün und Rot tragen nur Status. Nie als Dekoration, nie als zweiter Akzent.
**The Never-Color-Alone Rule.** Jeder Status hat zusätzlich ein Wort oder Symbol.

## Typography

**Body Font:** Source Sans 3 (mit system-ui, sans-serif)

**Character:** Eine einzige, gut lesbare Grotesk für alles; Hierarchie über Größe und Gewicht, nicht über weitere Schriften.

## Layout

Zwei Kontexte. **Behandlungsraum (iPad):** wenige, sehr große Bedienflächen, aus Armlänge lesbar und mit Handschuhen treffbar; eine Hauptaktion pro Bildschirm. **Zentrale (Mac):** dichter, tabellen- und formularorientiert, mit Seitennavigation.

## Elevation & Depth

Flach. Tiefe entsteht durch weiße Flächen auf grauem Hintergrund und feine Linien, nicht durch Schatten.

## Shapes

Kleine, gleichmäßige Radien: 3 px für Badges und kleine Elemente, 4 px für Knöpfe, Felder und Karten. Keine Pillen, keine runden Knöpfe außer wo die Form selbst Bedeutung hat.

## Components

### Buttons
- **Shape:** 4 px Radius.
- **Primary:** Praxisblau, weißer Text.
- **Aufnahme:** Aufnahme-Rot, weißer Text, nur zum Starten/Stoppen der Aufnahme.
- **Secondary:** weiße Fläche mit kräftiger Linie, Text in Praxisblau.

### Cards / Containers
- **Corner Style:** 4 px.
- **Background:** Weiß auf Hintergrundgrau.
- **Shadow Strategy:** keine; siehe Elevation.
- **Border:** feine Linie (#E1E6EB).

### Inputs / Fields
- **Style:** weiß, kräftige Linie (#C8D0D9), 4 px Radius.
- **Focus:** Rahmen in Praxisblau.

### Rückfrage (Signature Component)
Gelb hinterlegter Block (Unklar-Farben) mit der Frage, dem wörtlichen Zitat aus dem Gespräch und klaren Antwortmöglichkeiten.

## Do's and Don'ts

### Do:
- **Do** Praxisblau sparsam einsetzen, für Handlungen und aktive Zustände.
- **Do** Platzhalter für Patientendaten, Positionsnummern und Tarife klar als Platzhalter erkennbar machen.
- **Do** im Behandlungsraum große Ziele und kurze Texte verwenden.

### Don't:
- **Don't** Verläufe, Glows, Glasmorphismus oder „KI-Funkeln“ verwenden.
- **Don't** Pillenformen oder Radien über 4 px verwenden.
- **Don't** Emojis verwenden.
- **Don't** Statusfarben dekorativ einsetzen.
- **Don't** Schatten als Gestaltungsmittel einsetzen.
