# Bedient die fertige EXE (--probe) auf einem echten Windows: vorbereiten, Strg+F9, Rückfragen, Ergebnis prüfen.
# Läuft mit Windows PowerShell 5.1: Nur dort sieht UI Automation die einzelnen Bedienelemente von WinForms.
# Deshalb hat diese Datei ein BOM, sonst liest 5.1 die Umlaute falsch.
# Aufruf: powershell -STA -ExecutionPolicy Bypass -File windows/Tests/oberflaeche.ps1 -Exe PFAD -Bilder ORDNER
param([string]$Exe, [string]$Bilder)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms, System.Drawing, UIAutomationClient, UIAutomationTypes
Add-Type -Namespace T -Name N -MemberDefinition '[DllImport("user32.dll")] public static extern void keybd_event(byte v, byte s, uint f, System.IntPtr e);'
$A = [System.Windows.Automation.AutomationElement]
$Baum = [System.Windows.Automation.TreeScope]
New-Item -ItemType Directory -Force $Bilder | Out-Null
$aus = Join-Path ([IO.Path]::GetTempPath()) "kartei-$PID.txt"

function Bild($name) {
    $r = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
    $b = New-Object System.Drawing.Bitmap $r.Width, $r.Height
    $g = [System.Drawing.Graphics]::FromImage($b)
    $g.CopyFromScreen(0, 0, 0, 0, $b.Size)
    $b.Save((Join-Path $Bilder "$name.png")); $g.Dispose(); $b.Dispose()
}
function Suche($prozess, $name, $sekunden = 15) {
    $bed = New-Object System.Windows.Automation.AndCondition(
        (New-Object System.Windows.Automation.PropertyCondition($A::ProcessIdProperty, $prozess.Id)),
        (New-Object System.Windows.Automation.PropertyCondition($A::NameProperty, $name)))
    $ende = (Get-Date).AddSeconds($sekunden)
    while ((Get-Date) -lt $ende) {
        $e = $A::RootElement.FindFirst($Baum::Descendants, $bed)
        if ($e) { return $e }
        Start-Sleep -Milliseconds 200
    }
    Bild 'fehler'
    Write-Host "Prozess beendet: $($prozess.HasExited)"
    $A::RootElement.FindAll($Baum::Children, [System.Windows.Automation.Condition]::TrueCondition) |
        ForEach-Object { Write-Host "Fenster: $($_.Current.ProcessId) $($_.Current.ClassName) '$($_.Current.Name)'" }
    $meine = New-Object System.Windows.Automation.PropertyCondition($A::ProcessIdProperty, $prozess.Id)
    $A::RootElement.FindAll($Baum::Descendants, $meine) |
        ForEach-Object { Write-Host "  $($_.Current.ControlType.ProgrammaticName) '$($_.Current.Name)'" }
    throw "Nicht gefunden: $name"
}
function Klick($e) { $e.GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern).Invoke() }
function Waehle($e) { $e.GetCurrentPattern([System.Windows.Automation.SelectionItemPattern]::Pattern).Select() }
function Taste {
    (Suche $ziel 'Kartei').SetFocus(); Start-Sleep -Milliseconds 400
    [T.N]::keybd_event(0x11, 0, 0, 0); [T.N]::keybd_event(0x78, 0, 0, 0)
    [T.N]::keybd_event(0x78, 0, 2, 0); [T.N]::keybd_event(0x11, 0, 2, 0)
}
function Pruefe($ok, $was) { if (-not $ok) { Bild 'fehler'; throw "FEHLER: $was" }; Write-Host "ok: $was" }
function Kartei { if (Test-Path $aus) { [IO.File]::ReadAllText($aus) } else { '' } }

$ziel = Start-Process pwsh -PassThru -ArgumentList '-STA', '-NoProfile', '-File', "`"$PSScriptRoot/ziel.ps1`"", '-Titel', '"Kartei Platzhalter Anna (0001)"', '-Aus', "`"$aus`""
$app = Start-Process $Exe -PassThru -ArgumentList '--probe'
try {
    # 1. Richtige Kartei: Nummer und Name stehen im Titel
    Waehle (Suche $app 'Platzhalter Anna'); Start-Sleep -Milliseconds 500
    Bild '1-auswahl'
    Klick (Suche $app 'Einfügen vorbereiten'); Start-Sleep -Milliseconds 300
    Bild '2-vorbereitet'
    Pruefe ((Kartei) -eq '') 'vor dem Tastendruck steht nichts in der Kartei'
    Taste
    $ja = Suche $app 'Ja, hier einfügen'
    Bild '3-programm'
    Klick $ja
    $ja = Suche $app 'Ja, steht drin'
    Bild '4-angekommen'
    $text = Kartei
    Pruefe ($text.StartsWith('TESTEINTRAG AUS CHAIRSIDE') -and $text.EndsWith('in 6 Monaten, Kontrolle')) 'Text ist vollständig angekommen'
    Pruefe ($text.Contains('ä ö ü ß – „Anführung“')) 'Umlaute stimmen'
    Pruefe (-not [System.Windows.Forms.Clipboard]::ContainsText()) 'Zwischenablage ist wieder leer'
    Klick $ja
    [void](Suche $app 'Eingefügt und bestätigt: Platzhalter Anna')
    Bild '5-fertig'

    # 2. Falsche Kartei: Eintrag für Bernd, offen ist Anna
    Waehle (Suche $app 'Platzhalter Bernd'); Start-Sleep -Milliseconds 300
    Klick (Suche $app 'Einfügen vorbereiten'); Start-Sleep -Milliseconds 300
    Taste
    foreach ($i in 1..3) {
        $knopf = Suche $app 'Prüfen und einfügen'
        if ($i -eq 2) { Bild '6-falsche-kartei' }
        [System.Windows.Forms.SendKeys]::SendWait('0001'); Start-Sleep -Milliseconds 200
        Klick $knopf; Start-Sleep -Milliseconds 700
    }
    [void](Suche $app 'Nicht eingefügt: Die Nummer passt nicht. Bitte prüfen Sie, welche Kartei offen ist.')
    Bild '7-abgelehnt'
    Pruefe ((Kartei) -eq $text) 'in der falschen Kartei steht nichts Neues'
    Pruefe (-not $app.HasExited) 'Programm läuft noch'
}
finally {
    foreach ($p in $app, $ziel) { if (-not $p.HasExited) { $p.Kill() } }
    Remove-Item $aus -ErrorAction SilentlyContinue
}
