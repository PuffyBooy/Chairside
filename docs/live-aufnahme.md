# Live-Aufnahme (Server-Seite)

Stand: 6. Dezember 2026. Baut auf Phase 2 auf ([phase2-start.md](phase2-start.md)). Plan: Abschnitte 5.3, 6.3, 8.3, 11, 12.2 in [backend-plan.md](backend-plan.md).

## Was drin ist

- **Live-Audio per WebSocket** `/ws/aufnahme/{behandlung_id}`: Das iPad schickt jede Sekunde einen Block (16 kHz, 2 Kanäle, 16 Bit). Jeder Block hat eine laufende Nummer und eine Prüfsumme, der Server bestätigt (`ack`), die App löscht einen Block erst nach der Bestätigung aus ihrem Puffer.
- **WLAN-Abbruch ohne Verlust**: Nach dem Wiederverbinden sagt der Server, ab welcher Nummer er weitermacht und welche Blöcke fehlen. Doppelte Blöcke werden ignoriert, kaputte (falsche Prüfsumme) gemeldet und nachgefordert. Beim Stopp meldet der Server fehlende Blöcke, die App schickt sie nach.
- **Aufnahme ohne Sitzung** (Plan 8.3): Beim Anlegen der Behandlung bekommt das iPad ein eigenes Aufnahme-Token. Läuft die PIN-Sitzung ab, nimmt das iPad trotzdem weiter auf. Das Token gilt nur für diese Behandlung und endet mit dem Stopp.
- **Transkription während der Aufnahme**: Abgeschlossene Redeabschnitte werden schon während der Behandlung transkribiert. Nach dem Stopp ist nur noch der Rest dran, der Entwurf kommt also schneller. Läuft im Server mit (`[server] asr_eingebaut = true`) oder als eigener Prozess `chairside server asr`. Ein Neustart mitten drin macht ohne doppelte Abschnitte weiter.
- **Pegel**: Der Server schickt pro Kanal den Pegel (dBFS), Übersteuerung und „beide Kanäle gleich“ (Hinweis, dass ein Sender fehlt oder falsch steckt). Damit kann die iPad-App die Mikros anzeigen.
- **Unterbrechung und Notstopp**: Kommt 60 s kein Block, steht die Behandlung auf „unterbrochen“ (Zentrale sieht das). Nach 45 min ohne Block stoppt der Server von selbst (im Audit mit Grund).
- **Sender vertauscht**: `PUT /behandlungen/{id}/kanaele` dreht die Zuordnung Ärzt:in/Patient:in um, auch für schon transkribierte Abschnitte.
- **Nachhören** (nur Ärzt:in): `GET /behandlungen/{id}/abschnitte/{abschnitt}/audio` liefert den Abschnitt als WAV (5 s davor, 2 s danach). Steht im Audit. Nach der Übergabe ist das Audio gelöscht.
- **Spracherkennung hängt**: Fehlt das Modell oder stürzt es ab, steht die Fehlerart (kein Inhalt) im Status (`asr_fehler`), Raum und Ärzt:in bekommen nach 3 Versuchen ein Ereignis, der Server versucht es mit wachsender Pause (bis 60 s) weiter.
- **Datei-Upload** läuft jetzt über denselben Weg (Datei wird in Blöcke zerlegt).
- **REST-Stopp** `POST /behandlungen/{id}/stopp`, falls die App den WebSocket nicht mehr erreicht.

Das Blockformat steht oben in `server/chairside/live.py`, der Rest im API-Vertrag `schemas/openapi.json`.

**Nicht drin:** die iPad-App selbst (wartet auf die Designrichtung), Sprechererkennung mit Stimmprofil (pyannote, M3), Lasttest mit 3 Räumen.

## Ausprobieren am Mac

```bash
cd ~/Entwicklung/Chairside/server
git switch test && git pull     # bzw. den Branch des Pull Requests
uv sync --extra mac --extra silero
uv run pytest -q tests/test_live.py           # 16 Tests, ohne Modelle
uv run chairside server vorfuehrung --wav PFAD/zur/aufnahme.wav --echtes-modell
```

Mit `--wav` streamt die Vorführung deine Aufnahme (z. B. ein Rollenspiel aus `../daten/`) wie das iPad über den WebSocket, zeigt Fortschritt und Pegel und macht dann mit Entwurf, Rückfragen und Freigabe weiter. Spracherkennung ist die aus `chairside.toml` (`[asr]`). Ohne `--echtes-modell` kommt die feste Beispielantwort, die passt nicht zu deiner Aufnahme.

Gegen den laufenden Server (zweites Terminal, Server wie in Phase 2 gestartet):

```bash
uv run chairside server vorfuehrung --url https://localhost:8443 --code KOPPLUNGSCODE --kuerzel ADMIN --wav PFAD/zur/aufnahme.wav
```

Die Datei wird so schnell wie möglich geschickt, nicht in Echtzeit. Die Aufnahme bleibt im Datenordner (verschlüsselt) und wird nach der Übergabe gelöscht. **Nur Rollenspiele, keine echten Patient:innen.**

Neue Einstellungen in `[server]` (Standardwerte passen): `ack_intervall_s`, `pegel_intervall_s`, `unterbrochen_nach_s` (60), `auto_stopp_nach_min` (45), `max_aufnahme_min` (180), `asr_rand_s` (1,5 s Sicherheitsabstand zum offenen Ende), `asr_takt_s`, `asr_eingebaut`.

## Was ungetestet ist

- **Noch nie mit echter Spracherkennung über den Live-Weg.** Die Tests laufen mit einer Fake-Spracherkennung. Einmal lief ein echter TLS-Server mit echtem WebSocket (Python-Bibliothek `websockets`): Blöcke kamen an, wurden bestätigt, Stopp ging. Die Spracherkennung hat dort gefehlt (Cloud-Umgebung ohne Modell), deshalb gab es den neuen Fehlerstatus gleich im echten Lauf zu sehen.
- **Ob die Abschnitte live gut geschnitten werden**, hängt an der Sprechpausen-Erkennung (VAD) mit echter Sprache und Dialekt. Mit kurzen Pausen und Übersprechen bleibt ein Abschnitt länger offen, bis eine echte Pause kommt. Das ist Absicht (lieber später als mitten im Satz schneiden), muss aber am Aufnahmetag geprüft werden: Wie viel Rückstau bleibt nach dem Stopp?
- **Gegen eine echte iPad-App (URLSessionWebSocketTask)** noch nicht geprüft. Das Format ist bewusst einfach (fester 24-Byte-Kopf, Little Endian).
- Lasttest (3 Räume gleichzeitig) und Ausfalltests (Strom weg am Server, Plan 12.5) brauchen den Server.
