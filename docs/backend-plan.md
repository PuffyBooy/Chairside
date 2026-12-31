# Chairside – Backend-Plan (Umsetzungsebene)

Stand: 6. Dezember 2026 · Rev. 3.2 (mit Alex' Antworten auf Q1–Q5 und Testrechnern) · Status: Entwurf zur Diskussion, baut auf Rev. 2 (PR #2) auf

> **Hinweis Recht:** Alle Aussagen zu DSGVO, MDR, AI Act, Dokumentationspflichten und Aufbewahrungsfristen sind technische Annahmen, keine Rechtsberatung. Sie müssen von einer Fachanwältin bzw. einem Fachanwalt für Medizin- und Datenschutzrecht geprüft werden, **bevor echte Patientendaten verarbeitet werden**.

> **Platzhalter:** Positionsnummern (`POS-0000`), Tarife, Patientennamen („Patient:in A"), Präparate und Befunde sind erfunden und dienen nur der Veranschaulichung.

> **Schätzungen:** Alle Zahlen zu Geschwindigkeit, Speicher und Aufwand sind Schätzungen, nicht gemessen. Meilenstein M1 misst sie auf der echten Hardware.

---

## Inhalt

0. Kurzfassung und was sich gegenüber Rev. 2 ändert
1. Rahmen und Annahmen
2. Architektur: Prozesse, Repo, Laufzeit
3. Datenmodell (SQL)
4. Zustände einer Behandlung
5. API (REST und WebSocket)
6. Pipeline Schritt für Schritt, mit Modellen und Ressourcen
7. Prüfung, Rückfragen, Regel-Engine, Adapter, Lernen
8. Auth und Rollen (PIN, Touch ID, Freigabe)
9. Verschlüsselung, Speicherung, Löschung
10. Logging, Audit, Qualitätsmessung
11. Fehlerfälle
12. Tests und Evaluierung
13. Betrieb: Installation, Updates, Sicherung, Fernwartung
14. Meilensteine mit Abnahmekriterien
15. Recht und Regulatorik: technische Umsetzung
16. Was schwierig bleibt
17. Offene Fragen, priorisiert

---

## 0. Kurzfassung

- **Ein zentraler Server, alle Clients nur über die API.** iPads (Behandlungsraum) und Macs (Zentrale, Raum-Macs) sind native SwiftUI-Apps ohne Modelle und ohne dauerhafte Daten.
- **Server: noch nicht gekauft. Empfehlung: Mac Studio M5 Max (40-Kern-GPU) mit 64 GB und 1 TB**, Alternative Mac mini M5 Pro 64 GB (Abschnitt 13.1). Kauf erst nach M0. Der M4 Pro aus Rev. 2 ist seit August 2026 abgelöst. Der Code trennt Modelle hinter Schnittstellen, damit ein Linux-Server mit NVIDIA-Karte später möglich bleibt.
- **Python 3.12, FastAPI, SQLite (WAL), fünf Prozesse unter `launchd`:** `api`, `asr` (live), `worker` (Rest der Pipeline), `llm` (Modellserver, nur localhost), `bridge` (Kalender und Übergabe).
- **Pipeline:** DJI Mic 2 Stereo → iPad → WebSocket → Server → Silero VAD pro Kanal → Kanal-Dominanz → Whisper large-v3-turbo (MLX) → Sprecherprüfung per Stimmprofil, Diarisierung nur bei Bedarf → FDI-Normalisierung → Qwen-MoE mit festem JSON-Schema und Zitatpflicht → deterministische Prüfung → Rückfragen → Regel-Engine Leistungen → Freigabe nur durch Ärzt:innen → Übergabe → Audio löschen.
- **ASR-Modell wird in M0 entschieden, nicht vorher.** Kandidaten: Whisper large-v3-turbo, eine deutsch nachtrainierte Turbo-Variante und Voxtral (Mistral, Apache 2.0), das in einem aktuellen deutschen Medizin-Benchmark deutlich vor Whisper lag.
- **Freigabe ist kryptografisch an die Person gebunden:** am Mac per Touch ID (Schlüssel in der Secure Enclave), am iPad per PIN mit erneuter Abfrage. Der Server prüft die Rolle „Ärztin/Arzt".
- **Löschen heißt Schlüssel vernichten.** Audio, Transkript und Entwurf jeder Behandlung sind mit einem eigenen Schlüssel verschlüsselt. Audio weg nach Übergabe, spätestens nach 7 Tagen; Rest nach 30 Tagen (Vorschlag).
- **Zuerst messen (M0, M1), dann bauen (M2 ff.).** Wenn der Tiroler Dialekt im echten Raum nicht gut genug erkannt wird, ist alles danach Makulatur.

### Was sich gegenüber Rev. 2 ändert

| Thema | Rev. 2 | Rev. 3 | Warum |
|---|---|---|---|
| Prozesse | api, worker, bridge | + `asr` und `llm` getrennt | Live-Transkription darf nie hinter einem 30-Sekunden-LLM-Job warten. |
| ASR | Whisper gesetzt | Whisper vs. deutsche Turbo-Variante vs. Voxtral in M0 | Neuer Benchmark auf deutschen Anamnesegesprächen zeigt Whisper deutlich hinter Voxtral, besonders bei Dialekt. |
| LLM | „Qwen ca. 30 B" | konkrete Kandidaten, Startmodell Qwen3.6-35B-A3B | Seit Rev. 2 sind Qwen3.8-27B (August) und Qwen4-35B-A3B (3. Dezember) erschienen. |
| TLS | eigene CA als Profil auf iPads | CA-Fingerabdruck beim Koppeln per QR-Code in der App festgepinnt | Native Apps brauchen kein Konfigurationsprofil; weniger Fehlerquellen für die Praxis. |
| Auth | PIN, Passwort | PIN + Gerätebindung, Touch ID am Mac, Freigabe mit Signatur | Wunsch Alex; Freigabe muss nachweisbar von genau dieser Person kommen. |
| Verschlüsselung | nur Audio pro Datei | Audio **und** Inhalte pro Behandlung | Sonst überleben Transkripte in Sicherungen die Löschfrist. |
| Datenmodell | Skizze | SQL mit Constraints | Umsetzungsebene. |
| Fernwartung | nicht behandelt | eigener Abschnitt | Pilot ist in Tirol, Alex in Wien, Server ohne Internet. |

---

## 1. Rahmen und Annahmen

| Thema | Stand | Quelle |
|---|---|---|
| Praxis | Tirol; 2 Ärzt:innen (Onkel, Kollegin), Assistenz, Zahntechnik | Alex, 5./6.12. |
| Räume | 2–3 Behandlungsräume, je ein iPad, wahrscheinlich je ein Mac/iMac mit Ordinationssoftware | Alex, 5./6.12. |
| Behandlungen | ca. 30 min, überwiegend Privatpatient:innen, kein Diktat | Alex, 6.12. |
| Sprache | starker Tiroler Dialekt, gelegentlich Englisch | Alex, 5.12. |
| Mikrofone | DJI Mic 2, 2 Sender (Ärztin/Arzt, Patient:in), Empfänger per USB-C am iPad, Stereo-Modus | Alex, 5.12. |
| Assistenz | spricht mit, vorerst ohne Mikro | Alex, 5.12. |
| Einwilligung | einmal pro Patient:in, gilt bis Widerruf | Alex, 6.12. |
| Clients | komplett nativ: SwiftUI für iPad und Mac; für den Windows-PC im Behandlungsraum eine Oberfläche im Browser ([raum-pc.md](raum-pc.md)) | Alex, 5.12. und 31.12. |
| Server | zentral, Clients nur per API; muss kein Mac sein | Alex, 6.12. |
| Ordinationssoftware | unbekannt; Chairside soll Kalender lesen und Einträge übergeben | offen (Frage Q1) |
| Recht | Anwalt/Datenschutz noch nicht beauftragt | Alex, 6.12. |
| Team | Alex baut am eigenen Mac mit, Claude liefert Code | Alex, 6.12. |

**Lastannahme für die Auslegung:** 3 Räume gleichzeitig, je 30 min Aufnahme, 8 Stunden am Tag. Das sind höchstens ca. 48 Behandlungen am Tag und 3 parallele Live-Audiostreams.

---

## 2. Architektur

### 2.1 Prozesse

```
 Raum 1..3                                        Server (Mac, LAN)  
┌───────────────────────┐   wss:// (Audio, Events) ┌────────────────────────────────────────────┐
│ iPad-App "Raum"       │ ───────────────────────▶ │ api      FastAPI/uvicorn, :8443 TLS        │
│  AVAudioEngine 2 Kan. │ ◀─────────────────────── │          Auth, REST, WebSockets, Audio-    │
│  lokaler Puffer       │   https:// (REST)        │          Ingest (schreibt verschl. Blöcke) │
└───────────────────────┘                          │                                            │
┌───────────────────────┐                          │ asr      VAD + Kanal + Whisper, live       │
│ Mac-App "Raum/Zentr." │ ───────────────────────▶ │          liest Audio-Blöcke, schreibt      │
│  Freigabe (Touch ID)  │                          │          Abschnitte                        │
│  Kalender, Akte, ...  │                          │                                            │
└───────────────────────┘                          │ worker   Sprecherprüfung, Normalisierung,  │
                                                   │          Extraktion, Prüfung, Leistungen,  │
                                                   │          Löschjobs, Lernvorschläge         │
                                                   │                                            │
                                                   │ llm      Ollama oder mlx_lm.server,        │
                                                   │          nur 127.0.0.1                     │
                                                   │                                            │
 Ordinationssoftware ◀──── Adapter ─────────────── │ bridge   Kalender-Sync, Übergabe           │
                                                   │                                            │
                                                   │ SQLite (WAL) · /data/audio (verschlüsselt) │
                                                   └────────────────────────────────────────────┘
```

| Prozess | Aufgabe | Warum eigener Prozess | Neustart-Verhalten |
|---|---|---|---|
| `api` | REST, WebSockets, Audio annehmen und verschlüsselt ablegen, Auth, Audit | Muss immer antworten, auch wenn die GPU voll ist | `launchd` KeepAlive; iPads puffern und senden nach |
| `asr` | VAD, Kanalwahl, Transkription laufender Aufnahmen | Hat Vorrang vor allem anderen; ein langer LLM-Job im selben Prozess würde sie blockieren | setzt beim letzten bestätigten Abschnitt wieder an |
| `worker` | alle anderen Jobs aus der Warteschlange | schwere, aber nicht zeitkritische Arbeit | Jobs mit Lease laufen nach Ablauf neu |
| `llm` | Sprachmodell als lokaler HTTP-Dienst | Modell (20–37 GB) bleibt geladen, auch wenn `worker` neu startet; austauschbar (Ollama/MLX/vLLM) | Health-Check vor jedem Job |
| `bridge` | Fremdsoftware: Kalender lesen, Einträge übergeben | am ehesten instabil; Absturz darf Aufnahme nicht berühren | eigenständig, Jobs idempotent |

**Kommunikation zwischen Prozessen:** Alle teilen eine SQLite-Datenbank. Jobs stehen in der Tabelle `job`. Wenn `asr` oder `worker` etwas Neues haben, schicken sie zusätzlich eine kurze Nachricht an `api` über einen Unix-Socket (`/run/chairside/notify.sock`, `POST /intern/ereignis`); `api` verteilt das per WebSocket an die Clients. Fällt der Socket aus, fragt `api` alle 2 s die Tabelle `ereignis` ab. Warum kein Redis oder Message-Broker: ein Rechner, wenige Ereignisse pro Sekunde, ein Dienst weniger zu betreiben.

### 2.2 Repository-Struktur

```
Chairside/
├─ server/                         Python, uv
│  ├─ pyproject.toml, uv.lock
│  ├─ chairside/
│  │  ├─ config.py                 pydantic-settings, eine TOML-Datei pro Installation
│  │  ├─ db/                       SQLAlchemy 2 Modelle, Session, Repositories
│  │  ├─ crypto/                   Schlüsselhierarchie, AES-GCM, Datei-Container
│  │  ├─ auth/                     PIN, Geräte, Sessions, Touch-ID-Signaturen, Rollen
│  │  ├─ audit/                    Hash-Kette, Verifikation
│  │  ├─ api/                      FastAPI-Router (siehe Abschnitt 5)
│  │  ├─ ingest/                   WebSocket-Protokoll Audio, Blockablage
│  │  ├─ pipeline/
│  │  │  ├─ vad.py                 Silero VAD
│  │  │  ├─ kanal.py               Dominanz, Übersprechen
│  │  │  ├─ asr/                   Schnittstelle + mlx_whisper, voxtral, faster_whisper
│  │  │  ├─ sprecher.py            Stimmprofil-Abgleich, Diarisierung
│  │  │  ├─ normalisierung/        Zahlwörter, FDI-Parser, Flächen
│  │  │  ├─ extraktion/            Prompt-Bau, LLM-Client, Schema
│  │  │  ├─ pruefung/              Regeln V1–V14 (Abschnitt 7.1)
│  │  │  └─ rueckfragen.py
│  │  ├─ regeln/                   Regel-Engine Leistungen
│  │  ├─ adapter/
│  │  │  ├─ kalender/              manuell, ics, csv, (Hersteller-API)
│  │  │  └─ uebergabe/             zwischenablage, importordner, (Hersteller-API)
│  │  ├─ jobs/                     Warteschlange, Lease, Scheduler
│  │  ├─ loeschung/                Fristen, Crypto-Shredding, Tagesbericht
│  │  ├─ lernen/                   Vorschläge für Bausteine
│  │  └─ cli.py                    `chairside …` Verwaltungsbefehle
│  ├─ migrations/                  Alembic
│  └─ tests/
├─ eval/                           Auswertungsskripte; Daten NIE im Repo
├─ apps/                           Xcode-Projekt, SwiftUI Multiplatform
│  ├─ ChairsideKit/                Swift Package: generierter API-Client, Auth, Audio
│  ├─ Raum (iPad)/
│  └─ Zentrale (macOS)/
├─ schemas/                        eintrag.schema.json, regel.schema.json, ws-protokoll.md
├─ ops/                            launchd-Plists, Installationsskript, CA-Skripte
└─ docs/
```

**Warum ein Repo für Server und Apps:** Das JSON-Schema des Eintrags und die OpenAPI-Beschreibung sind der Vertrag zwischen beiden. Liegen sie im selben Repo, ändert ein Pull Request beide Seiten gleichzeitig, und CI prüft, dass der generierte Swift-Client zum Server passt.

### 2.3 Bibliotheken

| Zweck | Bibliothek | Warum |
|---|---|---|
| Web | FastAPI, uvicorn (uvloop), pydantic v2 | Async für WebSockets, Schemas, OpenAPI gratis |
| DB | SQLAlchemy 2, Alembic, sqlite3 (stdlib) | portabel nach PostgreSQL, Migrationen |
| Krypto | `cryptography` (AES-GCM, HKDF, ECDSA P-256), `argon2-cffi` | Standard, geprüft |
| Audio | `numpy`, `soundfile`, `soxr` (Resampling) | schnell, kein ffmpeg nötig |
| VAD | Silero VAD (ONNX über `onnxruntime`) | klein, CPU, robust |
| ASR | `mlx-whisper`; Kandidaten `mlx-audio` (Voxtral), `faster-whisper` (Linux) | Apple-GPU; Linux-Pfad offen halten |
| Sprecher | `pyannote.audio` (community-1, Embedding-Modell) | offline lauffähig, CC-BY-4.0 |
| LLM | HTTP an Ollama (`/api/chat` mit `format`=Schema) oder `mlx_lm.server` | strukturierte Ausgabe, austauschbar |
| Text | `rapidfuzz` (Zitatprüfung), `jiwer` (WER in eval) | schnell, deterministisch |
| Regeln | eigene kleine Engine, YAML via `ruamel.yaml`, JSON-Schema-Validierung | nachvollziehbar, keine Fremdlogik |
| Logs | `structlog` (JSON) | Felder per Allowlist filterbar |
| Tests | `pytest`, `hypothesis`, `httpx`, `pytest-asyncio` | Standard |
| Swift | `swift-openapi-generator`, `AVFoundation`, `LocalAuthentication`, `CryptoKit` | generierter Client, Secure Enclave |

---

## 3. Datenmodell

**Konventionen:**
- IDs sind ULIDs als Text (zeitlich sortierbar, offline erzeugbar, nicht erratbar wie fortlaufende Zahlen).
- Zeitstempel in UTC als ISO-8601-Text, Anzeige in Europe/Vienna.
- Spalten mit Suffix `_enc` sind mit dem Schlüssel der jeweiligen Behandlung bzw. dem Stammdatenschlüssel verschlüsselt (AES-256-GCM, Abschnitt 9). Die DB selbst enthält dann keine lesbaren Gesprächsinhalte.
- `PRAGMA foreign_keys=ON`, `journal_mode=WAL`, `synchronous=NORMAL`, `busy_timeout=5000`.

**Warum Felder verschlüsseln, obwohl die Platte schon verschlüsselt ist:** FileVault schützt nur, wenn der Rechner aus ist. Ein laufender Server ist entsperrt. Feldverschlüsselung pro Behandlung erlaubt außerdem echtes Löschen durch Schlüsselvernichtung, auch in Sicherungskopien.

```sql
-- ── Stammdaten ──────────────────────────────────────────────────────────
CREATE TABLE praxis (
  id            TEXT PRIMARY KEY,
  name          TEXT NOT NULL,
  einstellungen TEXT NOT NULL DEFAULT '{}'        -- JSON: Fristen, Pflichtangaben, Vorlagen
);

CREATE TABLE benutzer (
  id             TEXT PRIMARY KEY,
  anzeigename    TEXT NOT NULL,                    -- Mitarbeitende, nicht Patient:innen
  kuerzel        TEXT NOT NULL UNIQUE,             -- z. B. "DR-A"
  rollen         TEXT NOT NULL,                    -- JSON-Array: arzt|assistenz|verwaltung|admin
  pin_hash       TEXT,                             -- Argon2id
  pin_fehlversuche INTEGER NOT NULL DEFAULT 0,
  gesperrt_bis   TEXT,
  aktiv          INTEGER NOT NULL DEFAULT 1,
  erstellt_am    TEXT NOT NULL
);

CREATE TABLE stimmprofil (
  id               TEXT PRIMARY KEY,
  benutzer_id      TEXT NOT NULL REFERENCES benutzer(id),
  embedding_enc    BLOB NOT NULL,                  -- biometrisch, verschlüsselt
  modell           TEXT NOT NULL,                  -- Embedding-Modell + Version
  einwilligung_am  TEXT NOT NULL,
  erstellt_am      TEXT NOT NULL
);

CREATE TABLE raum (
  id    TEXT PRIMARY KEY,
  name  TEXT NOT NULL UNIQUE,
  kanal_belegung TEXT NOT NULL DEFAULT '{"L":"arzt","R":"patient"}'
);

CREATE TABLE geraet (
  id              TEXT PRIMARY KEY,
  typ             TEXT NOT NULL CHECK (typ IN ('ipad','mac')),
  raum_id         TEXT REFERENCES raum(id),        -- NULL = Zentrale
  name            TEXT NOT NULL,
  public_key      BLOB NOT NULL,                   -- P-256, Secure Enclave des Geräts
  gekoppelt_am    TEXT NOT NULL,
  zuletzt_gesehen TEXT,
  widerrufen_am   TEXT
);

-- Touch-ID-Schlüssel: pro Person und Mac ein Schlüsselpaar
CREATE TABLE anmeldeschluessel (
  id            TEXT PRIMARY KEY,
  benutzer_id   TEXT NOT NULL REFERENCES benutzer(id),
  geraet_id     TEXT NOT NULL REFERENCES geraet(id),
  public_key    BLOB NOT NULL,
  erstellt_am   TEXT NOT NULL,
  widerrufen_am TEXT,
  UNIQUE (benutzer_id, geraet_id)
);

CREATE TABLE sitzung (
  id            TEXT PRIMARY KEY,                  -- Token-Hash, nie das Token selbst
  benutzer_id   TEXT NOT NULL REFERENCES benutzer(id),
  geraet_id     TEXT NOT NULL REFERENCES geraet(id),
  methode       TEXT NOT NULL CHECK (methode IN ('pin','touchid')),
  erstellt_am   TEXT NOT NULL,
  zuletzt_aktiv TEXT NOT NULL,
  laeuft_ab     TEXT NOT NULL,
  beendet_am    TEXT
);

-- ── Patient:innen und Einwilligung ──────────────────────────────────────
CREATE TABLE patient (
  id               TEXT PRIMARY KEY,
  externe_id       TEXT NOT NULL UNIQUE,           -- ID in der Ordinationssoftware
  anzeigename_enc  BLOB NOT NULL,                  -- Stammdatenschlüssel
  geburtsjahr_enc  BLOB,                           -- nur zur Verwechslungsprüfung
  sprache          TEXT NOT NULL DEFAULT 'de',
  erstellt_am      TEXT NOT NULL
);

CREATE TABLE einwilligungstext (
  version       TEXT PRIMARY KEY,                  -- z. B. "2027-01-v1"
  text_sha256   TEXT NOT NULL,
  gueltig_ab    TEXT NOT NULL,
  wesentlich_geaendert INTEGER NOT NULL DEFAULT 0  -- 1 = alle neu fragen
);

CREATE TABLE einwilligung (
  id              TEXT PRIMARY KEY,
  patient_id      TEXT NOT NULL REFERENCES patient(id),
  textversion     TEXT NOT NULL REFERENCES einwilligungstext(version),
  umfang          TEXT NOT NULL,                   -- JSON: {"aufnahme":true,"stilbeispiele":false}
  form            TEXT NOT NULL CHECK (form IN ('ipad_unterschrift','papier_scan','ordinationssoftware')),
  dokument_enc    BLOB,                            -- Unterschrift/Scan, Stammdatenschlüssel
  eingeholt_von   TEXT NOT NULL REFERENCES benutzer(id),
  eingeholt_am    TEXT NOT NULL,
  widerrufen_am   TEXT,
  widerruf_erfasst_von TEXT REFERENCES benutzer(id)
);
CREATE INDEX einwilligung_patient ON einwilligung(patient_id) WHERE widerrufen_am IS NULL;

-- ── Termine und Behandlungen ────────────────────────────────────────────
CREATE TABLE termin (
  id            TEXT PRIMARY KEY,
  externe_id    TEXT,                              -- aus Ordinationssoftware
  quelle        TEXT NOT NULL,                     -- adapter name
  patient_id    TEXT REFERENCES patient(id),
  raum_id       TEXT REFERENCES raum(id),
  behandler_id  TEXT REFERENCES benutzer(id),
  beginn        TEXT NOT NULL,
  ende          TEXT NOT NULL,
  titel_enc     BLOB,                              -- Terminart, kann Gesundheitsinfo enthalten
  synchronisiert_am TEXT NOT NULL,
  storniert     INTEGER NOT NULL DEFAULT 0,
  UNIQUE (quelle, externe_id)
);
CREATE INDEX termin_tag ON termin(raum_id, beginn);

CREATE TABLE behandlung (
  id               TEXT PRIMARY KEY,
  termin_id        TEXT REFERENCES termin(id),
  patient_id       TEXT NOT NULL REFERENCES patient(id),
  raum_id          TEXT NOT NULL REFERENCES raum(id),
  behandler_id     TEXT NOT NULL REFERENCES benutzer(id),
  einwilligung_id  TEXT NOT NULL REFERENCES einwilligung(id),
  status           TEXT NOT NULL,                  -- siehe Abschnitt 4
  status_seit      TEXT NOT NULL,
  aufnahme_start   TEXT,
  aufnahme_ende    TEXT,
  dauer_ms         INTEGER,
  modellversionen  TEXT NOT NULL DEFAULT '{}',     -- JSON: asr, vad, llm, prompt, schema
  bausteinversionen TEXT NOT NULL DEFAULT '{}',
  abbruch_grund    TEXT,
  inhalte_geloescht_am TEXT,
  erstellt_am      TEXT NOT NULL,
  version          INTEGER NOT NULL DEFAULT 1      -- optimistische Sperre
);
CREATE INDEX behandlung_status ON behandlung(status, status_seit);

-- Ein Datenschlüssel (DEK) pro Behandlung, verpackt mit dem Hauptschlüssel (KEK)
CREATE TABLE schluessel (
  id            TEXT PRIMARY KEY,                  -- = behandlung_id oder 'stammdaten'
  dek_wrapped   BLOB NOT NULL,                     -- AES-KW mit KEK
  kek_version   INTEGER NOT NULL,
  erstellt_am   TEXT NOT NULL
);

-- ── Audio und Transkript ────────────────────────────────────────────────
CREATE TABLE audio_block (
  behandlung_id TEXT NOT NULL REFERENCES behandlung(id),
  seq           INTEGER NOT NULL,                  -- fortlaufend ab 0, 1 Block = 1 s
  start_sample  INTEGER NOT NULL,
  samples       INTEGER NOT NULL,
  datei_offset  INTEGER NOT NULL,                  -- Position im Container
  empfangen_am  TEXT NOT NULL,
  PRIMARY KEY (behandlung_id, seq)
);

CREATE TABLE abschnitt (
  id               TEXT PRIMARY KEY,               -- z. B. a-0007 je Behandlung, global ULID
  behandlung_id    TEXT NOT NULL REFERENCES behandlung(id),
  nr               INTEGER NOT NULL,               -- Reihenfolge in der Behandlung
  kanal            TEXT NOT NULL CHECK (kanal IN ('L','R','LR')),
  start_ms         INTEGER NOT NULL,
  ende_ms          INTEGER NOT NULL,
  sprecher         TEXT NOT NULL,                  -- arzt|patient|assistenz|unbekannt
  sprecher_quelle  TEXT NOT NULL,                  -- kanal|stimmprofil|diarisierung|manuell
  sprecher_sicherheit REAL NOT NULL,
  sprache          TEXT NOT NULL,                  -- de|en
  text_enc         BLOB NOT NULL,                  -- ASR-Rohtext
  text_norm_enc    BLOB NOT NULL,                  -- normalisiert (Zahlen, FDI)
  asr_logprob      REAL,                           -- Mittelwert, für Unsicherheit
  no_speech_prob   REAL,
  ueberlappend     INTEGER NOT NULL DEFAULT 0,
  verworfen_grund  TEXT,                           -- halluzination|stille|geraet
  UNIQUE (behandlung_id, nr)
);

-- ── Entwurf, Rückfragen, Leistungen, Freigabe ───────────────────────────
CREATE TABLE entwurf (
  id             TEXT PRIMARY KEY,
  behandlung_id  TEXT NOT NULL REFERENCES behandlung(id),
  version        INTEGER NOT NULL,
  inhalt_enc     BLOB NOT NULL,                    -- JSON nach schemas/eintrag.schema.json
  inhalt_sha256  TEXT NOT NULL,                    -- über kanonisches JSON (RFC 8785)
  erzeugt_von    TEXT NOT NULL,                    -- 'modell' | benutzer_id
  aenderung_enc  BLOB,                             -- JSON-Patch zur Vorversion
  erzeugt_am     TEXT NOT NULL,
  UNIQUE (behandlung_id, version)
);

CREATE TABLE rueckfrage (
  id             TEXT PRIMARY KEY,
  behandlung_id  TEXT NOT NULL REFERENCES behandlung(id),
  entwurf_version INTEGER NOT NULL,
  typ            TEXT NOT NULL,                    -- siehe 7.2
  feld_pfad      TEXT NOT NULL,                    -- JSON-Pointer, z. B. /therapie/0/zahn_fdi
  frage_enc      BLOB NOT NULL,
  zitate_enc     BLOB NOT NULL,                    -- [{abschnitt, zitat, start_ms}]
  vorschlaege_enc BLOB,                            -- Knöpfe
  antwort_enc    BLOB,
  antwort_art    TEXT CHECK (antwort_art IN ('vorschlag','freitext','nicht_dokumentieren')),
  beantwortet_von TEXT REFERENCES benutzer(id),
  beantwortet_am TEXT
);
CREATE INDEX rueckfrage_offen ON rueckfrage(behandlung_id) WHERE beantwortet_am IS NULL;

CREATE TABLE leistung_vorschlag (
  id             TEXT PRIMARY KEY,
  behandlung_id  TEXT NOT NULL REFERENCES behandlung(id),
  entwurf_version INTEGER NOT NULL,
  position       TEXT NOT NULL,                    -- Platzhalter POS-0000
  anzahl         INTEGER NOT NULL CHECK (anzahl > 0),
  zahn_fdi       TEXT,
  regel_id       TEXT,                             -- NULL = manuell
  regel_version  INTEGER,
  quelle_pfad    TEXT,                             -- JSON-Pointer im Entwurf
  status         TEXT NOT NULL CHECK (status IN ('vorgeschlagen','bestaetigt','gestrichen','manuell')),
  FOREIGN KEY (regel_id, regel_version) REFERENCES regel(id, version)
);

CREATE TABLE freigabe (
  id              TEXT PRIMARY KEY,
  behandlung_id   TEXT NOT NULL UNIQUE REFERENCES behandlung(id),
  entwurf_version INTEGER NOT NULL,
  eintrag_sha256  TEXT NOT NULL,                   -- Entwurf + Leistungen, kanonisch
  benutzer_id     TEXT NOT NULL REFERENCES benutzer(id),
  geraet_id       TEXT NOT NULL REFERENCES geraet(id),
  methode         TEXT NOT NULL CHECK (methode IN ('touchid','pin')),
  challenge       TEXT NOT NULL,
  signatur        BLOB,                            -- ECDSA bei Touch ID
  zeitpunkt       TEXT NOT NULL
);

CREATE TABLE uebergabe (
  id             TEXT PRIMARY KEY,
  behandlung_id  TEXT NOT NULL REFERENCES behandlung(id),
  adapter        TEXT NOT NULL,
  status         TEXT NOT NULL CHECK (status IN ('wartet','laeuft','ok','fehler','manuell_bestaetigt')),
  versuche       INTEGER NOT NULL DEFAULT 0,
  meldung        TEXT,                             -- ohne Inhalte
  bestaetigt_von TEXT REFERENCES benutzer(id),
  aktualisiert_am TEXT NOT NULL
);

-- ── Regeln und Lernbausteine ────────────────────────────────────────────
CREATE TABLE regel (
  id             TEXT NOT NULL,
  version        INTEGER NOT NULL,
  yaml           TEXT NOT NULL,
  aktiv          INTEGER NOT NULL DEFAULT 0,
  freigegeben_von TEXT REFERENCES benutzer(id),
  freigegeben_am TEXT,
  PRIMARY KEY (id, version)
);

CREATE TABLE lernbaustein (
  id             TEXT NOT NULL,
  version        INTEGER NOT NULL,
  typ            TEXT NOT NULL CHECK (typ IN ('vokabular','stilbeispiel','regelvorschlag','vorlage')),
  inhalt_enc     BLOB NOT NULL,                    -- Stammdatenschlüssel
  herkunft       TEXT NOT NULL,                    -- JSON: Zählungen, keine Inhalte
  status         TEXT NOT NULL CHECK (status IN ('vorgeschlagen','aktiv','abgelehnt','abgeloest')),
  entschieden_von TEXT REFERENCES benutzer(id),
  entschieden_am TEXT,
  PRIMARY KEY (id, version)
);

-- ── Infrastruktur ───────────────────────────────────────────────────────
CREATE TABLE job (
  id            TEXT PRIMARY KEY,
  typ           TEXT NOT NULL,
  prozess       TEXT NOT NULL CHECK (prozess IN ('asr','worker','bridge')),
  prioritaet    INTEGER NOT NULL,                  -- 1 hoch … 4 niedrig
  nutzlast      TEXT NOT NULL,                     -- JSON, nur IDs
  status        TEXT NOT NULL CHECK (status IN ('neu','laeuft','ok','fehler','tot')),
  versuche      INTEGER NOT NULL DEFAULT 0,
  max_versuche  INTEGER NOT NULL DEFAULT 5,
  nicht_vor     TEXT NOT NULL,
  lease_bis     TEXT,
  lease_von     TEXT,
  fehler        TEXT,                              -- Exception-Typ + Code, ohne Inhalte
  erstellt_am   TEXT NOT NULL,
  eindeutig     TEXT UNIQUE                        -- verhindert doppelte Jobs
);
CREATE INDEX job_bereit ON job(prozess, status, prioritaet, nicht_vor);

CREATE TABLE ereignis (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  ziel        TEXT NOT NULL,                       -- raum:<id> | zentrale | benutzer:<id>
  typ         TEXT NOT NULL,
  nutzlast    TEXT NOT NULL,                       -- nur IDs und Status
  erstellt_am TEXT NOT NULL
);

CREATE TABLE audit (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  zeitpunkt   TEXT NOT NULL,
  akteur      TEXT NOT NULL,                       -- benutzer_id | 'system:<prozess>'
  geraet_id   TEXT,
  aktion      TEXT NOT NULL,
  objekt_typ  TEXT NOT NULL,
  objekt_id   TEXT NOT NULL,
  details     TEXT NOT NULL,                       -- JSON, ohne Gesprächsinhalte
  hash_vorher TEXT NOT NULL,
  hash        TEXT NOT NULL UNIQUE
);
-- Trigger verhindern UPDATE und DELETE auf audit:
CREATE TRIGGER audit_kein_update BEFORE UPDATE ON audit BEGIN SELECT RAISE(ABORT,'audit ist append-only'); END;
CREATE TRIGGER audit_kein_delete BEFORE DELETE ON audit BEGIN SELECT RAISE(ABORT,'audit ist append-only'); END;

CREATE TABLE qualitaet (                           -- Kennzahlen pro Behandlung, keine Inhalte
  behandlung_id      TEXT PRIMARY KEY REFERENCES behandlung(id),
  abschnitte         INTEGER, abschnitte_verworfen INTEGER,
  sprecher_unsicher  INTEGER,
  rueckfragen        INTEGER, rueckfragen_nicht_dok INTEGER,
  felder_geaendert   INTEGER,                      -- in der Freigabe von Hand
  leistungen_ergaenzt INTEGER, leistungen_gestrichen INTEGER,
  zeit_stopp_bis_entwurf_s REAL,
  zeit_entwurf_bis_freigabe_s REAL,
  pruefregeln_ausgeloest TEXT                      -- JSON: {"V3":2,"V7":1}
);
```

**Warum Kennzahlen in einer eigenen Tabelle:** Inhalte werden nach 30 Tagen gelöscht, die Frage „wird es besser?" muss aber über Monate beantwortbar bleiben. Die Tabelle enthält nur Zählungen.

---

## 4. Zustände einer Behandlung

```
               ┌───────────── abgebrochen (jederzeit vor Freigabe, mit Grund) ─────────────┐
               │                                                                            ▼
 angelegt ─▶ aufnahme ─▶ nachlauf ─▶ extraktion ─▶ pruefung ─▶ rueckfragen ─▶ bereit ─▶ freigegeben
                                                     │                          ▲            │
                                                     └──── keine Rückfragen ────┘            ▼
                                                                                         uebergabe ─▶ uebertragen ─▶ abgeschlossen
                                                                                            │  ▲
                                                                                            ▼  │
                                                                                     uebergabe_fehler
```

| Von → Nach | Ausgelöst durch | Bedingung | Nebenwirkung |
|---|---|---|---|
| – → `angelegt` | `POST /behandlungen` (Arzt/Assistenz) | gültige Einwilligung mit `umfang.aufnahme=true`; Raum frei | DEK erzeugen, Audit |
| `angelegt` → `aufnahme` | erster Audio-Block | Gerät gehört zum Raum | Audit `aufnahme_start` |
| `aufnahme` → `nachlauf` | `POST …/stopp` oder 45 min ohne Block | – | asr verarbeitet Rest |
| `nachlauf` → `extraktion` | asr meldet „alle Blöcke transkribiert" | – | Job `sprecher_pruefen`, dann `extrahieren` |
| `extraktion` → `pruefung` | LLM-Ergebnis gültig nach Schema | sonst bis zu 2 Wiederholungen, dann `pruefung` mit leerem Entwurf und Rückfrage „Extraktion fehlgeschlagen" | Entwurf v1 |
| `pruefung` → `rueckfragen` / `bereit` | Prüfregeln V1–V14 | – | Rückfragen, Leistungen |
| `rueckfragen` → `bereit` | letzte Rückfrage beantwortet | – | ggf. neuer Entwurf, Leistungen neu |
| `bereit` → `freigegeben` | `POST …/freigabe` | Rolle `arzt`, eigene Behandlung (Vertretung: Q7), frische Authentisierung, `entwurf_version` aktuell, keine offenen Rückfragen | Freigabe-Datensatz, Entwurf eingefroren |
| `freigegeben` → `uebergabe` | automatisch | – | Adapter-Job |
| `uebergabe` → `uebertragen` | Adapter meldet ok **oder** Mensch bestätigt „eingefügt" | – | **Audio sofort löschen** |
| `uebertragen` → `abgeschlossen` | Löschjob nach Frist (30 Tage) | – | DEK vernichten |
| beliebig vor `freigegeben` → `abgebrochen` | Arzt oder Admin, mit Grund | – | Audio sofort löschen, Inhalte nach 7 Tagen |

Die Übergänge sind in **einer** Funktion `zustand.wechsel(behandlung, nach, akteur)` implementiert, mit erlaubter Übergangstabelle, optimistischer Sperre (`version`) und Audit-Eintrag in derselben Transaktion. Warum: Zustandsfehler sind die häufigste Quelle für „Audio wurde nicht gelöscht" oder „doppelt übergeben".

---

## 5. API

### 5.1 Grundregeln

- REST unter `https://<server>:8443/api/v1`, WebSockets unter `wss://<server>:8443/ws`.
- **Authentisierung** auf jedem Aufruf: Header `Authorization: Bearer <sitzungstoken>`; das Token ist an das Gerät gebunden (Abschnitt 8). Ohne Sitzung nur `/geraete/koppeln` und `/anmelden/*`.
- **Fehler** als `application/problem+json` (RFC 9457) mit eigenem `code`, z. B. `einwilligung_fehlt`, `rueckfragen_offen`, `version_veraltet`, `rolle_fehlt`. Die Apps zeigen pro `code` einen festen deutschen Text. Warum: Fehlermeldungen sollen in der Praxis verständlich sein und keine Inhalte enthalten.
- **Idempotenz:** Alle `POST`, die etwas auslösen (Freigabe, Antwort, Stopp, Übergabe bestätigen), verlangen `Idempotency-Key`. Ein doppelter Tipp mit Handschuh oder ein Netz-Wiederholversuch erzeugt so keine zweite Freigabe.
- **Gleichzeitige Änderungen:** Entwurf und Behandlung tragen `version`; Änderungen brauchen `If-Match: <version>`, sonst `409 version_veraltet`. Warum: iPad und Mac können gleichzeitig dieselbe Behandlung offen haben.
- **Antworten enthalten Klartext nur, wenn die Rolle ihn sehen darf.** Entschlüsselung passiert im `api`-Prozess pro Anfrage.

### 5.2 Endpunkte

Rollen: **A** = Ärztin/Arzt, **S** = Assistenz, **V** = Verwaltung, **Ad** = Admin. „eigen" = nur Behandlungen, bei denen man Behandler:in ist.

**Geräte und Anmeldung**

| Methode, Pfad | Rollen | Zweck |
|---|---|---|
| `POST /geraete/koppeln` | – (Einmalcode) | Gerät registriert Public Key, bekommt `geraet_id` |
| `POST /anmelden/challenge` | Gerät | Server-Nonce (60 s gültig) |
| `POST /anmelden/pin` | Gerät | `{benutzer_kuerzel, pin, challenge, geraete_signatur}` → Sitzung |
| `POST /anmelden/touchid` | Gerät (Mac) | `{anmeldeschluessel_id, challenge, signatur}` → Sitzung |
| `POST /abmelden` | alle | Sitzung beenden |
| `POST /anmeldeschluessel` | alle am Mac | Touch-ID-Schlüssel für diesen Mac registrieren (verlangt PIN) |
| `GET /ich` | alle | Rollen, Raum des Geräts, Einstellungen |

**Behandlungsraum**

| Methode, Pfad | Rollen | Zweck |
|---|---|---|
| `GET /raeume/{id}/tagesplan?datum=` | A, S | Termine mit Einwilligungsstatus |
| `POST /behandlungen` | A, S | `{termin_id \| patient_id, behandler_id}`; prüft Einwilligung → `409 einwilligung_fehlt` |
| `WS /ws/aufnahme/{behandlung_id}` | A, S | Audio-Protokoll (5.3) |
| `POST /behandlungen/{id}/stopp` | A, S | Aufnahme beenden |
| `POST /behandlungen/{id}/abbrechen` | A (eigen), Ad | `{grund}` |
| `GET /behandlungen/{id}` | A, S | Status, Zeiten, Zähler |
| `GET /behandlungen/{id}/entwurf` | A (alle), S | Entwurf + Belege + Leistungen |
| `PATCH /behandlungen/{id}/entwurf` | A | JSON-Patch auf Felder; erzeugt neue Version mit `erzeugt_von=benutzer` |
| `GET /behandlungen/{id}/transkript` | A | Abschnitte mit Sprecher und Zeit |
| `GET /abschnitte/{id}/audio` | A | kurzer Audioausschnitt zum Nachhören, nur bis zur Übergabe |
| `GET /behandlungen/{id}/rueckfragen` | A, S | offene und beantwortete |
| `POST /rueckfragen/{id}/antwort` | A (S: Q8) | `{art, wert}` |
| `POST /behandlungen/{id}/leistungen` | A | bestätigen, streichen, manuell ergänzen |
| `POST /behandlungen/{id}/freigabe/challenge` | A | Nonce + `eintrag_sha256`, das unterschrieben wird |
| `POST /behandlungen/{id}/freigabe` | A (eigen) | `{entwurf_version, challenge, methode, signatur \| pin}` |
| `GET /behandlungen/{id}/kartei-text` | A | gerenderter Text für die Ordinationssoftware (Vorlage) |
| `POST /behandlungen/{id}/uebergabe/bestaetigen` | A, S | „in Ordinationssoftware eingefügt" (Zwischenablage-Adapter) |
| `WS /ws/ereignisse` | alle | Ereignisse für Raum/Benutzer (5.4) |

**Zentrale**

| Methode, Pfad | Rollen | Zweck |
|---|---|---|
| `GET /patienten?suche=` | A, S, V | Suche über Kürzel/externe ID (Namen entschlüsselt im Speicher) |
| `GET/POST /patienten/{id}/einwilligungen` | A, S, V | erfassen, inkl. Unterschrift/Scan |
| `POST /einwilligungen/{id}/widerruf` | A, S, V | löscht offene Aufnahmen dieser Person sofort |
| `GET /behandlungen?status=&datum=&behandler=` | A, S, V (V ohne Inhalte) | Übersicht |
| `POST /uebergaben/{id}/wiederholen` | A, Ad | |
| `GET/POST /regeln`, `POST /regeln/{id}/{version}/aktivieren` | A (Q12), Ad | Regel-Engine |
| `POST /regeln/test` | A, Ad | Regelsatz gegen gespeicherte Beispielfälle laufen lassen |
| `GET /lernbausteine?status=vorgeschlagen`, `POST …/entscheiden` | A | Lernen nur mit Zustimmung |
| `GET/POST /benutzer`, `POST /benutzer/{id}/pin-zuruecksetzen` | Ad | |
| `GET/POST /geraete`, `POST /geraete/kopplungscode`, `POST /geraete/{id}/widerrufen` | Ad | |
| `GET/POST /stimmprofile` | betroffene Person selbst | einsprechen, löschen |
| `GET /audit?von=&bis=&aktion=` | Ad | |
| `GET /audit/pruefen` | Ad | Hash-Kette verifizieren |
| `GET /system/status` | Ad (Kurzfassung für alle) | Warteschlange, Speicher, GPU, Sicherung, Zertifikat, überfällige Löschungen |
| `GET /system/loeschbericht?datum=` | Ad | was wurde gelöscht, was ist überfällig |

**Intern (Unix-Socket, nicht im LAN):** `POST /intern/ereignis`, `GET /intern/gesund`.

### 5.3 Audio-Protokoll (`/ws/aufnahme/{behandlung_id}`)

**Warum ein eigenes kleines Protokoll:** Wir brauchen lückenlose Übertragung mit Nachsenden nach WLAN-Ausfall. Ein fertiges Streaming-Protokoll (z. B. WebRTC) optimiert auf niedrige Latenz und verwirft verlorene Pakete; wir brauchen das Gegenteil.

1. Client verbindet, Server sendet `{"typ":"hallo","naechste_seq":N,"format":"pcm_s16le_16k_2ch"}`. `N` ist der erste Block, den der Server noch nicht hat.
2. Client sendet ab Block `N` Binärnachrichten:

```
Offset  Länge  Inhalt
0       4      Magic "CSA1"
4       4      seq            uint32 LE, ab 0
8       8      start_sample   uint64 LE, Sample-Index ab Aufnahmestart
16      4      samples        uint32 LE, i. d. R. 16000 (= 1 s)
20      4      crc32          über die Nutzdaten
24      n      PCM s16le, 16 kHz, interleaved L/R  (1 s = 64 000 Byte)
```

3. Server schreibt den Block verschlüsselt in den Container (9.3), trägt `audio_block` ein und bestätigt gesammelt alle 2 s: `{"typ":"ack","bis_seq":K}`.
4. Client löscht bestätigte Blöcke aus seinem lokalen Puffer.
5. Pegel und Status zurück an den Client alle 1 s: `{"typ":"pegel","L":-23.1,"R":-31.4,"clipping":false}`. Warum: Die Assistenz sieht sofort, wenn ein Sender stumm ist oder falsch sitzt.
6. Lücken (fehlende `seq`) werden nach Ende vom Server angefordert: `{"typ":"fehlt","seq":[…]}`.

Das iPad nimmt mit der Rate des DJI-Empfängers (48 kHz) auf und rechnet selbst mit `AVAudioConverter` auf 16 kHz herunter. 64 KB/s pro Raum sind für jedes WLAN unkritisch; drei Räume brauchen zusammen unter 2 Mbit/s.

### 5.4 Ereignisse (`/ws/ereignisse`)

`aufnahme_status`, `abschnitt_neu` (nur Zähler, kein Text, außer der Client hat die Transkript-Ansicht offen und die Rolle A), `entwurf_fertig`, `rueckfrage_neu`, `freigabe_ok`, `uebergabe_status`, `tagesplan_geaendert`, `system_warnung`. Ereignisse tragen nur IDs; Inhalte holt der Client per REST. Warum: Ein WebSocket-Ereignis wird an mehrere Geräte verteilt; Inhalte sollen nur dort landen, wo jemand sie aktiv abruft.

---

## 6. Pipeline Schritt für Schritt

### 6.1 Überblick mit Ressourcen

| # | Schritt | Prozess | Modell / Verfahren | Läuft auf | Speicher (geschätzt) | Zeit (geschätzt) |
|---|---|---|---|---|---|---|
| 1 | Aufnahme, Resampling, Puffer | iPad | AVAudioEngine, AVAudioConverter | iPad | < 50 MB | Echtzeit |
| 2 | Annahme, Verschlüsselung | `api` | AES-256-GCM | CPU | gering | < 1 ms pro Block |
| 3 | VAD pro Kanal | `asr` | Silero VAD (ONNX, ~2 MB) | CPU | < 100 MB | < 1 % CPU pro Raum |
| 4 | Kanal-Dominanz, Übersprechen | `asr` | Energievergleich, eigene Logik | CPU | gering | vernachlässigbar |
| 5 | Transkription | `asr` | Whisper large-v3-turbo (MLX) **oder** Sieger aus M0 | GPU | 2–3 GB (Whisper), 3–8 GB (Voxtral Mini) | Abschnitt 10 s → ca. 0,3–1 s |
| 6 | Halluzinationsfilter | `asr` | Regeln auf ASR-Metadaten | CPU | gering | vernachlässigbar |
| 7 | Sprecherprüfung | `worker` | Stimmprofil (pyannote-Embedding) | CPU/GPU | < 1 GB | 30 min Audio → wenige Sekunden |
| 8 | Diarisierung (nur bei Bedarf) | `worker` | pyannote speaker-diarization-community-1 | CPU | ~1 GB | 30 min Audio → ca. 0,5–2 min auf CPU |
| 9 | Normalisierung | `worker` | Zahlwörter, FDI-Parser (deterministisch) | CPU | gering | ms |
| 10 | Extraktion | `worker` → `llm` | Qwen-MoE (Startmodell Qwen3.6-35B-A3B), JSON-Schema | GPU | 20 GB (4-bit) bis 37 GB (8-bit) + KV-Cache 1–2 GB | 15–60 s |
| 11 | Prüfung V1–V14 | `worker` | deterministisch, rapidfuzz | CPU | gering | < 1 s |
| 12 | Rückfragen erzeugen | `worker` | Vorlagen | CPU | gering | ms |
| 13 | Leistungen | `worker` | Regel-Engine | CPU | gering | ms |
| 14 | Kartei-Text rendern | `api` | Jinja2-Vorlage pro Praxis | CPU | gering | ms |
| 15 | Übergabe | `bridge` | Adapter | – | – | – |
| 16 | Löschen | `worker` | Crypto-Shredding | – | – | – |

**Speicherbudget Server mit 64 GB (Ziel):** macOS und Dienste 8 GB · ASR 3–8 GB · Sprecher 1–2 GB · LLM 20–37 GB · KV-Cache und Puffer 4 GB · Reserve ≥ 8 GB. Passt, aber nur mit **einem** großen Sprachmodell. macOS gibt der GPU standardmäßig nur einen Teil des Speichers frei; bei Bedarf wird die Grenze mit `sysctl iogpu.wired_limit_mb` angehoben (beim Installieren gesetzt, im Status angezeigt).

**Platte:** Modelle ca. 40–70 GB. Audio 115 MB pro 30 min, im ungünstigsten Fall (7 Tage nicht übergeben, 48 Behandlungen/Tag) ca. 40 GB. Datenbank klein (< 5 GB). Empfehlung: **1 TB SSD**, 512 GB reichen knapp.

### 6.2 Schritt 3–4: VAD und Kanalwahl

- Silero VAD auf beiden Kanälen getrennt, Fenster 32 ms, Schwelle 0,5, Mindest-Sprechdauer 250 ms, Mindest-Pause zum Schneiden 700 ms, Abschnitt höchstens 25 s (Whisper verarbeitet 30-s-Fenster; Puffer für Kontext). Alle Werte in `config.toml`, in M0 auf echten Aufnahmen eingestellt.
- Vorfilter: Hochpass 80 Hz (Absauger-Brummen), sonst nichts. Warum so wenig: Aggressive Rauschfilter verschlechtern Whisper oft mehr, als sie helfen. Ob der DJI-eigene Rauschfilter an oder aus besser ist, misst M0.
- **Dominanz:** Für jeden VAD-Abschnitt wird die RMS-Energie beider Kanäle verglichen. Differenz ≥ 6 dB → dominanter Kanal gewinnt, der andere Kanal ist an dieser Stelle Übersprechen und wird verworfen. Differenz < 6 dB und beide Kanäle mit Sprache → `ueberlappend=1`, beide Kanäle werden getrennt transkribiert.
- **Warum Kanal statt Diarisierung als erste Stufe:** Mit zwei Ansteckmikros ist der Pegelunterschied zwischen eigener Stimme und Gegenüber typischerweise groß. Das ist zuverlässiger und billiger als jedes Modell. Diarisierung nimmt Stereo ohnehin nur als Mono-Mix.

### 6.3 Schritt 5: Transkription

**Kandidaten (Entscheidung in M0 auf eigenen Tiroler Aufnahmen):**

| Modell | Lizenz | Laufzeit am Mac | Für | Gegen |
|---|---|---|---|---|
| Whisper large-v3-turbo | MIT | `mlx-whisper`, ausgereift, ca. 2× schneller als whisper.cpp | schnell, Kontext-Prompt, Sprache pro Abschnitt erkannt | schwächer bei starkem Akzent und Dialekt |
| primeline/whisper-large-v3-turbo-german | prüfen (Modellkarte) | nach MLX konvertieren | auf Deutsch nachtrainiert | Dialekt nicht Teil des Trainings; Englisch evtl. schlechter |
| Voxtral Mini (3 B) / Small (24 B) | Apache 2.0 | `mlx-audio` oder `transformers` (MPS), Reife prüfen | in einem deutschen Medizin-Benchmark (Anamnesegespräche, 2026) deutlich bessere Wortfehlerrate als Whisper large-v3, stabiler bei Dialekt | Small braucht 14+ GB und konkurriert mit dem LLM um Speicher; kein `initial_prompt` wie Whisper |

**Warum nicht vorher festlegen:** Der genannte Benchmark (arXiv 2601.19945) misst Hochdeutsch mit einzelnen Dialektsprecher:innen, nicht Tirol. Nur eigene Aufnahmen entscheiden.

**Einstellungen für Whisper (Start):**
- `language`: automatisch je Abschnitt, aber nur `de` oder `en` erlaubt; sonst `de` erzwingen.
- `temperature=0`, Fallback auf 0,2/0,4 nur wenn `compression_ratio > 2.4`.
- `initial_prompt` (≤ 220 Token): Praxisglossar (aktive Vokabular-Bausteine) + letzter Satz des vorherigen Abschnitts **desselben Sprechers**.
- `condition_on_previous_text=False` innerhalb eines Abschnitts. Warum: verhindert, dass sich ein Fehler über viele Abschnitte fortpflanzt.
- Wortzeitstempel an (für Zitate mit Zeitangabe und Nachhören).

**Halluzinationsfilter (Schritt 6), deterministisch:**
- Abschnitt verwerfen, wenn `no_speech_prob > 0,6` und `avg_logprob < -1,0`.
- Abschnitt verwerfen, wenn er nur aus bekannten Whisper-Floskeln besteht („Untertitel im Auftrag des ZDF", „Vielen Dank fürs Zuschauen", …), Liste in `config`.
- Wiederholungen: derselbe Satz ≥ 3× hintereinander → auf einmal kürzen und markieren.
- Verworfene Abschnitte bleiben mit `verworfen_grund` stehen (zählt in `qualitaet`), gehen aber nicht in die Extraktion.

**Echtzeit:** `asr` arbeitet Abschnitte in der Reihenfolge ihres Endes ab, Räume im Round-Robin. Bei Rückstau > 60 s Audio pro Raum: Warnung im Systemstatus. Bei 3 Räumen und einem Modell mit mindestens 10-facher Echtzeit entsteht kein Rückstau; das misst M1.

### 6.4 Schritt 7–8: Sprecher

1. **Kanal** liefert `arzt` (L) bzw. `patient` (R), Belegung pro Raum einstellbar.
2. **Stimmprofil:** Für jeden Abschnitt auf dem Arzt-Kanal wird ein Embedding berechnet und mit den Profilen der Ärzt:innen und (falls eingesprochen) der Assistenz verglichen (Kosinus-Ähnlichkeit). Liegt das beste Profil über der Schwelle und ist es nicht die eingetragene Behandler:in, wird `sprecher` korrigiert (z. B. Assistenz spricht ins Arzt-Mikro). Schwelle in M1 kalibriert.
3. **Diarisierung** (community-1, `exclusive_speaker_diarization`) läuft nur, wenn
   - mehr als 15 % der Arzt-Kanal-Abschnitte keinem Profil sicher zugeordnet werden können, oder
   - auf dem Patienten-Kanal eine Stimme auftaucht, die zu einem Mitarbeitenden-Profil passt (Sender vertauscht).
4. Ergebnis pro Abschnitt: `sprecher`, `sprecher_quelle`, `sprecher_sicherheit`. Unsichere Zuordnungen mit fachlichem Inhalt erzeugen Rückfrage `sprecher_unklar`.

**Warum die Sprecherrolle so wichtig ist:** Ein Befund zählt nur, wenn ihn die Ärztin/der Arzt sagt. Sagt die Patientin „der Sechser ist kaputt", ist das Anlass, kein Befund (Prüfregel V6).

**Assistenz ohne Mikro:** Sie landet leise auf beiden Kanälen. Ohne eigenes Profil wird sie oft als Übersprechen verworfen. Das ist meist unkritisch (Material, Absaugen), außer sie liest Befunde oder Werte vor. M0 zeigt, wie oft das passiert (Q11).

**Lizenz und Offline-Betrieb:** community-1 steht unter CC-BY-4.0 und lässt sich einmalig herunterladen und dann ohne Internet von der Platte laden. Für den Download braucht es ein Hugging-Face-Token, im Betrieb nicht. MPS (Apple-GPU) ist offiziell nicht dokumentiert; wir planen mit CPU.

### 6.5 Schritt 9: Normalisierung

Deterministischer Code, der den Rohtext **nicht ersetzt**, sondern eine zweite Fassung `text_norm` erzeugt (Zitate beziehen sich immer auf den Rohtext).

- Zahlwörter → Ziffern: „sechsunddreißig" → 36, „drei sechs" → 36 (nur in Zahn-Kontext), „Sechser" bleibt „Sechser" (Zahnposition ohne Quadrant).
- **FDI-Parser:** erkennt Muster wie „36", „drei-sechs", „Sechser unten links", „der linke untere Sechser", „unten links der Sechser". Quadranten aus Sicht der Patient:in: oben rechts 1, oben links 2, unten links 3, unten rechts 4; Milchzähne 5–8. Mehrdeutigkeit (nur „der Sechser", Quadrant fehlt) → kein Raten; der Parser liefert alle Kandidaten, und die Prüfung macht daraus eine Rückfrage mit Knöpfen.
- Flächen: „mesial-okklusal", „MO", „M O", „mesial und okklusal" → `["M","O"]`. Erlaubt: M, O/I, D, B/V, L/P (Mapping je nach Zahngruppe; O nur bei Seitenzähnen, I bei Frontzähnen).
- Ergebnis zusätzlich als Annotationen: `[{start_char, end_char, typ:"zahn", kandidaten:["36"]}]`. Das LLM bekommt den normalisierten Text mit Annotationen als Hilfe.

**Warum vor dem LLM:** Zahnnummern sind die häufigste und folgenreichste Fehlerquelle. Ein getesteter Parser ist verlässlicher als ein Modell, und seine Fehler lassen sich mit Testfällen dauerhaft beheben.

### 6.6 Schritt 10: Extraktion

**Startmodell und Kandidaten (Entscheidung in M1):**

| Modell | Art | Lizenz | Speicher 4-bit / 8-bit | Einschätzung |
|---|---|---|---|---|
| Qwen3.6-35B-A3B | MoE, ~3 B aktiv | Apache 2.0 | ~20 / ~37 GB | **Start.** Schnell, weil nur ~3 B Parameter pro Token rechnen; gut unterstützt in MLX und Ollama. |
| Qwen3.8-27B | dicht | Apache 2.0 | ~16 / ~29 GB | vermutlich genauer, aber mehrfach langsamer, weil alle 27 B pro Token rechnen. Vergleich in M1. |
| Qwen4-35B-A3B | MoE, ~3 B aktiv, Checkpoint ~57 B inkl. Einbettungstabelle | Apache 2.0 | ~32 GB+ (4-bit) | erschienen am 3.12.2026, MLX-Unterstützung ab Tag 1, Ollama unklar. Erst testen, wenn Werkzeuge reif sind; Speicher wird knapp. |

Größere Modelle (Qwen3.8-Max-Klasse) passen nicht auf 64 GB und kommen nicht in Frage.

**Einstellungen:** `temperature=0`, Denkmodus aus (Ausgabe kürzer und schneller; in M1 einmal mit Denkmodus vergleichen), strukturierte Ausgabe mit dem JSON-Schema aus `schemas/eintrag.schema.json` (Ollama: Parameter `format`; MLX: Grammatik-Beschränkung über `outlines` oder Prüfen-und-Wiederholen). Maximal 4 000 Ausgabe-Token.

**Prompt-Aufbau:**

```
[A fest, gecacht]   Rolle und Verbote
                    - Du extrahierst nur, was gesagt wurde. Keine Diagnose, keine Empfehlung.
                    - Jedes Feld braucht mindestens einen Beleg {abschnitt, zitat} mit wörtlichem Zitat.
                    - Was unklar ist, gehört in "nicht_zuordenbar", nicht geraten.
                    - Patient:innen-Aussagen sind Anlass/Anamnese, keine Befunde.
                    FDI-Regeln, Flächenkürzel
                    Praxis-Glossar (aktive Vokabular-Bausteine)
                    Stilbeispiele (aktive, pseudonymisierte Bausteine, max. 3)
                    JSON-Schema (Kurzform)
[B variabel]        Metadaten: Behandler-Kürzel, Raum, Dauer (keine Namen)
                    Transkript: eine Zeile pro Abschnitt
                    [a-0012 | 04:31 | ARZT] die Füllung auf dem Sechser unten links ist undicht  {zahn: 36}
```

- Ein 30-min-Gespräch ergibt geschätzt 3 000–5 000 Wörter, also 6 000–9 000 Token. Mit Teil A (3 000–5 000 Token) bleiben wir unter 15 000 Token. Das passt in **einen** Durchlauf; kein Zerstückeln nötig.
- Teil A ändert sich nur, wenn ein Baustein freigegeben wird. Der Prompt-Cache (Ollama hält ihn automatisch für den gleichen Präfix; bei `mlx_lm` explizit gespeichert) spart die Vorverarbeitung dieses Teils.
- **Keine Patientennamen im Prompt.** Das Modell braucht sie nicht, und so landen sie auch nicht versehentlich in einem Entwurf.

**Ablauf im Code:**
1. Prompt bauen → `llm` aufrufen (Timeout 180 s).
2. Antwort gegen JSON-Schema validieren. Ungültig → einmal mit Fehlermeldung als Zusatz wiederholen → noch einmal ungültig → Entwurf leer, Rückfrage `extraktion_fehlgeschlagen`, Alarm im Systemstatus.
3. Ergebnis an Prüfung (Abschnitt 7).

**Live-Vorschau:** im Pilot aus (Rev. 2, F6). Technisch vorbereitet: derselbe Job mit Teiltranskript, Priorität 3, höchstens alle 3 Minuten.

### 6.7 JSON-Schema des Eintrags

Gegenüber Rev. 2 erweitert um Anamnese-Änderungen und Materialien; Leistungen stehen weiterhin **nicht** im Modell-Schema.

```json
{
  "schema_version": "1.0",
  "anlass":      { "text": "...", "belege": [ { "abschnitt": "a-0007", "zitat": "..." } ] },
  "anamnese_aenderungen": [
    { "text": "neues Medikament: [Platzhalter]", "belege": [ ... ] }
  ],
  "befunde": [
    { "zahn_fdi": "36", "flaechen": ["M","O"], "beschreibung": "Füllung undicht", "belege": [ ... ] }
  ],
  "therapie": [
    { "typ": "fuellung", "zahn_fdi": "36", "flaechen": ["M","O"],
      "material": "Komposit",
      "anaesthesie": { "art": "Leitung", "praeparat": "[Platzhalter]", "menge": null },
      "belege": [ ... ] }
  ],
  "aufklaerung": [
    { "thema": "Risiken Füllung", "inhalt": "...", "patient_reaktion": "einverstanden", "belege": [ ... ] }
  ],
  "folgetermin": { "wann": "in 2 Wochen", "zweck": "Kontrolle", "belege": [ ... ] },
  "nicht_zuordenbar": [ { "abschnitt": "a-0022", "zitat": "...", "grund": "Zahn unklar" } ]
}
```

- `therapie.typ` ist eine feste Liste (`fuellung`, `extraktion`, `wurzelbehandlung`, `pzr`, `abdruck`, `krone_praep`, `kontrolle`, `roentgen`, `anaesthesie`, `sonstiges`, …), mit der Praxis in M4 abgestimmt. Warum: Die Regel-Engine braucht feste Werte, kein Freitext.
- `zahn_fdi` ist per Schema auf gültige Muster beschränkt (`^[1-4][1-8]$|^[5-8][1-5]$`).
- Es gibt bewusst **kein** Feld für Diagnosevorschlag, Empfehlung, Prognose oder Risiko-Einschätzung. Was das Schema nicht kennt, kann das Modell nicht liefern.

**Schema 1.1 (6.12.2026, Wunsch Alex: mehr aus jeder Aufnahme).** Drei Erweiterungen, alle mit Zitatpflicht und deterministisch geprüft (V15–V18 in 7.1). Gültig ist `server/chairside/schemas/eintrag.schema.json`.

```json
{
  "schema_version": "1.1",
  "kurzfassung": { "text": "2–3 Sätze, in 5 Sekunden lesbar", "belege": [ ... ] },
  "aufklaerung": [
    { "thema": "...", "inhalt": "ein Satz, worum es ging",
      "risiken":      [ { "text": "...", "belege": [ ... ] } ],
      "alternativen": [ { "text": "...", "belege": [ ... ] } ],
      "kosten":       [ { "text": "Krone etwa [Betrag] Euro", "belege": [ ... ] } ],
      "fragen":       [ { "frage": "...", "antwort": "... oder null", "belege": [ ... ] } ],
      "zustimmung":   { "ergebnis": "zugestimmt | abgelehnt | bedenkzeit", "belege": [ ... ] },
      "belege": [ ... ] }
  ],
  "aufgaben": [
    { "art": "termin | kostenvoranschlag | labor | rezept | ueberweisung | rueckruf | sonstiges",
      "text": "Auftrag in Kurzform", "frist": "wörtlich wie gesagt, z. B. in drei Wochen", "belege": [ ... ] }
  ]
}
```

- **Kurzfassung** steht oben im Eintrag und im Kartei-Text. Nach der Freigabe wird sie (mit dem Stammdaten-Schlüssel) für den **nächsten Termin** aufgehoben: Tagesplan und Akte zeigen „Letztes Mal" für Ärzt:innen und Assistenz, nicht für die Verwaltung.
- **Aufklärungsprotokoll** ersetzt `patient_reaktion` (1.0). Eine Zustimmung wird nie aus einem Freitext geraten: Alte 1.0-Entwürfe werden beim Lesen angehoben, `patient_reaktion` bleibt als Satz im Inhalt, `zustimmung` ist `null`.
- **Aufgaben** werden erst bei der **Freigabe** zu Aufträgen in der Zentrale (Tabelle `aufgabe`). Vorher sind sie Teil des Entwurfs und werden mit ihm geprüft und signiert. Für `termin` rechnet `fristen.py` aus der gesagten Frist einen Zeitraum aus („in drei, vier Wochen" → Tag + 21 bis + 28); unklare Fristen ergeben keinen Vorschlag statt eines geratenen. Die Assistenz sieht Art, Text, Frist, Vorschlag, Patient:in und Behandler:in, **keine Zitate**.

---

## 7. Prüfung, Rückfragen, Regel-Engine

### 7.1 Prüfregeln (deterministisch, nach der Extraktion)

| Nr. | Regel | Bei Verstoß | Warum |
|---|---|---|---|
| V1 | Jedes Feld hat ≥ 1 Beleg | Feld entfernen, Rückfrage `beleg_fehlt` | Zitatpflicht |
| V2 | Zitat steht im genannten Abschnitt (± 1 Nachbar): Ähnlichkeit ≥ 90 nach `rapidfuzz.partial_ratio` auf normalisiertem Text, Zitat ≥ 3 Wörter | Beleg verwerfen; ohne gültigen Beleg → V1 | Modell erfindet Zitate gelegentlich |
| V3 | **Belegdeckung:** inhaltstragende Wörter des Feldtexts (ohne Stoppwörter, mit Synonymliste) kommen zu ≥ 60 % in den Zitaten vor | Rückfrage `formulierung_pruefen` mit Zitat | fängt hinzugedichtete Aussagen |
| V4 | `zahn_fdi` gültig und im Zitat bzw. dessen Annotation als Kandidat vorhanden | Rückfrage `zahn_unklar` mit Kandidaten als Knöpfe | Zahnnummern sind kritisch |
| V5 | Flächen passen zur Zahngruppe (z. B. kein O an Frontzahn) | Rückfrage `flaeche_unklar` | |
| V6 | Befund und Therapie haben mindestens einen Beleg mit `sprecher=arzt` | Rückfrage `nur_patient_aussage` | Patient:innen-Aussagen sind keine Befunde |
| V7 | Widerspruch: gleicher Therapietyp mit unterschiedlichen Zähnen aus demselben Zitat, oder Extraktion an Zahn mit Füllung im selben Eintrag | Rückfrage `widerspruch` | |
| V8 | Pflichtangaben laut Praxis-Einstellung (z. B. Aufklärung bei `extraktion`, Anästhesie-Präparat bei Anästhesie) | Rückfrage `pflichtangabe_fehlt` | Praxisregel, nicht Modellwissen |
| V9 | Verbotene Formulierungen ohne wörtlichen Beleg: „empfohlen", „sollte", „indiziert", „wahrscheinlich", „Verdacht auf", „Prognose", … | Feld entfernen, Rückfrage `formulierung_pruefen` | MDR: keine Diagnose- oder Therapievorschläge |
| V10 | Belegter Abschnitt hat niedrige ASR-Sicherheit (`avg_logprob < -0,8`) und das Feld enthält Zahn, Material oder Präparat | Rückfrage `asr_unsicher` mit Nachhör-Knopf | Dialekt |
| V11 | Sprecher des Belegs unsicher (`sprecher_sicherheit < Schwelle`) bei Befund/Therapie | Rückfrage `sprecher_unklar` | |
| V12 | Einträge in `nicht_zuordenbar` | je eine Rückfrage `nicht_zuordenbar` | nichts still verlieren |
| V13 | Abschnitte mit Fachbegriffen (Glossar-Treffer, Zahnannotation), die in keinem Beleg vorkommen | Rückfrage `moeglicherweise_vergessen` (höchstens 3) | fängt Auslassungen |
| V14 | Leerer Entwurf bei Aufnahme > 2 min mit Arzt-Sprache | Rückfrage `extraktion_fehlgeschlagen` | |
| V15 | **Kurzfassung:** höchstens 3 Sätze / 400 Zeichen; ihre inhaltstragenden Wörter stehen zu ≥ 80 % im übrigen, geprüften Eintrag (Feldtexte und Zitate); jede Zahl und Zahnnummer kommt dort vor; ohne andere Felder wird sie entfernt | Rückfrage `kurzfassung_pruefen` | Zusammenfassen darf nichts Neues hinzufügen und nichts weitertragen, was die Prüfung entfernt hat |
| V16 | **Sprecherrollen:** Risiken und Alternativen mit Beleg der Ärztin/des Arztes, Kosten von Ärzt:in oder Assistenz, Fragen von der Patientin/dem Patienten, Aufgaben nicht nur von der Patientin; Zustimmung nur mit sicherem Beleg der Patientin/des Patienten | Rückfrage `sprecher_unklar` bzw. `nur_patient_aussage`; bei Zustimmung `zustimmung_unklar` mit Knöpfen zugestimmt / abgelehnt / Bedenkzeit | Eine Zustimmung, die die Ärztin gesagt hat, ist keine |
| V17 | **Zahlen:** jede Zahl in Anamnese, Risiko, Alternative, Kosten, Frage, Aufgabe und Folgetermin steht so in einem Zitat (Ziffern und Zahlwörter bis 9999) | Rückfrage `zahl_pruefen` | Ein falscher Betrag oder eine falsche Frist ist ein stiller Fehler, den V3 bei 60 % Deckung durchlässt |
| V18 | Belegter Folgetermin ohne Termin-Aufgabe | Aufgabe `termin` wird abgeleitet (fester Text, Frist und Belege vom Folgetermin), keine Rückfrage | Die Assistenz soll keinen Folgetermin verpassen |

Alle Schwellen stehen in `config.toml` und werden in M1/M2 auf dem Golden Set eingestellt. Jede ausgelöste Regel wird in `qualitaet.pruefregeln_ausgeloest` gezählt. Warum: So sehen wir, welche Regel nervt (zu viele Rückfragen) und welche wirklich Fehler fängt.

### 7.2 Rückfragen

- Typen: `beleg_fehlt`, `formulierung_pruefen`, `zahn_unklar`, `flaeche_unklar`, `nur_patient_aussage`, `widerspruch`, `pflichtangabe_fehlt`, `asr_unsicher`, `sprecher_unklar`, `nicht_zuordenbar`, `moeglicherweise_vergessen`, `extraktion_fehlgeschlagen`; ab Schema 1.1 auch `kurzfassung_pruefen`, `zustimmung_unklar` (Antwort setzt die Entscheidung), `zahl_pruefen`.
- Feldpfade können verschachtelt sein (`aufklaerung[0].kosten[1]`, `aufklaerung[0].zustimmung`). „Nicht dokumentieren" auf einem Thema erledigt die offenen Rückfragen zu seinen Teilen mit.
- Jede Rückfrage hat: kurzen Fragetext aus Vorlage, ≥ 1 Zitat mit Zeitstempel, optional Knöpfe (Kandidaten), Freitext, „Nicht dokumentieren", Nachhören (5 s vor bis 2 s nach dem Zitat).
- Reihenfolge: zuerst Zahn/Therapie, dann Aufklärung, dann Rest. Höchstens 7 Rückfragen auf einmal sichtbar; wenn mehr, Hinweis „Entwurf unsicher, bitte Transkript prüfen". Warum: 15 Rückfragen sind mehr Arbeit als selbst schreiben; dann soll das System das ehrlich sagen.
- Antwort → Feld im Entwurf setzen → neue Entwurfsversion (`erzeugt_von=benutzer`) → Prüfung V4–V9 erneut nur für dieses Feld → Leistungen neu berechnen.

### 7.3 Regel-Engine Leistungen

**Format** (YAML, validiert gegen `schemas/regel.schema.json`; alle Positionen sind Platzhalter):

```yaml
id: R-FUELLUNG-2F
version: 3
beschreibung: Zweiflächige Kompositfüllung
gilt_fuer:
  tarif: privat                       # nur Privatleistungen im Pilot
wenn:
  therapie.typ: fuellung
  therapie.material: [Komposit]
  anzahl(therapie.flaechen): 2
dann:
  - position: POS-0000
    anzahl: 1
    je: zahn
ausschluesse:
  - gleiche_position_gleicher_zahn_gleicher_tag
hinweis_fuer_freigabe: "Füllung {zahn_fdi} {flaechen}"
```

- Ausdrücke sind auf eine kleine, feste Menge Operatoren beschränkt (`gleich`, `in`, `anzahl`, `vorhanden`, `und`, `oder`); kein beliebiger Code in Regeln. Warum: Regeln sollen auch Nicht-Programmierer:innen lesen können, und eine Regel darf das System nicht kompromittieren.
- Auswertung: alle aktiven Regeln gegen jedes `therapie`-Element; Ergebnis mit `regel_id`, `regel_version`, `quelle_pfad`.
- **Testfälle pro Regel** (Eingabe-Entwurf → erwartete Positionen) sind Teil des Regelsatzes. `POST /regeln/test` lässt alle laufen; eine Regel lässt sich nur aktivieren, wenn alle Tests grün sind.
- **Keine Kassenlogik:** keine Limits, Kombinationsverbote der Kasse, Übermittlung. Das macht die Ordinationssoftware (Prinzip; Rev. 2).

### 7.4 Adapter: Kalender lesen, Einträge übergeben

Beide hängen an der noch unbekannten Ordinationssoftware (Q1). Deshalb sind sie Schnittstellen mit mehreren Umsetzungen, und der Rest des Systems kennt nur die Schnittstelle.

```python
class KalenderQuelle(Protocol):
    name: str
    def termine(self, tag: date) -> list[TerminDTO]: ...      # externe_id, patient_extern, raum, behandler, beginn, ende, titel
    def patient(self, externe_id: str) -> PatientDTO | None: ...

class UebergabeZiel(Protocol):
    name: str
    automatisch: bool                                        # False = Mensch bestätigt "eingefügt"
    def uebertrage(self, eintrag: FreigegebenerEintrag) -> UebergabeErgebnis: ...
    def pruefe(self, uebergabe_id: str) -> UebergabeErgebnis: ...   # "ist der Text angekommen?"
```

| Kalender | Wann | Umsetzung |
|---|---|---|
| `manuell` | immer verfügbar, M3 | Termine in der Zentrale anlegen oder morgens einfügen |
| `csv` / `ics` | wenn die Software Tagesliste oder Kalender exportiert | `bridge` liest alle 5 min einen Export-Ordner bzw. eine ICS/CalDAV-Adresse im LAN |
| `hersteller` | wenn es eine Schnittstelle gibt | eigener Adapter nach Doku |

Synchronisation ist idempotent über `(quelle, externe_id)`. Stornierte Termine werden markiert, nicht gelöscht, solange eine Behandlung daran hängt.

| Übergabe | Wann | Umsetzung |
|---|---|---|
| `zwischenablage` | Pilot, immer als Rückfallebene | Mac-App kopiert den Kartei-Text abschnittsweise; Person bestätigt „eingefügt" |
| `windows_helfer` | Ordinationssoftware auf Windows-PCs | Einfügehilfe (`windows/`) fügt den Kartei-Text nach Patientenprüfung per Tastendruck ein; Person bestätigt „eingefügt“, siehe [windows-einfuegehilfe.md](windows-einfuegehilfe.md) |
| `importordner` | wenn die Software Dateien importiert | `bridge` schreibt Datei im verlangten Format, prüft Abholung |
| `hersteller` | wenn es eine Schnittstelle gibt | API-Aufruf, Rückmeldung als Bestätigung |
| `bedienungshilfe` | nur wenn sonst nichts geht | Agent am Raum-Mac setzt Text per Accessibility-API; zerbrechlich, nach jedem Software-Update testen |

Der **Kartei-Text** entsteht aus dem freigegebenen Entwurf über eine Jinja2-Vorlage pro Praxis (Q13). Der Hash in der Freigabe umfasst den Entwurf, nicht den Text; die Vorlage ist versioniert, damit der Text reproduzierbar bleibt.

### 7.5 Lernen nur mit Zustimmung

Unverändert gegenüber Rev. 2: kein Nachtrainieren im Pilot, Lernen heißt Bausteine im Prompt und in den Regeln, jede Änderung braucht eine Freigabe durch eine Ärztin / einen Arzt.

| Baustein | Vorschlag entsteht aus | Wirkt auf |
|---|---|---|
| `vokabular` | Wörtern, die in Freigaben ≥ 3× gleich korrigiert wurden | Whisper-Kontext, LLM-Glossar, Normalisierung |
| `stilbeispiel` | freigegebenen Einträgen, die von Hand umformuliert wurden; pseudonymisiert; nur mit Einwilligung (Q15) | Beispiele im Prompt (max. 3) |
| `regelvorschlag` | Leistungen, die ≥ 3× gleich ergänzt oder gestrichen wurden | Regel-Engine (nur als Entwurf, Tests nötig) |
| `vorlage` | Änderungen am Kartei-Text-Format | Übergabe |

Vorschläge berechnet der `worker` nachts (Priorität 4). Jeder Baustein ist versioniert; jeder Entwurf speichert die Bausteinversionen, mit denen er entstand. Eine Bausteinänderung am Prompt läuft durch dasselbe Eval-Gate wie ein Modellwechsel (12.4).

---

## 8. Auth und Rollen

### 8.1 Grundidee: zwei Faktoren, ohne Tippen mit Handschuhen

- **Faktor 1, Besitz:** Nur gekoppelte Geräte der Praxis kommen überhaupt an die API. Jedes Gerät hat einen Schlüssel in seiner Secure Enclave, der das Gerät nie verlässt.
- **Faktor 2, Person:** PIN (iPad und Mac) oder Touch ID (Mac).
- Warum eine 6-stellige PIN reicht: Sie funktioniert nur zusammen mit einem gekoppelten Gerät im Praxis-LAN, und nach wenigen Fehlversuchen wird gesperrt. Ein Passwort wäre mit Handschuhen am iPad nicht zumutbar.

### 8.2 Geräte koppeln

1. Admin erzeugt in der Zentrale einen Kopplungscode (`POST /geraete/kopplungscode`, 10 min gültig, einmalig) und wählt Raum oder Zentrale.
2. Die Zentrale zeigt einen **QR-Code** mit Server-Adresse, Kopplungscode und **Fingerabdruck der Praxis-CA**.
3. Das iPad/der Mac scannt, erzeugt ein P-256-Schlüsselpaar in der Secure Enclave (`CryptoKit.SecureEnclave.P256.Signing`), vertraut ab jetzt nur Server-Zertifikaten dieser CA (Pinning in der App) und sendet den Public Key.
4. Server legt `geraet` an, Audit `geraet_gekoppelt`.

**Warum Pinning statt Konfigurationsprofil:** Unsere Apps sind die einzigen Clients. Ein installiertes Stammzertifikat würde dem ganzen iPad die Praxis-CA vertrauen lassen und braucht Schritte in den iOS-Einstellungen, die in der Praxis niemand machen will. Gepinnt vertraut nur Chairside der CA.

Gerät verloren → Admin widerruft es (`POST /geraete/{id}/widerrufen`), alle Sitzungen enden sofort.

### 8.3 Anmeldung am iPad (PIN)

1. App holt `challenge`, signiert sie mit dem Geräteschlüssel.
2. Person tippt auf ihr Kürzel (große Kacheln, nur Mitarbeitende) und gibt die 6-stellige PIN ein.
3. Server prüft Gerätesignatur, PIN (Argon2id, `m=64 MiB, t=3, p=1`), Sperre.
4. Sitzung: Token (32 Byte zufällig), in der DB nur als SHA-256. Ablauf: **15 min ohne Aktivität** am iPad, spätestens am Tagesende.
5. **Fehlversuche:** 5 → 5 min gesperrt, 10 → bis Admin entsperrt. Audit jeder Fehlversuch ohne PIN.

**Aufnahme ist unabhängig von der Sitzung.** Läuft die Sitzung während der Behandlung ab, nimmt das iPad weiter auf; nur Ansehen und Freigeben brauchen eine neue Anmeldung. Warum: Eine abreißende Aufnahme wegen Zeitablauf wäre schlimmer als eine kurze Anmeldung danach.

**Schneller Wechsel:** Ärztin und Assistenz teilen ein iPad. „Wechseln" beendet die Sitzung und zeigt die Kacheln, ohne die laufende Aufnahme zu berühren.

### 8.4 Anmeldung am Mac (Touch ID)

1. **Einrichtung pro Person und Mac:** Person meldet sich einmal mit PIN an, die App erzeugt einen zweiten Secure-Enclave-Schlüssel mit Zugriffsschutz `.biometryCurrentSet` und `.privateKeyUsage`. Der Public Key wird als `anmeldeschluessel` registriert.
2. **Anmelden:** Server-Challenge → macOS fragt Touch ID → Signatur → Server prüft gegen `anmeldeschluessel` → Sitzung (60 min ohne Aktivität).
3. `.biometryCurrentSet` bedeutet: Wird an diesem Mac ein neuer Finger hinzugefügt, wird der Schlüssel ungültig und muss neu eingerichtet werden. Warum: Sonst könnte jemand seinen Finger dazu speichern und sich als Ärztin anmelden.
4. **Fallback:** Mac ohne Touch ID (z. B. iMac ohne passende Tastatur) → PIN wie am iPad (Frage Q6).

**Warum kein Passwort in der Zentrale mehr (gegenüber Rev. 2):** Touch ID ist schneller und sicherer; ein Praxis-Passwort landet erfahrungsgemäß auf einem Zettel am Bildschirm.

### 8.5 Freigabe

Die Freigabe ist der rechtlich wichtigste Schritt und bekommt eine eigene, frische Bestätigung, auch wenn die Person schon angemeldet ist.

1. App ruft `POST /behandlungen/{id}/freigabe/challenge` → Server liefert `challenge` und `eintrag_sha256` (Hash über kanonisches JSON von Entwurf + bestätigten Leistungen, RFC 8785).
2. App zeigt den Eintrag so, wie er übergeben wird (Kartei-Text), und den Knopf „Freigeben".
3. **Mac:** Touch ID signiert `"chairside-freigabe|" + behandlung_id + "|" + eintrag_sha256 + "|" + challenge`.
   **iPad:** erneute PIN-Eingabe; der Server bindet Freigabe und PIN-Prüfung an dieselbe Challenge.
4. Server prüft: Rolle `arzt`, `behandler_id` = Person (oder Vertretungsregel, Q7), keine offenen Rückfragen, Entwurf unverändert seit Challenge, Signatur/PIN gültig. Dann `freigabe`-Datensatz, Zustand `freigegeben`, Audit.

**Warum Signatur über den Hash:** Damit ist später nachweisbar, dass genau diese Person genau diesen Inhalt freigegeben hat. Wird danach etwas geändert, passt der Hash nicht mehr.

### 8.6 Rollen und Rechte

| Recht | Ärztin/Arzt | Assistenz | Verwaltung | Admin |
|---|---|---|---|---|
| Tagesplan sehen | ✓ | ✓ | ✓ | – |
| Einwilligung erfassen/widerrufen | ✓ | ✓ | ✓ | – |
| Aufnahme starten/stoppen | ✓ | ✓ | – | – |
| Entwurf, Transkript sehen | ✓ | Entwurf ✓, Transkript Q8 | – | – |
| Audio nachhören | ✓ | – | – | – |
| Rückfragen beantworten | ✓ | Q8 | – | – |
| Entwurf ändern, Leistungen bearbeiten | ✓ | – | – | – |
| **Freigeben** | ✓ eigene (Vertretung Q7) | – | – | – |
| Übergabe bestätigen („eingefügt") | ✓ | ✓ | ✓ | – |
| Aufgaben sehen und abhaken (Schema 1.1, ohne Zitate) | ✓ | ✓ | ✓ (Vorschlag, mit Alex klären) | – |
| Kurzfassung „Letztes Mal" sehen | ✓ | ✓ | – | – |
| Regeln, Lernbausteine freigeben | ✓ | – | – | – |
| Benutzer, Geräte, System, Audit | – | – | – | ✓ |

**Admin sieht keine Inhalte.** Warum: Alex (oder ein IT-Dienstleister) betreut das System, soll aber keine Patientengespräche lesen können. Eine Person kann mehrere Rollen haben; die Ärzt:innen können zusätzlich Admin sein, wenn die Praxis das will (Q9).

---

## 9. Verschlüsselung, Speicherung, Löschung

### 9.1 Schlüsselhierarchie

```
KEK (Hauptschlüssel, 256 Bit)
 ├─ liegt im System-Schlüsselbund des Servers (macOS) bzw. in einer Datei 0400 auf
 │  verschlüsseltem Volume (Linux); Kopie offline auf Papier/USB im Praxistresor
 ├─ verpackt (AES-KW): DEK "stammdaten"  → Patientennamen, Einwilligungsdokumente,
 │                                         Stimmprofile, Lernbausteine
 └─ verpackt (AES-KW): DEK pro Behandlung → Audio, Abschnitte, Entwürfe, Rückfragen
```

- Verschlüsselung: AES-256-GCM, Nonce 96 Bit zufällig, Associated Data = Tabelle + Spalte + Zeilen-ID. Warum Associated Data: Verhindert, dass jemand mit DB-Zugriff verschlüsselte Werte zwischen Zeilen vertauscht.
- KEK-Rotation: jährlich oder bei Verdacht; alle DEKs werden neu verpackt (schnell, nur ein paar tausend Datensätze), Inhalte bleiben unangetastet.

### 9.2 Was wo liegt

| Daten | Ort | Verschlüsselt mit | Gesichert? |
|---|---|---|---|
| Audio | `/data/audio/<behandlung_id>.csa` | DEK Behandlung | **nie** |
| Transkript, Entwurf, Rückfragen | SQLite | DEK Behandlung | ja (nächtlich) |
| Patient:innen-Anzeigename, Einwilligungen | SQLite | DEK stammdaten | ja |
| Stimmprofile | SQLite | DEK stammdaten | ja |
| Audit, Kennzahlen, Jobs | SQLite | nicht (keine Inhalte) | ja |
| Modelle | `/opt/chairside/models` (Prüfsummen) | – | Installationspaket |
| iPad-Puffer | App-Container | Schlüssel im iOS-Schlüsselbund, `AfterFirstUnlockThisDeviceOnly` | nie; gelöscht nach Server-Bestätigung |

### 9.3 Audio-Container

Eine Datei pro Behandlung: Kopf (Format, Behandlungs-ID) + Folge von Datensätzen `[länge | nonce | ciphertext(1 s PCM) | tag]`. Anhängen ist billig, jeder Block ist einzeln lesbar (für Nachhören und asr), und ein abgebrochener Schreibvorgang beschädigt nur den letzten Block.

### 9.4 Löschfristen (Vorschlag, Anwalt prüfen)

| Daten | Frist | Auslöser |
|---|---|---|
| Audio | sofort nach `uebertragen` (Job innerhalb 5 min) | Zustand |
| Audio, wenn nie übergeben | spätestens 7 Tage nach Aufnahme; Warnung an Behandler:in ab Tag 5 | Zeit |
| Audio bei Abbruch oder Widerruf | sofort | Aktion |
| Transkript, Entwurf, Rückfragen | 30 Tage nach `uebertragen` bzw. `abgebrochen` (F19/Q14) | Zeit |
| Behandlung (Metadaten), Freigabe mit Hash und Signatur | wie Dokumentationspflicht (Anwalt; vermutlich viele Jahre) | – |
| Kennzahlen (`qualitaet`) | unbegrenzt, enthält nur Zählungen | – |
| Einwilligungen inkl. Dokument | solange als Nachweis nötig (Anwalt) | – |
| Stimmprofil | bei Widerruf oder Austritt sofort | Aktion |
| Kurzfassung für den nächsten Termin (Schema 1.1) | 400 Tage nach der Behandlung (`frist_kurzfassung_tage`, deckt den Jahres-Recall ab) | Zeit |
| Aufgaben der Assistenz | offen: bis erledigt; erledigt: 30 Tage (`frist_aufgaben_tage`) | Zeit |
| Technische Logs | 30 Tage | Zeit |
| Sicherungen | 14 Tage rollierend | Zeit |

**Löschen konkret:** (1) DEK-Zeile in `schluessel` löschen, (2) verschlüsselte Spalten auf NULL bzw. Zeilen löschen, (3) Audio-Datei löschen, (4) `PRAGMA incremental_vacuum`, (5) Audit `inhalte_geloescht`. Nach Schritt 1 ist alles unlesbar, auch Reste auf der SSD.

**Und die Sicherungen?** Eine Sicherung von gestern enthält den DEK noch. Deshalb laufen Sicherungen nach 14 Tagen ab. Die tatsächliche Höchstdauer für Transkripte ist also **30 + 14 = 44 Tage**. Das muss so in die DSFA. Alternative, falls der Anwalt das nicht will: Schlüsseltabelle nicht sichern; dann gehen bei einem Totalausfall nicht übergebene Entwürfe verloren (vertretbar, weil sie noch nicht verbindlich sind).

**Kontrolle:** Der `worker` erstellt täglich um 02:00 einen Löschbericht: was gelöscht wurde, was überfällig ist. Überfälliges erscheint als rote Warnung in der Zentrale. Ein Test (12.3) prüft, dass nach Ablauf wirklich nichts mehr entschlüsselbar ist.

### 9.5 Widerruf der Einwilligung

`POST /einwilligungen/{id}/widerruf` → (1) laufende Aufnahme dieser Person stoppen, (2) alle nicht freigegebenen Behandlungen abbrechen und Audio sofort löschen, (3) bereits übergebene Einträge bleiben in der Ordinationssoftware (Dokumentationspflicht), Chairside-Kopien nach normaler Frist, (4) künftige Aufnahmen gesperrt. Ob (3) so trägt: Anwalt.

---

## 10. Logging, Audit, Qualitätsmessung

Drei getrennte Ströme mit unterschiedlichem Zweck:

### 10.1 Audit (wer hat was getan)

- Tabelle `audit`, nur anhängen (DB-Trigger verhindern Änderungen).
- `hash = SHA-256(hash_vorher || kanonisches_JSON(zeitpunkt, akteur, geraet_id, aktion, objekt_typ, objekt_id, details))`. Erster Eintrag beginnt mit 64 Nullen.
- **Verankerung:** Der letzte Hash des Tages wird in die Sicherung geschrieben und in der Zentrale angezeigt. `chairside audit pruefen` rechnet die Kette nach. Warum: Wer DB-Zugriff hat, könnte die Kette sonst komplett neu berechnen; der Anker in der externen Sicherung macht das sichtbar.
- **Aktionen:** `anmeldung_ok/fehler`, `geraet_gekoppelt/widerrufen`, `einwilligung_erteilt/widerrufen`, `behandlung_angelegt`, `aufnahme_start/stopp` (mit Dauer), `entwurf_erzeugt` (mit Modell- und Bausteinversionen), `entwurf_geaendert` (Feldpfade, keine Werte), `rueckfrage_beantwortet` (Typ), `audio_nachgehoert`, `freigabe`, `uebergabe_ok/fehler/bestaetigt`, `audio_geloescht`, `inhalte_geloescht`, `regel_aktiviert`, `baustein_entschieden`, `benutzer_*`, `system_update`, `schluessel_rotiert`.
- **Nie im Audit:** Gesprächsinhalte, Namen von Patient:innen, PINs.

### 10.2 Technische Logs (was ist kaputt)

- `structlog` als JSON-Zeilen, `/var/log/chairside/<prozess>.log`, tägliche Rotation, 30 Tage.
- **Allowlist statt Blocklist:** Ein Log-Filter lässt nur bekannte Feldnamen durch (`behandlung_id`, `job_id`, `dauer_ms`, `fehler_code`, `modell`, …). Unbekannte Felder werden durch `"<entfernt>"` ersetzt. Exceptions werden ohne `args` geloggt (nur Typ, Datei, Zeile). Warum: Der häufigste Datenschutzunfall ist ein `log.debug(text)` beim Fehlersuchen.
- Ein Test (12.3) lässt eine Behandlung mit Erkennungswörtern durchlaufen und sucht sie danach in allen Logs.

### 10.3 Qualität (wird es besser?)

Tabelle `qualitaet` (Abschnitt 3), pro Behandlung nach der Freigabe befüllt. Daraus in der Zentrale: Rückfragen pro Behandlung, Anteil unveränderter Entwürfe, Zeit von Stopp bis Entwurf, häufigste Prüfregeln, je Woche und Ärzt:in. **Das ist die Messgröße für „null Nacharbeit".**

### 10.4 Systemstatus

`GET /system/status` liefert: Prozesse lebend, Warteschlange je Priorität, ASR-Rückstau pro Raum, GPU-Speicher, freie Platte, letzte Sicherung und Alter, Zertifikat-Ablauf, überfällige Löschungen, tote Jobs, Modellversionen. Die Mac-App zeigt Warnungen als Banner. Es gibt **keine E-Mail-Benachrichtigung**, solange der Server kein Internet hat (Q10).

---

## 11. Fehlerfälle

| Situation | Erkennung | Verhalten | Sichtbar für |
|---|---|---|---|
| WLAN fällt während Aufnahme aus | WebSocket bricht ab | iPad puffert weiter (Platz für > 8 h), verbindet mit Backoff 1–30 s neu, sendet ab `naechste_seq` | iPad: gelbes „Offline, nimmt weiter auf" |
| iPad-Akku leer / App abgestürzt | keine Blöcke > 60 s | Server markiert Behandlung „unterbrochen"; nach Neustart bietet App „Aufnahme fortsetzen" (neue Blöcke, gleiche Behandlung) | Raum, Zentrale |
| Sender stumm oder vertauscht | Pegel L/R < Schwelle bzw. Stimmprofil auf falschem Kanal | Warnung live; Kanalbelegung für diese Behandlung umschaltbar | iPad |
| DJI-Empfänger liefert Mono | App prüft Kanalzahl beim Start | Aufnahme nicht startbar, Hinweis „Stereo-Modus am Empfänger einstellen" | iPad |
| Server nicht erreichbar beim Start | Verbindungsfehler | Aufnahme trotzdem lokal möglich, wenn Behandlung vorher angelegt wurde; sonst Hinweis | iPad |
| `api` stürzt ab | launchd | Neustart in Sekunden; iPads senden nach | – |
| `asr` stürzt ab | launchd, Job-Lease | Neustart, setzt bei letztem Abschnitt fort | Statusbanner bei > 60 s Rückstau |
| `llm` hängt / zu langsam | Timeout 180 s, Health-Check | 2 Wiederholungen, dann Neustart `llm`, dann Entwurf leer + Rückfrage | Arzt: „Entwurf verzögert" |
| Ungültiges JSON vom Modell | Schema-Validierung | Wiederholung mit Fehlermeldung, dann wie oben | – |
| Speicher voll (GPU) | MLX/Ollama-Fehler | `worker` wartet, `asr` hat Vorrang; Alarm | Admin |
| Platte > 85 % | Status | Alarm; bei > 95 % keine neuen Aufnahmen | Zentrale |
| Stromausfall | – | USV überbrückt; nach Neustart braucht FileVault ggf. ein Passwort am Gerät (9.1, 13.4) | Admin |
| Uhrzeit falsch | NTP nicht erreichbar | Server ist Zeitquelle im LAN; Abweichung der Clients > 2 min → Warnung | Admin |
| Kalender-Sync schlägt fehl | Adapter-Fehler | letzter Stand bleibt, Banner „Tagesplan von 08:12"; Behandlung auch ohne Termin anlegbar | Raum, Zentrale |
| Patient:in nicht im Kalender | – | Suche nach Patient:in, Behandlung ohne Termin | – |
| Falsche Patient:in gewählt | Ärztin merkt es | Vor Freigabe: „Patient:in ändern" (prüft Einwilligung der neuen Person); nach Freigabe: Korrektur in Ordinationssoftware, Chairside-Eintrag als „verworfen" markieren | Arzt |
| Übergabe schlägt fehl | Adapter | 5 Versuche mit Backoff, dann `uebergabe_fehler`; Kopieren als Rückfallebene immer verfügbar; Audio bleibt bis Erfolg oder 7 Tage | Arzt, Zentrale |
| Ärztin gibt tagelang nicht frei | Zeit | Erinnerung ab Tag 1, Warnung Tag 5, Audio-Löschung Tag 7 (Entwurf bleibt) | Arzt |
| Zwei Geräte bearbeiten gleichzeitig | `If-Match` | `409`, App lädt neu und zeigt Änderung | beide |
| Doppelter Freigabe-Tipp | `Idempotency-Key` | zweiter Aufruf liefert dasselbe Ergebnis | – |
| Einwilligung widerrufen während Aufnahme | Ereignis | Aufnahme stoppt sofort, Audio gelöscht | Raum |
| Modell-Update verschlechtert Qualität | Eval-Gate (13.3) | Update wird nicht aktiviert | Admin |
| Audit-Kette gebrochen | nächtliche Prüfung | Alarm, keine automatische Reparatur | Admin |
| Löschung überfällig | Löschbericht | Alarm rot | Admin, Zentrale |

---

## 12. Tests und Evaluierung

**Grundsatz:** Alles Deterministische (Parser, Prüfregeln, Zustände, Krypto, Rechte, Regeln) wird mit klassischen Tests abgesichert. Alles mit Modellen wird mit einem festen **Golden Set** gemessen, nicht mit Unit-Tests. Warum: Modellausgaben schwanken; ein Test „Ausgabe gleich X" wäre ständig rot oder nichtssagend.

### 12.1 Unit-Tests (pytest, hypothesis)

- **FDI-Parser:** Property-Test: für jede gültige FDI-Nummer und jede Sprechweise aus einer Grammatik („sechsunddreißig", „drei sechs", „Sechser unten links", …) liefert der Parser die Nummer als einzigen Kandidaten; für Formen ohne Quadrant immer ≥ 2 Kandidaten, nie eine geratene Nummer.
- **Flächen** je Zahngruppe.
- **Zustandsmaschine:** jeder nicht erlaubte Übergang wirft; jeder erlaubte schreibt genau einen Audit-Eintrag.
- **Krypto:** Ver- und Entschlüsseln; vertauschte Associated Data schlägt fehl; nach DEK-Löschung ist Entschlüsseln unmöglich.
- **Audit-Kette:** Änderung oder Löschung einer Zeile (an den Triggern vorbei) wird von `audit pruefen` erkannt.
- **Prüfregeln V1–V14:** je mindestens ein Fall, der auslöst, und einer, der nicht auslöst.
- **Regel-Engine:** die Testfälle jedes Regelsatzes.
- **Log-Filter:** unbekannte Felder werden entfernt.

### 12.2 Integrationstests

- Kompletter Durchlauf über die echte API mit **Fake-ASR und Fake-LLM** (liefern feste Antworten aus Fixtures): Gerät koppeln → anmelden → Behandlung anlegen → Audio per WebSocket → Stopp → Entwurf → Rückfrage beantworten → Freigabe → Übergabe bestätigen → Audio gelöscht.
- **Rechte-Matrix** als parametrisierter Test: jede Rolle × jeder Endpunkt, erwartet 2xx oder 403 laut Tabelle 8.6. Warum: Rechtefehler fallen sonst erst im Betrieb auf.
- Idempotenz (doppelte Freigabe), gleichzeitige Änderung (`If-Match`), Einwilligung fehlt/widerrufen.
- Audio-Protokoll: Lücken, doppelte Blöcke, falsche CRC, Wiederverbinden mit `naechste_seq`.

### 12.3 Datenschutz-Tests

- **Kanarienwörter:** Fixture-Transkript mit eindeutigen Wörtern; nach dem Durchlauf dürfen sie in keiner Logdatei, keinem Audit-Eintrag und keinem Ereignis vorkommen.
- **Löschung:** Zeit vorspulen (Uhr injizierbar), Löschjob laufen lassen, prüfen: keine DEK, keine Audio-Datei, Entschlüsseln unmöglich, Löschbericht korrekt.
- **Sicherung:** Sicherung erzeugen, Wiederherstellung in leere Instanz, Audit-Kette gültig.

### 12.4 Golden Set und Evaluierung

- **Inhalt:** Rollenspiel-Aufnahmen aus M0/M1 (keine echten Patient:innen), pro Aufnahme: Audio, von Hand korrigiertes Referenztranskript pro Kanal, Referenzeintrag (von der Ärztin / vom Arzt erstellt). Ziel: 20–30 Behandlungen, verschiedene Behandlungsarten, beide Ärzt:innen, mit Lärm.
- **Speicherort:** verschlüsselt auf Alex' Mac und auf dem Server, **nie im Git-Repo, nie in der Cloud**.
- **Metriken** (`uv run python -m eval.run --set golden-v1`):
  - ASR: Wortfehlerrate je Kanal, Zahnnummern-Trefferquote, Fachbegriff-Trefferquote, Laufzeit/Echtzeitfaktor.
  - Sprecher: Anteil richtig zugeordneter Abschnitte.
  - Extraktion: Feld-Precision und -Recall gegen Referenzeintrag (Abgleich über Zahn + Typ), **stille Fehler** (falsches Feld ohne Rückfrage), Rückfragen pro Behandlung, Anteil gültiger Zitate vor der Prüfung (Maß für Halluzination), Zeit bis Entwurf.
  - Leistungen: Übereinstimmung mit Referenzpositionen.
- **Bericht** als Markdown nur mit Zahlen, eingecheckt unter `eval/berichte/` (keine Inhalte). So ist jede Modell- oder Prompt-Änderung im Repo nachvollziehbar.
- **Gate:** Eine Änderung an Modell, Prompt, Schema, Normalisierung oder Prüfregeln wird nur aktiv, wenn die Zahl der stillen Fehler nicht steigt und Precision/Recall um höchstens 1 Prozentpunkt fallen.

**Wichtigste Kennzahl ist „stille Fehler".** Eine Rückfrage kostet die Ärztin 3 Sekunden; ein falscher Zahn, der unbemerkt in die Akte geht, ist ein echtes Problem.

### 12.5 Last- und Ausfalltests (auf dem Server)

- 3 Räume gleichzeitig: 3 × 30 min Rollenspiel-Audio in Echtzeit eingespielt, dazu Extraktionen. Ziel: ASR-Rückstau < 10 s, Entwurf ≤ 90 s nach Stopp, kein Speicherfehler.
- Ausfälle: WLAN weg (Network Link Conditioner am iPad), `kill -9` auf jeden Prozess während einer Aufnahme, volle Platte simuliert, `llm` antwortet nicht. Erwartung laut Tabelle 11.

### 12.6 Apps

- XCTest für Audio-Puffer, Resampling, Protokoll und Wiederverbinden.
- UI-Tests für Freigabe und Rückfragen.
- Manueller Testplan im Raum: mit Handschuhen bedienen, iPad sperren während Aufnahme, Empfänger abziehen, Sender vertauschen.

### 12.7 CI (GitHub Actions)

`ruff`, `mypy --strict` für `chairside/`, `pytest` ohne Modelle, OpenAPI-Diff (bricht bei inkompatibler API-Änderung), Swift-Build des generierten Clients. Modelle und Golden Set laufen **nur lokal**. Warum: Golden-Set-Daten sind Stimmen echter Menschen und gehören nicht auf fremde Rechner.

---

## 13. Betrieb

### 13.1 Hardware und Netz

- **Server (Q3: noch nicht gekauft).** Seit August 2026 gibt es neue Modelle; der Mac mini M4 Pro aus Rev. 2 ist abgelöst. Aktuelle Optionen mit genug Speicher (US-Listenpreise laut Apple-Konfigurator; in Österreich mit USt. höher, vor dem Kauf auf apple.com/at prüfen):

  | Option | Konfiguration | US-Preis | Einschätzung |
  |---|---|---|---|
  | Mac mini M6 | max. 32 GB | – | **zu wenig Speicher** für Sprachmodell + Spracherkennung |
  | Mac mini M5 Pro | 18-Kern-CPU, 20-Kern-GPU, **64 GB**, 1 TB | ca. 3 200 $ | reicht für den Pilot; 2,5-Gbit-Ethernet |
  | **Mac Studio M5 Max** | 18-Kern-CPU, **40-Kern-GPU, 64 GB**, 1 TB | ca. 3 400 $ | **Empfehlung:** doppelt so viele GPU-Kerne und deutlich mehr Speicherbandbreite für ca. 200 $ mehr; das Sprachmodell wird dadurch ungefähr doppelt so schnell (geschätzt; die Geschwindigkeit hängt vor allem an der Bandbreite). 10-Gbit-Ethernet. Speicher lässt sich später nicht aufrüsten |
  | Mac Studio M5 Max 128 GB | wie oben, 128 GB | ca. 5 000 $ | nur wenn später mehrere Praxen oder größere Modelle geplant sind |

  **Warum 64 GB das Minimum sind:** Sprachmodell 20–37 GB, Spracherkennung 3–8 GB, Sprecher 1–2 GB, System 8 GB, Reserve. Mit 48 GB wären wir auf das kleinere, ungenauere 4-bit-Modell festgelegt.

  **Warum erst nach M0 kaufen:** M0 braucht nur Aufnahmen und einen beliebigen Apple-Silicon-Mac für die Spracherkennung. Ob Voxtral Small (14+ GB) statt Whisper nötig wird, ändert den Speicherbedarf; das wissen wir erst nach M0. Spätestens für M1 (echte Geschwindigkeit messen) muss der Server da sein.

  Aufstellung: per Ethernet, feste IP, Name `chairside.local`.
- Kleine USV (Line-Interactive, ca. 600 VA) mit USB-Signal an den Mac (sauberes Herunterfahren).
- 2 externe SSDs für Sicherungen im Wechsel.
- WLAN: Wenn möglich eigene SSID/VLAN für iPads und Server, getrennt vom Gäste-WLAN. Mindestens: Gäste-WLAN darf den Server nicht erreichen (Q10).

### 13.1a Alex' eigene Rechner zum Testen vor dem offiziellen Start

Stand 6.12.: MacBook Pro 14" M5 (Basis) und ein Laptop mit RTX 3080 und 16 GB Arbeitsspeicher. Das MacBook Pro M5 gibt es laut Apple nur mit **mindestens 16 GB** (16, 24 oder 32 GB, Bandbreite 153 GB/s); die vermuteten 8 GB stimmen wahrscheinlich nicht. Nachsehen unter Apple-Menü → „Über diesen Mac". Die Tabelle geht von 16 GB aus.

| Aufgabe | MacBook Pro M5, 16 GB | Laptop RTX 3080, 16 GB RAM | Server (nach M0) |
|---|---|---|---|
| Server-Code, API, Datenbank, Tests, Xcode/Apps | ✓ gut | nur Python-Teil (kein Xcode) | – |
| M0: Spracherkennung vergleichen (Whisper turbo, deutsche Turbo-Variante) | ✓ gut über MLX, ca. 2–3 GB | ✓ gut über `faster-whisper` (CUDA) | ✓ |
| M0: Voxtral Mini (3 B) | ✓ in 4- oder 8-bit | ✓ wenn die Karte 16 GB Grafikspeicher hat; mit 8 GB nur 4-bit | ✓ |
| M0: Voxtral Small (24 B) | ✗ zu groß | ✗ zu groß | ✓ |
| Sprecher (pyannote, Stimmprofil) | ✓ auf CPU | ✓ | ✓ |
| Sprachmodell für die Extraktion in Zielgröße (Qwen-MoE ~35 B, 20+ GB) | ✗ passt nicht | ✗ passt nicht (auch nicht mit Auslagern in 16 GB RAM) | ✓ |
| Kleines Sprachmodell (ca. 4–8 B, 4-bit, 3–5 GB) | ✓ läuft | ✓ läuft | – |
| 3 Räume gleichzeitig, Lasttest | ✗ | ✗ | ✓ |

**Was das für den Ablauf heißt:**
- **M0 geht komplett auf den eigenen Rechnern** (außer Voxtral Small). Das ist der wichtigste Test, und dafür muss nichts gekauft werden.
- **M1 lässt sich vorbereiten, aber nicht abschließen.** Mit einem kleinen Qwen-Modell (4–8 B) können wir den ganzen Code bauen: Prompt, Schema, Normalisierung, Prüfregeln V1–V14, Eval-Harness. Die **Qualität** der Extraktion sagt ein kleines Modell aber nicht voraus; es macht deutlich mehr Fehler als das Zielmodell. Die Abnahme von M1 (stille Fehler, Rückfragen, Laufzeit) braucht den Server. Deshalb bleibt es dabei: Server direkt nach M0 kaufen.
- Der Laptop mit RTX 3080 ist nützlich, um den Linux/NVIDIA-Pfad (`faster-whisper`) offen zu halten und ASR-Vergleiche parallel laufen zu lassen. Als Server taugt er nicht (zu wenig Speicher, Laptop im Dauerbetrieb).
- **Keine Cloud als Ersatz**, auch nicht für Tests: Rollenspiel-Aufnahmen sind Stimmen echter Mitarbeitender.

### 13.2 Installation

`ops/install.sh` (idempotent):
1. Dienstbenutzer `_chairside`, Verzeichnisse `/opt/chairside/{releases,models}`, `/data/{db,audio}`, `/var/log/chairside`.
2. `uv sync --frozen` aus mitgeliefertem Wheel-Cache (offline).
3. Modelle aus dem Paket kopieren, SHA-256 gegen Manifest prüfen.
4. Praxis-CA (ECDSA P-256, 10 Jahre) und Server-Zertifikat (SAN: IP und `chairside.local`, 2 Jahre) erzeugen. CA-Schlüssel danach offline (USB im Tresor).
5. KEK erzeugen, in den System-Schlüsselbund; Papierkopie drucken.
6. `launchd`-Daemons für `api`, `asr`, `worker`, `llm`, `bridge`.
7. Firewall (`pf`): eingehend nur 8443 aus dem Praxisnetz; ausgehend gesperrt bis auf NTP und das Wartungsfenster.
8. `pmset`: nie schlafen, nach Stromausfall automatisch starten; GPU-Speichergrenze setzen.
9. Admin-Konto und erste Kopplung der Zentrale.

### 13.3 Updates

- Offline-Paket: Code, Wheels, ggf. Modelle, Manifest mit SHA-256, signiert mit Alex' Release-Schlüssel.
- Einspielen: `chairside update pfad/zum/paket` → Signatur prüfen → in neues `releases/<version>` entpacken → Sicherung → Migrationen → bei Modell-/Prompt-Änderung Eval-Gate → Symlink umstellen → Dienste neu starten. Rückfall: Symlink zurück und Sicherung einspielen.
- Nur außerhalb der Ordinationszeiten; der Server verweigert Updates, solange eine Aufnahme läuft.

### 13.4 FileVault und Neustart (ehrlich)

FileVault verschlüsselt die Platte, aber nach einem **ungeplanten** Neustart (Stromausfall länger als die USV) wartet der Mac auf ein Passwort am Gerät. Bis jemand es eingibt, ist Chairside aus; die Praxis arbeitet ohne weiter. Geplante Neustarts (Updates) laufen mit `fdesetup authrestart` ohne Eingabe. Empfehlung: FileVault an, USV, und eine Person in der Praxis kennt das Passwort (Q16). Ohne FileVault wären Daten bei Diebstahl des ausgeschalteten Geräts nur noch durch die Feldverschlüsselung geschützt, deren Hauptschlüssel dann ungeschützt auf derselben Platte läge.

### 13.5 Sicherung

Nächtlich 01:30: SQLite Online-Backup → verschlüsselt mit eigenem Sicherungsschlüssel (`age`) → externe SSD; 14 Tage rollierend; Audit-Anker dazu. Audio nie. Monatlich automatischer Wiederherstellungstest in eine Wegwerf-Instanz, Ergebnis im Systemstatus. Warum testen: Eine Sicherung, die nie wiederhergestellt wurde, ist eine Hoffnung.

### 13.6 Fernwartung

Alex sitzt in Wien, der Server in Tirol und hat kein Internet. Optionen:

| Option | Wie | Für | Gegen |
|---|---|---|---|
| a) nur vor Ort | Updates per USB durch Praxis oder bei Besuch | kein Netzzugang von außen | langsam; Fehlersuche schwer |
| b) **Tunnel auf Knopfdruck** (Empfehlung) | WireGuard ausgehend zu einem Endpunkt von Alex, nur wenn in der Zentrale „Wartung erlauben" für z. B. 2 h aktiv ist; Admin-Rolle ohne Inhaltsrechte; jede Sitzung im Audit | Praxis behält Kontrolle; Fehler schnell behebbar | ein ausgehender Dienst mehr; braucht Internet am Server für dieses Fenster |
| c) dauerhafter Tunnel (z. B. Tailscale) | immer verbunden | bequem | dauerhaft offene Verbindung nach außen; widerspricht „alles lokal" |

Wichtig: Wer aus der Ferne wartet, ist datenschutzrechtlich wahrscheinlich **Auftragsverarbeiter** der Praxis; das braucht einen Vertrag (AVV). Anwalt (Q5, Q9).

---

## 14. Meilensteine

Aufwand in Wochen ist grob geschätzt. **Annahme nach Alex' Antwort (Q4: „viele Stunden"): ca. 30–40 Stunden pro Woche**, Code großteils von Claude, Alex testet, baut am Mac und ist für M0 und M5 vor Ort. Was sich durch mehr Zeit nicht beschleunigen lässt: Termine in der Praxis (M0, M5), App-Verteilung über das Apple-Developer-Konto und Gate R.

| # | Inhalt | Ergebnis | Abnahmekriterium (Vorschlag) | Aufwand |
|---|---|---|---|---|
| **M0 Messen** | 1 Tag in der Praxis: 15–20 Rollenspiel-Behandlungen mit DJI Mic 2 (interne Aufnahme der Sender und über iPad), Lärm echt, Ärzt:innen mit echtem Dialekt, Alex oder Personal als Patient:in. Danach ASR-Kandidaten vergleichen, DJI-Rauschfilter an/aus, Referenztranskripte erstellen | Entscheidung ASR-Modell und Aufnahmeweg; Golden Set v1 | Arzt-Kanal Wortfehlerrate ≤ 15 %, Zahnnummern ≥ 95 % richtig oder als Rückfrage erkannt; sonst Plan B (Nachtrainieren, Diktat-Gewohnheit) besprechen | 1 Tag vor Ort + 1 Woche |
| **M1 Pipeline-Prototyp** | Kommandozeile am Mac: `chairside verarbeite aufnahme.wav` → Transkript, Entwurf, Rückfragen, Leistungen (Platzhalterregeln); Eval-Harness; LLM-Kandidaten vergleichen; Ressourcen messen | Qualität messbar; Prompt, Schema, Prüfregeln stabil | stille Fehler ≤ 2 % der Felder; Median ≤ 3 Rückfragen pro Behandlung; Entwurf ≤ 90 s nach Ende auf dem Server | 2 Wochen |
| **M2 Server-Gerüst** | DB + Migrationen, Krypto, Auth (Kopplung, PIN), Rollen, Audit, Jobs, Zustände, Löschung, Systemstatus, REST ohne Audio | lauffähiger Dienst auf dem Server | alle Tests aus 12.1–12.3 grün; Rechte-Matrix vollständig | 2–3 Wochen |
| **M3 Aufnahme live** | iPad-App: Anmeldung, Tagesplan (manueller Kalender), Aufnahme mit Puffer und Pegelanzeige; `asr`-Prozess; WebSocket-Protokoll | Rollenspiel-Behandlung erzeugt Live-Transkript | 3 Räume parallel ohne Rückstau; WLAN-Ausfall 2 min ohne Datenverlust; `kill -9` ohne Datenverlust | 2–3 Wochen |
| **M4 Freigabe-Durchlauf** | Entwurf, Rückfragen, Nachhören, Freigabe (PIN, Touch ID), Kartei-Text, Kopieren, Übergabe bestätigen; Mac-App Grundgerüst | vollständiger Durchlauf mit Rollenspiel | Ärzt:innen geben 10 Rollenspiel-Behandlungen frei; Zeit vom Stopp bis Freigabe im Median ≤ 2 min | 2–3 Wochen |
| **Gate R** | **Rechtliche Freigabe:** DSFA, Einwilligungstext, Zweckbestimmung (MDR), Info zu KI (AI Act), AVV falls Fernwartung | Erlaubnis für echte Patientendaten | schriftlich vom Anwalt / von der Datenschutzberatung | parallel ab sofort |
| **M5 Pilot Raum 1** | 4 Wochen echter Betrieb in einem Raum, eine Ärztin / ein Arzt; Kalender-Adapter je nach Software | echte Kennzahlen | Ärzt:in will weitermachen; stille Fehler ≤ 1 % laut Stichprobe | 4 Wochen Betrieb |
| **M6 Leistungen** | Regelsatz für die 10 häufigsten Behandlungen mit der Praxis, Regel-Tests, Freigabe-UI für Leistungen | Leistungsvorschläge | ≥ 90 % der Positionen ohne Korrektur | 2–3 Wochen + Praxiszeit |
| **M7 Alle Räume + Lernen** | Rollout 2–3 Räume, beide Ärzt:innen; Vokabular- und Stilbausteine mit Freigabe | Normalbetrieb | Rückfragen pro Behandlung sinken über 4 Wochen | 2–3 Wochen |
| **M8 Übergabe automatisch** | Hersteller-Schnittstelle, Importordner oder Desktop-Agent | kein Kopieren mehr | abhängig von Software | offen |

**Technisch pilotbereit (Ende M4) in etwa 2,5–3 Monaten**, wenn M0 gut ausgeht. **Ob der Pilot dann starten kann, entscheidet Gate R, nicht der Code.**

**Zum Anwalt „als Letztes" (Q5):** Für den Code stimmt das, für den Zeitplan nicht. Ohne DSFA, geprüften Einwilligungstext und Zweckbestimmung dürfen keine echten Patient:innen aufgenommen werden, auch nicht „nur zum Testen". Eine Prüfung durch Anwalt oder Datenschutzberatung dauert erfahrungsgemäß einige Wochen (Schätzung). Wer erst nach M4 anfängt, wartet dann mit fertiger Software. Vorschlag:
- **Bis M0:** nichts beauftragen, aber eine Kanzlei bzw. Datenschutzberatung aussuchen.
- **Während M2:** beauftragen. Dann gibt es diesen Plan, ein Datenflussdiagramm und einen Entwurf des Einwilligungstexts; die Prüfung geht schneller und kostet weniger.
- **Vor M0:** nur eine kurze schriftliche Einwilligung der Mitarbeitenden, die bei den Rollenspielen sprechen (Vorlage liefern wir). Rollenspiele ohne echte Patient:innen brauchen kein Gate R.

**Zeitplan bei Start Mitte Dezember (Vorschlag):**

| Zeitraum | Was |
|---|---|
| bis Weihnachten | M0 vorbereiten: Aufnahme-Ablauf, Rollenspiel-Drehbücher, Mitarbeiter-Einwilligung; Apple-Developer-Konto anlegen |
| erste Jännerhälfte | M0-Tag in der Praxis, danach Auswertung; Server kaufen |
| Mitte Jänner bis Anfang Februar | M1 Pipeline-Prototyp |
| Februar | M2 Server-Gerüst; Anwalt / Datenschutzberatung beauftragen |
| Ende Februar bis Mitte März | M3 Aufnahme live |
| Mitte März bis Anfang April | M4 Freigabe-Durchlauf |
| ab April | M5 Pilot, sobald Gate R durch ist |

**Was wir in M0 und M1 bewusst nicht bauen:** keine Apps, keine Datenbank, keine Auth. Warum: Wenn die Erkennung nicht reicht, wäre all das umsonst.

---

## 15. Recht und Regulatorik: technische Umsetzung

> Anwalt prüfen. Hier steht nur, was die Technik beiträgt.

| Anforderung | Technische Maßnahme |
|---|---|
| DSGVO Art. 9 (Gesundheitsdaten) | nur lokal, Feldverschlüsselung, Rollen, Admin ohne Inhalte, Löschfristen, Audit |
| Einwilligung zur Aufnahme | Aufnahme technisch gesperrt ohne gültige Einwilligung; Textversionen; Widerruf mit sofortiger Löschung |
| Biometrie (Stimmprofile) | nur Mitarbeitende, eigene Einwilligung, verschlüsselt, löschbar; Patient:innen nie |
| DSFA | Abschnitte 2, 3, 9, 10 dieses Plans plus Datenflussdiagramm als Grundlage; schreiben muss sie die Praxis mit Beratung |
| Fernwartung | Tunnel nur auf Knopfdruck, Admin ohne Inhaltsrechte, Audit; AVV prüfen |
| MDR | Zweckbestimmung „Dokumentationshilfe"; Schema ohne Empfehlungsfelder; Prüfregel V9; keine Auswertung über Patient:innen hinweg |
| AI Act Transparenz | Patient:innen werden vorab informiert (Einwilligungstext); im Entwurf ist sichtbar, was vom Modell stammt und was Menschen geändert haben (`erzeugt_von`) |
| Dokumentationspflicht | verbindlich in der Ordinationssoftware; Chairside-Freigabe mit Hash und Signatur als Nachweis der Prüfung |
| Kassenabrechnung | nicht nachgebaut; nur Positionsvorschläge, Pilot nur privat |

---

## 16. Was schwierig bleibt

1. **Dialekt.** Weiterhin das größte Risiko. M0 entscheidet. Plan B in dieser Reihenfolge: anderes ASR-Modell (Voxtral), kurze Zusammenfassungs-Gewohnheit der Ärzt:innen am Ende („Zusammenfassung: sechsunddreißig MO Komposit"), Nachtrainieren auf Tiroler Aufnahmen (braucht eigene Rechtsgrundlage und 10+ Stunden korrigierte Daten).
2. **Gate R.** Ohne Anwalt keine echten Patientendaten. Das sollte sofort angestoßen werden, weil es Wochen dauert.
3. **Übergabe.** Hängt an der unbekannten Ordinationssoftware. Kopieren funktioniert immer, ist aber Nacharbeit.
4. **Fernbetreuung aus Wien.** Ohne Tunnel ist jede Störung ein Anruf oder eine Reise.
5. **Assistenz ohne Mikro.** Wird wahrscheinlich als Übersprechen verworfen. Ob das schadet, zeigt M0.
6. **Ein Rechner.** Fällt er aus, ist Chairside aus. Vertretbar, weil die Praxis ohne Chairside weiterarbeitet.
7. **Neue Modelle erscheinen monatlich.** Die Schnittstellen und das Eval-Gate machen einen Wechsel billig; der Reflex „neuestes Modell nehmen" ohne Messung ist trotzdem zu vermeiden.

---

## 17. Offene Fragen, priorisiert

**Priorität 1: blockiert den nächsten Schritt (M0/M1) oder Gate R**

| Nr. | Frage | Warum sie den Plan ändert |
|---|---|---|
| **Q1** | *Alex 6.12.: weiß er nicht.* Bitte den Onkel oder die Assistenz am Praxisrechner unter „Hilfe/Über …" nachsehen lassen, oder auf einer Rechnung bzw. dem Wartungsvertrag. Welche Ordinationssoftware läuft in der Praxis (Name, Version, auf welchen Rechnern)? Ein Blick in „Über …" reicht. Gibt es einen Kontakt beim Hersteller? (alt F10) | Bestimmt Kalender-Adapter und Übergabe komplett, und ob Einwilligungen dort oder in Chairside liegen. **Folge:** Bis zur Antwort bauen wir Kalender manuell (Adapter `manuell`) und Übergabe per Kopieren; beides braucht es ohnehin als Rückfallebene, es geht also keine Arbeit verloren. Spätestens für M4 sollten wir es wissen. |
| **Q2** | *Alex 6.12.: tendenziell möglich.* Nächster Schritt: Termin festlegen (Vorschlag erste Jännerhälfte, ein Nachmittag ohne Patient:innen). Sind beide Ärzt:innen bereit, an einem halben bis ganzen Tag 15–20 gespielte Behandlungen im echten Raum aufzunehmen (Alex oder Personal als Patient:in)? Wann? | Ohne diese Aufnahmen gibt es kein M0 und kein Golden Set; echte Patient:innen dürfen wir vor Gate R nicht aufnehmen. |
| ~~Q3~~ | *Alex 6.12.:* Server noch nicht gekauft → Empfehlung in 13.1, Kauf nach M0. Eigene Rechner: MacBook Pro M5 (Basis, laut Apple mind. 16 GB) und Laptop mit RTX 3080 / 16 GB RAM → 13.1a. | M0 geht auf den eigenen Rechnern; M1 braucht für die Abnahme den Server. |
| **Q4** | *Alex 6.12.: viele Stunden* → Zeitplan in Abschnitt 14 auf 30–40 h/Woche umgestellt. **Noch offen:** Gibt es einen Wunschtermin für den Pilotstart? | Ein fester Termin würde zeigen, ob Gate R früher angestoßen werden muss. |
| **Q5** | *Alex 6.12.: Anwalt kommt als Letztes* → Gegenvorschlag in Abschnitt 14: aussuchen bis M0, beauftragen während M2. Wann wird ein Anwalt / eine Datenschutzberatung beauftragt, und wer zahlt? Dürfen wir Rollenspiel-Aufnahmen von Mitarbeitenden für Tests nutzen (Einwilligung der Mitarbeitenden)? (alt F18) | Gate R ist der wahrscheinlichste Engpass. Auch Rollenspiele sind Stimmaufnahmen echter Menschen. |

**Priorität 2: ändert Design oder Umfang**

| Nr. | Frage | Warum sie den Plan ändert |
|---|---|---|
| **Q6** | Haben die Macs in den Behandlungsräumen Touch ID (Magic Keyboard mit Touch ID)? Wenn nicht: dürfen wir solche Tastaturen anschaffen? | Ohne Touch ID bleibt am Mac nur die PIN; die Freigabe-Signatur (8.5) wird dann serverseitig statt per Secure Enclave nachgewiesen. |
| **Q7** | Darf eine Ärztin die Behandlung des Kollegen freigeben (Urlaub, Krankheit)? Wenn ja: immer, oder nur mit ausdrücklicher Vertretungsfreigabe? (alt F7) | Rechteprüfung bei der Freigabe; und was mit Audio passiert, wenn jemand eine Woche weg ist (7-Tage-Grenze). |
| **Q8** | Darf die Assistenz Rückfragen beantworten (z. B. Material, Folgetermin) und das Transkript sehen? | Rechte-Matrix 8.6; weniger Arbeit für die Ärzt:innen, aber mehr Leute mit Einblick. |
| **Q9** | Wer ist Admin: Alex, ein IT-Dienstleister, jemand in der Praxis? Soll Alex aus Wien warten können (Tunnel auf Knopfdruck, 13.6)? | Bestimmt Fernwartung, AVV und ob der Server zeitweise ins Internet darf. |
| **Q10** | Wer betreut Netzwerk und WLAN? Gibt es ein Gäste-WLAN, und lässt sich ein eigenes Netz (VLAN/SSID) für Chairside einrichten? Wie gut ist das WLAN in den Räumen? (alt F3, F15) | Sicherheit (13.1) und ob der iPad-Puffer oft gebraucht wird. |
| **Q11** | Wäre ein drittes Mikro für die Assistenz denkbar, falls M0 zeigt, dass wichtige Aussagen von ihr verloren gehen? | DJI Mic 2 liefert nur 2 Kanäle; ein drittes Mikro heißt anderes Audio-Setup und neue Kanallogik. |
| **Q12** | Wer holt die Einwilligung ein (Rezeption beim Erstbesuch, Assistenz im Raum)? Unterschrift auf dem iPad oder auf Papier? | Wo die Einwilligungs-Funktion gebaut wird (Zentrale oder Raum) und ob wir Unterschriften speichern. |
| **Q13** | Wie sieht ein typischer Karteieintrag des Onkels heute aus? Ein anonymisiertes oder erfundenes Beispiel reicht. | Daraus entsteht die Vorlage für den Kartei-Text und die Stilregeln; sonst raten wir das Format. |

**Priorität 3: kann bis M4–M7 warten**

| Nr. | Frage | Warum sie den Plan ändert |
|---|---|---|
| **Q14** | Sind 30 Tage Aufbewahrung für Transkripte nach Übergabe in Ordnung (effektiv bis 44 Tage wegen Sicherungen)? (alt F19) | Löschfristen 9.4, DSFA. |
| **Q15** | Sollen freigegebene, pseudonymisierte Einträge als Stilbeispiele genutzt werden dürfen? (alt F20) | Eigene Einwilligung, Lernbausteine 7.5. |
| **Q16** | Wer in der Praxis kann nach einem Stromausfall das FileVault-Passwort am Server eingeben? Gibt es eine USV? | Betrieb 13.4. |
| **Q17** | Wer erstellt mit uns den Regelsatz für Leistungen, und welche 10 Behandlungen sind am häufigsten? (alt F12) | M6. |
| **Q18** | Folgetermin: nur im Eintrag notieren, oder soll Chairside ihn später in den Kalender der Ordinationssoftware schreiben? | Schreibzugriff auf den Kalender ist deutlich heikler als Lesen. Vorschlag: nur notieren. |
| **Q19** | Englischsprachige Patient:innen: Eintrag immer auf Deutsch, Zitate im englischen Original? | Prompt und Prüfregel V2/V3 (Zitat in anderer Sprache als Feldtext). |
| **Q20** | Soll Chairside Röntgen- oder Fotobefunde kennen (z. B. „auf dem Röntgen sieht man…")? | Bisher nur Gesprochenes; Bilder wären eine eigene Pipeline und regulatorisch heikler. Vorschlag: nein. |

---

## Quellen zu den Modellangaben (Stand Dezember 2026)

- Whisper large-v3-turbo für MLX: https://huggingface.co/mlx-community/whisper-large-v3-turbo
- mlx_whisper vs. whisper.cpp: https://notes.billmill.org/dev_blog/2026/01/updated_my_mlx_whisper_vs._whisper.cpp_benchmark.html
- Deutsch nachtrainierte Turbo-Variante: https://huggingface.co/primeline/whisper-large-v3-turbo-german
- ASR-Benchmark deutsche Anamnesegespräche (Voxtral vs. Whisper): https://arxiv.org/html/2601.19945v1
- pyannote speaker-diarization-community-1 (CC-BY-4.0, offline): https://huggingface.co/pyannote/speaker-diarization-community-1
- Qwen3.8-27B (Apache 2.0): https://www.eweek.com/news/alibaba-qwen3-8-27b-license-apac-china/
- Qwen4-35B-A3B (3.12.2026, Apache 2.0): https://rits.shanghai.nyu.edu/ai/qwen4-35b-a3b-open-weights-day-one-support/
- Qwen3.6-35B-A3B: https://rits.shanghai.nyu.edu/ai/qwen3-6-35b-a3b-alibaba-open-sources-a-frontier-class-agentic-coder/
- Ollama strukturierte Ausgabe: https://docs.ollama.com/capabilities/structured-outputs
- DJI Mic 2 FAQ (Stereo-Modus, interne Aufnahme): https://dji.com/mic-2/faq
- Mac mini und Mac Studio 2026, Konfigurationen und Preise: https://daringfireball.net/2026/08/configurations_and_pricing_for_new_mac_minis_and_mac_studios und https://macrumors.com/2026/08/25/mac-studio-mac-mini-tidbits
- MacBook Pro 14" M5, technische Daten: https://support.apple.com/125405
