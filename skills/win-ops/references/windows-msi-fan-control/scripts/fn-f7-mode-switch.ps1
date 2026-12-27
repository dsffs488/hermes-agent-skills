param(
  [string]$ConfigPath = "$env:LOCALAPPDATA\GhostDeckFnF7\config.json",
  [switch]$DryRun
)
# Fn+F7 3-way mode switcher for MSI laptops without MSI Center.
# Subscribes to the BIOS hotkey WMI event (root\WMI:MSI_Event, code 29 = PerformanceMode)
# and cycles GhostDeck profiles: extreme -> balanced -> silent -> extreme ... (CLI: --profile / --fanboost)
# MEASURED three-way mapping for MSI Pulse 15: Extreme + fanboost ON = ~6.9k RPM (perf)
#   / Balanced + fanboost OFF = auto curve (low temp stall) / Silent + fanboost OFF = ~2.5k low-speed (quiet).
# DEBOUNCE: one keypress emits 2-3x code=29 -> arm on FnKey(11), fire once on the first 29 within 3s.
#   Every keypress re-sends FnKey(11), so rapid presses still arm again and are NOT swallowed.
# GATE: run scripts/probe-msi-hotkey-events.ps1 first and confirm the key really emits code 29.
# MUST run inside the interactive user session (task ONLOGON + RL HIGHEST), NOT as SYSTEM:
# the ghostdeck:// protocol lives in HKCU\Software\Classes and SYSTEM cannot see it.
# Companion: scripts/tray-mode-switch.ps1 keeps a warm OSD window + tray menu. This daemon launches
# it and re-checks it every 5 min -- if the tray is gone we fall back to cold-starting osd-show.ps1.
# Config JSON (UTF-8; keys: ghostdeck, order, eventCode, log, state, boostFor, osd, osdReq, osdHb, tray):
#   {"ghostdeck":"D:\\<non-ascii-path>\\GhostDeck.exe","order":["Extreme","Balanced","Silent"],
#    "eventCode":29,"log":"<ascii path>","state":"<ascii path>","osd":"<scripts/osd-show.ps1>",
#    "osdReq":"<ascii path>","osdHb":"<ascii path>","tray":true,
#    "boostFor":{"Extreme":true,"Balanced":false,"Silent":false}}   # Cooler Boost per profile
# MEASURED: without Cooler Boost the three profiles barely differ (silent spins 2.5k, balanced/extreme stall
# at low temp) -> the mode switch FEELS dead unless fanboost is driven per profile. Use boostFor.
# KEEP log/state/osdReq OUT of hermes/cache/scratch: that dir is pruned after 24h idle and the daemon
# would come back up with no config. Default location: %LOCALAPPDATA%\GhostDeckFnF7\.
$ErrorActionPreference = 'Continue'

# SINGLE-INSTANCE GUARD (added 2026-11-15).
# This script loops forever. The scheduled task used to repeat every 5 minutes, so every
# trigger spawned a new instance while the old ones kept running: 278 orphan powershell.exe
# x ~12 MB = 3.3 GB, which starved the box and made the DSH renderer OOM three times.
# With the mutex, any extra launch exits immediately, so a repeating trigger is now harmless.
try {
  $script:singleInstanceMutex = $null
  $createdNew = $false
  $script:singleInstanceMutex = New-Object System.Threading.Mutex($true, 'Local\GhostDeckFnF7Daemon', [ref]$createdNew)
  if (-not $createdNew) {
    exit 0
  }
} catch {
  # If the mutex cannot be created, prefer running (hotkey works) over silently doing nothing.
}

$cfg = Get-Content -Path $ConfigPath -Encoding UTF8 -Raw | ConvertFrom-Json
$log = $cfg.log
$gd = $cfg.ghostdeck
$order = @($cfg.order)
$stateFile = $cfg.state
$evtCode = [int]$cfg.eventCode
$boostFor = $cfg.boostFor

function W([string]$m) {
  try {
    if ((Test-Path $log) -and ((Get-Item $log).Length -gt 262144)) {
      # rotate: keep the tail so the file cannot grow without bound
      $keep = @(Get-Content $log -Tail 400)
      Set-Content -Path $log -Value $keep -Encoding UTF8
    }
  } catch { }
  Add-Content -Path $log -Value ((Get-Date -Format 'yyyy-MM-dd HH:mm:ss') + ' ' + $m) -Encoding UTF8
}

function Get-Idx {
  # re-read the state file on every switch so the tray menu can also drive the cycle
  if (Test-Path $stateFile) {
    try {
      $i = [int]((Get-Content $stateFile -Encoding UTF8 -Raw).Trim())
      if ($i -ge 0 -and $i -lt $order.Count) { return $i }
    } catch { }
  }
  return 0
}

function Get-TrayAlive {
  $hb = $cfg.osdHb
  if ($hb -and (Test-Path $hb)) {
    return (((Get-Date) - (Get-Item $hb).LastWriteTime).TotalSeconds -lt 8)
  }
  return $false
}

function Start-Tray {
  if (-not $cfg.tray) { return }
  $tray = Join-Path $PSScriptRoot 'tray-mode-switch.ps1'
  if (-not (Test-Path $tray)) { return }
  if (Get-TrayAlive) { return }
  Start-Process -FilePath 'powershell.exe' -ArgumentList '-NoProfile', '-ExecutionPolicy', 'Bypass', '-WindowStyle', 'Hidden', '-File', $tray, '-ConfigPath', $ConfigPath -WindowStyle Hidden
  W 'tray launched'
}

function Get-GuiRunning {
  return (@(Get-Process GhostDeck -ErrorAction SilentlyContinue)).Count -gt 0
}

function Show-Osd([string]$name) {
  $osd = $cfg.osd
  if (-not $osd -or -not (Test-Path $osd)) { return }
  # If the user launched the GhostDeck GUI it already paints its own English OSD; painting the Chinese
  # label too would double up. Set osdWhenGui=true in the config to force ours anyway.
  if ($cfg.osdWhenGui -ne $true -and (Get-GuiRunning)) { W 'gui running -> skip custom osd'; return }
  if (Get-TrayAlive) {
    # preferred: hand the label to the resident tray app (warm window -> zero startup lag)
    try { Set-Content -Path $cfg.osdReq -Value $name -Encoding ASCII -ErrorAction Stop; W ('osd -> tray ' + $name); return } catch { }
  }
  # fallback: cold-start the standalone OSD (slower but self-sufficient)
  Start-Process -FilePath 'powershell.exe' -ArgumentList '-NoProfile', '-ExecutionPolicy', 'Bypass', '-WindowStyle', 'Hidden', '-File', $osd, '-Key', $name -WindowStyle Hidden
  W ('launched OSD ' + $name)
}

try {
  Register-WmiEvent -Namespace 'root\WMI' -Query 'SELECT * FROM MSI_Event' -SourceIdentifier 'MsiEvtDaemon' -ErrorAction Stop
  W ('DAEMON START dryrun=' + $DryRun + ' order=' + ($order -join '>') + ' code=' + $evtCode)
  Start-Tray
} catch {
  W ('SUBSCRIBE FAILED: ' + $_.Exception.Message)
  exit 1
}

$armedAt = $null
$lastTrayCheck = Get-Date
while ($true) {
  $ev = Wait-Event -SourceIdentifier 'MsiEvtDaemon' -Timeout 5 -ErrorAction SilentlyContinue
  if ($ev) {
    try {
      $raw = [uint32]$ev.SourceEventArgs.NewEvent['MSIEvt']
      $code = $raw -band 0xFF
      if ($code -eq 11) {
        $armedAt = Get-Date
        W 'FnKey(11) armed'
      } elseif ($code -eq $evtCode -and $armedAt -ne $null -and ((Get-Date) - $armedAt).TotalSeconds -le 3) {
        $armedAt = $null
        $idx = Get-Idx
        $next = ($idx + 1) % $order.Count
        $name = [string]$order[$next]
        W ('Fn+F7 -> ' + $name + ' (index ' + $next + ')')
        Set-Content -Path $stateFile -Value ([string]$next) -Encoding ASCII
        if (-not $DryRun) {
          try {
            Start-Process -FilePath $gd -ArgumentList '--profile', $name -WindowStyle Hidden
            W ('launched --profile ' + $name)
            Show-Osd $name
            $wantBoost = $null
            if ($boostFor -ne $null) { $wantBoost = $boostFor.$name }
            if ($wantBoost -ne $null) {
              $bArg = 'off'; if ($wantBoost) { $bArg = 'on' }
              Start-Process -FilePath $gd -ArgumentList '--fanboost', $bArg -WindowStyle Hidden
              W ('launched --fanboost ' + $bArg)
            }
          } catch {
            W ('launch FAILED: ' + $_.Exception.Message)
          }
        }
      } elseif ($code -eq $evtCode) {
        W ('ignored stray code=' + $code + ' (no recent FnKey arm)')
      } else {
        W ('ignored event code=' + $code + ' raw=' + $raw)
      }
    } catch {
      W ('event error: ' + $_.Exception.Message)
    }
    Remove-Event -EventIdentifier $ev.EventIdentifier -ErrorAction SilentlyContinue
  }

  # watchdog: bring the tray back if it died (checked every 5 min, cheap)
  if (((Get-Date) - $lastTrayCheck).TotalMinutes -ge 5) {
    $lastTrayCheck = Get-Date
    Start-Tray
  }
}