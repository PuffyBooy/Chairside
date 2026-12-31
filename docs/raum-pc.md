# Raum-PC: Chairside im Browser (Windows)

Stand: 31. Dezember 2026. Für Behandlungsräume ohne iPad und Mac: Aufnehmen, Prüfen und Freigeben auf dem Windows-PC, auf dem auch die Ordinationssoftware läuft. Es wird kein Programm installiert, der Praxisserver liefert die Seite unter `/raum/` selbst aus.

> **Noch nicht geprüft:** echter Windows-PC, echter DJI-Empfänger, Leiste über Softdent. Durchgespielt ist alles in Chromium unter Linux mit einem simulierten Mikrofon, auch mit unterbrochener Verbindung.

## So läuft eine Behandlung

1. **Anmelden:** Person anklicken, PIN eintippen.
2. **Aufnahme starten:** Der aktuelle Termin ist schon ausgewählt. Knopf klicken oder **Leertaste eine Sekunde halten**.
3. Es öffnet sich eine **schmale Leiste**, die über der Ordinationssoftware liegen bleibt: Zeit, Pegel beider Sender, Pause, Beenden. Man arbeitet normal in Softdent weiter.
4. **Beenden** in der Leiste. Im großen Fenster entsteht der Eintrag.
5. **Prüfen:** Rückfragen kommen einzeln, mit Zitat und Antwortknöpfen. Texte lassen sich ändern.
6. **Mit PIN freigeben**, dann **Kopieren** und in der Kartei mit Strg+V einfügen.
7. **Eingefügt** bestätigen (geht auch in der Leiste). Erst dann löscht der Server das Audio.

## Was der Browser kann und was nicht

| Frage | Antwort |
|---|---|
| Start/Stopp per Taste, während Softdent vorne ist? | **Nein.** Eine Webseite bekommt Tasten nur, wenn ihr Fenster aktiv ist. Dafür gibt es die Leiste: ein Klick. Eine Taste, die überall wirkt, bräuchte ein kleines Windows-Programm oder eine Browser-Erweiterung. |
| Warum die Leertaste halten? | Beim Abwischen der Schutzfolie werden Tasten gedrückt. Kurzes Antippen tut deshalb nichts. |
| Leiste immer im Vordergrund? | Ja, in **Edge und Chrome** (ab Version 116). Der Browser setzt sie nach rechts unten, man kann sie verschieben. In Firefox und Safari ist das nicht geprüft. |
| Mikrofon über `http://`? | **Nein.** Browser geben Mikrofon und Schlüssel nur über `https://` mit vertrautem Zertifikat frei. Deshalb Schritt 2 unten. |
| WLAN oder Netz fällt aus? | Die Aufnahme läuft weiter und wird nachgeschickt, solange das Fenster offen bleibt. |
| Fenster oder Browser geschlossen? | Die Aufnahme endet. Was der Server schon hat, bleibt erhalten, höchstens die letzten Sekunden fehlen. |

Nach 5 Minuten ohne Bedienung sperrt sich die Seite (nicht während einer Aufnahme). Patientendaten und Audio liegen nur im Arbeitsspeicher, auf dem PC wird davon nichts gespeichert. Den Browser-Übersetzer schaltet die Seite ab, weil er den Text ins Internet schicken würde.

## Einrichten

Voraussetzung: Der Server läuft und ist vom PC aus erreichbar (Port 8443), der Raum ist angelegt. Statt `praxis-server` den Namen oder die IP-Adresse des Servers nehmen. Sie muss im Zertifikat stehen, sonst am Server neu ausstellen und ihn neu starten: `uv run chairside server zertifikat --namen praxis-server,192.0.2.10,localhost`.

### 1. Code am Server holen

```bash
uv run chairside server kopplungscode --kuerzel ADMIN --pc-raum "Raum 1"
```

Das zeigt den Code, den Link für den PC und den **Fingerabdruck der Praxis-CA**. Der Code gilt 10 Minuten.

### 2. Praxis-Zertifikat am PC installieren (einmal pro PC)

1. In Edge `https://praxis-server:8443/raum/praxis-ca.crt` öffnen. Beim ersten Mal warnt der Browser. Nur für diesen Download fortfahren.
2. **Fingerabdruck vergleichen**, in PowerShell:

   ```powershell
   (Get-FileHash $HOME\Downloads\praxis-ca.crt -Algorithm SHA256).Hash
   ```

   Er muss gleich dem Fingerabdruck am Server sein (Groß- und Kleinschreibung egal). Wenn nicht: **nicht installieren.**
3. Datei doppelklicken → *Zertifikat installieren* → *Aktueller Benutzer* → *Alle Zertifikate in folgendem Speicher speichern* → **Vertrauenswürdige Stammzertifizierungsstellen**.
4. Browser ganz schließen und neu öffnen. Die Warnung darf nicht mehr kommen.

> Ab dann vertraut der PC allem, was mit dem Schlüssel dieser Praxis-CA unterschrieben ist, auch gefälschten anderen Webseiten. Die Datei `tls/ca.key` im Datenordner des Servers darf deshalb nie weitergegeben werden. Vor dem Einsatz mit der IT-Betreuung der Praxis besprechen.

### 3. Koppeln

Den Link aus Schritt 1 öffnen und **Koppeln** klicken. Der PC gehört jetzt fest zu diesem Raum. Entkoppeln geht in der Verwaltung unter „Räume & Geräte“. Wer im Browser die Websitedaten löscht, muss neu koppeln.

### 4. Bequem machen

- In Edge: Menü → *Apps* → *Diese Website als App installieren*. Dann hat Chairside ein eigenes Fenster und ein Symbol in der Taskleiste.
- Empfänger per USB anstecken und in Windows unter *Einstellungen → Datenschutz und Sicherheit → Mikrofon* Desktop-Apps den Zugriff erlauben.
- Beim ersten Start fragt der Browser nach dem Mikrofon: für diese Seite immer erlauben.
- In Chairside unter *Einstellungen* das Mikrofon fest auswählen. Ist es dann nicht angesteckt, startet keine Aufnahme, statt still das falsche Mikrofon zu nehmen.
- Der Empfänger muss auf **Stereo** stehen, damit jeder Sender einen eigenen Kanal hat.

## Ausprobieren am eigenen Rechner

```bash
cd server && uv run chairside server testmodus
```

Der Testmodus druckt unter „Raum-PC im Browser“ einen Link. In Chrome oder Edge öffnen, die Warnung bestätigen (nur hier am eigenen Rechner), koppeln, als `DR-A` anmelden. **Beispielgespräch einspielen** zeigt das Prüfen ohne Mikrofon.

## Grenzen

- Termine, Patient:innen und Einwilligungen anlegen geht bisher nur in der Mac-App. Der Raum-PC zeigt den fertigen Tagesplan.
- Der PC zählt am Server als Raum-Mac (Gerätetyp `mac` mit Raum). In der Geräteliste heißt er „PC Raum 1“.
- Der Geräteschlüssel liegt nicht exportierbar im Browserprofil, aber nicht in einem Sicherheitschip wie am Mac. Jede Person in der Praxis sollte sich nur mit der eigenen PIN anmelden.
- Der kopierte Kartei-Text bleibt in der Zwischenablage, bis etwas anderes kopiert wird. Den Windows-Zwischenablageverlauf und die Synchronisierung über Geräte (*Einstellungen → System → Zwischenablage*) ausschalten.

## Für die Entwicklung

`server/chairside/web/` sind reine Dateien ohne Build-Schritt, `weboberflaeche.py` liefert sie mit strenger Content-Security-Policy aus (nur eigene Dateien, nur eigener Server). Test: `server/tests/test_weboberflaeche.py`. Das Aufnahme-Protokoll steht in [live-aufnahme.md](live-aufnahme.md).
