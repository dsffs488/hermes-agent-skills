param(
  [string]$ConfigPath = "$env:LOCALAPPDATA\GhostDeckFnF7\config.json"
)
# Resident tray companion for the Fn+F7 mode switcher: keeps a WARM OSD window (no cold-start lag),
# shows a tray icon tinted by the active profile, and its menu can drive the same three-way cycle.
# Pure ASCII on purpose: every user-visible Chinese string comes from osd_labels.json (keys + "ui").
# Liveness contract with fn-f7-mode-switch.ps1: this process refreshes $cfg.osdHb every ~2s, and the
# daemon checks that file to choose between the fast path (write $cfg.osdReq) and the fallback
# (cold-start osd-show.ps1). If the tray dies, the OSD still works -- just half a second slower.

$ErrorActionPreference = 'Continue'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing

# ---- single instance (the daemon may try to launch us again) ----
$mtx = New-Object System.Threading.Mutex($false, 'Global\GhostDeckFnF7Tray')
if (-not $mtx.WaitOne(0)) { exit 0 }

$cfg = Get-Content -Path $ConfigPath -Encoding UTF8 -Raw | ConvertFrom-Json
$labels = Get-Content -Path (Join-Path (Split-Path $cfg.osd) 'osd_labels.json') -Encoding UTF8 -Raw | ConvertFrom-Json
$order = @($cfg.order)
$log = Join-Path (Split-Path $cfg.log) 'tray.log'
$palette = @{ 'Extreme' = '#FF5A3C'; 'Balanced' = '#3C7DFF'; 'Silent' = '#61E7A4'; 'SuperBattery' = '#F5B301' }

function W([string]$m) {
  try {
    if ((Test-Path $log) -and ((Get-Item $log).Length -gt 262144)) {
      $keep = @(Get-Content $log -Tail 200)
      Set-Content -Path $log -Value $keep -Encoding UTF8
    }
  } catch { }
  Add-Content -Path $log -Value ((Get-Date -Format 'yyyy-MM-dd HH:mm:ss') + ' ' + $m) -Encoding UTF8
}

function New-Dot([string]$hex) {
  $bmp = New-Object System.Drawing.Bitmap 32, 32
  $g = [System.Drawing.Graphics]::FromImage($bmp)
  $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
  $g.Clear([System.Drawing.Color]::Transparent)
  $br = New-Object System.Drawing.SolidBrush ([System.Drawing.ColorTranslator]::FromHtml($hex))
  $g.FillEllipse($br, 2, 2, 28, 28)
  $br.Dispose(); $g.Dispose()
  return [System.Drawing.Icon]::FromHandle($bmp.GetHicon())
}

# icon set is built once (creating icons per switch would leak handles)
$icons = @{}
foreach ($k in $palette.Keys) { $icons[$k] = New-Dot $palette[$k] }

# ---- warm OSD window: built once, shown/hidden forever after ----
# A tiny Form subclass so the OSD never steals focus while the user is typing: WinForms only honours
# ShowWithoutActivation through an override, and CreateParams adds WS_EX_NOACTIVATE / WS_EX_TOOLWINDOW.
Add-Type -ReferencedAssemblies System.Windows.Forms, System.Drawing -TypeDefinition @'
public class OsdForm : System.Windows.Forms.Form {
  protected override bool ShowWithoutActivation { get { return true; } }
  protected override System.Windows.Forms.CreateParams CreateParams {
    get {
      System.Windows.Forms.CreateParams cp = base.CreateParams;
      cp.ExStyle |= 0x08000000;  // WS_EX_NOACTIVATE -- show without stealing focus
      cp.ExStyle |= 0x00000080;  // WS_EX_TOOLWINDOW -- keep it out of alt-tab
      cp.ExStyle |= 0x00080000;  // WS_EX_LAYERED    -- required for Form.Opacity fade
      return cp;
    }
  }
}
'@

$OW = 440; $OH = 152
$scr = [System.Windows.Forms.Screen]::PrimaryScreen.WorkingArea
$form = New-Object OsdForm
$form.Text = 'GhostDeckOSD'
$form.FormBorderStyle = 'None'
$form.ShowInTaskbar = $false
$form.TopMost = $true
$form.StartPosition = 'Manual'
$form.BackColor = [System.Drawing.Color]::FromArgb(22, 24, 29)
$form.Width = $OW; $form.Height = $OH
$form.Left = [int](($scr.Width - $OW) / 2)
$form.Top = [int]($scr.Height * 0.70)
$form.Opacity = 0.92
$gp = New-Object System.Drawing.Drawing2D.GraphicsPath
$rr = 18
$gp.AddArc(0, 0, $rr * 2, $rr * 2, 180, 90)
$gp.AddArc($OW - $rr * 2 - 1, 0, $rr * 2, $rr * 2, 270, 90)
$gp.AddArc($OW - $rr * 2 - 1, $OH - $rr * 2 - 1, $rr * 2, $rr * 2, 0, 90)
$gp.AddArc(0, $OH - $rr * 2 - 1, $rr * 2, $rr * 2, 90, 90)
$gp.CloseFigure()
$form.Region = New-Object System.Drawing.Region($gp)

$bar = New-Object System.Windows.Forms.Panel
$bar.Width = 8; $bar.Height = $OH - 40; $bar.Left = 26; $bar.Top = 20
$form.Controls.Add($bar)

$lbl = New-Object System.Windows.Forms.Label
$lbl.Left = 54; $lbl.Width = $OW - 84; $lbl.Top = 30; $lbl.Height = $OH - 60
$lbl.ForeColor = [System.Drawing.Color]::White
$lbl.Font = New-Object System.Drawing.Font('Microsoft YaHei UI', 40, [System.Drawing.FontStyle]::Bold)
$form.Controls.Add($lbl)

$script:osdUntil = [datetime]::MinValue
function Show-Osd([string]$key) {
  $t = [string]$labels.$key; if (-not $t) { $t = $key }
  $hex = $palette[$key]; if (-not $hex) { $hex = '#3DE3FF' }
  $lbl.Text = $t
  $bar.BackColor = [System.Drawing.ColorTranslator]::FromHtml($hex)
  $ms = 1500; if ($labels.ms) { $ms = [int]$labels.ms }
  $script:osdUntil = (Get-Date).AddMilliseconds($ms + 300)
  $form.Opacity = 0.92
  $form.Show()
  $form.BringToFront()
}

# ---- tray icon + menu ----
$script:cur = 'Extreme'
if (Test-Path $cfg.state) {
  try {
    $i = [int]((Get-Content $cfg.state -Encoding UTF8 -Raw).Trim())
    if ($i -ge 0 -and $i -lt $order.Count) { $script:cur = [string]$order[$i] }
  } catch { }
}
$ni = New-Object System.Windows.Forms.NotifyIcon
$menu = New-Object System.Windows.Forms.ContextMenuStrip

function Update-Tray([string]$key) {
  $script:cur = $key
  if ($icons[$key]) { $ni.Icon = $icons[$key] } else { $ni.Icon = $icons['Balanced'] }
  $ni.Text = 'Fn+F7: ' + [string]$labels.$key
  foreach ($it in $menu.Items) {
    if ($it.Tag) { $it.Checked = ([string]$it.Tag -eq $key) }
  }
}

function Switch-Mode([string]$name) {
  try {
    Start-Process -FilePath $cfg.ghostdeck -ArgumentList '--profile', $name -WindowStyle Hidden
    $b = $null
    if ($cfg.boostFor -ne $null) { $b = $cfg.boostFor.$name }
    if ($b -ne $null) {
      $a = 'off'; if ($b) { $a = 'on' }
      Start-Process -FilePath $cfg.ghostdeck -ArgumentList '--fanboost', $a -WindowStyle Hidden
    }
    $idx = [array]::IndexOf($order, $name)
    if ($idx -ge 0) { Set-Content -Path $cfg.state -Value ([string]$idx) -Encoding ASCII }
    Update-Tray $name
    Show-Osd $name
    W ('menu switch -> ' + $name)
  } catch {
    W ('switch FAILED: ' + $_.Exception.Message)
  }
}

foreach ($k in $order) {
  $mi = New-Object System.Windows.Forms.ToolStripMenuItem
  $mi.Text = [string]$labels.$k
  $mi.Tag = $k
  $mi.add_Click({ param($s, $e) Switch-Mode ([string]$s.Tag) })
  [void]$menu.Items.Add($mi)
}
[void]$menu.Items.Add((New-Object System.Windows.Forms.ToolStripSeparator))

$miLog = New-Object System.Windows.Forms.ToolStripMenuItem
$miLog.Text = [string]$labels.ui.log
$miLog.add_Click({ param($s, $e) Start-Process notepad.exe $cfg.log })
[void]$menu.Items.Add($miLog)

$miExit = New-Object System.Windows.Forms.ToolStripMenuItem
$miExit.Text = [string]$labels.ui.exit
$miExit.add_Click({ param($s, $e) $script:running = $false })
[void]$menu.Items.Add($miExit)

$ni.ContextMenuStrip = $menu
$ni.Visible = $true
Update-Tray $script:cur
W ('TRAY START pid=' + $PID + ' mode=' + $script:cur)

# ---- main loop: pump messages, refresh heartbeat, watch for OSD requests ----
$script:running = $true
$lastHb = [datetime]::MinValue
while ($script:running) {
  [System.Windows.Forms.Application]::DoEvents()

  if ($script:osdUntil -gt [datetime]::MinValue) {
    $left = ($script:osdUntil - (Get-Date)).TotalMilliseconds
    if ($left -le 300) {
      if ($form.Visible) { $form.Hide() }
      $script:osdUntil = [datetime]::MinValue
    } elseif ($left -lt 600) {
      $form.Opacity = [Math]::Max(0.05, 0.92 * (($left - 300) / 300.0))
    }
  }

  if (((Get-Date) - $lastHb).TotalSeconds -gt 2) {
    $lastHb = Get-Date
    try { Set-Content -Path $cfg.osdHb -Value (Get-Date -Format 'HH:mm:ss') -Encoding ASCII -ErrorAction Stop } catch { }
  }

  if ($cfg.osdReq -and (Test-Path $cfg.osdReq)) {
    $req = ''
    try { $req = (Get-Content $cfg.osdReq -Encoding ASCII -Raw -ErrorAction Stop).Trim() } catch { }
    Remove-Item $cfg.osdReq -Force -ErrorAction SilentlyContinue
    if ($req) {
      Update-Tray $req
      Show-Osd $req
      W ('osd request -> ' + $req)
    }
  }

  Start-Sleep -Milliseconds 50
}

$ni.Visible = $false
$ni.Dispose()
$form.Close()
$form.Dispose()
W 'TRAY EXIT'