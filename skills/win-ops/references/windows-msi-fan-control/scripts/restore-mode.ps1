# Restore the fan mode the user last picked in ghostdeck-panel, at logon.
# MSI EC resets the fan mode to Balanced on every boot, so re-apply the choice.
# ASCII only; all names come from config.json / last_mode.txt.
param(
  [string]$ConfigPath = (Join-Path $env:LOCALAPPDATA 'GhostDeckFnF7\config.json')
)
$ErrorActionPreference = 'Stop'
$dir = Split-Path -Parent $ConfigPath
$log = Join-Path $dir 'restore.log'
function Log([string]$m) { try { Add-Content -Path $log -Value ((Get-Date -Format 'yyyy-MM-dd HH:mm:ss') + ' ' + $m) -Encoding UTF8 } catch { } }

try {
  $cfg = Get-Content -Path $ConfigPath -Raw -Encoding UTF8 | ConvertFrom-Json
  $lastFile = Join-Path $dir 'last_mode.txt'
  if (-not (Test-Path $lastFile)) { Log 'no last_mode.txt, skip'; exit 0 }
  $name = (Get-Content -Path $lastFile -Raw).Trim()
  $order = @($cfg.order)
  if ($order -notcontains $name) { Log ("bad mode name '" + $name + "', skip"); exit 0 }

  # give the EC / ACPI stack a moment to come up after logon
  Start-Sleep -Seconds 15

  & $cfg.ghostdeck --profile $name | Out-Null
  $fan = 'off'
  if ($cfg.boostFor.$name -eq $true) { $fan = 'on' }
  & $cfg.ghostdeck --fanboost $fan | Out-Null
  $i = [array]::IndexOf($order, $name)
  if ($i -lt 0) { $i = 0 }
  Set-Content -Path $cfg.state -Value ([string]$i) -Encoding ASCII
  Log ("restored " + $name + " (fanboost=" + $fan + ", idx=" + $i + ")")
  exit 0
} catch {
  Log ("ERROR: " + $_.Exception.Message)
  exit 1
}
