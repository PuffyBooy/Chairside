# Phase 2 starten (M2 Server-Gerüst)

Stand: 6. Dezember 2026. Baut auf Phase 1 auf ([phase1-start.md](phase1-start.md)). Läuft auf deinem MacBook genauso wie später auf dem Server; nur Sprachmodell und Speicherort ändern sich.

## Was Phase 2 ist und was nicht

**Drin** (Plan 14, M2, plus der Server-Teil von M3/M4, soweit er ohne Apps testbar ist):

- **Datenbank** (SQLite, Schema aus Plan 3 als SQL-Migration, Abweichungen im SQL markiert).
- **Verschlüsselung** (Plan 9): ein Schlüssel pro Behandlung, einer für Stammdaten, AES-256-GCM mit Zeilenbindung. Patientennamen, Transkripte, Entwürfe, Rückfragen, Audio liegen nur verschlüsselt auf der Platte. Löschen = Schlüssel vernichten.
- **Geräte und Login** (Plan 8): Kopplung per Einmalcode, Geräteschlüssel P-256 (in den Apps später Secure Enclave), PIN pro Person (Argon2id, Sperre nach 5 bzw. 10 Fehlversuchen), Touch-ID-Schlüssel pro Person und Mac, Sitzungen 15 min (iPad) bzw. 60 min (Mac), spätestens Tagesende.
- **Rollen** (Plan 8.6): Ärzt:in, Assistenz, Verwaltung, Admin. Admin sieht keine Inhalte. **Nur die behandelnde Ärztin / der behandelnde Arzt gibt frei**, mit frischer Touch-ID-Signatur oder PIN über den Hash des Eintrags.
- **Audit** (Plan 10.1): nur anhängen, Hash-Kette, keine Inhalte.
- **Zustände, Jobs, Worker** (Plan 4, 2.1): eine Funktion für alle Übergänge, Warteschlange mit Lease und Wiederholung.
- **REST-API** (Plan 5) mit Fehlercodes, `Idempotency-Key`, `If-Match`, Ereignisse per WebSocket. Doku unter `/docs`, Vertrag für die Apps in `schemas/openapi.json`.
- **Kalender manuell** (Plan 7.4, Adapter `manuell`): Termine in der Zentrale eintragen, Tagesplan pro Raum.
- **Übergabe per Kopieren** (Adapter `zwischenablage`): Kartei-Text holen, „eingefügt“ bestätigen, Audio wird sofort gelöscht.
- **Löschfristen** (Plan 9.4): Audio sofort nach Übergabe, sonst nach 7 Tagen; Inhalte 30 Tage nach Übergabe bzw. 7 Tage nach Abbruch. Löschbericht.
- **TLS** mit eigener Praxis-CA; der Fingerabdruck steht im QR-Code beim Koppeln (die Apps pinnen ihn).
- **Simuliertes Gerät** und `chairside server vorfuehrung`: der ganze Ablauf über die echte API, bis es die Apps gibt.

**Bewusst nicht drin:**

- **Apps (SwiftUI).** Kommen in Phase 3. Ich kann hier kein Xcode laufen lassen; die API ist so gebaut, wie die Apps sie brauchen (CryptoKit-Formate, Fehlercodes).
- **Live-Audio per WebSocket** (Plan 5.3) und der eigene `asr`-Prozess. Phase 2 nimmt eine fertige WAV-Datei oder ein Transkript an. *Nachtrag: inzwischen gebaut, siehe [live-aufnahme.md](live-aufnahme.md).*
- **Hauptschlüssel im macOS-Schlüsselbund.** Liegt jetzt als Datei (nur lesbar für den Server-Benutzer) im Datenordner. Schlüsselbund kommt mit der Installation auf dem Server.
- **Sicherung, launchd-Dienste, Kalender-Import (CSV/ICS), Regel- und Lern-Verwaltung, Stimmprofile.** Tabellen sind da, Logik kommt später (M3, M6, M7).
- **Vertretungsregel (Q7) und Rechte der Assistenz bei Rückfragen/Transkript (Q8):** bis zu deiner Entscheidung streng: nur eigene Behandlung, Assistenz sieht Entwurf, aber kein Transkript und beantwortet keine Rückfragen.

## 1. Ausprobieren ohne Server (eine Minute)

```bash
cd ~/Entwicklung/Chairside/server
git switch test && git pull     # bzw. den Branch des Pull Requests
uv sync --extra mac --extra silero
uv run chairside server vorfuehrung
```

Spielt den ganzen Ablauf mit Platzhalterdaten in einem Wegwerf-Ordner durch: Admin koppelt Mac und iPad, legt Ärztin und Assistenz an, Ärztin richtet Touch ID ein, Termin, Behandlung, Entwurf mit Rückfragen, Freigabe mit Signatur, Kartei-Text, „eingefügt“, Audio gelöscht, Audit-Kette geprüft. Mit `--echtes-modell` nimmt sie dein Ollama-Modell statt der absichtlich fehlerhaften Beispielantwort.

## 2. Echten Server starten

```bash
uv run chairside server init          # fragt die Admin-PIN, legt ../daten/server an
uv run chairside server start         # https://<dein-mac>:8443, API-Doku unter /docs
```

`init` zeigt einen **Kopplungscode** (10 min gültig) und den **Fingerabdruck der Praxis-CA**. In einem zweiten Terminal:

```bash
uv run chairside server vorfuehrung --url https://localhost:8443 --code <CODE> --kuerzel ADMIN
```

Läuft gegen den echten Server mit Worker und deinem Sprachmodell. Danach stehen Ärztin `DR-A` und Assistenz `AS-B` (Platzhalter-PINs in `chairside/vorfuehrung.py`) in der Datenbank.

Weitere Befehle:

| Befehl | Was |
|---|---|
| `uv run chairside server kopplungscode --kuerzel ADMIN` | Notfall: neuer Code, wenn kein Admin-Mac mehr gekoppelt ist |
| `uv run chairside server audit` | Audit-Kette nachrechnen |
| `uv run chairside server loeschen` | Löschlauf jetzt (läuft sonst stündlich im Worker) |
| `uv run chairside server zertifikat --namen praxis-server.local,192.168.1.10` | Zertifikat für andere Namen/IPs |
| `uv run chairside server openapi --aus ../schemas/openapi.json` | API-Vertrag neu schreiben (Test prüft, dass er aktuell ist) |
| `uv run chairside server start --ohne-tls` | nur zum Entwickeln, nur 127.0.0.1 |

**Wichtig:**
- `../daten/server/hauptschluessel.bin` ist der Schlüssel zu allem. Ohne ihn sind alle Inhalte weg, mit ihm kann jeder mit der Datenbank alles lesen. Auf dem Server später: Kopie offline (USB im Tresor), nicht in der Cloud.
- Nur Platzhalterdaten. Echte Patient:innen erst nach Gate R (Plan 14).

## 3. Was ungetestet ist

- Alles lief in der Cloud-Umgebung unter Linux mit Fake-Modellen (336 Tests) und einmal mit echtem TLS-Server und Worker, aber ohne Sprachmodell. **Noch nie auf einem Mac** und noch nie mit Ollama über den Server-Weg.
- Die Signatur- und Schlüsselformate entsprechen dem, was CryptoKit liefert (DER). Gegen eine echte Swift-App geprüft ist das erst in Phase 3.
- Lasttest (3 Räume) und Ausfalltests (Plan 12.5) brauchen den Server und Live-Audio.

Fehler bitte mit der Meldung im Terminal melden; die Server-Logs enthalten absichtlich keine Inhalte.
