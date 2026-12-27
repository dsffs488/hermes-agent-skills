$ErrorActionPreference = 'SilentlyContinue'
$ws = New-Object -ComObject WScript.Shell
$bad = @()

# 1) 快捷方式（桌面 / 开始菜单 / 启动 / 公共）
$roots = @("$env:USERPROFILE\Desktop", "$env:PUBLIC\Desktop", "$env:APPDATA\Microsoft\Windows\Start Menu", "$env:ProgramData\Microsoft\Windows\Start Menu")
foreach ($r in $roots) {
  Get-ChildItem -Path $r -Recurse -Filter *.lnk | ForEach-Object {
    $l = $ws.CreateShortcut($_.FullName)
    $t = $l.TargetPath; $a = $l.Arguments
    $s = "$t $a"
    if ($s -match '技能\\' -or $s -match 'agent\\') {
      $paths = [regex]::Matches($s, '[A-Za-z]:\\[^"]+') | ForEach-Object { $_.Value.Trim() }
      foreach ($p in $paths) {
        if ($p -match '技能' -and -not (Test-Path $p)) { $bad += "LNK 断链: $($_.FullName) -> $p" }
      }
    }
  }
}

# 2) 计划任务 Actions
Get-ScheduledTask | ForEach-Object {
  $tn = $_.TaskName
  foreach ($a in $_.Actions) {
    $s = "$($a.Execute) $($a.Arguments)"
    foreach ($m in [regex]::Matches($s, 'D:\\agent\\[^"]+?\.(ps1|py|exe|vbs)')) {
      $p = $m.Value
      if (-not (Test-Path $p)) { $bad += "TASK 断链: $tn -> $p" }
    }
  }
}

if ($bad.Count -eq 0) { Write-Output "OK: 快捷方式与计划任务里没有指向技能旧路径的断链" }
else { $bad | Sort-Object -Unique | ForEach-Object { Write-Output $_ } }
