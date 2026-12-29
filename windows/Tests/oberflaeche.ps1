# Bedient die fertige EXE (--probe) auf einem echten Windows: vorbereiten, Strg+F9, Rückfragen, Ergebnis prüfen.
# Sucht Fenster über Win32 und klickt mit der echten Maus, wie ein Mensch.
# Aufruf: pwsh -STA -File windows/Tests/oberflaeche.ps1 -Exe PFAD -Bilder ORDNER
param([string]$Exe, [string]$Bilder)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
Add-Type -TypeDefinition @'
using System; using System.Runtime.InteropServices; using System.Text; using System.Collections.Generic;
public static class W {
    delegate bool P(IntPtr h, IntPtr l);
    [StructLayout(LayoutKind.Sequential)] struct R { public int l, t, r, b; }
    [DllImport("user32.dll")] static extern bool EnumWindows(P p, IntPtr l);
    [DllImport("user32.dll")] static extern bool EnumChildWindows(IntPtr h, P p, IntPtr l);
    [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
    [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr h, out R r);
    [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetClassName(IntPtr h, StringBuilder s, int n);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern IntPtr SendMessage(IntPtr h, uint m, IntPtr w, StringBuilder s);
    [DllImport("user32.dll")] static extern bool SetCursorPos(int x, int y);
    [DllImport("user32.dll")] static extern void mouse_event(uint f, int x, int y, uint d, IntPtr e);
    [DllImport("user32.dll")] public static extern void keybd_event(byte v, byte s, uint f, IntPtr e);
    public static List<IntPtr> Alle(int pid) {
        var l = new List<IntPtr>();
        P nimm = (h, _) => { if (IsWindowVisible(h)) l.Add(h); return true; };
        EnumWindows((h, _) => { uint p; GetWindowThreadProcessId(h, out p);
            if (p == pid && IsWindowVisible(h)) { l.Add(h); EnumChildWindows(h, nimm, IntPtr.Zero); } return true; }, IntPtr.Zero);
        return l;
    }
    public static string Text(IntPtr h) { var s = new StringBuilder(4096); SendMessage(h, 0x0D, (IntPtr)s.Capacity, s); return s.ToString(); }
    public static string Klasse(IntPtr h) { var s = new StringBuilder(256); GetClassName(h, s, 256); return s.ToString(); }
    public static int Zeilen(IntPtr h) { return (int)SendMessage(h, 0x018B, IntPtr.Zero, null); }
    // dx, dy ab der linken oberen Ecke; negativ = Mitte
    public static void Klick(IntPtr h, int dx, int dy) {
        R r; GetWindowRect(h, out r);
        SetCursorPos(dx < 0 ? (r.l + r.r) / 2 : r.l + dx, dy < 0 ? (r.t + r.b) / 2 : r.t + dy);
        System.Threading.Thread.Sleep(100);
        mouse_event(2, 0, 0, 0, IntPtr.Zero); mouse_event(4, 0, 0, 0, IntPtr.Zero);
    }
}
'@
New-Item -ItemType Directory -Force $Bilder | Out-Null
$aus = Join-Path ([IO.Path]::GetTempPath()) "kartei-$PID.txt"

function Bild($name) {
    $r = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
    $b = New-Object System.Drawing.Bitmap $r.Width, $r.Height
    $g = [System.Drawing.Graphics]::FromImage($b)
    $g.CopyFromScreen(0, 0, 0, 0, $b.Size)
    $b.Save((Join-Path $Bilder "$name.png")); $g.Dispose(); $b.Dispose()
}
function Warte($prozess, $was, [scriptblock]$passt) {
    $ende = (Get-Date).AddSeconds(15)
    while ((Get-Date) -lt $ende) {
        foreach ($h in [W]::Alle($prozess.Id)) { if (& $passt $h) { return $h } }
        Start-Sleep -Milliseconds 200
    }
    Bild 'fehler'
    Write-Host "Prozess beendet: $($prozess.HasExited)"
    foreach ($h in [W]::Alle($prozess.Id)) { Write-Host "Fenster: $([W]::Klasse($h)) '$([W]::Text($h))'" }
    throw "Nicht gefunden: $was"
}
function Suche($prozess, $name) { Warte $prozess $name { param($h) [W]::Text($h) -eq $name } }
function Klick($h) { [W]::Klick($h, -1, -1) }
function WaehleErsten($anzahl) {
    $l = Warte $app "Liste mit $anzahl Einträgen" { param($h) [W]::Klasse($h) -match 'LISTBOX' -and [W]::Zeilen($h) -eq $anzahl }
    [W]::Klick($l, 60, 20); Start-Sleep -Milliseconds 500
}
function Taste {
    # Links am Rand, dort verdeckt das Chairside-Fenster das Ziel nicht
    $feld = Warte $ziel 'Textfeld' { param($h) [W]::Klasse($h) -match 'EDIT' }
    [W]::Klick($feld, 15, 150); Start-Sleep -Milliseconds 400
    [W]::keybd_event(0x11, 0, 0, [IntPtr]::Zero); [W]::keybd_event(0x78, 0, 0, [IntPtr]::Zero)
    [W]::keybd_event(0x78, 0, 2, [IntPtr]::Zero); [W]::keybd_event(0x11, 0, 2, [IntPtr]::Zero)
}
function Pruefe($ok, $was) { if (-not $ok) { Bild 'fehler'; throw "FEHLER: $was" }; Write-Host "ok: $was" }
function Kartei { if (Test-Path $aus) { [IO.File]::ReadAllText($aus) } else { '' } }

$ziel = Start-Process pwsh -PassThru -ArgumentList '-STA', '-NoProfile', '-File', "`"$PSScriptRoot/ziel.ps1`"", '-Titel', '"Kartei Platzhalter Anna (0001)"', '-Aus', "`"$aus`""
$app = Start-Process $Exe -PassThru -ArgumentList '--probe'
try {
    # 1. Richtige Kartei: Nummer und Name stehen im Titel
    WaehleErsten 2
    [void](Suche $app 'Platzhalter Anna (Jahrgang 1980)')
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
    Klick (Suche $app 'Eintrag links auswählen'); Start-Sleep -Milliseconds 500 # Chairside nach vorne holen
    WaehleErsten 1
    [void](Suche $app 'Platzhalter Bernd (Jahrgang 1975)')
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
