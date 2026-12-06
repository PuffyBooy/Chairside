# Apps starten (Etappe 1: Gerüst, Anmeldung, Freigabe am Mac)

Stand: 6. Dezember 2026. Native SwiftUI-Apps für Mac (Zentrale, Stil „Klar“) und iPad (Behandlungsraum, Stil „Apple-Standard“), siehe [DESIGN.md](../DESIGN.md). Sie sprechen die REST-API aus [phase2-start.md](phase2-start.md) an.

## Was drin ist

- **Gemeinsames Paket** `apps/ChairsideKit`: Modelle passend zu `schemas/openapi.json`, API-Client (Fehlercodes, `Idempotency-Key`, `If-Match`), Statusbadges, Theming-Logik (Akzentfarbe ableiten, Kontrast und Rot/Orange prüfen), Zeiten in Wiener Zeit. Mit Tests.
- **Kopplung**: Server-Adresse, Kopplungscode und Fingerabdruck der Praxis-CA eingeben (oder das QR-JSON einfügen). Das Gerät erzeugt seinen Schlüssel im Secure Enclave, wenn möglich, sonst im Schlüsselbund.
- **Zertifikat gepinnt**: Die App akzeptiert nur Server-Zertifikate, die von der Praxis-CA mit diesem Fingerabdruck stammen. Dafür schickt der Server jetzt Zertifikat und CA zusammen (siehe unten).
- **Anmeldung**: Personenkacheln und PIN (6 Stellen). Am Mac nach der ersten PIN-Anmeldung das Angebot, Touch ID einzurichten; danach Anmeldung mit dem Finger.
- **Mac, Seitenleiste** mit allen Bereichen aus DESIGN.md. Gebaut sind **Freigaben** und **Einstellungen**, der Rest zeigt „noch nicht gebaut“.
- **Mac, Freigaben**: Filter (Offen, Mit Rückfrage, Heute freigegeben), Liste, Eintrag mit Rückfragen als gelber Block mit Zitat und Zeitstempel, Antwortknöpfe, Felder mit Zitat darunter, Stelle nachhören (nur Ärzt:in), Leistungen streichen, Freigabe mit Touch ID oder PIN, Kartei-Text kopieren, „Eingefügt“ bestätigen (danach löscht der Server das Audio).
- **Regeln, wie besprochen**: Nur die behandelnde Ärztin / der behandelnde Arzt beantwortet Rückfragen und gibt frei, keine Vertretung. Assistenz sieht den Entwurf, aber kein Transkript, und kann nach der Freigabe kopieren und bestätigen. Der Server erzwingt das ohnehin, die App zeigt es nur an.
- **iPad**: Kopplung, Anmeldung mit Avataren und Zifferntasten, Tagesplan „Heute“ des Raums (Jetzt, Später, Erledigt). Der Knopf „Aufnahme starten“ ist da, aber noch ohne Funktion.
- **Einstellungen (Mac)**: Praxisname, Ort, Akzentfarbe mit Prüfung, Gerätedaten, Touch ID entfernen, Gerät entkoppeln.

## Was noch fehlt (nächste Etappen)

- **iPad-Aufnahme** mit DJI Mic 2 (Stereo), Live-Streaming über `/ws/aufnahme`, Pegel, Pause/Beenden.
- **Mac: Kalender** (manuelle Termine, Räume als Spalten), **Patientenakte**, Patient:innen anlegen, Einwilligung erfassen.
- **Entwurf bearbeiten** (Text eines Feldes ändern über `PATCH …/entwurf`). Jetzt geht nur: Rückfragen beantworten, „Nicht dokumentieren“, Leistungen streichen.
- **Praxis-Darstellung vom Server**: Es gibt noch keinen Endpunkt dafür. Bis dahin stellt man Name, Ort und Farbe an jedem Mac in den Einstellungen ein; das iPad zeigt die Standardfarbe.
- **QR-Code scannen** am iPad, Ereignisse per WebSocket statt Abfrage alle 5 s, Logo als Bild.

## Einmalig einrichten

1. **Xcode** aus dem App Store installieren (die Command Line Tools aus dem Setup-Skript reichen nicht), einmal starten und die Zusatzkomponenten installieren lassen. Für das iPad im Simulator: in Xcode unter *Settings → Components* die iOS-Plattform laden.
2. Im Terminal:

```bash
cd ~/Entwicklung/Chairside
git fetch && git switch claude/project-thread-by122u   # bzw. test, sobald gemergt
bash apps/oeffnen.sh
```

`oeffnen.sh` installiert beim ersten Mal [XcodeGen](https://github.com/yonaskolb/XcodeGen) über Homebrew, erzeugt `apps/Chairside.xcodeproj` aus `apps/project.yml` und öffnet Xcode. Das Projekt selbst liegt nicht im Repo; nach einem `git pull` einfach wieder `bash apps/oeffnen.sh`.

## Server für die Apps vorbereiten

Die Apps brauchen den echten Server mit TLS (die Vorführung allein reicht nicht, weil sie einen Wegwerf-Ordner nimmt).

```bash
cd ~/Entwicklung/Chairside/server
uv run chairside server init            # nur beim ersten Mal; fragt die Admin-PIN
uv run chairside server zertifikat --namen "$(scutil --get LocalHostName).local,localhost,127.0.0.1"
uv run chairside server start
```

**Wichtig:** `zertifikat` einmal neu ausführen, auch wenn es schon eins gibt. Ab diesem PR enthält `server.pem` auch die CA, sonst lehnt die App die Verbindung ab. Die Namen müssen den Namen enthalten, den du in der App als Server-Adresse eingibst.

In einem zweiten Terminal Testdaten anlegen: Ärztin `DR-A`, Assistenz `AS-B`, Raum 1 und eine Behandlung, deren Entwurf mit Rückfragen **offen bleibt** (PINs stehen in `server/chairside/vorfuehrung.py`). Den Kopplungscode zeigt `init`; ist er verbraucht oder abgelaufen, gibt es mit `kopplungscode` einen neuen:

```bash
uv run chairside server kopplungscode --kuerzel ADMIN
uv run chairside server vorfuehrung --url https://localhost:8443 --code <CODE> --kuerzel ADMIN --offen-lassen
```

`--offen-lassen` ist neu: Die Vorführung hört nach dem Entwurf auf, Rückfragen und Freigabe macht man dann in der Mac-App. Jeder Lauf legt eine weitere offene Behandlung an.

Kopplungscodes für die Apps (jeder gilt 10 Minuten, einmal):

```bash
uv run chairside server kopplungscode --kuerzel ADMIN                       # für die Mac-App
uv run chairside server kopplungscode --kuerzel ADMIN --ipad-raum "Raum 1"  # für die iPad-App
```

Der Befehl zeigt auch den **Fingerabdruck der Praxis-CA**, den die App beim Koppeln braucht.

## Mac-App starten

1. In Xcode oben links das Schema **ChairsideMac** und als Ziel **My Mac** wählen, dann ⌘R.
2. Koppeln: Server-Adresse `https://localhost:8443` (oder `https://<dein-mac>.local:8443`), Kopplungscode, Fingerabdruck.
3. Als `DR-A` mit PIN anmelden. Touch ID einrichten, wenn gefragt.
4. **Freigaben**: Die Behandlung aus der Vorführung steht unter „Offen“ mit Rückfragen. Beantworten, freigeben, Kartei-Text kopieren, „Eingefügt“. Zum Vergleich als `AS-B` anmelden: sieht den Eintrag, darf aber nicht freigeben.

Signierung: Ohne Apple-Entwicklerkonto signiert Xcode „lokal“. Das reicht am eigenen Mac. Dann klappt der Secure Enclave womöglich nicht, und die App nimmt den Schlüsselbund (steht in den Einstellungen unter „Geräteschlüssel“). Mit Team (Xcode → Target → *Signing & Capabilities*) sollte es der Secure Enclave sein. macOS fragt eventuell einmal nach dem Schlüsselbund-Zugriff.

## iPad-App starten

- **Simulator**: Schema **ChairsideiPad**, Ziel z. B. *iPad Pro 13-inch*, ⌘R. Der Simulator erreicht den Server auf demselben Mac unter `https://localhost:8443`. Code mit `--ipad-raum "Raum 1"` (siehe oben). Der Tagesplan zeigt die Termine, die die Vorführung angelegt hat.
- **Echtes iPad**: braucht ein Apple-Entwicklerkonto (kostenlos geht für 7 Tage) und dass Mac und iPad im selben WLAN sind. Server-Adresse dann `https://<dein-mac>.local:8443`.

## Was ungeprüft ist

Ich habe keinen Mac und kein Xcode. Deshalb ehrlich:

- **Gebaut und getestet wird auf GitHub** (Workflow `apps`, macOS-Runner): Paket-Tests, Mac-App und iPad-App für den Simulator. Wenn der Check grün ist, kompiliert alles. **Gestartet und angeklickt hat die Apps noch niemand.**
- **Noch nie gegen den echten Server gelaufen**: Kopplung, Signaturen (Format laut Tests gleich wie am Server), Zertifikats-Pinning, Touch ID, Freigabe.
- **Touch ID und Secure Enclave** hängen an der Signierung (siehe oben). Mit lokaler Signierung fällt die App auf den Schlüsselbund zurück; das ist zum Ausprobieren in Ordnung, im Betrieb nicht.
- **Touch ID an geteilten Macs**: Touch ID kennt alle Finger, die im macOS-Benutzerkonto hinterlegt sind. Teilen sich mehrere Personen ein macOS-Konto, kann jeder dieser Finger einen Touch-ID-Schlüssel in Chairside freigeben. Im Betrieb also: ein macOS-Konto pro Ärzt:in am Raum-Mac, oder Freigabe nur mit PIN. Das muss im Pilot entschieden werden.
- **Aussehen**: nach den Mockups gebaut, aber nicht mit Screenshots verglichen. Abstände und Größen werden nach dem ersten Start sicher nachgezogen.
