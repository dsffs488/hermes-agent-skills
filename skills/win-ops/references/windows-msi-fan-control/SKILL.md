---
name: windows-msi-fan-control
description: "MSI笔记本免MSI Center控风扇/性能模式/Fn热键，与MSI彻底卸载。"
whenToUse: "要免 MSI Center 控制 MSI 笔记本风扇性能模式或彻底卸载时用。"
version: 1.0.0
author: 小钱 (Qian Lixi), Hermes Agent
license: MIT
platforms: [windows]
metadata:
  hermes:
    tags: [win-ops, msi, fan, ec, hotkey]
---

# 免 MSI Center 控制 MSI 笔记本（风扇 / 性能模式 / Fn 热键）

MSI Center 是蛀虫：装它才控得住风扇/模式，它自己又常年故障（本机实测过热硬崩）。本技能＝把它彻底删掉，用开源工具接管同一批硬件功能。

配套：`references/tool-matrix.md`（替代方案全表）、`scripts/probe-msi-hotkey-events.ps1`（Fn 键事件探针，已验证）、`scripts/fn-f7-mode-switch.ps1`（Fn+F7 三挡守护，**先跑探针确认事件码再启用**）、`scripts/tray-mode-switch.ps1`（**常驻托盘程序＝热 OSD＋右键菜单**，由守护自动拉起）、`scripts/osd-show.ps1` + `scripts/osd_labels.json`（冷启动中文 OSD，托盘不在时兜底）、`scripts/probe-osd-window.ps1`（Win32 枚举实证 OSD 真的可见，不必肉眼）。部署、自启与运维见 §8。


> ✅ **现行用法（2026-11-15 定稿，老板实测"有用"）：手动面板，不跑 daemon。**
> 开始菜单／桌面「风扇模式」→ 点开选 性能/均衡/安静 → 关闭，零常驻。
> 启动链：`$WORK_DIR\工具\GhostDeck\风扇模式.vbs`（**必须 UTF-16LE + BOM 存盘**：系统 ACP=65001（开了 UTF-8 区域支持）时 GBK/ANSI 存的 vbs 会把中文路径按 UTF-8 解码成乱码 → 弹「找不到面板脚本」；UTF-8 无 BOM 同样不行）→ `pythonw.exe` + `run_hidden.py`（CREATE_NO_WINDOW，不闪黑窗）→ `scripts/ghostdeck-panel.ps1`。
>
> **计划任务**：`GhostDeckFnF7` / `GhostDeckFnF7Keepalive` / `GhostDeckAutostart` 三个**保持 Disabled**；`GhostDeckRestoreMode`（ONLOGON，延迟 20s，HighestAvailable，**Enabled**）开机恢复上次档位：`scripts/restore-mode.ps1` 读 `%LOCALAPPDATA%\GhostDeckFnF7\last_mode.txt`（面板 Set-Mode 时写入的用户点选名字）→ `--profile` + 按 boostFor 下发 `--fanboost` → 回写 `state.txt`，日志 `restore.log`。
>
> ⚠ **两类状态别混**：`state.txt` = 硬件当前档位（会过期），`last_mode.txt` = 用户上次点选（持久意图）。`Get-Idx` 以 `ghostdeck --status` 的 `profile` 为准并回写 `state.txt`（带 `$script:idxCache` 缓存，点按钮后直接更新缓存，不重复起进程）；重启后 EC 会把档位回落到均衡，只有 `last_mode.txt` 能还原用户意图 → **别拿 state.txt 当用户选择**。

### 排障：「双击面板没反应」先分清是哪一层

判据链（每步都有硬证据，别凭感觉）：
1. `Get-CimInstance Win32_Process -Filter "Name='wscript.exe'"` 看有没有卡住的 wscript；有 → `EnumChildWindows` 读它的对话框 `Static` 文本（`GetWindowTextW`，带 `CharSet=Unicode`），能直接看到是「找不到面板脚本」这种 MsgBox，而不是猜。
2. 有 pythonw/powershell 进程且 `MainWindowTitle` = 面板标题 → 窗口其实已开；再用 `EnumChildWindows` 读 `当前模式` 标签验证面板显示是否与 `--status` 一致（**UIA 的 `FindAll(Descendants)` 对这块 WinForms 面板常返回空 → 直接用 Win32 子窗口枚举 + `SendMessage(BM_CLICK=0xF5)` 点按钮**）。
3. 只有 wscript 卡着、无 pythonw → 卡在 vbs 自身（编码/路径）。
4. 直接 `timeout 15 powershell -File ghostdeck-panel.ps1`：超时（exit 124）= 面板本身没问题、问题在启动链。
>
> ⚠ **历史缺陷（2026-11-14，已彻底修复）**：`scripts/fn-f7-mode-switch.ps1` 曾是常驻 daemon 且**没有单实例锁**，
> 配套任务带「每 5 分钟重复」，累积 **278 个 powershell 吃 3.3 GB**，系统只剩 2.7 GB 可用，
> 导致 DSH 渲染进程 OOM 崩三次。
> **2026-11-15 修复**：脚本开头已加 `Local\GhostDeckFnF7Daemon` 命名互斥体，拿不到锁立即 `exit 0`。
> 所以**现在直接 `Enable-ScheduledTask` 恢复热键是安全的**，不会再堆积；但默认仍不启用（老板要手动开）。
> 备份：原脚本 + 三个任务 XML 曾存于 `$WORKSPACE\_备份\GhostDeck-加锁-20261115\`，**该备份已于 2026-12 清理（目录实测不存在）**。

### 技能目录改名/移动后：必须同步的 5 处外部引用（2026-12-27 实测踩到）

面板脚本在技能目录里，但**启动链的 5 个节点全在技能目录之外**，技能目录一改名（如 `windows-ops` → `win-ops`），面板立刻「双击没反应」。改完必须逐个回读，缺一处就断链：

| # | 位置 | 里面写死的路径 | 断了的表现 |
|---|---|---|---|
| 1 | 桌面 `风扇模式.lnk` | 曾直接指 `ghostdeck-panel.ps1` 的旧绝对路径 | 双击闪一下没窗口 |
| 2 | 开始菜单 `风扇模式.lnk` | → `wscript.exe "…\GhostDeck\风扇模式.vbs"`（一般不受影响，但要确认它指的 vbs 还在） | 同上 |
| 3 | `$WORK_DIR\工具\GhostDeck\风扇模式.vbs` | 内嵌 `ghostdeck-panel.ps1` 的绝对路径 | wscript 弹「找不到面板脚本」MsgBox |
| 4 | `%LOCALAPPDATA%\GhostDeckFnF7\config.json` 的 `osd` 键 | `osd-show.ps1` 的绝对路径 | 面板能开但启动即报 `osd_labels.json` PathNotFound 并退出（**最隐蔽**，`-SelfTest` 才看得出来） |
| 5 | 计划任务 `GhostDeck*`（`FnF7` / `Keepalive` / `RestoreMode`）的 `Arguments` | 三个脚本的绝对路径 | 开机恢复档位/热键静默失效 |

- 统一做法：桌面 .lnk 也改指 `wscript.exe "…\风扇模式.vbs"`（和开始菜单一致，免控制台窗口），别直指 .ps1。
- 改 `config.json` 前先 `cp config.json config.json.bak-<日期>`；写完跑 `powershell -File ghostdeck-panel.ps1 -SelfTest`，输出里 `labels :` 必须指向存在的新路径、`order/current` 正常，再 `wscript 风扇模式.vbs` 起真面板并用 `Get-Process powershell | ? MainWindowTitle -eq '风扇模式'` 验窗。
- 通用体检脚本：`powershell -NoProfile -ExecutionPolicy Bypass -File $SKILLS\skill-forge\scripts\外部引用体检.ps1`（扫桌面/开始菜单/公共桌面所有 .lnk 与全部计划任务 Actions，凡含 `技能\` 或 `$AGENT_HOME\` 的绝对路径逐一 Test-Path，报断链清单）。技能改名收尾必跑。

## 1. 先选路：Windows 上只有两条

| 路线 | 机制 | 代表工具 |
|---|---|---|
| ① **固件 WMI 接口** `MSI_ACPI` | BIOS/EC 提供，Windows 自带 `wmiacpi.sys` 承载，免驱动免内核模块 | GhostDeck / M-Control / MsiFan / YAMDCC / Wattkin / MSIRuntime |
| ② 内核驱动直打 EC I/O 端口 | `WinRing0` / `PawnIO` 的 `LpcACPIEC`，仅 `0x62`/`0x66`，兼容 HVCI | FanControl.MsiEc 插件 |

- 选路判据：`Get-CimClass -Namespace root/WMI -ClassName MSI_ACPI` 能返回 → **走①**。①与系统共存最好、风险最低。
- **EC 独占铁律**：所有第三方风扇工具写的是同一个 EC，**绝不能同时跑两个**（试新工具前先退掉现有那个）。
- 启动器类工具不注册 MOF 也能用①，因为类描述来自「接口描述文件」（见 §3）。

## 2. 本机规格（MS-1585 / Pulse 15 B13VFK）

- EC 固件 `1585EMS1.115`；msi-ec 配置类 `CONF_G2_1`。
- `cooler_boost = EC 0x98 bit7`；`fan_mode = EC 0xD4`（auto `0x0d` / silent `0x1d` / basic `0x4d` / advanced `0x8d`）。
- 转速读数：CPU `0x71`、GPU `0x89`；充电阈值 `EC 0xD7`（`BC`=60% / `D0`=80% / `E4`=100%）。
- GhostDeck 支持表本机条目：`1585EMS1 | G2 | tested`。

## 3. GhostDeck＝本机主方案

- 落地位置 `$WORK_DIR\工具\GhostDeck\GhostDeck.exe`，配置 `%APPDATA%\GhostDeck\settings.json`（含 `LastFirmware`、`ProfileOnAC`、`ProfileOnBattery`）。
- 命令：`GhostDeck.exe ghostdeck://profile/silent|balanced|extreme|superbattery`；`--status`(JSON) / `--fanboost on|off` / `--profile <Name>` / `--panic`。
- **app 在跑 / 不在跑，决定两件不同的事**：① app 在跑 → CLI 把命令**交给 app**（免管理员，但**提示由 app 自己画**，是英文 profile 名）；app 没跑 → CLI **自己直写 EC、完全静默无提示**（要管理员权限，放进 `RL HIGHEST` 的计划任务里就不弹 UAC）。② 所以「谁画屏幕提示」是由 GUI 在不在跑决定的 —— 想自绘中文提示就必须**让 GUI 退出**，否则英文 OSD 会和自绘的叠着弹。常驻守护与 GUI 不能同时存在。
- settings.json 里 `Autostart=True` **不一定**落 Run 键 → 自建计划任务（`ONLOGON` + `RL HIGHEST`）最稳。
- 验收闭环（缺一不可）：`--fanboost off` ↔ `on` 看 RPM 真变化；`--status` 报 `writable:true` / `tier:Tested`。

## 4. Fn 键 ＝ BIOS 发的 WMI 事件（不是全局热键）

- **`Fn+*` 在 Windows 层看不到按键** → 只能订阅 `root\WMI` 的事件类，RegisterHotKey / 键盘钩子一律接不到。所以 GhostDeck 那套可自定义热键（`Ctrl+Alt+F?`）永远绑不到 Fn 键。
- 接口描述来源＝**`msiapcfg.dll`**：`HKLM\SYSTEM\CurrentControlSet\Services\WmiAcpi → MofImagePath = %windir%\sysWOW64\msiapcfg.dll`。类：`MSI_ACPI`（方法包）+ `MSI_Event`（事件）。**删掉 MSI 软件后这些类只要描述还在就仍可用**（本机删后仍能订阅）——不需要重装 MSI Center 就能接回 Fn 键。
- 事件类 `MSI_Event`：属性 `MSIEvt`(uint32)；`code = MSIEvt & 0xFF`，`extra = MSIEvt >> 8`。
- 事件码表（实测枚举）：`4`=Cooler Boost、`11`=FnKey、`25`=MicMute、`29`=**PerformanceMode（Fn+F7）**、`67/68`=Touchpad 关/开、`70`=LaunchCC、`75`=MonitorOff、`87`=Webcam、`92`=FnLock、`95`=WiFi、`3`=CameraApp、`120`=BluetoothSettings。
- **MSI 原生语义**：`PerformanceMode` 的处理动作是 `CycleProfile()` → **按一下 Fn+F7 循环切一挡**，不是弹选择框。要「和 MSI 一样」就照抄这个语义。
- 干净系统（从没装过 MSI 软件）没有这些 WMI 类 → 需自注册 MOF：用 `IMofCompiler` 把描述编译进 `WmiAcpi.MofImagePath`，并**改用自己的类名**（Wattkin 用 `Wattkin_MsiAcpi` / `Wattkin_MsiPackage32` / `Wattkin_MsiEvent`）以免与残留描述冲突。

### 订阅与验证（本机实测通过）

```powershell
Register-WmiEvent -Namespace 'root\WMI' -Query 'SELECT * FROM MSI_Event' -SourceIdentifier MsiEvt
$ev = Wait-Event -SourceIdentifier MsiEvt -Timeout 2      # 按键时才返回
$raw = [uint32]$ev.SourceEventArgs.NewEvent['MSIEvt']; $raw -band 0xFF
Remove-Event -EventIdentifier $ev.EventIdentifier
```

### 接三挡的步骤（性能 / 均衡 / 安静）

1. 跑 `scripts/probe-msi-hotkey-events.ps1`，**请用户按 3 次 Fn+F7** → 日志出现 `code=29 name=PerformanceMode` 才算确认；探针窗口给足（≥15 分钟），用户不一定立刻在电脑前。
2. 确认后启用 `scripts/fn-f7-mode-switch.ps1`（常驻订阅 → 循环下发 `ghostdeck://profile/extreme|balanced|silent`）。
3. 三挡映射：**性能=`extreme` / 均衡=`balanced` / 安静=`silent`**（`superbattery` 不占档）。
4. **屏幕提示必须自己画**：GhostDeck 的 OSD 只有英文 profile 名，内嵌语言仅 en/pl/de/fr/es/pt/tr/vi/id/it —— **无中文语言包**，改 `settings.json` 的 `Language` 这条路是死的 → 见下节「中文 OSD」。
5. 常驻：计划任务 `ONLOGON` + `RL HIGHEST`。

### ★ 去抖：必须靠 `11` 配对，否则一次按键连跳几挡（实测）

一次 `Fn+F7` 会连发 **2–3 个 `29`**（实测 `14:10:00.599` 与 `14:10:00.967` 都是 `code=29`）→ 只判 `code -eq 29` 就切会**一次按键跳好几挡**。正确配对逻辑：

> 收到 `11` → `armed=true` 记时刻；收到 `29` 且 `armed` 且距 armed ≤3 秒 → **执行一次切换**、`armed=false`；其余 `29` 一律忽略。

实测（用户连续快按 4 次 → 精确切 4 次）：
```
14:09:59.344 code=11        14:10:01.624 code=11        14:10:02.857 code=11
14:10:00.599 code=29 -> 切   14:10:01.884 code=29 -> 切   14:10:03.114 code=29 -> 切
14:10:00.967 code=29 忽略    14:10:02.359 code=29 忽略    14:10:03.369 code=29 忽略
```
`scripts/fn-f7-mode-switch.ps1` 已按此实现；`-DryRun` 只记日志不切。

### 中文 OSD：GUI 退出 + 自绘（替代 GhostDeck 的英文提示）

1. **先让 GUI 不跑**：`Stop-Process -Name GhostDeck -Force`，并禁用登录自启任务（`ghostdeck` 自建的那个）。此时 `--profile` / `--fanboost` 直写 EC、**静默无任何 OSD**，屏幕上的提示权归我们。
2. 切挡后立刻调 `scripts/osd-show.ps1 -Key <Extreme|Balanced|Silent>` 自绘提示（WinForms 无边框 + `TopMost`，屏幕高 70%、约 1.5 秒后淡出）。**文案＝纯中文三词「性能／均衡／安静」，不要副标题、不要英文、不要口号**（用户明确要求过）；配色随挡位（性能橙红／均衡蓝／安静绿）。
3. **中文绝不进 .ps1**：`osd-show.ps1` 保持纯 ASCII，中文文案放同目录 `osd_labels.json`（UTF-8），用 `[System.IO.File]::ReadAllText($p, [System.Text.UTF8Encoding]::new($false))` 读；默认路径用 `$PSScriptRoot` 拼，脚本跟着技能走不会失联。（含 CJK 的 .ps1 漏掉 BOM 会被 PowerShell 按 GBK 解析而崩 —— 用外置 JSON 比补 BOM 更稳。）
4. **弹提示两条路，优先热路径**：daemon 先看托盘还活着没（`$cfg.osdHb` 心跳文件龄 <8 秒）→ 活着就把挡位名**写进 `$cfg.osdReq`**，由托盘常驻的**热窗口 ~150ms** 画出来；托盘没跑才回落到 `Start-Process powershell.exe -File osd-show.ps1 -Key $name`（冷启动 ~0.8s，慢半拍但自足）。两条路都不加 `-Wait`（阻塞会拖垮切挡体感）。
5. **OSD 窗口必须带 `WS_EX_NOACTIVATE`**，否则每按一次 Fn+F7 都抢一次焦点、**打断正在打的字**。WinForms 只有在**子类 override** `ShowWithoutActivation => true` 且 `CreateParams` 补上 `WS_EX_NOACTIVATE(0x08000000) | WS_EX_TOOLWINDOW(0x80)` 时才生效（`WS_EX_LAYERED(0x80000)` 一并加，`Form.Opacity` 淡出要靠它）。`scripts/tray-mode-switch.ps1` 已内联该子类（类名 `OsdForm`）。
6. 下发顺序：`--profile <Name>` → 按 `boostFor` 下发 `--fanboost on|off` → 弹 OSD。
7. 验收：先跑 `scripts/probe-osd-window.ps1` —— 它用 `EnumWindows` 抓可见 WinForms 窗口，**不用肉眼看屏幕就能证明**「请求后出现 440x152 可见窗口」且 `exstyle` 含 `0x8000000`，淡出后窗口消失；最后让用户真按 Fn+F7（WMI 事件没法伪造）。

### 本节的坑

- **常驻监听必须跑在交互用户会话，不要用 SYSTEM**：`ghostdeck://` 协议注册在 `HKCU\Software\Classes`，SYSTEM 会话看不到，Start-Process 会失败。
- 脚本**保持纯 ASCII 落地**；非 ASCII 路径（如工具目录）写进 **UTF-8 JSON 配置**，用 `Get-Content $cfg -Encoding UTF8 -Raw | ConvertFrom-Json` 读入 —— 这比给 .ps1 补 BOM 更稳，中文路径经 shell 传参会坏。
- 先验证再施工：事件码没实测确认前不要写常驻守护（若 Fn+F7 其实由 EC 自行处理而不发事件，整条设计要换）。
- **常驻守护只在启动时读一次 JSON 配置**：改完 `fn_f7_config.json`（例如新增 `osd` 键）必须 `Stop-ScheduledTask` → 杀旧守护进程 → `Start-ScheduledTask` 重启，否则新键静默不生效，改了半天没反应。判断是否真的重启过，看日志有没有新的 `DAEMON START` 行。
- **查「守护进程还在不在」不要用 `CommandLine -like '*脚本名*'`**：这条查询会匹配到**你自己刚敲的那行命令**，永远返回假阳性，看起来像跑着其实早死了。用 `-like '*-File*<脚本名>.ps1*' -and $_.ProcessId -ne $PID`。
- **别用 `patch` 工具改含 Windows 路径的 JSON**：反斜杠转义会被写坏（`Invalid \\escape`），改用 Python `json.load` → 改键 → `json.dump(..., ensure_ascii=False, indent=2)` 回写。
- **`write` 拒绝覆盖「只分页读过」的文件**（`Refusing to overwrite ... partial view`），`skill_manage` 的 `write` 也拒绝覆盖已存在文件 → 大改脚本走「写到 `cache\scratch\<name>.new.ps1` → 用 Python `shutil.copy2` 覆到技能库」这条路。
- **`Add-Type` 的类名在同一 PowerShell 进程里只能定义一次**（重复定义报「类型已存在」）→ 只有同进程二次执行托盘脚本才会撞，重启进程即可。
- **运行态文件绝不能放 `hermes\cache\scratch`**（闲置 24h 被清 → 守护重启后读不到配置、静默失效）。一律 `%LOCALAPPDATA%\GhostDeckFnF7\`。

## 5. 把 MSI 彻底卸载

- 真身清单：服务 `MSI_Center_Service` / `MSI Foundation Service` / `MSI Sendevsvc` / `Micro Star SCM`（→`SysWOW64\MSIService.exe`）/ `MSIAPService.exe`、驱动 `MSIO`(`MsIo64.sys`)、`NahimicService`。
- **`MSiSCSI` / `msiserver` 是微软自带，绝不能碰**（真实服务名是 `MSI_Center_Service`，曾误用它导致修复链空转）。
- 顺序：停服务 → 禁服务 → 杀进程 → 静默卸载器 → 清目录 → 清注册表 → 清服务 → 清计划任务。
- 被锁残留 DLL：`SampleAcaDetectorDll.dll` 其实是 Intel 的 `SampleAcaDetector.dll`（音频分类代理、被 MSI 重签分发），由 `IntelAudioService` 加载 → **先扫 COM/APO 引用确认无人引用**（MMDevices FxProperties + CLSID InprocServer32），再「备份 → `sc stop IntelAudioService` → 删文件 → `sc start`」。**不要直接杀这个 Intel 服务。**
- `NahimicAPO4.dll` 挂音频端点，删了影响音效 → 不擅动。
- **`LEDKeeper2` 计划任务就是键盘灯效进程，禁了背光全灭** —— 永远不要把它当无害止血。

## 6. 汇报纪律（用户点名过）

排障中禁用「重大发现 / 大发现」式铺垫和长清单式汇报；给**现在在做什么 → 结果 → 下一步需要用户做什么**，一句一条。用户要速度时（「速度完成任务」），先干完再说话，中间只报「在干/没卡」。

## 7. 上游资源：给 AI agent 用的逆向工程项目（GitHub 实测抓取 2026-10-16）

> 定位：厂商没留任何公开通道、必须读私有二进制时才上这套工具链。本机不需要——`MSI_ACPI`/`MSI_Event` 本就是官方 WMI 通道，ghostdeck/Wattkin 已逆向并封装好，直接复用。

| 项目 | 星 | 说明 |
|---|---|---|
| `Integuru-AI/Integuru` | 4781 | AI agent 逆向平台内部 API 做免授权集成（「插接」思路同类） |
| `vmoranv/jshookmcp` | 2052 | **MCP 服务器**：search-first、profile-aware 的 AI 逆向工作台，36 域 735 工具 |
| `scadastrangelove/awesome-ai-security-tools` | 1660 | AI 安全 / AI 辅助逆向工具清单 |
| `weirdmachine64/GhidraGPT` | 826 | Ghidra 内嵌 LLM |
| `akiselev/ghidra-cli` | 245 | headless Ghidra，结构化 JSON 输出给 AI agent |
| `index-login/MobileRE-Skill` | 186 | **AI agent 技能集**：Frida hook / 脱壳 / 反检测 / DEX dump / Ghidra MCP |
| `WanLanglin/-awesome-cc-harness` | 105 | 逆向 Claude Code 源码（agent loop / tool 系统 / 权限模型） |
| `Karib0u/kernagent` | 103 | headless、确定性逆向的 AI agent |
| `shells-above/ida-swarm` | 41 | AI 驱动的多 agent 逆向 swarm |
| `RamuneIDA/Ramune-ida` | 31 | headless IDA Pro MCP Server |
| `veritas501/ida-hub-agent-skills` | 25 | 中心 Hub 编排多 IDA 实例的 agent 技能 |
| `2233admin/reverse-skill-evolver` | 17 | 给 AI coding agent 的逆向**技能**（IDA/MCP、APK/JS、swarm、路由评测） |
| `zhuyansen/awesome-ai-reverse-engineering` | 2 | 清单：Ghidra MCP / IDA MCP / jadx / Frida / skills，122 仓库逐个读过 |

检索法（本机实测）：`curl -H "Accept: application/vnd.github+json" "https://api.github.com/search/repositories?q=<关键词>&sort=stars" --proxy 127.0.0.1:7892`（GitHub API 直连不通，必须走代理；⚠ 原生 curl 不认 `/c/...`，输出路径用 `C:/...`）。

## 8. 部署 / 自启 / 运维（本轮定稿）

### 运行态文件一律放 `%LOCALAPPDATA%\GhostDeckFnF7\`（**别放临时目录**）

| 文件 | 用途 |
|---|---|
| `config.json` | daemon 与托盘共用配置（UTF-8） |
| `state.txt` | 当前挡位下标；**托盘菜单与 Fn+F7 共用**，每次切换都重读 → 两边不会各记各的而漂移 |
| `daemon.log` / `tray.log` | 日志，**超 256KB 自动截尾轮转**（写日志的函数里轮转，不要另开定时器） |
| `osd_heartbeat.txt` | 托盘每 2s 刷一次；daemon 靠它判托盘死活（龄 <8s 为活） |
| `osd_request.txt` | daemon 写挡位名 → 托盘读完即删（这就是热路径，免掉每次冷启动） |

`config.json` 全键：`ghostdeck`（exe 路径，可含中文）、`order`、`fnKeyCode`、`eventCode`、`log`、`state`、`boostFor`、`osd`、`osdReq`、`osdHb`、`tray`、`osdWhenGui`。

### 自启：一个计划任务就够

`GhostDeckFnF7`（`ONLOGON` + `RL HIGHEST` + `Interactive` + 无限时长 + `MultipleInstances=IgnoreNew`）：
- 登录 → daemon 起 → daemon **按 `$cfg.tray` 自动拉起托盘**，并**每 5 分钟自检**，托盘死了补拉。
- **daemon 自身的崩溃自愈交给 SCHEDULER**：`RestartCount=3` / `RestartInterval=PT1M`（比在脚本里写 while 包一层可靠得多）。
- 🔴 **别用 `schtasks /Create`**：`/TR` 只有 261 字符，塞不下「powershell.exe -File <脚本> -ConfigPath <配置>」→ 用 `Register-ScheduledTask` / `Set-ScheduledTask`（`New-ScheduledTaskAction` + `New-ScheduledTaskSettingsSet`）。改完先 `Export-ScheduledTask` 备份。

### 🔴 自愈必须两层（2026-11-05 实测补：daemon 停摆 11 天没人发现）

**故障模式**：`fn-f7-mode-switch.ps1` 只守护托盘（每 5 min `Start-Tray`），**没有任何东西守护 daemon 自己**；`LogonTrigger` 不带 `<Repetition>` = 只在登录时触发一次。所以 daemon 一旦被杀（注销／清理进程／崩溃），就**永久停摆到下次登录**，而 Win11 快速启动下用户几天不真重启 → 实测 10-25 16:38 停到 11-05，托盘还活到 11-04 21:08 才一起死。任务 `LastTaskResult=0xC000013A`（被终止）＋ `RestartOnFailure` 救不了这种退出。

**两层修法（缺一不可）**：

1. **主任务加重复触发**：`<LogonTrigger>` 里补 `<Repetition><Interval>PT5M</Interval><StopAtDurationEnd>false</StopAtDurationEnd></Repetition>`（任务本身 `MultipleInstances=IgnoreNew`，在跑就跳过）。🔴 **别用 `New-ScheduledTaskTrigger -RepetitionDuration ([TimeSpan]::MaxValue)`**：会序列化成 `P99999999DT23H59M59S`，`Set-ScheduledTask` 报 `0x80041318`（任务 XML 含超出范围的值）；**XML 里省略 `<Duration>` 才是「无限期」**，改走 `Export-ScheduledTask` → 字符串替换 → `Register-ScheduledTask -Xml -Force`。
2. **独立看门狗任务** `GhostDeckFnF7Keepalive`（每 5 min，`scripts/ghostdeck-keepalive.ps1`）：查 daemon 进程在不在 → 不在就 `Start-ScheduledTask GhostDeckFnF7`；进程在但 `daemon.log` 陈旧 >15 min → 判卡死，`Stop-Process` 后重启任务。健康时只写一行 `RUN daemon=N tray=N`，不刷屏。
   - 装：`RunLevel Highest` + `InteractiveToken`（**不能 SYSTEM**，`ghostdeck://` 在 HKCU）；`ExecutionTimeLimit=PT5M`、`MultipleInstances=IgnoreNew`、再加 `BootTrigger`。
   - **验收（必做，不用肉眼）**：`Stop-Process` 杀掉 daemon → `Start-ScheduledTask GhostDeckFnF7Keepalive` → 20 s 内 `keepalive.log` 出现 `daemon MISSING -> restarting task` 和 `recovered, daemon pid=<新pid>`，`Get-ScheduledTask GhostDeckFnF7` 回到 `Running`。
   - ⚠️ 手动 `-File` 跑能成功**不代表任务里能跑**：先在任务里跑一次看日志有没有 `RUN daemon=` 行，无日志＝脚本没被执行（查 `Get-ScheduledTaskInfo` 的 `LastTaskResult`）；**没这行就下结论＝误判成已修好**。
   - 改任何一处后照旧 `Stop-ScheduledTask` → 杀旧进程 → `Start-ScheduledTask`，并确认日志出现新的 `DAEMON START`。

**查「为什么停了」三件套**：`Get-ScheduledTaskInfo`（`LastRunTime`/`LastTaskResult`）＋ `daemon.log` 末行时间 ＋ `osd_heartbeat.txt` 的 mtime（托盘最后活着的时间点）。三者时间差就是停摆区间。

### 「做成一个软件」＝ 托盘程序 `tray-mode-switch.ps1`

不是 exe，是**常驻托盘的 PowerShell 脚本**（登录即起、无窗口、占用几十 MB）：
- 图标＝按当前挡位变色的圆点；鼠标悬停显示 `Fn+F7: 性能/均衡/安静`。
- 右键菜单＝三挡（当前挡打勾）／打开日志／退出；选一挡就走与 Fn+F7 同一条链路（CLI 切 EC → 写 `state.txt` → 弹中文 OSD）。
- 好处：**热 OSD 窗口**（~150ms vs 冷启动 ~0.8s）＋**有个能看能点的入口**，不用记命令。
- 单实例锁：`Global\GhostDeckFnF7Tray`（daemon 可能重复拉它）。
- 想真做成 exe 可上 `ps2exe`，但**没必要**：脚本已随登录自启、图标/菜单/热键都在，打包只多一层维护成本。

### 验收清单（改完必跑，不用肉眼）

1. `[System.Management.Automation.PSParser]::Tokenize(Get-Content -Raw $f, [ref]$e)` 两个脚本 → 零错误。
2. 重启任务后日志出现新的 `DAEMON START` + `tray launched`；`Get-Process` 能查到 daemon 与托盘两个 pid。
3. `probe-osd-window.ps1` → 「请求后出现 440x152 可见窗口，`exstyle` 含 `0x8000000`，淡出后消失」。
4. 最后让**用户真按 Fn+F7**：日志出现 `Fn+F7 -> <挡>`、RPM 真变化、屏幕上出现纯中文提示（WMI 事件没法伪造）。

## 9. 「放到任务栏」/ 桌面面板（用户会说「做成一个软件、放任务栏」）

- **`scripts/ghostdeck-panel.ps1`** ＝ 可点的小面板：标题＋当前模式＋三挡按钮＋「打开日志/关闭」。点一下走**与 Fn+F7 完全相同**的链路（`--profile` → 按 `boostFor` 给 `--fanboost` → 写 `state.txt` → 弹中文 OSD），所以托盘菜单、Fn+F7、面板三条路的状态永远一致。`-SelfTest` 只打印配置不弹窗，便于机检。
- **快捷方式**（桌面＋开始菜单各一份，用 `WScript.Shell.CreateShortcut`）：`TargetPath`＝全路径 `powershell.exe`；`Arguments`＝`-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "<panel.ps1>"`；`IconLocation`＝`<ghostdeck.exe>,0`；`WorkingDirectory`＝脚本目录。名字从 `osd_labels.json` 的 `ui.lnkName` 取 → 部署脚本保持纯 ASCII。
- 🔴 **Win11 系统级禁掉了「固定到任务栏」的编程入口**，别浪费时间：`Shell.Application` 的 `Verbs()` 里没有该项（只剩「固定到开始屏幕」）；`InvokeVerb('taskbarpin')` 静默失败；往 `User Pinned\TaskBar\` 丢 lnk 不生效（真正的开关是 `Taskband` 的 `Favorites` REG_BINARY，伪造它高风险、会搞乱用户任务栏 → **不做**）。**能做的是**：托盘图标常显（下条）＋ 让用户**右键快捷方式 →「固定到任务栏」**（一步的事），并如实告知这是微软的限制。
- **托盘图标常显（Win11）**：`HKCU\Control Panel\NotifyIconSettings\<id>` 里找 `ExecutablePath` 匹配 `...WindowsPowerShell\v1.0\powershell.exe` 的那项 → `IsPromoted = 1`（DWord）。explorer 立即生效。顺手把 `ExecutablePath` 匹配 `MSICenter` 的残留项删掉。**改前先 `reg export "HKCU\Control Panel\NotifyIconSettings" <备份.reg>`**。
- ⚠️⚠️ **自己写 `EnumWindows` 探针时，`DllImport` 必须写 `CharSet = CharSet.Unicode`**（`GetWindowTextW`/`GetClassNameW`/`EnumWindows`）。少了它 `StringBuilder` 会按 ANSI marshaling 去读 W 函数 → **类名只剩首字符（表现为 `class=W`）、标题变乱码**，极易被误判成「窗口根本没创建」。修好前我为此白查了一轮。判据：正确时应看到 `class=WindowsForms10.Window.8...` 且标题长度 = 汉字个数。

## 10. 「MSI 卸干净」判据（用户会反复问「怎么没删干净」）

🔴 **最容易漏的是 MSIX/Store 那一半**：这台机器的 MSI Center 主体不是 Win32 程序，而是**应用商店包**
`9426MICRO-STARINTERNATION.MSICenter`（+ `MSIGameBar`）。只停服务、删 `ProgramData\MSI`、删 Win32 卸载项，
用户打开「设置 → 应用」或开始菜单**照样看得见 MSI**，而且它会在登录时把 `C:\ProgramData\MSI`、托盘项
（`DCv2.exe`）**重建回来** → 必须两个都拔：

```powershell
Get-AppxPackage | ? Name -match 'MSICenter|MSIGameBar' | Remove-AppxPackage -AllUsers            # 已有账号
Get-AppxProvisionedPackage -Online | ? DisplayName -match 'MSICenter|MSIGameBar' |
    Remove-AppxProvisionedPackage -Online                                                        # 预置包，防新账号自动装回
```

**「干净」的十条判据**（逐条 `Test-Path`/计数，缺一条就不算干净）：

| # | 检查点 | 干净值 |
|---|---|---|
| 1 | `Get-AppxPackage` 名字含 MSI | 0 |
| 2 | `Get-AppxProvisionedPackage -Online` 含 MSI | 0（**这条最容易漏**） |
| 3 | `C:\Program Files\WindowsApps\*MICRO-STAR*` | 不存在 |
| 4 | `C:\MSI`、`C:\ProgramData\MSI`、`%LOCALAPPDATA%\MSI` | 全不存在 |
| 5 | `Get-StartApps` 名字含 MSI | 0 |
| 6 | `NotifyIconSettings` 里 `ExecutablePath` 含 `MSICenter`/`DCv2` | 0 |
| 7 | 服务 `MSI_Center_Service`/`Micro Star SCM`/`MSIAPService` | 无 |
| 8 | `HKLM/HKCU:\SOFTWARE\MSI`、`Micro-Star`、`WOW6432Node\MSI` | 全 False |
| 9 | Uninstall 键 `DisplayName` 含 `MSI `/`MSI Center`/`Dragon Center` | 0 |
| 10 | `Run` 键 / 计划任务 / 启动文件夹 | 无 MSI 项 |

⚠️ **`.sys`/`.dll` 里带 "msi" 不等于 MSI 品牌，误删会废系统**：`msisadrv.sys`（磁盘）、`msiserver`/`msiexec.exe`/`msi*.dll`
（**Windows Installer**）、`MSiSCSI`/`msiscsi.sys`+`iScsiPrt`（**iSCSI**）全是微软的，**一律不碰**。

⚠️ **Nahimic 不是 MSI 组件**：它是 A-Volute（SteelSeries）的音频增强，MSI 只是预装方。表现为
`HKLM\SOFTWARE\Nahimic` + `NahimicBTLink.sys`/`Nahimic_Mirroring.sys` 两个虚拟声卡驱动 + 各音频端点的
APO 链挂着 `A-Volute.Nahimic`。**删它会断音频链**（设备管理器出黄叹号、要重启）→ 只报告、不擅动，等用户点头。
同理 DriverStore 里 `intcdmic*_msi*.inf`、`hdx_msiext_*.inf`、`hdxsstmsi.inf` 都是 **MSI 定制的音频扩展驱动**，保留。
