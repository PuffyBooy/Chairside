-- Live-Aufnahme (Plan 5.3, 6.3, 11). Abweichungen vom Plan-Schema, weil der Plan diese Zustände
-- nur beschreibt, nicht als Spalten anlegt.

-- Aufnahme läuft unabhängig von der Sitzung (Plan 8.3): eigenes Token für das iPad, das die
-- Behandlung angelegt hat. Nur der SHA-256 liegt in der DB.
ALTER TABLE behandlung ADD COLUMN aufnahme_token_hash TEXT;
ALTER TABLE behandlung ADD COLUMN aufnahme_geraet_id TEXT REFERENCES geraet(id);
-- Kanalbelegung dieser Behandlung, falls Sender vertauscht sind (Plan 11). NULL = wie der Raum.
ALTER TABLE behandlung ADD COLUMN kanal_belegung TEXT;
-- Stand der Live-Transkription: bis zu diesem Sample (16 kHz) ist alles transkribiert
ALTER TABLE behandlung ADD COLUMN asr_bis_sample INTEGER NOT NULL DEFAULT 0;
ALTER TABLE behandlung ADD COLUMN asr_fertig INTEGER NOT NULL DEFAULT 0;
ALTER TABLE behandlung ADD COLUMN letzter_block_am TEXT;
ALTER TABLE behandlung ADD COLUMN unterbrochen_seit TEXT;
-- Anzahl Blöcke, die beim Stopp fehlten und als Stille gezählt wurden
ALTER TABLE behandlung ADD COLUMN fehlende_bloecke INTEGER NOT NULL DEFAULT 0;
-- Letzter Fehler der Live-Transkription (nur Fehlerart, kein Inhalt), NULL = in Ordnung.
-- Damit Zentrale und iPad sehen, dass eine Behandlung hängt (z. B. Modell fehlt).
ALTER TABLE behandlung ADD COLUMN asr_fehler TEXT;
ALTER TABLE behandlung ADD COLUMN asr_fehlversuche INTEGER NOT NULL DEFAULT 0;
