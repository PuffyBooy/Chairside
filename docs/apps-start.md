# Apps starten (Etappe 1 + 2: Anmeldung, Freigabe, Aufnahme an den Raumgeräten)

Stand: 6. Dezember 2026. Native SwiftUI-Apps für Mac (Zentrale, Stil „Klar“) und iPad (Behandlungsraum, Stil „Apple-Standard“), siehe [DESIGN.md](../DESIGN.md). Sie sprechen die REST-API aus [phase2-start.md](phase2-start.md) an.

## Was drin ist

- **Gemeinsames Paket** `apps/ChairsideKit`: Modelle passend zu `schemas/openapi.json`, API-Client (Fehlercodes, `Idempotency-Key`, `If-Match`), Statusbadges, Theming-Logik (Akzentfarbe ableiten, Kontrast und Rot/Orange prüfen), Zeiten in Wiener Zeit. Mit Tests.
- **Kopplung**: Server-Adresse, Kopplungscode und Fingerabdruck der Praxis-CA eingeben (oder das QR-JSON einfügen). Das Gerät erzeugt seinen Schlüssel im Secure Enclave, wenn möglich, sonst im Schlüsselbund.
- **Zertifikat gepinnt**: Die App akzeptiert nur Server-Zertifikate, die von der Praxis-CA mit diesem Fingerabdruck stammen. Dafür schickt der Server jetzt Zertifikat und CA zusammen (siehe unten).
- **Anmeldung**: Personenkacheln und PIN (6 Stellen). Am Mac nach der ersten PIN-Anmeldung das Angebot, Touch ID einzurichten; danach Anmeldung mit dem Finger.
- **Mac, Seitenleiste** mit den Bereichen aus DESIGN.md, je nach Rolle: Admin sieht nur **Räume & Geräte**, **Personen** und **Einstellungen**; Ärzt:innen, Assistenz und Verwaltung sehen den Praxisalltag. Alle Bereiche sind gebaut. Nach der Anmeldung öffnet sich die **Übersicht**.
- **Mac, Kalender** (21.12.): ein Tag, eine Spalte pro Raum, Tag vor/zurück. Jeder Termin mit Zeit, Person, Art, Kürzel und Status (Geplant, Einwilligung fehlt, Aufnahme, Rückfragen, Freigegeben …). **Neuer Termin**: Person suchen oder gleich neu anlegen (mit Einwilligung), Raum, Behandler:in, Beginn („Jetzt“-Knopf), Dauer, Art. Termin anklicken: Angaben, „Letztes Mal“, **Zur Akte**, **Stornieren**. Im Testmodus zusätzlich **Beispielgespräch einspielen** (siehe unten).
- **Mac, Patient:innen** (21.12.): Suche nach Name oder Nummer, **Neue Patient:in**, Akte mit Einwilligung (erfassen mit Form und Umfang, widerrufen mit Warnung: bricht nicht freigegebene Behandlungen ab), „Letztes Mal“ und allen Behandlungen der Person. Eine Behandlung öffnet den Eintrag als Blatt (prüfen, freigeben wie unter Freigaben). Die Verwaltung sieht nur Stammdaten und Einwilligung.
- **Mac, Verwaltung (Admin)** (21.12.): **Räume & Geräte**: Räume anlegen, gekoppelte Geräte mit „zuletzt gesehen“, Gerät widerrufen, **Gerät koppeln** (iPad im Raum, iMac im Raum, Mac Zentrale) mit QR-Code, Code und Knopf „Kopplungstext kopieren“; dazu „Für den Simulator auf diesem Mac kopieren“ mit der Adresse, unter der der Mac selbst den Server erreicht. **Personen**: anlegen (Name, Kürzel, Rolle, auf Wunsch zusätzlich Admin, PIN), PIN zurücksetzen, entsperren, deaktivieren. Damit braucht es `kopplungscode` und Co. im Terminal nicht mehr.
- **Mac, Übersicht** (21.12.): Kacheln für Termine heute (davon aufgenommen), offene Einträge (davon mit Rückfrage), heute freigegeben und offene Aufgaben; ein Klick führt in den Bereich. Darunter „Als Nächstes“ mit den kommenden Terminen aller Räume.
- **Mac, Einträge** (21.12.): alle Behandlungen (die letzten 200) mit Datum, Person, Raum, Kürzel, Dauer und Stand. Filter nach Stand, Ärzt:in (Ärzt:innen sehen zuerst ihre eigenen) und Name oder Nummer. Ein Klick öffnet den Eintrag als Blatt. Für Ärzt:innen und Assistenz.
- **Mac, Leistungen** (21.12.): Leistungen aus freigegebenen Einträgen für einen Zeitraum (Tag der Freigabe, höchstens drei Monate), nach Tag gruppiert, Summe je Position, gestrichene auf Wunsch. **Als Tabelle kopieren** für Numbers oder Excel. Chairside rechnet nicht ab. Für Ärzt:innen und Verwaltung.
- **Mac, Lernen** (21.12.): Wörter für die Spracherkennung. Chairside schlägt Wörter vor, die in mindestens drei Einträgen von Hand eingefügt wurden; sie wirken erst nach **Übernehmen**. Eigene Wörter lassen sich direkt eintragen (wirkt sofort) und wieder entfernen. Nur Ärzt:innen. Jeder Eintrag merkt sich, welcher Wortstand galt.
- **Mac, Freigaben**: Filter (Offen, Mit Rückfrage, Heute freigegeben), Liste, Eintrag mit Rückfragen als gelber Block mit Zitat und Zeitstempel, Antwortknöpfe, Felder mit Zitat darunter, Stelle nachhören (nur Ärzt:in), Leistungen streichen, Freigabe mit Touch ID oder PIN, Kartei-Text kopieren, „Eingefügt“ bestätigen (danach löscht der Server das Audio).
- **Regeln, wie besprochen**: Nur die behandelnde Ärztin / der behandelnde Arzt beantwortet Rückfragen und gibt frei, keine Vertretung. Assistenz sieht den Entwurf, aber kein Transkript, und kann nach der Freigabe kopieren und bestätigen. Der Server erzwingt das ohnehin, die App zeigt es nur an.
- **Raumgeräte (Etappe 2)**: Jeder Behandlungsraum hat entweder ein iPad oder einen iMac, nie beides. Beide können dasselbe: Tagesplan des Raums, Aufnahme, Rückfragen beantworten, Text bearbeiten, Leistungen streichen, freigeben.
  - **iPad**: Tagesplan „Heute“ (Jetzt, Später, Erledigt), Aufnahme mit Zeit, Pegel beider Sender, Pause/Beenden (je 96 pt), danach Prüfen mit großen Antwortknöpfen (64 pt) und Freigabe mit PIN (am iPad immer PIN, Plan 8.5).
  - **iMac im Raum** („Raum-Mac“): Wird der Mac beim Koppeln einem Raum zugeordnet, erscheint oben in der Seitenleiste **Behandlungsraum** mit demselben Ablauf im Stil „Klar“. Freigabe mit Touch ID oder PIN.
  - **Aufnahme**: Mikrofon wird auf 16 kHz, Stereo, 16 Bit gebracht und jede Sekunde als Block an `/ws/aufnahme` geschickt. Ein Block bleibt in der App, bis der Server ihn bestätigt. Fällt das WLAN aus, nimmt die App weiter auf und schickt alles nach. Pause hält das Mikrofon an. „Verwerfen“ (nur die behandelnde Ärztin / der Arzt) löscht die Aufnahme am Server.
  - **Nach der Aufnahme**: Jede Ärztin / jeder Arzt stellt einmal ein (Einstellungen), was nach dem Stopp passiert: **gleich am Raumgerät prüfen und freigeben** oder **speichern, später am Mac**. Gilt auf allen Geräten. Ein erledigter Termin lässt sich im Tagesplan jederzeit wieder öffnen.
- **Zahn angenommen** (12.12.): Sagt die Ärztin im Satz nur „beim Fünfer“, kurz davor aber „Sechser unten links“, übernimmt die Prüfung 35 aus dem Gespräch davor, ohne Rückfrage. Das Feld zeigt dann einen blauen Hinweis „Zahn 35 angenommen“ mit **Passt** und **Ändern**. Die Freigabe geht auch ohne Klick (mit der Freigabe gilt der Zahn als bestätigt). Ohne passenden Zahn davor bleibt es eine Rückfrage. Einstellung `[pruefung] kontext_zahn_s` (120 s).
- **Text bearbeiten**: Kurzfassung, Anlass, Anamnese, Befund, Therapie, Aufklärung (auch einzelne Risiken, Kosten, Antworten), Folgetermin und Aufgaben lassen sich direkt ändern (`PATCH …/entwurf`). Zahn und Flächen laufen weiter über Rückfragen, damit die Leistungsregeln greifen.
- **Einstellungen (Mac)**: Praxisname, Ort, Akzentfarbe mit Prüfung, Gerätedaten, Touch ID entfernen, Gerät entkoppeln. Am Raum-Mac zusätzlich **Mikrofon** (Standard des Systems oder ein bestimmtes Gerät, z. B. der DJI-Empfänger).
- **iPad** (21.12.): **QR-Code scannen** beim Koppeln (Kamera). Unter Einstellungen „Dieses iPad“ das **Mikrofon**. **Sperre** nach 5 Minuten ohne Berührung (nie während einer Aufnahme); danach wieder PIN.
- **Sender vertauscht** (21.12.): Während der Aufnahme (iPad und Raum-Mac) ein Knopf, falls Sender 1 an der Patient:in steckt. Der Server tauscht die Kanäle für die ganze Aufnahme.
- **Live-Updates** (21.12.): Die Apps hören auf Ereignisse vom Server (`/ws/ereignisse`) und laden Listen sofort neu, wenn sich etwas ändert. Abfragen gibt es nur noch als Sicherheitsnetz jede Minute; ist die Verbindung weg, wieder alle 5 bis 15 s.
- **Mehr aus jeder Aufnahme (Schema 1.1)**:
  - **Kurzfassung** steht ganz oben im Eintrag (bearbeitbar). Beim nächsten Termin derselben Person zeigt der Tagesplan am iPad und am Raum-Mac „Letztes Mal“ mit Datum und Kürzel. Das sehen Ärzt:innen und Assistenz, die Verwaltung nicht.
  - **Aufklärungsprotokoll** im Abschnitt Aufklärung: Risiken, Alternativen, Kosten, Fragen der Patientin mit Antwort, Entscheidung. Jeder Punkt hat sein Zitat. Die Rückfrage „Hat die Patientin selbst so entschieden?“ hat die Knöpfe Zugestimmt, Abgelehnt und Bedenkzeit erbeten.
  - **Aufgaben** stehen im Eintrag (prüfen, Text ändern) und werden bei der Freigabe zu Aufträgen. In der Mac-Seitenleiste gibt es den Bereich **Aufgaben** mit Zähler: Er ist nach Art gruppiert, zeigt Patient:in, die gesagte Frist und den Terminvorschlag. Aufgaben lassen sich abhaken und wieder öffnen. Zitate gibt es dort keine.

## Was noch fehlt (nächste Etappen)

- Kalender-Wochenansicht, Termine verschieben.
- Lernen: bisher nur Wörter (Vokabular); Prompt-Bausteine für den Eintrag kommen, wenn es echte Korrekturen gibt.
- Raum-Mac: keine eigene Sperre nach Inaktivität (macOS-Bildschirmsperre verwenden).
- **Praxis-Darstellung vom Server**: Es gibt noch keinen Endpunkt dafür. Bis dahin stellt man Name, Ort und Farbe an jedem Mac in den Einstellungen ein; das iPad zeigt die Standardfarbe.
- Logo als Bild.

## Einmalig einrichten

1. **Xcode** aus dem App Store installieren (die Command Line Tools aus dem Setup-Skript reichen nicht), einmal starten und die Zusatzkomponenten installieren lassen. Für das iPad im Simulator: in Xcode unter *Settings → Components* die iOS-Plattform laden.
2. Im Terminal:

```bash
cd ~/Entwicklung/Chairside
git fetch && git switch claude/project-thread-by122u   # bzw. test, sobald gemergt
bash apps/oeffnen.sh
```

`oeffnen.sh` installiert beim ersten Mal [XcodeGen](https://github.com/yonaskolb/XcodeGen) über Homebrew, erzeugt `apps/Chairside.xcodeproj` aus `apps/project.yml` und öffnet Xcode. Das Projekt selbst liegt nicht im Repo; nach einem `git pull` einfach wieder `bash apps/oeffnen.sh`.

## Schnellstart: Testmodus (Doppelklick)

Im Finder `Chairside/scripts/Chairside-Testmodus.command` doppelklicken (beim ersten Mal: Rechtsklick → Öffnen, weil macOS Skripte aus dem Internet erst nachfragt). Es öffnet sich ein Terminal-Fenster mit dem Server; offen lassen, solange getestet wird. Gleichwertig im Terminal:

```bash
cd ~/Entwicklung/Chairside/server
uv run chairside server testmodus
```

Das macht alles auf einmal: eigener Datenordner `../daten/testmodus` (getrennt vom echten Server), Zertifikat, Server starten, Testdaten (Ärztin `DR-A`, Assistenz `AS-B`, Raum 1, Platzhalter-Patient:in mit Einwilligung), **4 freie Termine ab jetzt** in Raum 1 und ein Kopplungscode für die Mac-App als Raum-Mac. Das Kopplungs-JSON liegt danach in der Zwischenablage: in der App ins Feld „Server-Adresse“ einfügen (⌘V), „Koppeln“. Die PINs stehen in der Ausgabe. Strg+C beendet den Server.

- Jeder Neustart legt weitere freie Termine an. Gekoppelt bleibt die App.
- `--neu` löscht den Testmodus-Ordner und fängt von vorne an (dann in der App „Gerät entkoppeln“ und neu koppeln).

Danach geht alles in der Mac-App, ohne Terminal:

- **Als `ADMIN`** anmelden: unter **Räume & Geräte** Räume anlegen und das iPad koppeln („Gerät koppeln“ → iPad im Raum → „Code erzeugen“). Für den iPad-Simulator auf demselben Mac „Für den Simulator auf diesem Mac kopieren“ und in der iPad-App ins Feld „Server-Adresse“ einfügen. Für ein echtes iPad den Kopplungstext (oder später den QR-Code) nehmen. Unter **Personen** weitere Ärzt:innen oder Assistenz anlegen.
- **Als `DR-A` oder `AS-B`**: unter **Patient:innen** Platzhalter-Personen mit Einwilligung anlegen, im **Kalender** Termine („Jetzt“ für eine Aufnahme gleich danach).
- **Ohne Mikro**: im Kalender einen Termin mit Einwilligung anklicken, **Beispielgespräch einspielen**. Der Server nimmt dann ein Rollenspiel-Transkript aus `beispiele/` statt einer Aufnahme; Entwurf und Rückfragen entstehen wie nach einer echten Aufnahme (braucht also das lokale LLM). Danach unter **Freigaben** prüfen und freigeben. Den Knopf gibt es nur, wenn der Server im Testmodus läuft (`POST /test/beispielgespraech`, sonst 404).
- War die App vorher mit einem anderen Datenordner gekoppelt: in den Einstellungen „Gerät entkoppeln“.

**Urologie ausprobieren:** statt dessen `scripts/Chairside-Testmodus-Urologie.command` doppelklicken und die App neu koppeln, siehe [urologie.md](urologie.md).

Die einzelnen Schritte unten braucht man nur noch für den echten Server.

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
uv run chairside server kopplungscode --kuerzel ADMIN                       # für die Mac-App (Zentrale)
uv run chairside server kopplungscode --kuerzel ADMIN --ipad-raum "Raum 1"  # für die iPad-App
uv run chairside server kopplungscode --kuerzel ADMIN --mac-raum "Raum 1"   # für einen iMac im Raum (statt iPad)
```

Ein Raum hat entweder ein iPad oder einen iMac. Zum Ausprobieren am selben Mac reicht ein zweiter Code mit `--mac-raum` nicht, weil die App pro Mac nur eine Kopplung kennt: In den Einstellungen „Gerät entkoppeln“ und neu koppeln.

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

## Aufnahme ausprobieren

1. Termin anlegen, der jetzt läuft. Die Vorführung mit `--offen-lassen` verbraucht ihren Termin selbst; für eine eigene Aufnahme gibt es einen frischen Termin (ab jetzt, 30 min, Raum 1, mit Einwilligung):

   ```bash
   uv run chairside server kopplungscode --kuerzel ADMIN
   uv run chairside server vorfuehrung --url https://localhost:8443 --code <CODE> --kuerzel ADMIN --nur-termin
   ```
2. Am iPad (oder Raum-Mac) den Termin antippen, **Aufnahme starten**. Beim ersten Mal fragt das System nach dem Mikrofon.
3. DJI Mic 2: Empfänger per USB-C ans iPad / an den Mac, beide Sender einschalten, Empfänger auf **Stereo** stellen (Sender 1 = links = Ärzt:in, Sender 2 = rechts = Patient:in). Die Pegel zeigen, ob beide ankommen. Steht „Beide Kanäle gleich“, liefert der Empfänger Mono oder ein Sender fehlt.
4. Am Mac muss der Empfänger unter *Systemeinstellungen → Ton → Eingabe* gewählt sein.
5. **Beenden**: Der Rest geht an den Server, danach je nach Einstellung gleich zum Eintrag oder zurück zum Tagesplan.

Nur Rollenspiele aufnehmen, keine echten Patient:innen.

## Golden Set mit der App aufnehmen (Testmodus)

Statt Audacity und Dateien von Hand: Rollenspiele (Szenarien aus [m0-aufnahmetag.md](m0-aufnahmetag.md)) gleich mit iPad oder Raum-Mac aufnehmen.

1. Server mit `chairside server testmodus` starten (oder Doppelklick auf `scripts/Chairside-Testmodus.command`). Termin im Kalender anlegen, am Raumgerät aufnehmen.
2. Eintrag prüfen und so freigeben, wie die Ärztin ihn haben will. Der freigegebene Eintrag wird zur Referenz.
3. **Vor** „Eingefügt“ unten im Eintrag **Ins Golden Set** klicken (nur die behandelnde Ärztin, nur im Testmodus), Szenario-Nummer und Notizen eintragen. Der Server legt `daten/golden-v1/rNN/` an: Aufnahme, Eintrag, Transkript und zwei Entwürfe `entwurf_referenz_arzt.txt` / `entwurf_referenz_patient.txt`.
4. Die Entwürfe **von Hand** gegen die Aufnahme korrigieren und als `referenz_arzt.txt` / `referenz_patient.txt` speichern. Erst dann zählt die Aufnahme bei `chairside eval asr`. Details in [eval/README.md](../eval/README.md).
5. Danach „Eingefügt“ bestätigen; der Server löscht sein Audio, die Kopie im Golden Set bleibt.

## Alles wieder entfernen

```bash
bash ~/Entwicklung/Chairside/scripts/uninstall-mac.sh --trocken   # nur anzeigen
bash ~/Entwicklung/Chairside/scripts/uninstall-mac.sh
```

Das Gegenstück zu `setup-mac.sh`. Es sucht, was da ist, fragt für jeden Punkt einzeln, zeigt die Liste und löscht erst nach der Eingabe `ja`.

- **Vorschlag „ja“** für alles, was nur Chairside gehört: das Repo samt `daten/` (Server-Datenbank, Hauptschlüssel, Zertifikate, Aufnahmen) und `ausgabe/`, die Whisper-Modelle, die Qwen-Modelle in Ollama, die App-Daten (Geräteschlüssel im Schlüsselbund, Einstellungen der Mac-App, Xcode-Zwischenstände, iPad-App im Simulator). Vor dem Repo warnt es, wenn es Änderungen gibt, die nicht committet oder nicht gepusht sind. Gelöscht wird endgültig, nicht in den Papierkorb.
- **Vorschlag „nein“** für Werkzeuge, die es auch ohne Chairside geben kann: Ollama (ganz, mit allen Modellen), uv, git aus Homebrew, Audacity, XcodeGen, pre-commit-Cache, Homebrew selbst. Ausnahme: Das Setup merkt sich ab jetzt in `~/Library/Application Support/Chairside/setup-protokoll.txt`, was es selbst neu installiert hat; das schlägt das Skript dann mit „ja“ vor. Wer das Setup vor diesem Stand laufen ließ, hat kein Protokoll und bekommt überall „nein“ vorgeschlagen.
- **Nie angefasst**: Xcode und die Command Line Tools. Das Skript sagt am Ende, wie man sie entfernt.

## Was ungeprüft ist

Ich habe keinen Mac und kein Xcode. Deshalb ehrlich:

- **Gebaut und getestet wird auf GitHub** (Workflow `apps`, macOS-Runner): Paket-Tests, Mac-App und iPad-App für den Simulator. Wenn der Check grün ist, kompiliert alles. **Gestartet und angeklickt hat die Apps noch niemand.**
- **Noch nie gegen den echten Server gelaufen**: Kopplung, Signaturen (Format laut Tests gleich wie am Server), Zertifikats-Pinning, Touch ID, Freigabe.
- **Touch ID und Secure Enclave** hängen an der Signierung (siehe oben). Mit lokaler Signierung fällt die App auf den Schlüsselbund zurück; das ist zum Ausprobieren in Ordnung, im Betrieb nicht.
- **Touch ID an geteilten Macs**: Touch ID kennt alle Finger, die im macOS-Benutzerkonto hinterlegt sind. Teilen sich mehrere Personen ein macOS-Konto, kann jeder dieser Finger einen Touch-ID-Schlüssel in Chairside freigeben. Im Betrieb also: ein macOS-Konto pro Ärzt:in am Raum-Mac, oder Freigabe nur mit PIN. Das muss im Pilot entschieden werden.
- **Aufnahme**: Nie mit echtem Mikrofon gelaufen. Ungeprüft sind vor allem: ob der DJI-Empfänger am iPad wirklich als Stereo-Eingang mit 2 Kanälen kommt (wenn nicht: beide Kanäle gleich, Hinweis erscheint), Umwandlung auf 16 kHz, Ab- und Anstecken des Empfängers während der Aufnahme, Anruf oder Sperrbildschirm am iPad, WLAN-Abbruch mit Wiederverbinden. Das Blockformat selbst ist gegen dieselben Prüfwerte getestet wie am Server.
- **Sitzung während der Aufnahme**: Die Aufnahme läuft mit eigenem Token und braucht keine Anmeldung. Ist die PIN-Sitzung nach dem Stopp abgelaufen, kommt die Anmeldung; danach den Termin unter „Erledigt“ öffnen.
- **uninstall-mac.sh**: Nur mit shellcheck geprüft, nie auf einem Mac gelaufen. Zuerst mit `--trocken` starten.
- **Aussehen**: nach den Mockups gebaut, aber nicht mit Screenshots verglichen. Abstände und Größen werden nach dem ersten Start sicher nachgezogen.
