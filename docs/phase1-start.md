# Phase 1 starten (M0 messen, M1 Pipeline-Prototyp)

Stand: 6. Dezember 2026. Alles läuft lokal am Mac, nichts geht ins Internet außer dem einmaligen Laden der Modelle.

## Was Phase 1 ist und was nicht

**Drin** (laut Backend-Plan, Abschnitt 14 und 13.1a):

- **M0 Messen:** Spracherkennung mehrerer Modelle auf eigenen Aufnahmen vergleichen (Wortfehlerrate, Zahnnummern, Fachbegriffe, Geschwindigkeit). Werkzeug für den Rollenspiel-Tag, Golden-Set-Format, Bericht nur mit Zahlen.
- **M1 Pipeline-Prototyp (Code komplett, Abnahme erst auf dem Server):** `chairside verarbeite aufnahme.wav` → Transkript mit Sprecher (über den Kanal), Zahnnummern und Flächen, Entwurf nach festem JSON-Schema mit Zitatpflicht, Prüfregeln V1–V14, Rückfragen, Leistungen nach Platzhalter-Regeln, Kartei-Text zum Kopieren.
- Ein **kleines Sprachmodell** (Qwen 3.5, 9 B) hinter einer Schnittstelle. Das große Modell auf dem Server ist später nur ein anderer Eintrag in `chairside.toml`.

**Bewusst nicht drin** (kommt ab M2/M3, Plan 14): Apps, Datenbank, Login, Verschlüsselung, Kalender, automatische Übergabe. Ein Stimmprofil (pyannote) kommt erst, wenn es echte Aufnahmen zum Einstellen gibt; bis dahin bestimmt der Kanal die Sprecherrolle.

**Ehrlich:** Die Qualität des Entwurfs mit dem kleinen Modell sagt wenig über das Zielmodell. Sie zeigt, dass alles zusammenspielt und dass die Prüfung Fehler abfängt. Die Zahlen für die M1-Abnahme kommen erst vom Server.

## 1. Einmalig einrichten (ca. 20 min plus Downloads)

**Am einfachsten mit einem Befehl** (macht alles aus diesem Abschnitt, siehe [entwicklung.md](entwicklung.md)):

```bash
bash -c "$(curl -fsSL https://raw.githubusercontent.com/PuffyBooy/Chairside/main/scripts/setup-mac.sh)"
```

Oder Schritt für Schritt im Terminal am MacBook:

```bash
# Apple-Entwicklerwerkzeuge (git, Compiler)
xcode-select --install

# Homebrew, falls noch nicht da: Befehl von https://brew.sh kopieren

# Werkzeuge
brew install uv git ollama
brew services start ollama

# kleines Sprachmodell laden (ca. 6–7 GB). Bei nur 8 GB RAM stattdessen qwen3.5:4b
ollama pull qwen3.5:9b
```

Arbeitsspeicher nachsehen: Apple-Menü → „Über diesen Mac“.

**Wichtig für den Datenschutz:** Das Repo **nicht** in „Dokumente“ oder „Schreibtisch“ legen, wenn iCloud diese Ordner synchronisiert. Sonst landen Aufnahmen in der Cloud. Zum Beispiel `~/Entwicklung` verwenden. FileVault einschalten (Systemeinstellungen → Datenschutz & Sicherheit).

```bash
mkdir -p ~/Entwicklung && cd ~/Entwicklung
git clone https://github.com/PuffyBooy/Chairside.git
cd Chairside/server
uv sync --extra mac --extra silero      # Python, Whisper (MLX), Silero VAD
cp chairside.toml.beispiel chairside.toml
uv run chairside einrichtung            # prüft alles und sagt, was fehlt
```

## 2. Ausprobieren in drei Stufen

**a) Ohne Modelle** (Sekunden): eine erfundene Behandlung mit einer absichtlich fehlerhaften Modellantwort.

```bash
uv run chairside verarbeite ../beispiele/rollenspiel-01.transkript.json \
  --llm fake:../beispiele/rollenspiel-01.modellantwort.json
```

Erwartet: Der geratene Zahn („oben der Sechser“ → 26) wird zur Rückfrage mit den Knöpfen 16 und 26, die erfundene „Empfehlung“ wird entfernt. Genau dafür ist die Prüfung da.

**b) Mit dem kleinen Sprachmodell** (ca. 1–3 min):

```bash
uv run chairside verarbeite ../beispiele/rollenspiel-01.transkript.json
```

**c) Mit Audio, ganz durch** (der erste Lauf lädt Whisper, ca. 1,6 GB):

```bash
uv run chairside testaudio ../beispiele/rollenspiel-02.transkript.json ../daten/golden-test/synth-02
uv run chairside verarbeite ../daten/golden-test/synth-02/aufnahme.wav --kopieren
```

`testaudio` erzeugt mit der Mac-Sprachausgabe eine Stereo-Aufnahme (links Ärzt:in, rechts Patient:in). Das ist Hochdeutsch ohne Lärm, also viel leichter als die Praxis; es testet nur, dass der Weg funktioniert. `--kopieren` legt den Kartei-Text in die Zwischenablage.

Jeder Lauf schreibt einen Ordner unter `ausgabe/` mit `ergebnis.md` (zum Lesen), `transkript.txt`, `entwurf.json`, `rueckfragen.json`, `leistungen.json` und `kartei.txt`. `ausgabe/` und `daten/` sind in `.gitignore`.

## 3. Eigene Probeaufnahmen mit dem DJI Mic 2 (vor dem Praxistag)

Zwei, drei Aufnahmen zu Hause, du als Ärzt:in, jemand anderes als Patient:in, nach einem Szenario aus [m0-aufnahmetag.md](m0-aufnahmetag.md). Zwei Wege, beide testen:

1. **Über den Empfänger:** Empfänger per USB-C an den Mac, Stereo-Modus (Sender 1 = links = Ärzt:in, Sender 2 = rechts = Patient:in). Aufnehmen mit Audacity (kostenlos), 48 kHz, 2 Kanäle, als WAV exportieren.
2. **Interne Aufnahme der Sender:** an beiden Sendern einschalten, danach die zwei Dateien zusammenlegen; der zeitliche Versatz wird automatisch ausgeglichen:

   ```bash
   uv run chairside kombiniere sender1.wav sender2.wav ../daten/golden-test/probe-01/aufnahme.wav
   ```

Dann `uv run chairside transkribiere ../daten/golden-test/probe-01/aufnahme.wav` und anschauen. Die Rauschunterdrückung des DJI einmal an, einmal aus.

## 4. Golden Set und Auswertung (M0)

Format: [eval/README.md](../eval/README.md). Pro Aufnahme ein Ordner mit `aufnahme.wav` und von Hand korrigiertem `referenz_arzt.txt` / `referenz_patient.txt`. Tipp: Mit `transkribiere` einen Rohtext erzeugen und ihn dann korrigieren, statt alles abzutippen.

```bash
# M0: Spracherkennung vergleichen
uv run chairside eval asr --set ../daten/golden-v1 --modelle mlx-whisper,mlx-whisper-german
# optional, experimentell: Voxtral Mini (uv sync --extra voxtral, lädt ca. 9 GB)
uv run chairside eval asr --set ../daten/golden-v1 --modelle voxtral-mini

# M1: Extraktion messen (braucht referenz_eintrag.json und referenz_transkript.json)
uv run chairside eval extraktion --set ../daten/golden-v1
```

Berichte landen in `eval/berichte/` und enthalten nur Zahlen; die dürfen ins Repo. Alles mit Inhalten liegt in `daten/…/_ergebnisse/` und bleibt lokal.

## 5. Laptop mit RTX 3080 (optional)

Nur nötig, um den NVIDIA-Weg offen zu halten. Für M0 reicht der Mac. Unter Windows: uv installieren (`powershell -c "irm https://astral.sh/uv/install.ps1 | iex"`), dann `uv sync --extra nvidia` und `--modelle faster-whisper`. faster-whisper braucht die CUDA-Bibliotheken cuBLAS 12 und cuDNN 9; unter Windows ist das erfahrungsgemäß fummelig (Anleitung im faster-whisper-README). Wenn es hakt: weglassen.

## 6. Nützliche Befehle

| Befehl | Was |
|---|---|
| `uv run chairside --help` | alle Befehle |
| `uv run chairside einrichtung` | prüft Installation, Ollama, Modell |
| `uv run chairside verarbeite DATEI [--asr …] [--llm …]` | Aufnahme oder Transkript → Ergebnis |
| `uv run chairside transkribiere DATEI [--asr …]` | nur Spracherkennung |
| `uv run chairside kombiniere S1.wav S2.wav ZIEL.wav` | DJI-Sender zusammenlegen |
| `uv run chairside eval asr/extraktion --set ORDNER` | Auswertung mit Bericht |
| `uv run chairside regeln` | Testfälle der Leistungsregeln |
| `uv run pytest -q` | alle Tests (ohne Modelle, ca. 2 s) |

## Wenn etwas nicht geht

- `Ollama nicht erreichbar`: `brew services start ollama`, dann `uv run chairside einrichtung`.
- `mlx-whisper fehlt`: `uv sync --extra mac`.
- Der erste Whisper-Lauf hängt scheinbar: Er lädt das Modell (1,6 GB) von Hugging Face. Danach ohne Internet.
- Entwurf leer, Rückfrage `extraktion_fehlgeschlagen`: Das kleine Modell hat zweimal ungültiges JSON geliefert. Mit `-v` erneut laufen lassen; `ergebnis.md` listet die Fehler. Mit `qwen3.5:9b` passiert das seltener als mit `4b`.
- Einen Fehler bitte mit `ergebnis.md` melden, **nicht** mit Audio oder Transkript, sobald echte Stimmen drin sind.
