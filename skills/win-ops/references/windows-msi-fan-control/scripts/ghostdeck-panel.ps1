# GhostDeck mode panel -- a small clickable window for the three fan modes.
# Pin THIS (its shortcut) to the taskbar / desktop and you get a real button:
# click it, pick a mode, done. Same EC path the Fn+F7 daemon uses.
#
# Pure ASCII on purpose: every user-visible Chinese string comes from
# osd_labels.json next to this script (keys = profile names, plus "ui").
#
# Reads the same config.json the daemon/tray use, so state never drifts:
#   mode -> ghostdeck --profile <Name>  (+ --fanboost on|off per boostFor)
#        -> write state.txt
#        -> pop the Chinese OSD (tray hot path if alive, else cold start)
param([switch]$SelfTest)

$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing

$here    = Split-Path -Parent $MyInvocation.MyCommand.Path
$cfgPath = Join-Path $env:LOCALAPPDATA 'GhostDeckFnF7\config.json'
if (-not (Test-Path $cfgPath)) {
  [void][System.Windows.Forms.MessageBox]::Show('config.json not found: ' + $cfgPath, 'GhostDeck')
  exit 1
}
$cfg  = Get-Content -Path $cfgPath -Raw -Encoding UTF8 | ConvertFrom-Json
$lbl  = Join-Path (Split-Path $cfg.osd) 'osd_labels.json'
$L    = Get-Content -Path $lbl -Raw -Encoding UTF8 | ConvertFrom-Json

$order = @($cfg.order)
$pal   = @{ Extreme = '#FF5A3C'; Balanced = '#3C7DFF'; Silent = '#61E7A4'; SuperBattery = '#F5B301' }

$script:idxCache = $null
function Get-Idx([switch]$Fresh) {
  if (-not $Fresh -and $null -ne $script:idxCache) { return $script:idxCache }
  # Truth = what GhostDeck reports from EC. state.txt goes stale after a
  # reboot / EC reset (fan mode falls back to Balanced), so never trust it
  # alone: refresh the cache from --status and rewrite state.txt to match.
  $p = $null
  try { $p = (& $cfg.ghostdeck --status 2>$null | Out-String | ConvertFrom-Json).profile } catch { $p = $null }
  if ($p) {
    $j = [array]::IndexOf($order, [string]$p)
    if ($j -ge 0) {
      $script:idxCache = $j
      try { Set-Content -Path $cfg.state -Value ([string]$j) -Encoding ASCII } catch { }
      return $j
    }
  }
  $v = 0
  try { $v = [int]((Get-Content -Path $cfg.state -Raw).Trim()) } catch { $v = 0 }
  if ($v -lt 0 -or $v -ge $order.Count) { $v = 0 }
  $script:idxCache = $v
  return $v
}

function Set-Mode([string]$name) {
  Start-Process -FilePath $cfg.ghostdeck -ArgumentList @('--profile', $name) -WindowStyle Hidden
  $fan = 'off'
  if ($cfg.boostFor.$name -eq $true) { $fan = 'on' }
  Start-Process -FilePath $cfg.ghostdeck -ArgumentList @('--fanboost', $fan) -WindowStyle Hidden
  $i = [array]::IndexOf($order, $name)
  if ($i -lt 0) { $i = 0 }
  Set-Content -Path $cfg.state -Value ([string]$i) -Encoding ASCII
  try { Set-Content -Path (Join-Path (Split-Path $cfg.state) 'last_mode.txt') -Value $name -Encoding ASCII } catch { }
  $script:idxCache = $i
  Start-Process -FilePath 'powershell.exe' -WindowStyle Hidden -ArgumentList @(
    '-NoProfile', '-ExecutionPolicy', 'Bypass', '-WindowStyle', 'Hidden', '-File', $cfg.osd, '-Key', $name)
}

if ($SelfTest) {
  'cfg      : ' + $cfgPath
  'labels   : ' + $lbl
  'order    : ' + ($order -join ', ')
  'state idx: ' + (Get-Idx)
  'current  : ' + $order[(Get-Idx)] + ' (' + $L.($order[(Get-Idx)]) + ')'
  'gd exe   : ' + (Test-Path $cfg.ghostdeck)
  foreach ($n in $order) {
    $fan = 'off'; if ($cfg.boostFor.$n -eq $true) { $fan = 'on' }
    '  - ' + $n + ' = ' + $L.$n + '  fanboost=' + $fan
  }
  'panelTitle: ' + $L.ui.panelTitle
  'cp.title  : ' + (([int[]][char[]][string]$L.ui.panelTitle) -join ',')
  'cp.now    : ' + (([int[]][char[]][string]$L.ui.now) -join ',')
  'ui keys   : ' + (($L.ui.PSObject.Properties.Name) -join ',')
  exit 0
}

# ---------------- UI ----------------
$form = New-Object System.Windows.Forms.Form
$form.Text            = [string]$L.ui.panelTitle
$form.ClientSize      = New-Object System.Drawing.Size(352, 184)
$form.StartPosition   = 'CenterScreen'
$form.FormBorderStyle = 'FixedDialog'
$form.MaximizeBox     = $false
$form.MinimizeBox     = $false
$form.BackColor       = [System.Drawing.ColorTranslator]::FromHtml('#141414')
$form.ForeColor       = [System.Drawing.Color]::White

$fontBig = New-Object System.Drawing.Font('Microsoft YaHei UI', 12, [System.Drawing.FontStyle]::Bold)
$fontMid = New-Object System.Drawing.Font('Microsoft YaHei UI', 11, [System.Drawing.FontStyle]::Bold)

$lblNow = New-Object System.Windows.Forms.Label
$lblNow.SetBounds(16, 12, 320, 28)
$lblNow.Font = $fontBig
$lblNow.ForeColor = [System.Drawing.Color]::White
$form.Controls.Add($lblNow)

function Update-Now {
  $i = Get-Idx
  $lblNow.Text = [string]$L.ui.now + ': ' + [string]$L.($order[$i])
  $lblNow.ForeColor = [System.Drawing.ColorTranslator]::FromHtml($pal[$order[$i]])
}
$script:UpdateNow = ${function:Update-Now}

$x = 16
foreach ($n in $order) {
  if (-not $L.$n) { continue }
  $b = New-Object System.Windows.Forms.Button
  $b.Text      = [string]$L.$n
  $b.SetBounds($x, 52, 100, 46)
  $b.FlatStyle = 'Flat'
  $b.FlatAppearance.BorderSize = 0
  $b.BackColor = [System.Drawing.ColorTranslator]::FromHtml($pal[$n])
  $b.ForeColor = [System.Drawing.Color]::White
  $b.Font      = $fontMid
  $b.Tag       = $n
  $b.Add_Click({
    try {
      Set-Mode ([string]$this.Tag)
      Update-Now
    } catch {
      [void][System.Windows.Forms.MessageBox]::Show($_.Exception.Message, 'GhostDeck')
    }
  })
  $form.Controls.Add($b)
  $x += 108
}

$btnLog = New-Object System.Windows.Forms.Button
$btnLog.Text = [string]$L.ui.log
$btnLog.SetBounds(16, 114, 150, 32)
$btnLog.FlatStyle = 'Flat'
$btnLog.BackColor = [System.Drawing.ColorTranslator]::FromHtml('#2A2A2A')
$btnLog.ForeColor = [System.Drawing.Color]::White
$btnLog.Add_Click({ try { Start-Process -FilePath $cfg.log } catch { } })
$form.Controls.Add($btnLog)

$btnClose = New-Object System.Windows.Forms.Button
$btnClose.Text = [string]$L.ui.close
$btnClose.SetBounds(186, 114, 150, 32)
$btnClose.FlatStyle = 'Flat'
$btnClose.BackColor = [System.Drawing.ColorTranslator]::FromHtml('#2A2A2A')
$btnClose.ForeColor = [System.Drawing.Color]::White
$btnClose.Add_Click({ $form.Close() })
$form.Controls.Add($btnClose)

Update-Now
[void]$form.ShowDialog()
$form.Dispose()