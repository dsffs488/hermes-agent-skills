# scan-msi-residue.ps1 -- READ-ONLY post-uninstall residue sweep for MSI Center on an MSI laptop.
#
# Run AFTER the uninstaller (procedure + rules: SKILL.md section 5) to prove what is really gone
# and what survived. This script DELETES NOTHING -- it only enumerates and reports.
#
# Usage:  powershell -NoProfile -ExecutionPolicy Bypass -File scan-msi-residue.ps1
#
# *** READ THIS BEFORE EDITING OR ACTING ON THE OUTPUT ***
# Half of what matches /^msi/ on a Windows box is Microsoft's own Windows Installer, NOT MSI Center:
#   msi.dll  msiexec.exe  msihnd.dll  msisip.dll  msiinfo32.exe  msiltcfg.dll  msisadrv.sys
#   services: MSiSCSI, msiserver
# Deleting those breaks the OS. Real MSI Center service names look nothing like them
# (MSI_Center_Service, 'MSI Foundation Service', MSI Sendevsvc, 'Micro Star SCM', MSIAPService).
# This script keeps the two classes explicitly separated in the output. Keep it that way.
#
# Pure ASCII on purpose (no BOM headaches). It prints Chinese-free labels only.

$ErrorActionPreference = 'SilentlyContinue'

function Head($t) { Write-Output ''; Write-Output ('=== ' + $t + ' ===') }

$msiSvcNames = @('MSI_Center_Service','MSI Foundation Service','MSI Sendevsvc','Micro Star SCM',
                 'MSIAPService','MSI_Service','MSI Instant Display','NahimicService')
$msiDirHints = @("$env:ProgramFiles\MSI", "${env:ProgramFiles(x86)}\MSI", "$env:ProgramData\MSI",
                 "$env:LOCALAPPDATA\MSI", "$env:APPDATA\MSI",
                 "$env:ProgramFiles\Micro-Star International", "${env:ProgramFiles(x86)}\Micro-Star International",
                 "$env:ProgramData\Micro-Star International")
$msiRegKeys  = @('HKLM:\SOFTWARE\MSI','HKLM:\SOFTWARE\WOW6432Node\MSI','HKCU:\SOFTWARE\MSI',
                 'HKLM:\SOFTWARE\Micro-Star International','HKLM:\SOFTWARE\WOW6432Node\Micro-Star International')

$findings = 0

Head '1. REAL MSI services (the only ones worth touching)'
foreach ($n in $msiSvcNames) {
  $s = Get-Service -Name $n
  if ($s) { Write-Output ('  FOUND  {0} = {1}' -f $s.Name, $s.Status); $findings++ }
}
Write-Output '  -- other services whose name merely looks MSI-ish (review, do not blanket-delete) --'
Get-Service | Where-Object { $_.Name -match 'msi|micro.?star|nahimic' } | ForEach-Object {
  $mark = ''
  if ($_.Name -in @('MSiSCSI','msiserver')) { $mark = '   <-- MICROSOFT WINDOWS INSTALLER: NEVER TOUCH' }
  Write-Output ('  {0} = {1}  ({2}){3}' -f $_.Name, $_.Status, $_.DisplayName, $mark)
}

Head '2. drivers (MSI kernel/EC drivers)'
Get-CimInstance Win32_SystemDriver | Where-Object { $_.Name -match 'MsIo|MSIO' -or $_.PathName -match 'MsIo64' } |
  ForEach-Object { Write-Output ('  {0} state={1} path={2}' -f $_.Name, $_.State, $_.PathName); $findings++ }
Write-Output '  (MsiScsi / msisadrv are Microsoft -- omitted on purpose)'

Head '3. live processes'
Get-Process | Where-Object { $_.Name -match 'MSICenter|MicroStar|MSIAP|Mystic|Dragon|Nahimic' } |
  ForEach-Object { Write-Output ('  {0} pid={1} {2}' -f $_.Name, $_.Id, $_.Path); $findings++ }

Head '4. leftover directories'
foreach ($p in $msiDirHints) {
  if (Test-Path $p) {
    $sz = (Get-ChildItem $p -Recurse -Force -ErrorAction SilentlyContinue | Measure-Object Length -Sum).Sum
    Write-Output ('  DIR {0}  ({1:N1} MB)' -f $p, ($sz/1MB)); $findings++
  }
}
Write-Output '  -- scan Program Files / ProgramData for MSI-ish dir names --'
Get-ChildItem "$env:ProgramFiles", "${env:ProgramFiles(x86)}", "$env:ProgramData" -Directory |
  Where-Object { $_.Name -match 'MSI|Micro-Star|Nahimic|Mystic|Dragon Center' } |
  ForEach-Object { Write-Output ('  DIRFOUND {0}' -f $_.FullName); $findings++ }

Head '5. System32 / SysWOW64 files -- CLASSIFIED, do not act from this alone'
$sysHits = Get-ChildItem "$env:windir\System32", "$env:windir\SysWOW64" -File |
  Where-Object { $_.Name -match '^(MSI|Nahimic|Mystic|SampleAca)' }
foreach ($f in $sysHits) {
  $cls = 'MSI-Center-or-vendor carrier'
  if ($f.Name -match '^(msi|msihnd|msisip|msiinfo|msiltcfg|msisadrv|MsiSCSI)') { $cls = '!!! MICROSOFT WINDOWS INSTALLER / SYSTEM -- NEVER DELETE !!!' }
  Write-Output ('  {0}  ({1:N0} B)  [{2}]' -f $f.Name, $f.Length, $cls)
}
if (-not $sysHits) { Write-Output '  (none)' }

Head '6. scheduled tasks'
Get-ScheduledTask | Where-Object { $_.TaskName -match 'MSI|Micro|Nahimic|Mystic|Dragon' } |
  ForEach-Object {
    $note = ''
    if ($_.TaskName -match 'LEDKeeper') { $note = '   <-- KEEPS KEYBOARD BACKLIGHT: disabling kills the lights' }
    Write-Output ('  {0} state={1} path={2}{3}' -f $_.TaskName, $_.State, $_.TaskPath, $note)
    $findings++
  }

Head '7. registry keys'
foreach ($k in $msiRegKeys) { if (Test-Path $k) { Write-Output ('  REG {0}' -f $k); $findings++ } }

Head '8. uninstall entries'
$roots = @('HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall',
           'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall',
           'HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall')
foreach ($r in $roots) {
  Get-ChildItem $r | ForEach-Object {
    $dn = (Get-ItemProperty $_.PSPath).DisplayName
    if ($dn -match 'MSI|Micro-Star|Nahimic|Mystic|Dragon Center') {
      Write-Output ('  UNINST {0}  ->  {1}' -f $dn, $_.PSChildName); $findings++
    }
  }
}

Head '9. start menu / desktop shortcuts'
$lnkDirs = @("$env:ProgramData\Microsoft\Windows\Start Menu\Programs",
             "$env:APPDATA\Microsoft\Windows\Start Menu\Programs",
             "$env:USERPROFILE\Desktop", "$env:PUBLIC\Desktop")
foreach ($d in $lnkDirs) {
  Get-ChildItem $d -Recurse | Where-Object { $_.Name -match 'MSI|Micro-Star|Nahimic|Mystic|Dragon' } |
    ForEach-Object { Write-Output ('  LNK {0}' -f $_.FullName); $findings++ }
}

Head '10. TRAY ICON registry entries (the #1 reason it still LOOKS installed)'
$trayHits = 0
Get-ChildItem 'HKCU:\Control Panel\NotifyIconSettings' | ForEach-Object {
  $p = Get-ItemProperty $_.PSPath
  $exe = [string]$p.ExecutablePath
  if ($exe -match 'MSICenter|Micro-Star|MSI Center') {
    Write-Output ('  TRAY {0}  promoted={1}  {2}' -f $_.PSChildName, $p.IsPromoted, $exe)
    $trayHits++
  }
}
if ($trayHits -eq 0) { Write-Output '  (none)' }
$findings += $trayHits

Head '11. Nahimic: decide ALIVE vs DEAD before touching it'
$svc  = Get-Service -Name 'NahimicService'
$proc = @(Get-Process -Name 'Nahimic*').Count
Write-Output ('  service NahimicService : ' + $(if ($svc) { $svc.Status } else { 'NOT PRESENT' }))
Write-Output ('  Nahimic processes      : ' + $proc)
$apo = cmd /c 'reg query "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\MMDevices\Audio" /s /f Nahimic /d 2>nul'
$refs = if ($apo) { ($apo | Select-String 'A-Volute.Nahimic|Nahimic_Mirroring|NahimicBTLink').Count } else { 0 }
Write-Output ('  audio-endpoint references: ' + $refs)
if ($refs -gt 0) {
  Write-Output '  VERDICT: ALIVE -- deleting will break the audio chain (yellow bangs / loss of effects / reboot needed).'
  Write-Output '           Report it and let the USER decide. Do NOT delete on your own.'
} elseif ($svc -or $proc -gt 0) {
  Write-Output '  VERDICT: still running somewhere -- investigate before any removal.'
} else {
  Write-Output '  VERDICT: looks dead (no service, no process, no endpoint refs) -- cleanup is safe if the user wants it.'
}

Head '12. SUMMARY'
Write-Output ('  MSI-Center-ish findings above : ' + $findings)
Write-Output '  Reminder: anything flagged MICROSOFT WINDOWS INSTALLER / SYSTEM stays. Always.'
Write-Output ('  Re-check criteria for "clean": ProgramData\MSI + LocalAppData\MSI absent, no MSI services, tray hits = 0 (got ' + $trayHits + ')')
Write-Output '  Back up before deleting anything (Copy-Item -Recurse / reg export) into the case folder.'
Write-Output '=== SCAN DONE (read-only) ==='
