# Chairside – Backend-Plan

Stand: 5. Dezember 2026 (Rev. 2, mit Alex' ersten Antworten) · Status: Entwurf zur Diskussion

> **Hinweis Recht:** Alle Aussagen zu DSGVO, MDR, AI Act, Dokumentationspflichten und Aufbewahrungsfristen in diesem Dokument sind technische Annahmen, keine Rechtsberatung. Sie müssen von einer Fachanwältin bzw. einem Fachanwalt für Medizin- und Datenschutzrecht geprüft werden, bevor echte Patientendaten verarbeitet werden.

> **Platzhalter:** Positionsnummern, Tarife, Patientennamen und Befunde in diesem Dokument sind erfunden und dienen nur der Veranschaulichung (z. B. `POS-0000`, „Patient:in A").

---

## 0. Kurzfassung

- **Ein Server, ein Prozessverbund, kein Cluster.** Ein Mac mini M4 Pro (64 GB) im Praxis-LAN betreibt alles: API, Datenbank, Audio-Pipeline, Sprachmodell. Keine Cloud, kein Docker (Docker auf macOS hat keinen Zugriff auf die Apple-GPU).
- **Python als Hauptsprache.** MLX, Whisper, pyannote und die LLM-Werkzeuge leben im Python-Ökosystem. Ein zweiter Stack (Node, Go) würde nur Übersetzungsschichten bringen.
- **SQLite statt PostgreSQL** für den Pilot, auf einem verschlüsselten Volume. Eine Praxis erzeugt wenige tausend Einträge pro Jahr; ein Datenbankserver wäre Wartung ohne Nutzen.
- **Die Kanaltrennung der Mikrofone ist der wichtigste Sprecherhinweis**, Stimmprofil und Diarisierung sind Absicherung und für Dritte (Assistenz).
- **Das Sprachmodell extrahiert, es entscheidet nichts.** Jede Aussage im Entwurf braucht ein wörtliches Zitat aus dem Transkript. Was kein Zitat hat, wird zur Rückfrage, nicht zur Vermutung.
- **Leistungen kommen aus einer deterministischen Regel-Engine,** nicht aus dem Sprachmodell. Nachvollziehbar, prüfbar, versionierbar.
- **Chairside ist nicht das führende System.** Die Akte bleibt in der bestehenden Ordinationssoftware. Chairside hält Daten nur so lange wie nötig und löscht dann.
- **Die zwei größten Risiken** sind (1) Erkennung von österreichischem Dialekt und Fachsprache im Behandlungslärm und (2) die Übergabe an die Ordinationssoftware. Beides muss vor allem anderen am echten Ort getestet werden.

---

## 1. Rahmen und Annahmen

| Thema | Annahme | Quelle |
|---|---|---|
| Server | Mac mini M4 Pro, 64 GB RAM, im LAN der Praxis | Brief |
| Clients | iPad pro Behandlungsraum, Mac als Zentrale, **beide als native Apps** (SwiftUI, gemeinsame Codebasis); keine Web-UI | Alex, 5.12. |
| Audio | DJI Mic 2 (2 Sender, 1 Empfänger) pro Raum im Stereo-Modus, Arzt links / Patient rechts, Empfänger per USB-C am iPad | Alex, 5.12. |
| Sprache | Pilot in Tirol: starker Dialekt; sonst gelegentlich Englisch | Alex, 5.12. |
| Assistenz | redet wahrscheinlich mit, vorerst ohne eigenes Mikro | Alex, 5.12. |
| Personal | 2 Ärzt:innen (Alex' Onkel und eine Kollegin), mehrere Assistent:innen und Zahntechniker:innen | Alex, 6.12. |
| Ablauf | Kein Diktat bisher, alles ergibt sich aus dem Gespräch; Behandlung ca. 30 min | Alex, 6.12. |
| Patient:innen | überwiegend privat | Alex, 6.12. |
| Einwilligung | einmal pro Patient:in, gilt bis Widerruf | Alex, 6.12. |
| Arbeitsplätze | Ordinationssoftware läuft wahrscheinlich auch in den Behandlungsräumen auf Macs (iMacs) | Alex, 6.12. |
| Räume | 2–3 Behandlungsräume | Alex, 5.12. |
| Internet | Server braucht im Betrieb kein Internet; Updates manuell oder über ein kontrolliertes Fenster | Prinzip „alles lokal" |
| Ordinationssoftware | noch unbekannt, bestimmt die Übergabe fast vollständig; Chairside soll den Tagesplan von dort lesen | Frage F10 |
| Regulatorik | Chairside bleibt Dokumentationswerkzeug ohne Diagnose- oder Therapievorschläge, Ziel höchstens MDR Klasse I, eher gar kein Medizinprodukt | Brief, Anwalt prüfen |

---

## 2. Architektur im Überblick

**Grundsatz (mit Alex abgestimmt, 6.12.):** Ein zentraler Server verarbeitet alles. iPads und Macs sind reine Clients, die nur über die API zugreifen. Auf den Clients läuft kein Modell und es liegen dort keine Daten dauerhaft.

**Warum der Server trotzdem ein Mac mini sein sollte**, obwohl es kein Mac sein muss:
- Apple Silicon teilt den Speicher zwischen CPU und GPU. Mit 64 GB passen Whisper, Diarisierung und ein 30-B-Sprachmodell gleichzeitig hinein. Eine Grafikkarte im PC hat 24–32 GB eigenen Speicher, das wird knapp.
- Leise, klein, wenig Strom (unter 100 W unter Last), läuft jahrelang durch. Ein PC mit großer Grafikkarte ist lauter, braucht deutlich mehr Strom und mehr Pflege (Treiber, CUDA-Versionen).
- Die Praxis kennt Macs.
- **Wann ein PC mit NVIDIA-Karte besser wäre:** wenn später viele Räume gleichzeitig live laufen oder mehrere Praxen an einem Server hängen. Dafür ist die Modellschicht austauschbar gebaut (Ollama/MLX hinter einer Schnittstelle), und die Wahl kann später fallen. Reicht der Mac mini nicht, wäre der nächste Schritt ein Mac Studio.


```
 Behandlungsraum                                 Mac mini (Server)
┌──────────────────────┐        LAN / TLS       ┌───────────────────────────────────────────────┐
│ Funkempfänger (2 Kan)│                         │  chairside-api  (FastAPI, uvicorn)            │
│        │ USB-C       │   WebSocket: Audio      │   ├─ REST: Tagesplan, Einträge, Freigabe      │
│ iPad: Aufnahme-App   │ ───────────────────────▶│   ├─ WS: Audio-Ingest, Live-Status           │
│  - puffert lokal     │ ◀─────────────────────── │   └─ Auth, Audit-Log                          │
│  - zeigt Entwurf     │   WS: Status, Rückfragen│                                               │
└──────────────────────┘                         │  chairside-worker (eigener Prozess)           │
                                                 │   ├─ VAD + Filter         (CPU)               │
 Zentrale                                        │   ├─ ASR Whisper MLX      (GPU)               │
┌──────────────────────┐   HTTPS                 │   ├─ Sprecherzuordnung    (CPU/GPU)           │
│ Mac: native App      │ ───────────────────────▶│   ├─ Extraktion LLM       (GPU, Ollama/MLX)   │
│ Kalender, Akte,      │                         │   ├─ Prüfung + Rückfragen (deterministisch)   │
│ Abrechnung, Lernen   │                         │   └─ Regel-Engine Leistungen                  │
└──────────────────────┘                         │                                               │
                                                 │  chairside-bridge (Übergabe-Adapter)          │
 Ordinationssoftware  ◀──── Import / Agent ──────│                                               │
                                                 │  SQLite (WAL) + verschlüsselte Audiodateien   │
                                                 │  auf FileVault-Volume                         │
                                                 └───────────────────────────────────────────────┘
```

**Warum drei Prozesse und keine Microservices?**
- `api` muss immer reagieren, auch wenn die GPU gerade 20 Sekunden an einem Entwurf rechnet. Deshalb läuft die schwere Arbeit in einem eigenen `worker`-Prozess.
- `bridge` spricht mit fremder Software und ist am ehesten instabil (Fenster-Automatisierung, Dateiimporte). Wenn sie abstürzt, darf das die Aufnahme nicht berühren.
- Mehr Trennung bringt bei einem einzelnen Rechner nur Betriebsaufwand. Alle drei Prozesse teilen eine Codebasis und eine Datenbank und werden über `launchd` gestartet und bei Absturz neu gestartet.

---

## 3. Komponenten und Entscheidungen

### 3.1 Laufzeit und Betrieb

| Entscheidung | Warum | Verworfen |
|---|---|---|
| Python 3.12, Abhängigkeiten mit `uv` gesperrt | MLX, mlx-whisper, pyannote, Silero-VAD sind Python-first. `uv` liefert reproduzierbare Installationen in Sekunden. | Node/Go: alle ML-Teile bräuchten trotzdem Python. |
| FastAPI + uvicorn | Async für viele WebSockets, Pydantic für Schemas, die wir sowieso für das JSON des Eintrags brauchen. OpenAPI gratis, daraus der Swift-Client für die Apps. | Django: zu viel Ballast für eine API ohne Server-Templates. |
| `launchd`-Dienste direkt auf macOS | Metal/GPU ist nur nativ erreichbar. Automatischer Neustart, Start beim Hochfahren. | Docker: kein GPU-Zugriff auf macOS, Modelle wären nur über CPU nutzbar. |
| Job-Warteschlange als Tabelle in SQLite | Ein Rechner, wenige Jobs pro Minute. Jobs überleben Neustarts, ohne Redis oder RabbitMQ zu betreiben. | Redis/Celery: zusätzlicher Dienst ohne Gewinn bei dieser Last. |
| Modelle werden offline installiert und mit Prüfsumme festgehalten | Kein Download im Betrieb, gleiche Ergebnisse nach jedem Neustart, nachvollziehbar welche Version einen Eintrag erzeugt hat. | Automatische Modell-Updates: verändern Verhalten ohne Freigabe. |

### 3.2 Datenhaltung

**SQLite im WAL-Modus** auf einem APFS-Volume mit FileVault.
- Warum: Eine Praxis mit 4 Räumen erzeugt vielleicht 80 Einträge am Tag. Das ist für SQLite nichts. Sicherung ist das Kopieren einer Datei (über die Online-Backup-API), Wiederherstellung ebenso. Kein Datenbankserver, keine Passwörter, keine Wartung.
- Gleichzeitige Schreiber: Nur `worker`, `api` und `bridge` schreiben, jeweils kurz. Mit WAL und `busy_timeout` reicht das.
- **Audiodateien liegen nicht in der Datenbank,** sondern als Dateien, jeweils mit einem eigenen Schlüssel verschlüsselt (AES-GCM). Der Schlüssel steht in der Datenbank. Löschen heißt: Schlüssel vernichten und Datei überschreiben/löschen. Warum: Auf SSDs ist „Datei überschreiben" nicht verlässlich; ein vernichteter Schlüssel macht Reste unlesbar (Crypto-Shredding).
- Hauptschlüssel im macOS-Schlüsselbund des Dienstbenutzers.
- **Wechselpfad:** Wenn Chairside später mehrere Standorte oder einen zentralen Server bedienen soll, wird auf PostgreSQL gewechselt. Deshalb läuft aller Datenzugriff über SQLAlchemy und Alembic-Migrationen, kein SQLite-Spezial-SQL.

### 3.3 Audio-Aufnahme und Transport

Das ist der Teil, bei dem ich am meisten Vorbehalte habe.

**Weg des Signals:** DJI Mic 2, zwei Sender am Revers von Ärztin/Arzt und Patient:in → Empfänger im Stereo-Modus (Sender 1 links, Sender 2 rechts) → USB-C → iPad-App → WLAN → Server.

**Entscheidung: alles nativ (SwiftUI) statt Web-UI.** Safari liefert die zwei Kanäle eines USB-Empfängers nicht verlässlich getrennt und schaltet Echo-Unterdrückung und Pegelautomatik nicht sicher ab. Eine native App mit `AVAudioEngine` bekommt die Kanäle sauber. Da iPad und Mac dieselbe SwiftUI-Codebasis nutzen können, ist eine native Zentrale kaum Mehraufwand gegenüber einer Web-UI, und wir bauen die Oberfläche nur einmal.

**Was dabei zu beachten ist:**
- Der eingebaute Rauschfilter des DJI-Empfängers kann Sprache für die Erkennung verschlechtern. Im Mikrofon-Test beides vergleichen (an/aus).
- Die Sender können zusätzlich intern aufnehmen. Für den ersten Test (Phase 0) heißt das: Aufnahmen ganz ohne App, direkt von den Sendern, reichen zum Messen der Erkennung.
- Die App muss im Hintergrund weiter aufnehmen, auch wenn das iPad gesperrt wird (Audio-Hintergrundmodus).
- Verteilung über ein Apple-Developer-Konto (99 € im Jahr) per TestFlight bzw. als interne App. Bauen geht nur mit Xcode auf einem Mac.

**Format und Protokoll:**
- 16 kHz, 16 bit, 2 Kanäle PCM. Das sind rund 64 KB/s pro Raum, für jedes WLAN unkritisch. Keine verlustbehaftete Kompression, damit ASR nicht leidet.
- Übertragung in Blöcken von 1 Sekunde über WebSocket mit fortlaufender Nummer.
- Das iPad **puffert alles lokal** (verschlüsselt) bis der Server den Empfang bestätigt. Bei WLAN-Ausfall wird nachgesendet. Warum: Eine verlorene Minute im Aufklärungsgespräch ist ein Dokumentationsloch.
- Aufnahme startet nur, wenn für die Patientin / den Patienten eine gültige Einwilligung hinterlegt ist (siehe 3.11).

### 3.4 VAD und Filter

- **Silero VAD** pro Kanal. Warum: klein, schnell auf CPU, robust, gut erprobt.
- Pegel- und Rauschfilter vor der VAD (Hochpass gegen Absauger-Brummen, einfaches Noise-Gate). Ob das reicht, zeigt erst der Mikrofon-Test mit Bohrer, Absauger und Ultraschall.
- **Übersprechen:** Das Arzt-Mikro hört den Patienten leise mit und umgekehrt. Für jedes Sprachstück wird verglichen, auf welchem Kanal es lauter ist. Nur der dominante Kanal geht in die Transkription. Bei unklarer Dominanz (beide sprechen) werden beide transkribiert und als „überlappend" markiert.
- Stille und Gerätelärm werden verworfen, bevor teure Modelle laufen.

### 3.5 Transkription (ASR)

- **Whisper large-v3-turbo über mlx-whisper,** optional eine deutsch nachtrainierte Variante. Vor der Wahl der Variante wird ihre Lizenz geprüft und auf unseren eigenen Testaufnahmen verglichen, nicht auf Benchmarks aus dem Netz.
- **Abschnittsweise live:** Sobald die VAD einen Sprachabschnitt abschließt (typisch 2–15 s), wird er transkribiert. Am Ende der Behandlung liegt das Transkript damit schon fast fertig vor; Warten nach „Stopp" schrumpft auf den letzten Abschnitt plus die Extraktion.
- **Fachvokabular:** Whisper akzeptiert einen kurzen Text als Kontext (`initial_prompt`, ca. 220 Token). Dorthin kommen das Praxisvokabular (Materialnamen, Abkürzungen, Eigenheiten der Ärztin / des Arztes) und der Text des vorherigen Abschnitts. Das ist der erste und billigste Lernhebel.
- **Zahlen und Zähne:** Whisper schreibt „sechsunddreißig", „36" oder „drei sechs" uneinheitlich. Eine Normalisierung nach der ASR wandelt Zahnangaben in FDI-Form um, behält aber den Originaltext für das Zitat.
- **Ehrlich:** Wie gut Whisper starken Dialekt, Murmeln mit Mundschutz und den Patienten mit offenem Mund versteht, weiß niemand vorab. Das ist das Hauptziel des Mikrofon-Tests.

### 3.5a Tiroler Dialekt: was hilft, in der Reihenfolge des Aufwands

1. **Gutes Signal.** Ansteckmikro nah am Mund, richtiger Pegel, Rauschfilter getestet. Das bringt meist mehr als jedes Modell.
2. **Whisper normalisiert von selbst.** Whisper schreibt Dialekt meist schon als ungefähres Hochdeutsch. Für uns ist das gut, weil wir keine Dialekt-Abschrift brauchen, sondern den Inhalt.
3. **Kontext-Prompt mit Praxisvokabular** (siehe 3.5). Hilft vor allem bei Fachbegriffen, Materialien und Zahnnummern.
4. **Die wichtigen Fakten kommen meist von der Ärztin / vom Arzt.** Zahn, Befund, Therapie und Aufklärung sagt fast immer die behandelnde Person, und die spricht im Fachteil erfahrungsgemäß deutlicher. Patient:innen-Dialekt betrifft vor allem den Anlass.
5. **Rückfragen statt Raten** fangen den Rest ab, und wir messen, wie viele es pro Behandlung sind.
6. **Nachtrainieren (LoRA-Fine-Tuning) von Whisper auf Tiroler Aufnahmen**, falls 1–5 nicht reichen. Das ist der wirksamste, aber teuerste Hebel: Es braucht Aufnahmen mit eigener Einwilligung zum Training, von Menschen korrigierte Abschriften (realistisch 10+ Stunden) und eine rechtliche Grundlage. Training geht lokal auf dem Mac mini mit MLX. Erst nach Phase 0 entscheiden.

**Messgröße:** Wortfehlerrate auf 20–30 echten Tiroler Testausschnitten, plus getrennt die Trefferquote bei Zahnnummern und Therapiebegriffen, weil die für uns zählen.

### 3.6 Sprecherzuordnung

Drei Stufen, von billig nach teuer:

1. **Kanal** (aus 3.4). Erledigt geschätzt den Großteil.
2. **Stimmprofil** beider Ärzt:innen (und der Assistenz, falls gewünscht): einmalig 1–2 Minuten einsprechen, daraus ein Sprecher-Embedding. Jeder Abschnitt wird damit verglichen. Warum: bestätigt Stufe 1 und erkennt Vertretungen.
3. **Diarisierung (pyannote community-1 oder Sortformer)** nur, wenn Stufe 1 und 2 widersprechen oder eine dritte Stimme auftaucht. Warum nicht immer: kostet Rechenzeit und ist bei zwei sauberen Kanälen schlechter als der Kanal selbst.

**Die Assistenz hat vorerst kein Mikrofon,** spricht aber wahrscheinlich mit. Sie landet meist leise auf dem Arzt-Kanal. Das muss Stufe 2/3 lösen, oder die Assistenz bekommt ein drittes Mikro (Frage F2).

Stimmprofile sind biometrische Daten. Sie werden nur mit ausdrücklicher Einwilligung der betroffenen Mitarbeitenden gespeichert und sind jederzeit löschbar. Patient:innen bekommen **kein** Stimmprofil.

### 3.7 Extraktion mit dem Sprachmodell

**Modell:** Qwen (aktuelle Generation, Größe nach Test, z. B. ein MoE-Modell mit ca. 30 B Parametern in 4- oder 8-bit). Auf 64 GB passen Whisper, Diarisierung und ein solches Modell gleichzeitig in den Speicher.

**Laufzeit: zuerst Ollama, hinter einer eigenen Schnittstelle.**
- Warum Ollama zuerst: Strukturierte Ausgabe mit JSON-Schema ist eingebaut, Modellverwaltung ist einfach, die API ist stabil.
- Warum austauschbar: `mlx-lm` ist auf Apple Silicon oft schneller und erlaubt feinere Kontrolle über das Wiederverwenden des Prompt-Caches. Sobald wir messen, dass es sich lohnt, wird gewechselt, ohne den Rest des Codes anzufassen.

**Prompt-Aufbau mit Caching:**
```
[ fest, gecacht ]  Rolle, Verbote, JSON-Schema, FDI-Regeln, Praxis-Glossar, Stilbeispiele
[ variabel      ]  Transkript dieser Behandlung (mit Abschnitts-IDs und Sprechern)
```
Der feste Teil ist mehrere tausend Token lang und ändert sich nur, wenn ein Lernbaustein freigegeben wird. Er wird einmal vorberechnet und wiederverwendet. Warum: spart bei jedem Eintrag den Großteil der Vorverarbeitung.

**Zweistufig: erst extrahieren, dann deterministisch prüfen.**

1. Das Modell füllt das Schema (Abschnitt 6). **Jedes Feld trägt die IDs der Transkript-Abschnitte und ein wörtliches Zitat.**
2. Python-Code prüft danach ohne Sprachmodell:
   - Steht das Zitat wirklich so im Transkript? Sonst: Feld verwerfen, Rückfrage.
   - Ist die Zahnangabe eine gültige FDI-Nummer (bleibend 11–48, Milchzähne 51–85)? Sonst Rückfrage.
   - Widersprechen sich Angaben (zwei verschiedene Zähne für dieselbe Füllung)? Rückfrage.
   - Ist eine Pflichtangabe leer, die laut Praxisregel nötig ist (z. B. Aufklärung bei Extraktion)? Rückfrage.
   - Enthält der Text Formulierungen, die nach Diagnose- oder Therapievorschlag klingen und nicht wörtlich gesagt wurden? Verwerfen.

Warum so: Ein Sprachmodell erfindet manchmal plausible Dinge. In einer Patientenakte ist das nicht akzeptabel. Die Zitatpflicht macht jede Aussage überprüfbar, und der Prüfcode ist im Gegensatz zum Modell vorhersagbar und testbar.

**Live-Vorschau:** Während der Behandlung kann alle 1–2 Minuten ein Zwischenentwurf erzeugt werden. Das kostet GPU-Zeit, die anderen Räumen fehlt. Vorschlag: im Pilot aus, nur Endentwurf, den die Ärztin / der Arzt liest und freigibt (Frage F6).

### 3.8 Rückfragen

Eine Rückfrage ist ein eigener Datensatz mit: Feld, Grund, Zitat(en), Vorschlägen zum Antippen und Freitext.

Beispiel: *„Welcher Zahn? Gesagt wurde: ‚…unten links die hintere Füllung…' (02:14)"* mit Knöpfen 36 · 37 · 38 · anderer.

Rückfragen sind auf dem iPad direkt nach der Behandlung sichtbar und in der Zentrale. Ein Eintrag kann erst freigegeben werden, wenn alle Rückfragen beantwortet oder bewusst als „nicht dokumentieren" markiert sind.

### 3.9 Regel-Engine für Leistungen

- **Deklarative Regeln** (YAML in der Datenbank, versioniert): *Wenn* Therapie-Typ = Füllung *und* Flächen = 2 *und* Versicherung = Kasse *dann* Leistung `POS-0000` × 1 je Zahn.
- Jede vorgeschlagene Leistung verweist auf die Regel und auf das Feld des Eintrags, aus dem sie kommt. In der Freigabe sieht man also: „POS-0000 wegen Füllung 36 MO, Regel R-12 v3".
- **Warum kein Sprachmodell:** Abrechnung muss nachvollziehbar und reproduzierbar sein. Dieselbe Eingabe muss immer dieselbe Leistung ergeben, und eine Prüfung muss erklären können, warum.
- **Keine Nachbildung der Kassenabrechnung.** Chairside schlägt Positionen vor, die Abrechnung selbst (Prüfregeln, Limits, Übermittlung an die Kasse) bleibt in der Ordinationssoftware. Warum: Das wäre ein eigenes Produkt mit eigenem Haftungsrisiko und laufender Pflege jeder Tarifänderung.
- Den Regelsatz für den Pilot schreibt nicht die KI, sondern ihr gemeinsam mit der Praxis (Frage F12).

### 3.10 Freigabe und Übergabe

**Zustände eines Eintrags:**
```
geplant → aufnahme → transkription → entwurf → rückfragen_offen → bereit
       → freigegeben → übertragen → abgeschlossen (Audio gelöscht)
                     ↘ übergabe_fehlgeschlagen → (erneut) übertragen
abgebrochen / verworfen  (jederzeit, mit Grund, Audio sofort gelöscht)
```
Nur Ärzt:innen geben frei, jede:r die eigenen Behandlungen (Vertretungsregel offen). Eine Freigabe ist eine signierte Aktion (Benutzer, Zeitpunkt, Prüfsumme des Eintrags) im Audit-Log. Nach der Freigabe ist der Eintrag in Chairside unveränderlich; Korrekturen erfolgen in der Ordinationssoftware.

**Übergabe-Adapter**, je nach Software, in dieser Reihenfolge der Vorliebe:
1. **Offizielle Schnittstelle oder Importformat** der Ordinationssoftware (API, Importordner, Austauschformat). Stabil, aber nur möglich, wenn der Hersteller sie anbietet.
2. **Desktop-Agent** am Arbeitsplatz-Mac, der über die macOS-Bedienungshilfen Text in die richtigen Felder setzt. Funktioniert ohne Hersteller, ist aber **zerbrechlich**: Jedes Update der Software kann Feldpositionen ändern. Braucht Tests nach jedem Update und eine Kontrolle „Text ist angekommen".
3. **Kopieren mit einem Klick** (strukturierter Text in die Zwischenablage, Abschnitt für Abschnitt). Kein Automatismus, aber immer möglich und als Rückfallebene Pflicht.

Da die Ordinationssoftware wahrscheinlich auch im Behandlungsraum auf einem Mac läuft, passt dort gut die Mac-App von Chairside: Freigabe am Raum-Mac, und Variante 2 oder 3 direkt dort, wo die Akte der Patientin / des Patienten ohnehin offen ist. Das iPad bleibt für Aufnahme und schnelle Rückfragen mit Handschuhen.

Für den Pilot würde ich mit Variante 3 anfangen und parallel klären, ob 1 geht. Variante 2 nur, wenn 1 nicht geht und 3 im Alltag zu mühsam ist.

### 3.11 Einwilligung, Löschung, Audit

- **Einwilligung** einmal pro Patient:in, gültig bis zum Widerruf. Ändert sich der Einwilligungstext wesentlich, wird bei der nächsten Behandlung neu gefragt. Gespeichert werden: Textversion, Zeitpunkt, wer sie eingeholt hat, Form (unterschrieben auf dem iPad oder Papier gescannt), Umfang (Aufnahme ja/nein, Nutzung anonymisierter Ausschnitte für Stilbeispiele ja/nein). Widerruf jederzeit, mit sofortiger Löschung offener Aufnahmen.
- **Ohne gültige Einwilligung ist der Aufnahmeknopf gesperrt.** Warum technisch erzwingen statt nur anzeigen: In der Hektik vergisst man es sonst.
- **Löschfristen (Vorschlag, Anwalt prüfen):**
  - Audio: sofort nach erfolgreicher Übergabe, spätestens nach 7 Tagen, auch ohne Freigabe.
  - Transkript und Entwurf: 30 Tage nach Übergabe (für Rückfragen und Fehlersuche), dann gelöscht. Die verbindliche Dokumentation liegt in der Ordinationssoftware.
  - Audit-Log: ohne Gesprächsinhalte, nur Metadaten, Aufbewahrung nach Vorgabe des Anwalts.
- **Audit-Log** als Tabelle, in die nur angehängt wird. Jeder Eintrag enthält die Prüfsumme des vorherigen (Hash-Kette), sodass nachträgliche Änderungen auffallen. Protokolliert werden: Einwilligung erteilt/widerrufen, Aufnahme Start/Stopp mit Dauer, Entwurf erzeugt (mit Modellversionen), Rückfrage beantwortet, Freigabe, Übergabe, Löschung von Audio/Transkript, Anmeldungen, Änderungen an Regeln und Lernbausteinen.
- **Technische Protokolle** (Fehler, Laufzeiten) enthalten keine Gesprächsinhalte und keine Namen, nur IDs.

### 3.12 Lernen nur mit Zustimmung

Kein Nachtrainieren der Modelle im Pilot. Lernen heißt: **Bausteine im festen Prompt-Teil und in den Regeln ändern**, und jede Änderung braucht eine Freigabe in der Zentrale.

| Baustein | Woher der Vorschlag kommt | Wirkt auf |
|---|---|---|
| Vokabular | Wörter, die in Freigaben wiederholt korrigiert wurden | Whisper-Kontext, LLM-Glossar |
| Stilbeispiele | Freigegebene Einträge, bei denen die Ärztin / der Arzt den Text umformuliert hat; pseudonymisiert | Beispiele im LLM-Prompt |
| Regelvorschläge | Leistungen, die in der Freigabe wiederholt ergänzt oder gestrichen wurden | Regel-Engine |

Jeder Baustein ist versioniert. Jeder Entwurf speichert, mit welchen Bausteinversionen er entstand. Warum: Wenn die Qualität plötzlich sinkt, kann man auf die letzte gute Version zurück, und man kann erklären, warum ein Entwurf so aussah.

Warum kein Fine-Tuning: braucht viele Daten, Rechenzeit, eine eigene rechtliche Grundlage für die Nutzung von Patientendaten zum Training und macht das Verhalten schwer nachvollziehbar. Prompt-Bausteine sind sofort wirksam, sofort rückgängig zu machen und lesbar.

### 3.13 Sicherheit im LAN

- **TLS überall**, auch im LAN. Eigene kleine Zertifizierungsstelle; das Stammzertifikat wird auf iPads und Zentrale als Profil installiert. Warum: Audio und Gesundheitsdaten im WLAN unverschlüsselt sind nicht vertretbar, und iPad-Apps verlangen ohnehin HTTPS.
- **Geräte-Kopplung:** Jedes iPad wird einmalig mit einem Code gekoppelt und ist einem Raum zugeordnet. Anmeldung auf dem iPad mit kurzer PIN (Handschuhe!), in der Zentrale mit Passwort. Rollen: Arzt/Ärztin, Assistenz, Verwaltung, Admin.
- **Netz:** Server nimmt nur Verbindungen aus dem Praxis-LAN an. Ausgehender Verkehr per Firewall gesperrt, außer in einem bewusst geöffneten Update-Fenster.
- **Sicherung:** Nächtliche verschlüsselte Kopie der Datenbank (ohne Audio) auf eine externe Platte. Audio wird nie gesichert, weil es kurzlebig sein soll.
- **Ausfall:** Wenn der Mac mini ausfällt, arbeitet die Praxis wie vorher weiter. Chairside ist eine Ergänzung, kein Pflichtsystem. Eine kleine USV ist trotzdem sinnvoll, damit laufende Aufnahmen nicht abreißen.

### 3.14 Tagesplan und Patientenstammdaten

Entschieden (Alex, 5.12.): Chairside liest den Tagesplan aus der Ordinationssoftware. Die Zentrale zeigt ihn an. **Ich empfehle weiterhin, keinen zweiten Kalender und keine zweite Patientenkartei zu bauen**, sondern den Tagesplan aus der Ordinationssoftware zu lesen (Export, Schnittstelle oder notfalls Abtippen der Termine am Morgen). Warum: Zwei Kalender laufen nach wenigen Tagen auseinander, und Chairside würde dann doch zum führenden System mit allen Pflichten. Siehe Frage F11.

---

## 4. Datenmodell (vereinfacht)

```
praxis(id, name, einstellungen_json)
benutzer(id, name, rolle, pin_hash, passwort_hash, stimmprofil_id?, aktiv)
stimmprofil(id, benutzer_id, embedding_verschluesselt, einwilligung_am, erstellt_am)
raum(id, name)
geraet(id, raum_id, name, oeffentlicher_schluessel, gekoppelt_am, aktiv)

patient(id, externe_id, anzeigename_verschluesselt)        -- nur Verweis auf Ordinationssoftware
einwilligung(id, patient_id, textversion, umfang_json, eingeholt_von, eingeholt_am,
             form, widerrufen_am?)

termin(id, patient_id, raum_id, behandler_id, beginn, ende, quelle)
behandlung(id, termin_id?, patient_id, raum_id, behandler_id, status,
           aufnahme_start, aufnahme_ende, modellversionen_json, bausteinversionen_json)

audio_datei(id, behandlung_id, pfad, schluessel_verschluesselt, dauer_s, sha256, geloescht_am?)
abschnitt(id, behandlung_id, kanal, start_ms, ende_ms, sprecher, sprecher_sicherheit,
          text, text_normalisiert, ueberlappend)

entwurf(id, behandlung_id, version, json, erzeugt_am, erzeugt_von)   -- 'modell' oder benutzer_id
rueckfrage(id, entwurf_id, feld_pfad, grund, zitate_json, vorschlaege_json,
           antwort?, beantwortet_von?, beantwortet_am?)
leistung_vorschlag(id, entwurf_id, position, anzahl, zahn?, regel_id, regel_version, quelle_feld,
                   status)   -- vorgeschlagen | bestaetigt | gestrichen | manuell
freigabe(id, behandlung_id, entwurf_version, benutzer_id, zeitpunkt, sha256_eintrag)
uebergabe(id, behandlung_id, adapter, status, versuche, letzte_meldung, zeitpunkt)

regel(id, version, yaml, aktiv, freigegeben_von, freigegeben_am)
lernbaustein(id, typ, version, inhalt, quelle_json, status, freigegeben_von?, freigegeben_am?)

job(id, typ, nutzlast_json, status, prioritaet, versuche, nicht_vor, gesperrt_von?, erstellt_am)
audit(id, zeitpunkt, akteur, aktion, objekt_typ, objekt_id, details_json, hash_vorher, hash)
```

---

## 5. Schnittstellen (API)

REST unter `/api/v1`, WebSockets unter `/ws`. OpenAPI wird automatisch erzeugt; daraus entsteht der Swift-Client für die iPad- und Mac-App.

**Behandlungsraum (iPad)**
- `GET  /raeume/{id}/tagesplan` – Termine heute
- `POST /behandlungen` – Behandlung zu Termin anlegen (prüft Einwilligung)
- `WS   /ws/aufnahme/{behandlung_id}` – Audio-Blöcke rein, Bestätigungen und Live-Status raus
- `POST /behandlungen/{id}/stopp`
- `GET  /behandlungen/{id}/entwurf` – aktueller Entwurf mit Zitaten
- `POST /rueckfragen/{id}/antwort`
- `POST /behandlungen/{id}/freigabe`
- `WS   /ws/raum/{id}` – Ereignisse (Entwurf fertig, neue Rückfrage, Übergabe ok)

**Zentrale**
- `GET/POST /patienten/{id}/einwilligungen`, `POST /einwilligungen/{id}/widerruf`
- `GET  /behandlungen?status=…&datum=…`
- `GET/PUT /regeln`, `GET /lernbausteine?status=vorgeschlagen`, `POST /lernbausteine/{id}/freigabe`
- `POST /uebergaben/{id}/wiederholen`
- `GET  /audit?…` (nur Admin)
- `GET  /system/status` – Warteschlange, GPU-Auslastung, Speicherplatz, letzte Sicherung

---

## 6. JSON-Schema des Eintrags (Beispiel mit Platzhaltern)

```json
{
  "anlass": {
    "text": "Schmerzen beim Kauen unten links seit einer Woche",
    "belege": [{"abschnitt": "a-0007", "zitat": "seit einer Woche tut's unten links beim Beißen weh"}]
  },
  "befunde": [
    {
      "zahn_fdi": "36",
      "flaechen": ["M", "O"],
      "beschreibung": "Füllung undicht",
      "belege": [{"abschnitt": "a-0012", "zitat": "die Füllung auf dem Sechser ist undicht"}]
    }
  ],
  "therapie": [
    {
      "typ": "fuellung",
      "zahn_fdi": "36",
      "flaechen": ["M", "O"],
      "material": "Komposit",
      "anaesthesie": {"art": "Leitung", "praeparat": "[Platzhalter]"},
      "belege": [{"abschnitt": "a-0019", "zitat": "wir machen das mit Komposit neu"}]
    }
  ],
  "aufklaerung": [
    {
      "thema": "Risiken Füllung",
      "inhalt": "Mögliche Empfindlichkeit, eventuell Wurzelbehandlung später",
      "patient_reaktion": "einverstanden",
      "belege": [{"abschnitt": "a-0016", "zitat": "es kann sein, dass er danach ein paar Tage empfindlich ist"}]
    }
  ],
  "folgetermin": {
    "wann": "in 2 Wochen",
    "zweck": "Kontrolle",
    "belege": [{"abschnitt": "a-0031", "zitat": "schauen wir in zwei Wochen nochmal drauf"}]
  },
  "nicht_zuordenbar": [
    {"abschnitt": "a-0022", "zitat": "…und dann der da hinten auch…", "grund": "Zahn unklar"}
  ]
}
```

Leistungen stehen bewusst **nicht** im Modell-Schema. Sie werden von der Regel-Engine aus `therapie` abgeleitet (Abschnitt 3.9).

---

## 7. Leistung und Kapazität

Alle Zahlen sind **Schätzungen, nicht gemessen**. Der erste Prototyp muss sie auf dem echten Mac mini messen.

| Schritt | Annahme | Folge |
|---|---|---|
| Whisper turbo auf M4 Pro | deutlich schneller als Echtzeit | 4 Räume live sollten gehen; muss gemessen werden |
| LLM-Endentwurf, 20 min Gespräch (~4 000 Token Transkript) | 15–60 s | Akzeptabel, wenn der Entwurf fertig ist, bevor die Ärztin / der Arzt im nächsten Raum ist |
| Speicher | Whisper ~2 GB, Diarisierung <1 GB, LLM 18–35 GB, Rest System/Puffer | 64 GB reichen, aber kein zweites großes Modell daneben |

**Vorrangregeln für die GPU:** (1) Live-Transkription vor (2) Endentwurf vor (3) Lernvorschläge. Lernvorschläge laufen nachts. Warum: Eine stockende Live-Transkription baut Rückstau auf, ein Entwurf, der 30 s später kommt, stört kaum.

---

## 8. Recht und Regulatorik – technische Umsetzung

> Anwalt prüfen. Hier steht nur, was die Technik dazu beiträgt.

| Anforderung | Technische Maßnahme |
|---|---|
| DSGVO Art. 9 (Gesundheitsdaten) | Nur lokal, verschlüsselt, Rollen, Löschfristen, Audit-Log |
| Einwilligung zur Aufnahme | Gesperrter Aufnahmeknopf ohne gültige Einwilligung, Widerruf mit Löschung |
| DSFA | Dieses Dokument plus Datenflussdiagramm als Grundlage; die DSFA selbst schreibt die Praxis mit Anwalt/Datenschutzberatung |
| MDR | Keine Diagnose- und Therapievorschläge: Zitatpflicht, Prüfcode filtert, Schema ohne Felder für Empfehlungen. Zweckbestimmung schriftlich festhalten |
| AI Act Transparenz | Patient:innen werden informiert, dass KI transkribiert und zusammenfasst; im Entwurf ist sichtbar, was vom Modell stammt und was Menschen geändert haben |
| Stimmprofile (biometrisch) | Nur Mitarbeitende, nur mit Einwilligung, löschbar |
| Dokumentationspflicht | Verbindlich in der Ordinationssoftware; Chairside als Zuarbeit. Ob das so trägt, klärt der Anwalt |

---

## 9. Was schwierig ist (ehrlich)

1. **Dialekt und Lärm.** Der größte Unsicherheitsfaktor. Wenn Whisper bei echten Aufnahmen mehr als gelegentlich danebenliegt, bricht „null Nacharbeit" zusammen. Erst messen, dann weiterbauen.
2. **Native Apps statt Web.** Löst das Stereo-Problem, heißt aber: Xcode, Apple-Developer-Konto, App-Verteilung per TestFlight, Hintergrundaufnahme auf dem iPad. Machbar, aber Arbeit, und gebaut werden kann nur auf einem Mac.
3. **Übergabe an die Ordinationssoftware.** Ohne offizielle Schnittstelle bleibt es Kopieren oder ein zerbrechlicher Agent. Das ist eher eine Frage an den Hersteller als an uns.
4. **„Null Nacharbeit" ist ein Ziel, kein Startzustand.** Realistisch ist am Anfang: lesen, ein, zwei Rückfragen antippen, freigeben. Die Rückfragen sind genau die Nacharbeit, die wir in Kauf nehmen, statt Fehler zu riskieren.
5. **Kein Diktat.** Weil alles aus dem normalen Gespräch kommt, muss das Modell Zahn, Flächen und Therapie aus Nebensätzen zusammensetzen. Das ist schwerer als ein Diktat und erzeugt mehr Rückfragen. Eine kurze Gewohnheit wie „Zusammenfassung: sechsunddreißig, MO, Komposit“ am Ende würde viel helfen, ist aber eine Bitte an die Ärzt:innen, kein Muss.
6. **Regelsatz für Leistungen.** Fachlich aufwändig und nur mit der Praxis zusammen machbar. Ohne gute Regeln ist das Leistungsfeld wertlos.
7. **Ein einziger Rechner.** Einfach, aber ein Ausfall stoppt Chairside. Akzeptabel, weil die Praxis ohne Chairside weiterarbeiten kann.

---

## 10. Reihenfolge der Umsetzung

| Phase | Inhalt | Ergebnis |
|---|---|---|
| 0. Messen | Mikrofon-Test im echten Raum mit DJI Mic 2 (interne Aufnahme der Sender reicht), 20–30 Probeausschnitte mit Einwilligung oder gespielt; Whisper-Varianten auf Tiroler Dialekt vergleichen; DJI-Rauschfilter an/aus | Entscheidung: reicht die Erkennung? Welcher Aufnahmeweg? |
| 1. Pipeline-Prototyp | Kommandozeile am Mac: Audiodatei rein, Transkript + Entwurf + Rückfragen raus | Qualität messbar, Prompt und Schema stabil |
| 2. Server-Gerüst | FastAPI, SQLite, Jobs, Audit, Einwilligung, Auth, TLS | Lauffähiger Dienst ohne UI |
| 3. Aufnahme live | Native iPad-App (SwiftUI) mit Aufnahme, Puffer, abschnittsweise ASR | Echte Behandlung erzeugt Live-Transkript |
| 4. Freigabe | Rückfragen, Freigabe, Kopieren in die Ordinationssoftware | Erster vollständiger Durchlauf im Pilot |
| 5. Regeln und Leistungen | Regel-Engine, erster Regelsatz mit der Praxis | Leistungsvorschläge |
| 6. Lernen | Vokabular, Stilbeispiele, Regelvorschläge mit Freigabe | Qualität steigt messbar |
| 7. Übergabe automatisch | Schnittstelle oder Agent | Kein Kopieren mehr |

Phase 0 und 1 entscheiden, ob sich der Rest lohnt. Ich würde vorher nichts von Phase 2 bauen.

---

## 11. Offene Fragen

**Praxis und Ablauf**
- ~~F1~~ 2–3 Räume, 2 Ärzt:innen.
- ~~F2~~ Assistenz redet mit, vorerst ohne Mikro. Offen: Soll sie im Transkript als eigene Sprecherin vorkommen?
- ~~F3~~ DJI Mic 2, Empfänger am iPad. Offen: Wie gut ist das WLAN in den Räumen?
- ~~F4~~ ca. 30 min. (Ursprünglich: Wie lang ist eine typische Behandlung, und wie viele gibt es am Tag?)
- ~~F5~~ einmal pro Patient:in; offen, wer sie einholt. (Ursprünglich: Wer holt die Aufnahme-Einwilligung ein (Rezeption beim Erstkontakt, Assistenz im Raum)? Einmalig oder pro Besuch?)
- ~~F6~~ Die Ärztin / der Arzt liest und gibt frei; Endentwurf reicht vorerst. (Ursprünglich: Reicht ein Entwurf nach dem Ende, oder soll während der Behandlung eine Live-Vorschau mitlaufen?)
- **F7** Wer gibt frei: nur die behandelnde Ärztin / der behandelnde Arzt, oder auch eine Vertretung?

**Sprache**
- ~~F8~~ Tirol, starker Dialekt; sonst nur Englisch. (Ursprünglich: Wie stark ist der Dialekt im Gespräch, bei der Ärztin / dem Arzt und bei den Patient:innen? Gibt es oft andere Sprachen (z. B. Englisch, BKS, Türkisch)?)
- ~~F9~~ kein Diktat. (Ursprünglich: Diktiert die Ärztin / der Arzt Befunde schon heute (z. B. „sechsunddreißig MO Karies") oder ergibt sich alles aus dem Gespräch?)

**Bestehende Software**
- **F10** (noch offen) Welche Ordinationssoftware läuft in der Praxis, welche Version, auf welchem Rechner? Gibt es dort eine Import-Schnittstelle oder einen Ansprechpartner beim Hersteller?
- ~~F11~~ Chairside liest den Tagesplan aus der Ordinationssoftware.
- **F12** Wer erstellt mit uns den ersten Regelsatz für Leistungen, und für welche Behandlungen zuerst (Vorschlag: die zehn häufigsten)?
- ~~F13~~ überwiegend privat.

**Technik**
- **F14** Ist der Mac mini schon da, und darf er ausschließlich für Chairside laufen?
- **F15** Gibt es jemanden in der Praxis oder einen IT-Dienstleister, der Netzwerk, Zertifikate auf den iPads und Sicherungen betreuen kann?
- ~~F16~~ Alles nativ (iPad und Mac).
- ~~F17~~ Alex und Claude gemeinsam, gebaut auf Alex' Mac. (Ursprünglich: Wer programmiert: du allein, mit mir, oder mit weiteren Leuten? Davon hängt ab, wie viel Struktur und Tests am Anfang sinnvoll sind.)

**Recht**
- **F18** (noch offen: Anwalt und Datenschutz noch nicht beauftragt) Gibt es schon eine Anwältin / einen Anwalt oder eine Datenschutzberatung für die DSFA und die Einwilligungstexte?
- **F19** Wie lange dürfen bzw. sollen Transkripte nach der Übergabe in Chairside bleiben (Vorschlag 30 Tage)?
- **F20** Sollen freigegebene, pseudonymisierte Einträge als Stilbeispiele verwendet werden dürfen? Das braucht eine eigene Einwilligung und eine rechtliche Prüfung.
