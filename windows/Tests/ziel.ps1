# Steht im Oberflächentest für die Ordinationssoftware: ein Fenster mit Titel und Textfeld.
param([string]$Titel, [string]$Aus)
Add-Type -AssemblyName System.Windows.Forms
$f = New-Object System.Windows.Forms.Form
$f.Text = $Titel; $f.Width = 520; $f.Height = 320; $f.StartPosition = 'Manual'; $f.Left = 10; $f.Top = 10
$t = New-Object System.Windows.Forms.TextBox
$t.Multiline = $true; $t.Dock = 'Fill'; $t.AccessibleName = 'Kartei'
$t.Add_TextChanged({ [IO.File]::WriteAllText($Aus, $t.Text) })
$f.Controls.Add($t)
[void]$f.ShowDialog()
