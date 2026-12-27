param(
  [string]$Key = 'Extreme',
  [string]$ConfigPath = ''
)
# Chinese mode-name OSD for the Fn+F7 mode switcher (replaces GhostDeck's English profile toast).
# The labels live in a UTF-8 JSON next to this script (osd_labels.json) so this file stays pure
# ASCII: a .ps1 containing CJK must carry a UTF-8 BOM or PowerShell parses it as GBK and breaks.
# Run it detached (daemon uses Start-Process -WindowStyle Hidden); it shows ~1.5s then fades out.
$ErrorActionPreference = 'SilentlyContinue'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing

if ([string]::IsNullOrWhiteSpace($ConfigPath)) { $ConfigPath = Join-Path $PSScriptRoot 'osd_labels.json' }
$json = [System.IO.File]::ReadAllText($ConfigPath, [System.Text.UTF8Encoding]::new($false))
$cfg  = $json | ConvertFrom-Json
$text = [string]$cfg.$Key
if ([string]::IsNullOrWhiteSpace($text)) { $text = $Key }
$sub  = [string]$cfg.sub
$ms   = 1500
if ($cfg.ms) { $ms = [int]$cfg.ms }

$palette = @{ 'Extreme' = '#FF5A3C'; 'Balanced' = '#3C7DFF'; 'Silent' = '#61E7A4'; 'SuperBattery' = '#F5B301' }
$accent = $palette[$Key]
if (-not $accent) { $accent = '#3DE3FF' }

$W = 440; $H = 152
$scr = [System.Windows.Forms.Screen]::PrimaryScreen.WorkingArea

$f = New-Object System.Windows.Forms.Form
$f.FormBorderStyle = 'None'
$f.ShowInTaskbar   = $false
$f.TopMost         = $true
$f.StartPosition   = 'Manual'
$f.BackColor       = [System.Drawing.Color]::FromArgb(22, 24, 29)
$f.Width = $W; $f.Height = $H
$f.Left = [int](($scr.Width - $W) / 2)
$f.Top  = [int]($scr.Height * 0.70)
$f.Opacity = 0.92

$gp = New-Object System.Drawing.Drawing2D.GraphicsPath
$r = 18
$gp.AddArc(0, 0, $r * 2, $r * 2, 180, 90)
$gp.AddArc($W - $r * 2 - 1, 0, $r * 2, $r * 2, 270, 90)
$gp.AddArc($W - $r * 2 - 1, $H - $r * 2 - 1, $r * 2, $r * 2, 0, 90)
$gp.AddArc(0, $H - $r * 2 - 1, $r * 2, $r * 2, 90, 90)
$gp.CloseFigure()
$f.Region = New-Object System.Drawing.Region($gp)

$bar = New-Object System.Windows.Forms.Panel
$bar.Width = 8; $bar.Height = $H - 40; $bar.Left = 26; $bar.Top = 20
$bar.BackColor = [System.Drawing.ColorTranslator]::FromHtml($accent)
$f.Controls.Add($bar)

$hasSub = -not [string]::IsNullOrWhiteSpace($sub)
$lbl = New-Object System.Windows.Forms.Label
$lbl.Left = 54; $lbl.Width = $W - 84
if ($hasSub) {
  $lbl.Top = 28; $lbl.Height = 64
  $lbl.Font = New-Object System.Drawing.Font('Microsoft YaHei UI', 30, [System.Drawing.FontStyle]::Bold)
} else {
  $lbl.Top = 30; $lbl.Height = $H - 60
  $lbl.Font = New-Object System.Drawing.Font('Microsoft YaHei UI', 40, [System.Drawing.FontStyle]::Bold)
}
$lbl.ForeColor = [System.Drawing.Color]::White
$lbl.Text = $text
$f.Controls.Add($lbl)

if ($hasSub) {
  $sl = New-Object System.Windows.Forms.Label
  $sl.Left = 56; $sl.Top = 94; $sl.Width = $W - 84; $sl.Height = 30
  $sl.ForeColor = [System.Drawing.Color]::FromArgb(158, 166, 178)
  $sl.Font = New-Object System.Drawing.Font('Microsoft YaHei UI', 11)
  $sl.Text = $sub
  $f.Controls.Add($sl)
}

$f.Show()
$sw = [System.Diagnostics.Stopwatch]::StartNew()
while ($sw.ElapsedMilliseconds -lt $ms) { [System.Windows.Forms.Application]::DoEvents(); Start-Sleep -Milliseconds 40 }
for ($i = 9; $i -ge 0; $i--) {
  $f.Opacity = ($i / 10.0) * 0.92
  [System.Windows.Forms.Application]::DoEvents()
  Start-Sleep -Milliseconds 28
}
$f.Close()
$f.Dispose()
