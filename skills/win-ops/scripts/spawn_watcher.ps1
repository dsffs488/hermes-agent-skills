# 进程启动哨兵：抓“谁启动了 <目标exe>”的现行，记录整条父进程链。
# 用法（经 git-bash）:
#   powershell.exe -NoProfile -ExecutionPolicy Bypass -File <此文件> -Name wsl.exe -Seconds 7200 -Log C:\...\wsl_watch.log
param(
  [Parameter(Mandatory=$true)][string]$Name,      # 例: 'wsl.exe'
  [int]$Seconds = 7200,                            # 值守时长
  [string]$Log = (Join-Path $env:TEMP "spawn_watch.log"),
  [int]$IntervalMs = 400
)
$seen = @{}
Add-Content $Log ("watcher start target=$Name " + (Get-Date -Format o))
$iters = [int]($Seconds * 1000 / $IntervalMs)
for ($i = 0; $i -lt $iters; $i++) {
  try {
    $procs = Get-CimInstance Win32_Process -Filter "Name='$Name'" -ErrorAction SilentlyContinue
    foreach ($p in $procs) {
      if (-not $seen.ContainsKey($p.ProcessId)) {
        $seen[$p.ProcessId] = 1
        $cur = $p; $chain = @()
        for ($d = 0; $d -lt 6; $d++) {
          $pp = Get-CimInstance Win32_Process -Filter ("ProcessId=" + $cur.ParentProcessId) -ErrorAction SilentlyContinue
          if (-not $pp) { break }
          $chain += ("{0}(pid={1})" -f $pp.Name, $pp.ProcessId)
          $cur = $pp
        }
        Add-Content $Log (("{0} | {1} pid={2} args='{3}' | chain: {4}" -f (Get-Date -Format o), $Name, $p.ProcessId, $p.CommandLine, ($chain -join ' <- ')))
      }
    }
  } catch {}
  Start-Sleep -Milliseconds $IntervalMs
}
Add-Content $Log ("watcher end " + (Get-Date -Format o))
