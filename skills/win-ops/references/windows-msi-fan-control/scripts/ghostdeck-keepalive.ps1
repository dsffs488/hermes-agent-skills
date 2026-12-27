# Keepalive watchdog for the Fn+F7 fan-mode daemon (task GhostDeckFnF7).
# Why: the daemon only watches the tray; nothing watches the daemon. Windows Task
# Scheduler's RestartOnFailure fires only on a failed exit code, and a LogonTrigger
# without <Repetition> never re-fires -> one kill = permanently dead until next logon.
# This task runs every few minutes: if the daemon is gone (or its log went stale while
# the process lingers), it restarts the scheduled task. Pure ASCII on purpose.

param(
  [string]$ConfigPath = "$env:LOCALAPPDATA\GhostDeckFnF7\config.json",
  [string]$TaskName   = 'GhostDeckFnF7',
  [int]$StaleMinutes  = 15
)

$ErrorActionPreference = 'SilentlyContinue'
$dir = Split-Path $ConfigPath -Parent
$log = Join-Path $dir 'keepalive.log'

function W([string]$m) {
  $line = (Get-Date).ToString('yyyy-MM-dd HH:mm:ss') + ' ' + $m
  try {
    if ((Test-Path $log) -and (Get-Item $log).Length -gt 256KB) {
      $tail = Get-Content $log -Tail 300
      Set-Content -Path $log -Value $tail -Encoding UTF8
    }
    Add-Content -Path $log -Value $line -Encoding UTF8
  } catch { }
}

$cfg = $null
if (Test-Path $ConfigPath) {
  try { $cfg = Get-Content $ConfigPath -Encoding UTF8 -Raw | ConvertFrom-Json } catch { }
}
$daemonLog = $dir + '\daemon.log'
if ($cfg -and $cfg.log) { $daemonLog = $cfg.log }

function Get-DaemonProcs {
  Get-CimInstance Win32_Process -Filter "Name='powershell.exe'" |
    Where-Object { $_.CommandLine -like '*-File*fn-f7-mode-switch.ps1*' -and $_.ProcessId -ne $PID }
}

function Get-TrayProcs {
  Get-CimInstance Win32_Process -Filter "Name='powershell.exe'" |
    Where-Object { $_.CommandLine -like '*-File*tray-mode-switch.ps1*' -and $_.ProcessId -ne $PID }
}

$d = @(Get-DaemonProcs)
$t = @(Get-TrayProcs)
W ('RUN daemon=' + $d.Count + ' tray=' + $t.Count)
$stale = $false
if (Test-Path $daemonLog) {
  $age = ((Get-Date) - (Get-Item $daemonLog).LastWriteTime).TotalMinutes
  # daemon writes nothing while idle, so only treat a long-stale log as suspect
  if ($age -gt $StaleMinutes -and $d.Count -gt 0) { $stale = $true }
}

if ($d.Count -eq 0) {
  W "daemon MISSING -> restarting task $TaskName"
  Start-ScheduledTask -TaskName $TaskName
  Start-Sleep -Seconds 6
  $d = @(Get-DaemonProcs)
  if ($d.Count -gt 0) { W ('recovered, daemon pid=' + ($d[0].ProcessId)) } else { W 'restart attempted, daemon still absent' }
} elseif ($stale) {
  W ('daemon pid=' + ($d[0].ProcessId) + ' log stale >' + $StaleMinutes + 'm -> recycle')
  Stop-Process -Id ($d | Select-Object -First 1).ProcessId -Force
  Start-Sleep -Seconds 2
  Start-ScheduledTask -TaskName $TaskName
  Start-Sleep -Seconds 6
  $d = @(Get-DaemonProcs)
  if ($d.Count -gt 0) { W ('recovered, daemon pid=' + ($d[0].ProcessId)) }
} else {
  # healthy; keep quiet unless the tray needs a poke (daemon covers it within 5 min anyway)
  if ($t.Count -eq 0) { W 'tray missing (daemon will relaunch within 5 min)' }
}
exit 0
