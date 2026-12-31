# Einfügehilfe für Windows-PCs

Kleines Windows-Programm für Praxen, deren Ordinationssoftware auf Windows läuft. Es holt freigegebene Einträge vom Chairside-Server und fügt sie auf Tastendruck in die offene Kartei ein. Aufnehmen, prüfen und freigeben kann es nicht.

Es arbeitet mit jedem Programm, in dessen Textfeld sich mit Strg+V einfügen lässt. Es greift nie auf die Datenbank der Ordinationssoftware zu. Gibt es vom Hersteller eine Schnittstelle, ist sie der bessere Weg (Plan 7.4).

## Zuerst ausprobieren, ohne Server

1. `Chairside-Einfuegen.exe` auf den PC kopieren. Eine Installation ist nicht nötig (Windows 10 oder 11).
2. Mit Probedaten starten: Windows-Taste + R, dann `"C:\Pfad\Chairside-Einfuegen.exe" --probe`.
3. In der Ordinationssoftware eine **Testkartei** öffnen, nie eine echte.
4. In Chairside „Platzhalter Anna“ wählen, **Einfügen vorbereiten**, ins Textfeld der Kartei klicken, **Strg+F9**.
5. Bei der Frage nach der Patientennummer `0001` eingeben.

Dabei bitte notieren:
- Kommt der Text vollständig an, mit Umlauten und Zeilenumbrüchen? Gibt es eine Längenbegrenzung?
- Was steht in der Titelleiste, wenn eine Kartei offen ist? Mit Nummer **und** Name entfällt das Abtippen.

Das Programm ist noch nicht signiert. Windows warnt deshalb beim ersten Start („Der Computer wurde durch Windows geschützt“).

## Mit dem Server verbinden

Einmal pro PC: In der Mac-App als Admin **Räume & Geräte → Gerät koppeln → Mac Zentrale**, den Kopplungstext kopieren und am PC einfügen (gilt 10 Minuten). Der PC steht danach als „mac“ in der Geräteliste; einen eigenen Gerätetyp gibt es noch nicht. Im Kopplungstext muss die Adresse stehen, unter der der PC den Server im Praxisnetz erreicht, nicht `localhost`.

Danach meldet sich jede Person mit ihrer PIN an. Einfügen dürfen Ärzt:innen und Assistenz. Nach 15 Minuten ohne Eingabe meldet sich das Programm ab.

**Wichtig:** Beim Anlegen einer Patient:in in Chairside muss die Nummer aus der Ordinationssoftware eingetragen sein. Sonst lehnt die Prüfung jedes Einfügen ab.

## Schutz vor der falschen Kartei

| Prüfung | Verhalten |
|---|---|
| Programm | Beim ersten Mal wird gefragt, welches Programm die Ordinationssoftware ist. In andere Fenster wird nichts eingefügt. |
| Patient:in | Stehen Nummer und voller Name im Fenstertitel, wird eingefügt. Sonst muss die Nummer aus der Ordinationssoftware abgetippt werden. Chairside zeigt sie absichtlich nicht an. Nach drei falschen Nummern ist Schluss. |
| Letzter Moment | Wechselt das Fenster oder sein Titel vor dem Einfügen, wird nichts eingefügt. |
| Doppelt | Jede Vorbereitung gilt für einmal Einfügen und höchstens 5 Minuten. Hat ein anderer PC den Eintrag schon bestätigt, wird nichts eingefügt. |
| Bestätigung | Erst nach „Ja, steht drin“ gilt der Eintrag als übertragen, und der Server löscht die Aufnahme. Der Weg der Prüfung steht im Audit. |

**Grenzen:** Wer die Nummer vom falschen Ort abtippt, umgeht die Prüfung. Wechselt in der Ordinationssoftware die Kartei, ohne dass sich der Fenstertitel ändert, merkt das Programm es nicht. Deshalb bleibt die Kontrolle nach dem Einfügen nötig.

## Datenschutz

- Verbindung nur zum gekoppelten Server im Praxisnetz, mit festgelegtem Zertifikat und ohne Proxy.
- Auf dem PC gespeichert werden Serveradresse, Gerätekennung und der Name der Ordinationssoftware (`%APPDATA%\Chairside\einfuegen.json`), keine Patientendaten. Der Geräteschlüssel liegt nicht exportierbar im Windows-Schlüsselspeicher, wenn möglich im TPM.
- Der Text liegt für etwa 1,5 Sekunden in der Zwischenablage. Er ist für den Windows-Verlauf und den Cloud-Abgleich gesperrt. Andere Programme auf dem PC könnten ihn in dieser Zeit lesen.

## Wenn nichts ankommt

- Läuft die Ordinationssoftware als Administrator, blockiert Windows den Tastendruck. Dann muss auch die Einfügehilfe als Administrator laufen.
- Läuft sie über Remotedesktop, muss die Zwischenablage dort freigegeben sein. Ungetestet.
- Nach „Nein“ bleibt der Eintrag offen und kann noch einmal eingefügt werden. Reste vorher in der Kartei löschen.

## Für die Entwicklung

`windows/Kern` (Logik ohne Windows-Aufrufe), `windows/Einfuegen` (Programm, .NET Framework 4.8), `windows/Tests`. Bauen und testen geht mit dem .NET-SDK auch am Mac: `dotnet build windows/Einfuegen -c Release` und `dotnet test windows/Tests`. Starten geht nur auf Windows. Der Workflow `windows` baut die EXE, testet gegen den echten Server und bedient das Programm auf einem Windows-Rechner. Die fertige EXE hängt dort als Artefakt „Chairside-Einfuegen“.
