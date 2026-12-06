-- Chairside Schema v1, nach Backend-Plan Abschnitt 3 (Rev. 3.1).
-- Abweichungen vom Plan sind mit "Abweichung:" markiert.
-- Spalten mit _enc sind mit AES-256-GCM verschlüsselt (chairside/krypto.py).

-- ── Stammdaten ──────────────────────────────────────────────────────────
CREATE TABLE praxis (
  id            TEXT PRIMARY KEY,
  name          TEXT NOT NULL,
  einstellungen TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE benutzer (
  id               TEXT PRIMARY KEY,
  anzeigename      TEXT NOT NULL,
  kuerzel          TEXT NOT NULL UNIQUE,
  rollen           TEXT NOT NULL,                  -- JSON-Array: arzt|assistenz|verwaltung|admin
  pin_hash         TEXT,                           -- Argon2id
  pin_fehlversuche INTEGER NOT NULL DEFAULT 0,
  gesperrt_bis     TEXT,                           -- 'dauerhaft' = bis Admin entsperrt
  aktiv            INTEGER NOT NULL DEFAULT 1,
  erstellt_am      TEXT NOT NULL
);

CREATE TABLE stimmprofil (
  id               TEXT PRIMARY KEY,
  benutzer_id      TEXT NOT NULL REFERENCES benutzer(id),
  embedding_enc    BLOB NOT NULL,
  modell           TEXT NOT NULL,
  einwilligung_am  TEXT NOT NULL,
  erstellt_am      TEXT NOT NULL
);

CREATE TABLE raum (
  id             TEXT PRIMARY KEY,
  name           TEXT NOT NULL UNIQUE,
  kanal_belegung TEXT NOT NULL DEFAULT '{"L":"arzt","R":"patient"}'
);

CREATE TABLE geraet (
  id              TEXT PRIMARY KEY,
  typ             TEXT NOT NULL CHECK (typ IN ('ipad','mac')),
  raum_id         TEXT REFERENCES raum(id),
  name            TEXT NOT NULL,
  public_key      BLOB NOT NULL,                   -- P-256, DER (SubjectPublicKeyInfo)
  gekoppelt_am    TEXT NOT NULL,
  zuletzt_gesehen TEXT,
  widerrufen_am   TEXT
);

-- Abweichung: eigene Tabelle für Einmal-Kopplungscodes (Plan 8.2 nennt sie nur)
CREATE TABLE kopplungscode (
  code_hash     TEXT PRIMARY KEY,                  -- SHA-256 des Codes
  typ           TEXT NOT NULL CHECK (typ IN ('ipad','mac')),
  raum_id       TEXT REFERENCES raum(id),
  name          TEXT NOT NULL,
  erstellt_von  TEXT NOT NULL,
  laeuft_ab     TEXT NOT NULL,
  verwendet_am  TEXT
);

CREATE TABLE anmeldeschluessel (
  id            TEXT PRIMARY KEY,
  benutzer_id   TEXT NOT NULL REFERENCES benutzer(id),
  geraet_id     TEXT NOT NULL REFERENCES geraet(id),
  public_key    BLOB NOT NULL,
  erstellt_am   TEXT NOT NULL,
  widerrufen_am TEXT,
  UNIQUE (benutzer_id, geraet_id)
);

-- Abweichung: Server-Nonces für Anmeldung und Freigabe (60 s, einmalig)
CREATE TABLE challenge (
  wert          TEXT PRIMARY KEY,
  geraet_id     TEXT,
  zweck         TEXT NOT NULL,                     -- anmelden | freigabe:<behandlung_id>
  laeuft_ab     TEXT NOT NULL,
  verwendet_am  TEXT
);

CREATE TABLE sitzung (
  id            TEXT PRIMARY KEY,                  -- SHA-256 des Tokens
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
  externe_id       TEXT NOT NULL UNIQUE,
  anzeigename_enc  BLOB NOT NULL,
  geburtsjahr_enc  BLOB,
  sprache          TEXT NOT NULL DEFAULT 'de',
  erstellt_am      TEXT NOT NULL
);

CREATE TABLE einwilligungstext (
  version       TEXT PRIMARY KEY,
  text_sha256   TEXT NOT NULL,
  gueltig_ab    TEXT NOT NULL,
  wesentlich_geaendert INTEGER NOT NULL DEFAULT 0
);
-- Platzhalter, bis der Anwalt den echten Text liefert (Gate R)
INSERT INTO einwilligungstext VALUES ('PLATZHALTER-v0', '0000000000000000000000000000000000000000000000000000000000000000', '2026-12-01T00:00:00.000Z', 0);

CREATE TABLE einwilligung (
  id              TEXT PRIMARY KEY,
  patient_id      TEXT NOT NULL REFERENCES patient(id),
  textversion     TEXT NOT NULL REFERENCES einwilligungstext(version),
  umfang          TEXT NOT NULL,
  form            TEXT NOT NULL CHECK (form IN ('ipad_unterschrift','papier_scan','ordinationssoftware')),
  dokument_enc    BLOB,
  eingeholt_von   TEXT NOT NULL REFERENCES benutzer(id),
  eingeholt_am    TEXT NOT NULL,
  widerrufen_am   TEXT,
  widerruf_erfasst_von TEXT REFERENCES benutzer(id)
);
CREATE INDEX einwilligung_patient ON einwilligung(patient_id) WHERE widerrufen_am IS NULL;

-- ── Termine und Behandlungen ────────────────────────────────────────────
CREATE TABLE termin (
  id            TEXT PRIMARY KEY,
  externe_id    TEXT,
  quelle        TEXT NOT NULL,
  patient_id    TEXT REFERENCES patient(id),
  raum_id       TEXT REFERENCES raum(id),
  behandler_id  TEXT REFERENCES benutzer(id),
  beginn        TEXT NOT NULL,
  ende          TEXT NOT NULL,
  titel_enc     BLOB,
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
  status           TEXT NOT NULL,
  status_seit      TEXT NOT NULL,
  aufnahme_start   TEXT,
  aufnahme_ende    TEXT,
  dauer_ms         INTEGER,
  modellversionen  TEXT NOT NULL DEFAULT '{}',
  bausteinversionen TEXT NOT NULL DEFAULT '{}',
  pruef_hinweis    TEXT,                           -- Abweichung: fester Text, z. B. "Entwurf unsicher"
  abbruch_grund    TEXT,
  audio_geloescht_am   TEXT,                       -- Abweichung: macht die Audio-Löschung prüfbar
  inhalte_geloescht_am TEXT,
  erstellt_am      TEXT NOT NULL,
  version          INTEGER NOT NULL DEFAULT 1
);
CREATE INDEX behandlung_status ON behandlung(status, status_seit);

CREATE TABLE schluessel (
  id            TEXT PRIMARY KEY,
  dek_wrapped   BLOB NOT NULL,
  kek_version   INTEGER NOT NULL,
  erstellt_am   TEXT NOT NULL
);

-- ── Audio und Transkript ────────────────────────────────────────────────
CREATE TABLE audio_block (
  behandlung_id TEXT NOT NULL REFERENCES behandlung(id),
  seq           INTEGER NOT NULL,
  start_sample  INTEGER NOT NULL,
  samples       INTEGER NOT NULL,
  datei_offset  INTEGER NOT NULL,
  empfangen_am  TEXT NOT NULL,
  PRIMARY KEY (behandlung_id, seq)
);

CREATE TABLE abschnitt (
  id               TEXT PRIMARY KEY,
  behandlung_id    TEXT NOT NULL REFERENCES behandlung(id),
  nr               INTEGER NOT NULL,
  kanal            TEXT NOT NULL,                  -- Abweichung: auch '-' (Transkript-Eingabe)
  start_ms         INTEGER NOT NULL,
  ende_ms          INTEGER NOT NULL,
  sprecher         TEXT NOT NULL,
  sprecher_quelle  TEXT NOT NULL,
  sprecher_sicherheit REAL NOT NULL,
  sprache          TEXT NOT NULL,
  text_enc         BLOB,
  text_norm_enc    BLOB,                           -- JSON {text_norm, annotationen}
  asr_logprob      REAL,
  no_speech_prob   REAL,
  ueberlappend     INTEGER NOT NULL DEFAULT 0,
  verworfen_grund  TEXT,
  UNIQUE (behandlung_id, nr)
);

-- ── Entwurf, Rückfragen, Leistungen, Freigabe ───────────────────────────
CREATE TABLE entwurf (
  id             TEXT PRIMARY KEY,
  behandlung_id  TEXT NOT NULL REFERENCES behandlung(id),
  version        INTEGER NOT NULL,
  inhalt_enc     BLOB,
  inhalt_sha256  TEXT NOT NULL,
  erzeugt_von    TEXT NOT NULL,
  aenderung_enc  BLOB,
  erzeugt_am     TEXT NOT NULL,
  UNIQUE (behandlung_id, version)
);

CREATE TABLE rueckfrage (
  id             TEXT PRIMARY KEY,
  behandlung_id  TEXT NOT NULL REFERENCES behandlung(id),
  entwurf_version INTEGER NOT NULL,
  nr             INTEGER NOT NULL,                 -- Abweichung: Reihenfolge laut Plan 7.2
  typ            TEXT NOT NULL,
  regel          TEXT NOT NULL DEFAULT '',         -- Abweichung: auslösende Prüfregel (V1–V14)
  feld_pfad      TEXT NOT NULL,
  frage_enc      BLOB,
  zitate_enc     BLOB,
  vorschlaege_enc BLOB,
  antwort_enc    BLOB,
  antwort_art    TEXT CHECK (antwort_art IN ('vorschlag','freitext','nicht_dokumentieren','bestaetigt')),
  beantwortet_von TEXT REFERENCES benutzer(id),
  beantwortet_am TEXT
);
CREATE INDEX rueckfrage_offen ON rueckfrage(behandlung_id) WHERE beantwortet_am IS NULL;

-- Abweichung: kein Fremdschlüssel auf regel(id, version), solange der Regelsatz aus YAML kommt (M6)
CREATE TABLE leistung_vorschlag (
  id             TEXT PRIMARY KEY,
  behandlung_id  TEXT NOT NULL REFERENCES behandlung(id),
  entwurf_version INTEGER NOT NULL,
  position       TEXT NOT NULL,
  anzahl         INTEGER NOT NULL CHECK (anzahl > 0),
  zahn_fdi       TEXT,
  regel_id       TEXT,
  regel_version  INTEGER,
  quelle_pfad    TEXT,
  status         TEXT NOT NULL CHECK (status IN ('vorgeschlagen','bestaetigt','gestrichen','manuell'))
);

CREATE TABLE freigabe (
  id              TEXT PRIMARY KEY,
  behandlung_id   TEXT NOT NULL UNIQUE REFERENCES behandlung(id),
  entwurf_version INTEGER NOT NULL,
  eintrag_sha256  TEXT NOT NULL,
  benutzer_id     TEXT NOT NULL REFERENCES benutzer(id),
  geraet_id       TEXT NOT NULL REFERENCES geraet(id),
  methode         TEXT NOT NULL CHECK (methode IN ('touchid','pin')),
  challenge       TEXT NOT NULL,
  signatur        BLOB,
  zeitpunkt       TEXT NOT NULL
);

CREATE TABLE uebergabe (
  id             TEXT PRIMARY KEY,
  behandlung_id  TEXT NOT NULL REFERENCES behandlung(id),
  adapter        TEXT NOT NULL,
  status         TEXT NOT NULL CHECK (status IN ('wartet','laeuft','ok','fehler','manuell_bestaetigt')),
  versuche       INTEGER NOT NULL DEFAULT 0,
  meldung        TEXT,
  bestaetigt_von TEXT REFERENCES benutzer(id),
  aktualisiert_am TEXT NOT NULL
);

-- ── Regeln und Lernbausteine (ab M6/M7 genutzt) ─────────────────────────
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
  inhalt_enc     BLOB NOT NULL,
  herkunft       TEXT NOT NULL,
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
  prioritaet    INTEGER NOT NULL,
  nutzlast      TEXT NOT NULL,
  status        TEXT NOT NULL CHECK (status IN ('neu','laeuft','ok','fehler','tot')),
  versuche      INTEGER NOT NULL DEFAULT 0,
  max_versuche  INTEGER NOT NULL DEFAULT 5,
  nicht_vor     TEXT NOT NULL,
  lease_bis     TEXT,
  lease_von     TEXT,
  fehler        TEXT,
  erstellt_am   TEXT NOT NULL,
  eindeutig     TEXT UNIQUE
);
CREATE INDEX job_bereit ON job(prozess, status, prioritaet, nicht_vor);

CREATE TABLE ereignis (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  ziel        TEXT NOT NULL,
  typ         TEXT NOT NULL,
  nutzlast    TEXT NOT NULL,
  erstellt_am TEXT NOT NULL
);

-- Abweichung: gespeicherte Antworten für Idempotency-Key (Plan 5.1)
CREATE TABLE idempotenz (
  schluessel    TEXT NOT NULL,
  benutzer_id   TEXT NOT NULL,
  pfad          TEXT NOT NULL,
  status_code   INTEGER NOT NULL,
  antwort       TEXT NOT NULL,                     -- nur IDs und Status, keine Inhalte
  erstellt_am   TEXT NOT NULL,
  PRIMARY KEY (schluessel, benutzer_id)
);

CREATE TABLE audit (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  zeitpunkt   TEXT NOT NULL,
  akteur      TEXT NOT NULL,
  geraet_id   TEXT,
  aktion      TEXT NOT NULL,
  objekt_typ  TEXT NOT NULL,
  objekt_id   TEXT NOT NULL,
  details     TEXT NOT NULL,
  hash_vorher TEXT NOT NULL,
  hash        TEXT NOT NULL UNIQUE
);
CREATE TRIGGER audit_kein_update BEFORE UPDATE ON audit BEGIN SELECT RAISE(ABORT,'audit ist append-only'); END;
CREATE TRIGGER audit_kein_delete BEFORE DELETE ON audit BEGIN SELECT RAISE(ABORT,'audit ist append-only'); END;

CREATE TABLE qualitaet (
  behandlung_id      TEXT PRIMARY KEY REFERENCES behandlung(id),
  abschnitte         INTEGER, abschnitte_verworfen INTEGER,
  sprecher_unsicher  INTEGER,
  rueckfragen        INTEGER, rueckfragen_nicht_dok INTEGER,
  felder_geaendert   INTEGER,
  leistungen_ergaenzt INTEGER, leistungen_gestrichen INTEGER,
  zeit_stopp_bis_entwurf_s REAL,
  zeit_entwurf_bis_freigabe_s REAL,
  pruefregeln_ausgeloest TEXT
);
