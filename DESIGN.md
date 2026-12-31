---
name: Chairside
description: Lokale KI-Dokumentation für Zahnarztpraxen. Mac klar und tabellarisch, iPad im Apple-Standard, Theming pro Ordination.
colors:
  accent: "#4E7D5B"
  accent-dark: "#3F6A4B"
  accent-tint: "#EEF4EF"
  accent-soft: "#DAE7DD"
  background: "#F3F4F2"
  surface: "#FFFFFF"
  line: "#E5E7E3"
  line-subtle: "#EEF0EC"
  text: "#1C2320"
  text-muted: "#66706A"
  text-faint: "#8C948F"
  ipad-background: "#F2F2F7"
  ipad-separator: "#E3E3E8"
  status-done-bg: "#E7F3EA"
  status-done-text: "#276236"
  status-open-bg: "#FFF2D6"
  status-open-text: "#7A4D00"
  status-recording-bg: "#FCE9E7"
  status-recording: "#B42D25"
  status-neutral-bg: "#F0F1EF"
  status-neutral-text: "#4D5650"
  status-info-bg: "#EAF0FA"
  status-info-text: "#2D4F8C"
typography:
  body:
    fontFamily: "SF Pro (Systemschrift), in Mockups Inter"
rounded:
  badge: "12px (Pille)"
  control: "8px"
  card: "12px"
  panel: "14px"
  ipad-button: "16px"
components:
  button-primary:
    backgroundColor: "{colors.accent}"
    textColor: "{colors.surface}"
    rounded: "{rounded.control}"
  button-record-stop:
    backgroundColor: "{colors.status-recording}"
    textColor: "{colors.surface}"
    rounded: "{rounded.ipad-button}"
  card:
    backgroundColor: "{colors.surface}"
    rounded: "{rounded.card}"
  badge-done:
    backgroundColor: "{colors.status-done-bg}"
    textColor: "{colors.status-done-text}"
    rounded: "{rounded.badge}"
  badge-open:
    backgroundColor: "{colors.status-open-bg}"
    textColor: "{colors.status-open-text}"
    rounded: "{rounded.badge}"
  badge-recording:
    backgroundColor: "{colors.status-recording-bg}"
    textColor: "{colors.status-recording}"
    rounded: "{rounded.badge}"
---

# Design System: Chairside

Entschieden am 6.12.2026 von Alex nach fünf Runden. Ersetzt alle früheren Designregeln (Praxisblau, Source Sans 3, „keine Pillen“, „Die Karteikarte“).

Mockups: Canvas „Chairside – Neues Gesamtkonzept“, Seite „Gewählt: Mac Klar + iPad Apple“. Die Bilder liegen in den Projektdateien unter `design/gewaehlt/`.

## Überblick

**Zwei Geräte, zwei Haltungen, eine Familie.**

- **Mac (Zentrale und Raum-Mac): „Klar“.** So ist man es von Verwaltungssoftware gewohnt: Seitenleiste mit Gruppen, Brotkrumen, großer Seitentitel mit Symbolkachel, Tabellen, Filter, Suche, Export und Status-Badges. *Warum:* Assistenz und Rezeption kennen dieses Muster aus anderer Software und finden sich sofort zurecht. Jeder Bereich ist einen Klick entfernt.
- **iPad (Behandlungsraum): „Apple-Standard“.** Das iPad sieht aus wie Apples eigene Apps: große Titel, Listen in Gruppen, wenige große Elemente pro Bildschirm, Standard-Steuerelemente. *Warum:* Im Behandlungsraum ist kaum Aufmerksamkeit frei, und man trägt Handschuhe. Weniger auf dem Schirm ist hier besser. Außerdem liefert SwiftUI das fast alles von Haus aus.

Was beide zusammenhält: **eine Akzentfarbe pro Praxis, dieselben Status-Badges, dieselbe Schrift, dieselben Wörter.**

## Theming pro Ordination

Fest im Kern (in keiner Praxis änderbar):
- Statusfarben und ihre Bedeutung (siehe unten).
- Schrift, Größen, Abstände, Radien, Aufbau der Screens.

Pro Praxis einstellbar (einmal bei der Einrichtung, liegt am Zentralserver, alle Geräte laden es beim Start):
- **Logo** (SVG oder PNG). Ohne Logo: Kachel in Akzentfarbe mit Initialen, z. B. „B“ oder „ZM“.
- **Praxisname und Ort.**
- **Akzentfarbe.** Genau eine. Am Mac für Primärknöpfe, aktive Navigation, Symbolkacheln und Auswahl. Am iPad als SwiftUI `.tint`. Abgeleitet werden automatisch: dunkle Stufe (Rahmen, Hover), helle Tönung (Auswahl-Hintergrund) und weiche Stufe (Avatare).
- **Raumnamen** (z. B. „Raum 1“ oder eigene Namen).

Regeln für die Akzentfarbe: weiße Schrift darauf muss mindestens 4,5 : 1 Kontrast haben. Rot- und Orangetöne werden abgelehnt, weil sie mit „Aufnahme läuft“ verwechselbar sind. Beispiele: Praxis A Salbei `#4E7D5B`, Praxis B Blau `#3B63A6`.

## Farben

### Akzent (pro Praxis)
- **Akzent** (Standard Salbei #4E7D5B): Primärknopf, aktive Navigation, Symbolkachel im Seitentitel, Zähler-Badges in der Seitenleiste, Auswahlrahmen.
- **Akzent dunkel** (#3F6A4B), **Akzent Tönung** (#EEF4EF), **Akzent weich** (#DAE7DD): abgeleitet, nie frei gewählt.

### Neutral
- **Mac:** Hintergrund #F3F4F2, Inhaltsfläche weiß mit Rand #E5E7E3 und 14 px Radius, Zeilentrenner #EEF0EC, Text #1C2320, gedämpft #66706A.
- **iPad:** Systemfarben. Hintergrund `systemGroupedBackground` (#F2F2F7), Gruppen weiß, Trenner `separator`. Dunkelmodus kommt am iPad über die Systemfarben automatisch mit.

### Status (fest, überall gleich)
| Status | Hintergrund | Text | Wofür |
|---|---|---|---|
| Freigegeben / Gut | #E7F3EA | #276236 | freigegebener Eintrag, Einwilligung erteilt, Mikro gut |
| Rückfrage / In Freigabe / Einwilligung fehlt | #FFF2D6 | #7A4D00 | alles, was noch eine Handlung braucht |
| Aufnahme | #FCE9E7 | #B42D25 | nur laufende Aufnahme, mit Punkt davor |
| Geplant / Bereit | #F0F1EF | #4D5650 | neutraler Zustand |
| Als Nächstes | #EAF0FA | #2D4F8C | Hinweis auf den nächsten Termin |

Volles Rot (#B42D25 als Fläche) gibt es nur für den „Beenden“-Knopf der Aufnahme und die Jetzt-Linie im Kalender.

### Named Rules
**Status-ist-Bedeutung.** Grün, Gelb und Rot tragen nur Status, nie Dekoration. Die Akzentfarbe ist nie ein Status.
**Nie-nur-Farbe.** Jeder Status hat ein Wort im Badge („Freigegeben“, „Rückfrage“, „Aufnahme“), nie nur einen Punkt.

## Typografie

**Schrift:** SF Pro (Systemschrift) auf Mac und iPad, mit Dynamic Type. In den Mockups steht Inter als Ersatz, weil SF Pro nur auf Apple-Geräten lizenziert ist.

- **Mac:** Seitentitel 24 pt halbfett, Kartentitel 14,5 pt halbfett, Text 14 pt, Tabellenkopf 13 pt gedämpft, Gruppenüberschrift in der Seitenleiste 11,5 pt Versalien.
- **iPad:** `.largeTitle` für „Heute“ und den Namen, `.headline` für Namen in Listen, `.body` mindestens 17 pt. Die Aufnahmezeit groß und leicht (über 100 pt).
- Zahlen in Zeiten und Tabellen mit gleich breiten Ziffern (`.monospacedDigit()`).

## Layout

### Mac
- Seitenleiste 252 pt: Praxis-Umschalter (Logo, Name, Ort), Gruppen „Praxisalltag“ (Übersicht, Kalender, Patient:innen, Freigaben), „Dokumentation“ (Einträge, Leistungen, Lernen), „System“ (Räume & Mikros, Einstellungen), unten die angemeldete Person.
- Inhaltsfläche: Brotkrumen und Aktionen oben, darunter Titel mit Symbolkachel, dann Inhalt.
- Kennzahlen-Karten nur, wo sie zu einer Handlung führen (z. B. „Warten auf Freigabe 3“). Höchstens vier, ohne Diagramme.
- **Kalender:** Tagesansicht mit Räumen als Spalten, Termine mit Status-Badge, rote Jetzt-Linie.
- **Patientenakte:** Kachelraster: Stammdaten, Einwilligung & Hinweise, Termine, Zahnschema (FDI, markierte Zähne), Leistungen, Einträge als Tabelle.
- **Freigabe:** links die offenen Einträge, rechts der Eintrag. Rückfrage oben als gelber Block mit Frage, wörtlichem Zitat, Zeitstempel und Antwortknöpfen. Jedes Feld zeigt sein Zitat klein und kursiv darunter. Unten „Mit Touch ID freigeben“, gesperrt, solange eine Rückfrage offen ist.

### iPad
- Geteilte Ansicht: links der Tag als Liste („Heute“, gruppiert in erledigt / jetzt / später), rechts die gewählte Person.
- Eine Hauptaktion pro Bildschirm, ganz unten: „Aufnahme starten“, mindestens 96 pt hoch, volle Breite. Darunter höchstens eine Nebenaktion.
- **Aufnahme:** Name, laufende Zeit, Pegel, Status der zwei Mikros, unten zwei Knöpfe „Pause“ und „Beenden“, je mindestens 96 pt hoch.
- **Anmeldung:** runde Personen-Avatare in einer Reihe, darunter Code-Eingabe mit runden Zifferntasten wie beim iPad-Sperrbildschirm. Am Mac dieselbe Logik als Karte mit Personenkacheln und PIN-Feld.
- Mindestgröße für alles Tippbare im Behandlungsraum: 64 pt, Hauptaktionen 96 pt.

## Formen und Tiefe

- Radien: Badges als Pille (12 pt), Steuerelemente 8 pt, Karten 12 pt, Inhaltsfläche 14 pt, große iPad-Knöpfe 16 pt oder Kapsel.
- Flach. Tiefe entsteht durch weiße Flächen auf grauem Hintergrund und feine Linien. Höchstens ein sehr leichter Schatten am aktiven Seitenleisten-Eintrag.

## Bewegung

Ruhig und kurz. Bewegung erklärt, was sich geändert hat, und ist nie Dekoration.

- Hover, Auswahl, Druck: 0,12 s. Etwas erscheint oder verschwindet: 0,2 s (`Bewegung.kurz`, `Bewegung.mittel`). Kein Nachwippen.
- Alles Anklickbare am Mac reagiert auf die Maus: Karten mit `KartenStil`, Tabellenzeilen mit `ZeilenStil`.
- Nachladen im Hintergrund ist unsichtbar. Eine Ladeanzeige (`LadeAnzeige`) kommt erst nach 0,5 s und hat festen Platz, damit nichts springt.
- Die Auswahl springt nie von selbst weg, solange am gewählten Eintrag noch etwas zu tun ist.
- „Bewegung reduzieren“ wird beachtet: dann nur Überblenden, kein Schütteln.

## Komponenten

- **Primärknopf:** Akzent, weiße Schrift, 36 pt hoch (Mac).
- **Sekundärknopf:** weiß mit Rand #E5E7E3.
- **Filter-Chips:** wie Sekundärknopf, aktiv in Akzent. Zähler als kleine Zahl im Chip.
- **Tabelle:** Kopfzeile auf #F7F8F6 mit abgerundeten Enden, Zeilen mit feiner Trennlinie, Status als Badge, Aktionen hinter „…“.
- **Status-Badge:** Pille mit Hintergrund, Text und feinem Rand in der Statusfarbe.
- **Rückfrage (Kernkomponente):** gelber Block mit Symbol, Frage in fett, Zitat kursiv mit Zeitstempel, Antworten als Knöpfe (konkrete Antworten zuerst, dann „Anderer Zahn“, „Nicht dokumentieren“).
- **Avatar:** Initialen auf Akzent weich (Mac) bzw. grau (iPad, wie in Kontakte).

## Raum-PC (Browser)

Windows-PC im Behandlungsraum, kleiner, fast quadratischer Schirm (5:4), Tastatur unter Schutzfolie, Ordinationssoftware am selben Schirm. Seit 31.12.2026, Umsetzung in `server/chairside/web/`.

- Stil „Klar“ mit denselben Farben, Badges und Wörtern, aber ohne Seitenleiste: ein Schritt pro Ansicht.
- Hauptaktionen 72 px hoch, andere Knöpfe mindestens 44 px. Alles geht mit der Maus, getippt wird fast nur die PIN.
- **Leiste** (500 × 76 px) liegt über der Ordinationssoftware und zeigt immer nur Zustand und nächsten Schritt. Beim Prüfen steht die Hauptaktion links unten, weil die Leiste rechts unten aufgeht.
- Leertaste **halten** startet und beendet, der Knopf füllt sich dabei. Kurzes Antippen löst nichts aus (Wischdesinfektion).

## Do's und Don'ts

### Do
- **Do** am Mac das bekannte Verwaltungs-Muster einhalten und am iPad SwiftUI-Standardelemente nehmen, statt eigene zu bauen.
- **Do** Rückfragen immer mit wörtlichem Zitat und Zeitstempel zeigen.
- **Do** Platzhalter für Patientendaten, Positionsnummern (`POS-0000`) und Tarife verwenden.

### Don't
- **Don't** Verläufe, Glows, Glas-Effekte oder „KI-Funkeln“ verwenden.
- **Don't** Diagramme oder Kennzahlen ohne Handlung zeigen.
- **Don't** Statusfarben als Akzent oder Dekoration verwenden.
- **Don't** Emojis verwenden.
- **Don't** am iPad mehr als eine Hauptaktion pro Bildschirm zeigen.
