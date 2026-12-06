-- Einstellungen pro Person (Apps, Etappe 2). Abweichung vom Plan-Schema.
-- Im Behandlungsraum steht entweder ein iPad oder ein iMac. Jede Ärztin / jeder Arzt legt einmal fest,
-- was nach dem Stopp der Aufnahme passiert:
--   'sofort'  = gleich am Gerät im Raum Rückfragen beantworten und freigeben
--   'spaeter' = speichern, später in der Zentrale (Mac) prüfen und freigeben
ALTER TABLE benutzer ADD COLUMN nach_aufnahme TEXT NOT NULL DEFAULT 'sofort'
  CHECK (nach_aufnahme IN ('sofort', 'spaeter'));
