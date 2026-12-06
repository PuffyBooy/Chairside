-- Schema 1.1 des Eintrags: Kurzfassung und Aufgaben für die Assistenz. Abweichung vom Plan-Schema.
-- Beide Tabellen entstehen erst bei der FREIGABE aus dem freigegebenen Entwurf; vorher ist alles nur
-- Teil des Entwurfs und wird mit ihm geprüft.
--
-- Verschlüsselt mit dem Stammdaten-Schlüssel, nicht mit dem Schlüssel der Behandlung: Die Inhalte
-- einer Behandlung werden 30 Tage nach der Übergabe vernichtet, die Kurzfassung soll aber beim
-- nächsten Termin (oft Monate später) noch lesbar sein, und offene Aufgaben sollen nicht verschwinden.
-- Eigene Fristen: frist_kurzfassung_tage und frist_aufgaben_tage (Anwalt prüfen).

CREATE TABLE kurzfassung (
  behandlung_id  TEXT PRIMARY KEY REFERENCES behandlung(id),
  patient_id     TEXT NOT NULL REFERENCES patient(id),
  behandler_id   TEXT NOT NULL REFERENCES benutzer(id),
  datum          TEXT NOT NULL,                    -- Tag der Behandlung (YYYY-MM-DD)
  text_enc       BLOB NOT NULL,
  erstellt_am    TEXT NOT NULL
);
CREATE INDEX kurzfassung_patient ON kurzfassung(patient_id, datum);

CREATE TABLE aufgabe (
  id             TEXT PRIMARY KEY,
  behandlung_id  TEXT NOT NULL REFERENCES behandlung(id),
  patient_id     TEXT NOT NULL REFERENCES patient(id),
  behandler_id   TEXT NOT NULL REFERENCES benutzer(id),
  nr             INTEGER NOT NULL,                 -- Reihenfolge im Eintrag
  art            TEXT NOT NULL CHECK (art IN ('termin','kostenvoranschlag','labor','rezept',
                                              'ueberweisung','rueckruf','sonstiges')),
  text_enc       BLOB NOT NULL,
  frist_enc      BLOB,                             -- wörtlich wie gesagt, z. B. "in drei Wochen"
  termin_von     TEXT,                             -- Vorschlag aus der Frist (fristen.py), nur Datum
  termin_bis     TEXT,
  status         TEXT NOT NULL DEFAULT 'offen' CHECK (status IN ('offen','erledigt')),
  erledigt_von   TEXT REFERENCES benutzer(id),
  erledigt_am    TEXT,
  erstellt_am    TEXT NOT NULL,
  UNIQUE (behandlung_id, nr)
);
CREATE INDEX aufgabe_status ON aufgabe(status, termin_von);
