---
name: windows-process-kill-forensics
description: 排查 Windows 常驻进程/服务被系统强杀（凌晨"崩溃"、无缘无故消失）。先查事件日志取证再归因。
whenToUse: "要查常驻进程被系统强杀、凌晨崩溃或无故消失的原因时用。"
category: windows
---

> 本技能只管被系统强杀的取证（聚焦强杀事件 ID）；已死进程归因见 `windows-crash-forensics`，谁启动了它见 `windows-process-spawn-forensics`。

# Windows 进程被强杀取证（事件日志法）

## 触发
- 常驻进程/后台服务（gateway、守护进程、爬虫、长任务）早上发现没了，用户问"崩溃了/谁杀的"
- 日志显示进程无正常退出路径（Hermes gateway 特征：`lifecycle_ledger ... exited UNCLEANLY (no exit path ran — SIGKILL / OOM / VM death)`）
- 用户质疑归因（"我人不在电脑旁"）——此时必须取证，禁止拍脑袋猜"关机/OOM"

## 核心纪律
**先取证再归因。** 人不在场 + 凌晨进程被杀 → 默认怀疑 Windows Update 计划内自动重启，用 Event 1074 证实或证伪。猜"关机"被证伪会直接打击可信度（2026-08-28 真实教训）。

## 取证流程（30 秒定位）

1. 机器是否重启过：
   `powershell -NoProfile -Command '(Get-CimInstance Win32_OperatingSystem).LastBootUpTime'`
   与进程死亡/重建时间吻合 → 机器重启过。

2. 【关键】谁发起的关机/重启（Event 1074）：
   `powershell -NoProfile -Command 'Get-WinEvent -FilterHashtable @{LogName="System"; Id=1074} -MaxEvents 5 | Select-Object TimeCreated, Message | Format-List'`
   - 请求者 `MoUsoCoreWorker.exe`（C:\WINDOWS\uus\AMD64\...）+ NT AUTHORITY\SYSTEM + 原因"系统: Service Pack (计划内)" → **Windows Update 自动重启**（最常见真凶，装完驱动/补丁排队重启，多在凌晨 3-5 点）
   - 请求者 StartMenuExperienceHost + 用户 $USER → 手动关机，与用户作息核对

3. 排除硬断电/蓝屏：
   - Event 6008（意外关机记录）、Kernel-Power 41 都没有 → 计划内重启，不是断电

4. 确认装了什么更新：
   `powershell -NoProfile -Command 'Get-WinEvent -FilterHashtable @{LogName="System"; ProviderName="Microsoft-Windows-WindowsUpdateClient"} -MaxEvents 10'`
   （44=开始下载，43=开始安装，19=安装成功——装完等待重启的元凶）

5. 恢复确认：进程重新出现、新 PID 与旧不同 = 开机自启生效，系统自愈。

## 事件 ID 语义速查
| 事件 | 含义 |
|------|------|
| 1074 | 关机/重启请求（看请求进程+用户+原因） |
| 1074 + MoUsoCoreWorker + SYSTEM + "Service Pack (计划内)" | Windows Update 计划内自动重启 |
| 1074 + StartMenuExperienceHost + $USER | 手动关机 |
| 6006 | 事件日志服务正常停止（关机流程） |
| 6008 | 意外关机（无则排除硬断电） |
| Kernel-Power 41 | 系统异常断电/重启（无则排除） |
| Kernel-Power 577/578 | 休眠/唤醒转换 |
| WindowsUpdateClient 19/43/44 | 19=安装成功 43=开始安装 44=开始下载 |

## 防打扰建议（给用户的可选项）
设置 → Windows 更新 → 高级选项 → 活动时间拉长（如 8:00-24:00），Windows 不在活跃时间外自动重启。用户不在乎可跳过——重点是先给结论"没坏，是 Windows 自己重启"，别制造恐慌。

## 排查进程命令行归属（Windows git-bash 的坑）

要看"哪个进程在干什么"（多 hermes/gateway/python 并存时判断归属），用 PowerShell 写临时脚本查（见下），**不要**直接在 bash 里嵌 PowerShell 内联表达式——`$_` 被 bash 吃掉、`/PID` 被 MSYS 路径转换破坏。已知正确姿势：

1. wmic 在 git-bash 下常无输出（exit 1），别依赖。
2. 内联 `powershell -Command "... $_ ..."` 因 bash 展开 `$_` 必炸（语法错误一堆）。正确做法：写 .ps1 文件到 %TEMP% → `powershell -NoProfile -ExecutionPolicy Bypass -File path.ps1`。
3. 杀进程用 `taskkill //PID` 双斜杠仍可能报"无效参数"，直接 `powershell -NoProfile -Command "Stop-Process -Id <PID> -Force"` 最稳。
4. 查进程启动时间佐证归属：同一时间戳的一组进程 = 同一会话进程树；不同时间戳 = 残留。

模板（查看进程 PID/名称/命令行）：
```powershell
Get-CimInstance Win32_Process -Filter "Name='python.exe' or Name='node.exe' or Name='hermes.exe'" | ForEach-Object {
    $cmd = $_.CommandLine
    if ($cmd -and $cmd.Length -gt 180) { $cmd = $cmd.Substring(0,180) }
    "PID=$($_.ProcessId)  NAME=$($_.Name)`n  CMD=$cmd`n"
} | Out-String | Write-Output
```

## 参考
- 完整案例时间线 + 命令速查：references/windows-kill-event-forensics.md
- 适用范围：Hermes gateway、Ollama、ComfyUI server、定时任务、任何常驻后台进程