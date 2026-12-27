---
name: windows-crash-forensics
description: 排查后台进程/网关/服务"神秘死亡"——用事件日志分辨是 Windows 更新自动重启、休眠恢复、还是软件 bug。
whenToUse: "要查后台进程或服务神秘死亡是不是更新重启还是软件 bug 时用。"
category: windows
version: 1.0.0
metadata:
  hermes:
    tags: [windows, forensics, crash, event-log, powershell, gateway, reboot]
    category: windows
    related_skills: [windows-software-troubleshooting]
---

> 本技能只管已死进程的归因（事件日志分辨更新重启/休眠恢复/软件 bug）；被系统强杀的取证见 `windows-process-kill-forensics`，谁启动了它见 `windows-process-spawn-forensics`。

> ⛔ 历史参考：`D:\Hermes` 已于 11-14 删除，勿照跑。

# Windows 后台进程死因取证

## 触发
- 网关 / 后台进程 / 服务 / cron 半夜或无人时"崩溃"，用户早上看到异常退出
- 日志显示 SIGKILL / VM death / "no exit path ran" / unclean exit
- 用户问"没人动电脑怎么自己挂了"

## 核心原则
先判是不是系统干的，别急着怀疑软件 bug。Windows 半夜自动做三件事：安装更新后计划内重启、自动睡眠/休眠、蓝屏/断电——都会强杀进程且不留正常退出路径。判定顺序：系统是否重启过 → 谁发起的重启 → 是否睡前前后。

## 排查步骤（bash 下调 PowerShell）

### 1. 系统启动时间（最关键的第一步）
```bash
powershell.exe -NoProfile -Command '(Get-CimInstance Win32_OperatingSystem).LastBootUpTime'
```
对比进程死亡时刻：系统启动时间在死亡之后几分钟内 → 机器确实重启/恢复过。

### 2. 关机/重启请求（Event 1074，直接给凶手）
```bash
powershell.exe -NoProfile -Command 'Get-WinEvent -FilterHashtable @{LogName="System"; Id=1074} -MaxEvents 5 -ErrorAction SilentlyContinue | Select-Object TimeCreated, Message | Format-List'
```
Message 三段关键信息（中文消息可能乱码，但 Id 和 ProviderName 可靠）：
- 请求者进程：`C:\WINDOWS\uus\AMD64\MoUsoCoreWorker.exe`（Microsoft Update 核心进程）= Windows 更新干的；StartMenuExperienceHost = 用户点关机
- 请求原因：`系统: Service Pack (计划内)`（0x80020010）= 计划内重启（更新装完要生效）
- 关机类型：重启 / 关机 / 睡眠

### 3. 坐实 Windows Update
```bash
powershell.exe -NoProfile -Command 'Get-WinEvent -FilterHashtable @{LogName="System"; ProviderName="Microsoft-Windows-WindowsUpdateClient"} -MaxEvents 10 -ErrorAction SilentlyContinue | Select-Object TimeCreated, Id, Message | Format-List'
```
Id 43/19/44 = 开始安装/安装成功/开始下载。驱动类更新（Intel 等）装完常触发计划内重启。

### 4. 睡眠/休眠/断电类
```bash
# Kernel-Power 42=进入睡眠 107=恢复睡眠；41=非正常断电/重启
powershell.exe -NoProfile -Command 'Get-WinEvent -FilterHashtable @{LogName="System"; ProviderName="Microsoft-Windows-Kernel-Power"; Id=42,107,41} -MaxEvents 6 -ErrorAction SilentlyContinue | Select-Object TimeCreated, Id | Format-Table -AutoSize'
# 6008=意外关机（记录在下次开机时）；6006=正常关机 6005=开机
powershell.exe -NoProfile -Command 'Get-WinEvent -FilterHashtable @{LogName="System"; Id=6008} -MaxEvents 5 -ErrorAction SilentlyContinue | Select-Object TimeCreated | Format-Table -AutoSize'
```
577（准备离开 Active）/578（从 Active 恢复）events 出现在睡眠/混合待机（S0 现代待机）流程中。

### 5. 应用侧佐证
- Hermes/网关类：查 `$HERMES_DATA\logs\gateway-exit-diag.log` 与 `$HERMES_DATA\logs\gateway.log`——`exited UNCLEANLY (no exit path ran — SIGKILL / OOM / VM death)` + 心跳最后时刻 ≈ 系统重启时刻，即被系统强杀
- 比对心跳/最后活跃时间与 LastBootUpTime/1074 时间戳，落点在系统动作前后即系统所为

## 常见结论模式
| 证据组合 | 结论 |
|---|---|
| 1074 由 MoUsoCoreWorker + "计划内" + LastBootUpTime 紧跟 | Windows Update 半夜自动重启（最常见） |
| Kernel-Power 42/577 + 6006，无 1074 重启 | 系统自动睡眠/休眠 |
| Kernel-Power 41（Critical） | 断电/硬重启/蓝屏 |
| 6008 + 开机后事件 | 上次非正常关机 |

## 防打扰（用户可选）
设置 → Windows 更新 → 高级选项 → 活动时间 拉长覆盖作息（如 8:00-24:00），Windows 不会在活动时间外自动重启。要配需用户自己决定，别默认改。

## 坑
- git-bash 里 PowerShell 命令用单引号包裹整个 `-Command '...'`，内部用双引号
- 中文系统消息可能输出乱码（GBK/编码），判断靠 Id/ProviderName/时间戳，不靠消息文本
- Get-WinEvent 时间过滤用 StartTime/EndTime 键；无匹配事件会报错 → 加 -ErrorAction SilentlyContinue
- "进程崩溃"结论要链完整：死亡时刻 ≈ 系统动作时刻（±几分钟），否则仍是软件自身问题

## Hermes Desktop"闪退"四分型（2026-10-15 实证）
desktop.log grep `is quitting|keeps crashing|listening on` + 事件日志 Id=1000/1074/41 交叉判型：
1. `Hermes Desktop is quitting` = **正常退出**——多由外部关机/重启流程触发（1074 事件看发起者），不是崩溃；重启被别的程序阻塞时机器没重启、只有 Hermes 关了，用户体感=闪退
2. `keeps crashing` + agent.log `WinError 1450 系统资源不足` = **全系统图形/资源风暴**——看 dwm.exe/explorer.exe 是否同窗口连环崩（1000 事件），根因通常 NVIDIA 驱动（616.64 对 8-bit 面板；升 617.14 后本机清零），Hermes 是受害者不是肇事者
3. 升级时段多条 quitting = hermes update 主动退休重拉，正常
4. 凌晨整点重启 + MoUsoCoreWorker = WU 计划重启

## 关闭 Windows Update（10-14 用户明示已执行）
NoAutoUpdate=1 策略 + wuauserv/UsoSvc/WaaSMedicSvc 三服务 disabled + UpdateOrchestrator Reboot 任务禁用。恢复=策略删除 + `sc config wuauserv start= demand` + UsoSvc 同。副作用：Windows Store/安全补丁也不自动更，需要时用户手动开。

## LEDKeeper2（MSI 灯效）每晚必崩
任务 `MSI Task Host - LEDKeeper2_Host`（10-7/10/14 连续崩）。
⚠️**它本身就是维持键盘背光/RGB 的进程：禁用该任务 = 键盘灯效全灭**，绝不能再把「禁任务」当无害止血（2026-10-15 曾误用，用户 10-16 报「键盘灯效被禁掉了」）。
⚠️MSI Center 每次开机**重注册**该任务（`C:\Windows\System32\Tasks\MSI Task Host - LEDKeeper2_Host` 的 mtime = 开机时刻），手动 disable 重启后被静默还原——查「灯效被禁用」先核任务 Enabled + 文件 mtime。
崩溃处置顺序：①保留任务（灯效优先）；②只读取证崩溃日志；③确需静音才 disable 且必须同时告知用户「键盘背光会灭」；④复原=`Enable-ScheduledTask` + 重启 `Mystic_Light_Service`。

## MSI Center 卡「等待SDK初始化」——灯不亮的第二种原因（2026-10-16 实证）
MSI Center 主界面进不去（打开只有 ~633×253 小窗，文字「等待SDK初始化.」+ 版本号）→ **Mystic Light 模块不下发 → 键盘灯不亮**，与 LEDKeeper2 无关（先查这个再查任务）。

### 判据（读 DCv2 日志，两句定性）
`C:\ProgramData\MSI\MSI Center\DCv2\<SID>\Admin_DCv2_<日期>.txt`：
| | SDK 通信 | 结果 |
|---|---|---|
| 健康 | `Communication to SDK Start/receive` **仅 2 次** | `# ID_1=8888 , ID_2=8888` → `SDK_Ready = true` → `PreLoading_UI Begin` → 进主界面 |
| 故障 | 每 ~0.3 秒一轮，无休止 | **永远** `# ID_1=0201 , ID_2=0001` → `Communication_To_SDK timeout. SDK_Count = 0, CentralServer_Counts = 1` → `PreLoading CMD_AliveStatus = null or 0.` |
`SDK_Count = 0` 是定性关键：**SDK 端组件从未向 CentralServer 注册**。（`SDK exit.` 只在故障日出现、健康日全无，可作旁证。）
**该状态重启服务 / 重拉进程 / kill 进程栈均无效（已实测 3 轮）**——不要在此方向空转，直接走重启机器或重装。
排除顺序（省时间）：WTS 会话（健康/故障日志里 Session 0/1 行完全一致 → 排除）｜UWP 包完整性（`Get-AppxPackage` Status=Ok）｜有无 WER/Application Error（无 → 不是崩溃退出）｜BypassUAC ERR（红鲱鱼）。

### 灯效服务自己没起来（比查计划任务更快的一条）
`LightKeeperService`（`C:\Program Files (x86)\MSI\MSI Center\Mystic Light\LightKeeperService.exe`，StartMode=Auto，`http://localhost:1462/` 的 URL 组注册者就是它）若 `State=Stopped` → **Mystic Light 整条下发链断 → 灯不亮**，且与主界面能否打开无关。
- 修：`Get-Service LightKeeperService` → `Start-Service LightKeeperService` → 验证 `netstat -ano | findstr :1462` 出 LISTENING（持有者 PID 4 = HTTP.sys，正常）。
- 佐证：起来后 `Log\MLModule.txt` 会追加新 `Dump Information` 记录（停止期间不写）。
- 同批要查 `Micro Star SCM`（`C:\WINDOWS\SysWOW64\MSIService.exe`，Auto）：若 Stopped 且事件 7034 时间戳**与你 kill 进程栈的时刻吻合**，那是你自造的，别当原生病因。

### Win11「重启」vs「关机再开」——硬断电排障必须用重启
`HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\Power` 的 `HiberbootEnabled=1`（默认）时，**「关机再开」是从 hiberfile 恢复内核态**，硬断电（电池耗尽）留下的坏状态被原样带回。排障要完整重建时：
- 让用户点**「重启」（Restart）**——不走快速启动。
- 或 `powercfg /h off`（禁快速启动+休眠、删 hiberfile）后再关机（可还原 `powercfg /h on`）。
- 旁证信号：硬断电后**若干 StartMode=Auto 的服务停在 Stopped 且起不来**（本例 `LightKeeperService`），提示那次开机服务初始化不完整。

### 排查脚手架纪律（本项目反复踩到）
- 写 `.ps1` 后**必先用 python313 补 UTF-8 BOM** 再 `powershell.exe -NoProfile -ExecutionPolicy Bypass -File <file>`；不补报 `ParserError: MissingEndParenthesisInExpression`。
- **不要用 `$pid` 作循环变量**（PowerShell 只读自动变量）；`Get-Process -Id $PID` 只读用法没问题。
- **别用 `Stop-Process` kill 服务宿主进程来「重启服务」**：会在事件日志留下 `7034 服务 X 意外停止`，污染病因判读（本轮就自造了 7034 假线索）。用 `Restart-Service`。
- 服务查询别只信 `Get-Service`：`Get-CimInstance Win32_Service` 才拿得到 `StartMode/ExitCode/PathName`；找「异常未启动」的过滤式 `Where-Object { $_.StartMode -eq 'Auto' -and $_.State -ne 'Running' }`（`MapsBroker`/`sppsvc`/`Intel Platform License Manager` 属正常按需，别误报）。
- `Reset-AppxPackage` 用 `Get-AppxPackage -Name <family-name>` 会**未命中**（带 `_kzh8wxbdkxb8p` 的 family name 不是 Name）：传裸包名 `9426MICRO-STARINTERNATION.MSICenter`，或取 `PackageFullName` 后传 `-Package`。
- 顺手捞到的可用事实：本机电源方案默认只有「平衡」，`powercfg -duplicatescheme 8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c` 可建「高性能」并 `setactive`（还原 `powercfg /setactive 381b4222-f694-41f0-9685-ff5bb260df2e`）。