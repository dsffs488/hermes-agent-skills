## 三之二、按 profile 精确关闭 Edge 调试实例（9222）

用户日常浏览窗口与自动化调试实例是**两棵独立的树**，只清后者、保留前者。判据是命令行里的 `--user-data-dir=...hermes-edge-debug` 或 `--remote-debugging-port=9222`，**不是进程名**——`Stop-Process -Name msedge` 会把用户正在浏览的窗口一起杀掉。

```bash
powershell -NoProfile -Command "
\$all = Get-CimInstance Win32_Process -Filter \"Name='msedge.exe'\"
\$dbg = \$all | Where-Object { \$_.CommandLine -like '*hermes-edge-debug*' -or \$_.CommandLine -like '*remote-debugging-port=9222*' }
\$dbg | ForEach-Object { Stop-Process -Id \$_.ProcessId -Force -ErrorAction SilentlyContinue }
"
```

- 实测一棵调试实例树 **47 个进程 / 1.36GB**，关掉后可用内存 2.5GB→5.3GB（84%→68%）；用户的日常窗口进程仍在（Edge 总数不会归零）。
- 这是抓取/自动化用完忘关的残留，`mem_guard.py` 的 E 类默认只报不杀；确认是 9222 调试实例时用本方法清。
- 关完复查两项：调试实例残留进程数=0；Edge 总进程数=用户日常窗口应有的数量。
- 动手前先问一句再杀：用户可能正在用那个调试实例跑抓取。
