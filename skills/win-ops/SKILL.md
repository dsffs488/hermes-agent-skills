---
name: win-ops
description: "Windows 终端/装工具/GUI 自动化/蓝屏与崩溃 dump 取证/显示故障/磁盘整理一站解决。触发：终端怪问题、装软件、模拟点击、蓝屏或崩溃取证、显示异常、清理磁盘。机器变慢、内存吃紧、进程堆积走 resource-guard。"
whenToUse: "Windows 终端/装工具/GUI 自动化/蓝屏崩溃取证/显示故障/磁盘整理时（卡顿与内存走 resource-guard）。"
version: 1.0.0
license: MIT
platforms: [windows]
metadata:
  hermes:
    tags: [win-ops]
last_updated: 2026-11-14
category: 系统运维
---


# win-ops

合并伞技能。子技能全文在 references/<名>/SKILL.md，用 read 读取。

## 本机顶级警告
- **★ 家目录红线（老板明令）**：这台机器**只许在 `$AGENT_HOME` 内建文件**——临时文件、备份、下载、解包、`pip install --target` 全都算；`C:\Users\...`、`C:\ProgramData`、系统目录里**未经同意一个字节也不许建**。
  - 要改系统配置（如 `~/.gitconfig`）先报备；改前把原件 `cp` 到 `$AGENT_HOME\_归档\家外暂存-<日期>\`，**不要在家外留 .bak**。
  - 装依赖优先装进项目 venv 或工具自带的包管理（如 Hermes 的 `hermes pm install X` → `$HERMES_HOME/data/tools`），**别 `pip install` 到系统解释器**；已经装错就 `pip uninstall` 撤回，别将错就错。
  - 越界过的痕迹要主动清理并报备（列清哪几处、还剩哪处没撤回），不要等用户发现。
- **本机没有 WSL**：Windows 路径下找不到文件 ≠ 在 Linux 子系统里，严禁调 `wsl.exe` 探测（弹黑窗+乱码报错，用户明确反感）。用户级配置都在 `AppData\Local\` / `AppData\Roaming\` 原生目录。
- **PowerShell 经 git-bash 传参必须整体单引号**：`powershell.exe -Command "...$_..."` 的双引号会让 bash 先展开 `$_`（实测变成 `Get-Process  | Where-Object { .ProcessName ...}` 然后满屏语法错），用 `-Command '...$_...'`。**带 `$_`、`$env:`、`{ }` 脚本块或管道的命令不要拼引号，直接落 `.ps1` 再跑**：`powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$WORKSPACE/_tmp/x.ps1"`——一次性写法，永不踩引号坑，比 `-Command` 稳。
- 黑色终端窗口的排查归 hermes-ops/hermes-runtime-forensics（多为 Hermes 的 git-bash 壳，非 WSL）。
- 若弹窗是 **别的程序** 裸调 `wsl.exe` 等系统存根触发（如“未安装 WSL，按任意键”黑窗）：无害可 ESC/等超时，溯源走子技能 windows-process-spawn-forensics（预取锚时间→state.db 关联→入口扫雷→实测证伪→spawn_watcher.ps1 抓父链）。
- **内存吃穿期「什么进程都起不来」**：先跑 `python scripts/mem_probe.py --top 10`（load≥95% 或 avail<0.3GB 即尖峰）；处置与坑见 `references/内存吃穿期.md`。

## 子技能索引

`windows-crash-forensics` / `windows-disk-organization` / `windows-encoding` / `windows-display-gpu-troubleshooting` / `windows-exe-locked-update` / `windows-process-kill-forensics` / `windows-process-spawn-forensics` / `windows-python-scripting` / `windows-software-troubleshooting` / `windows-terminal` / `windows-tool-install` / `windows-gui-automation` / `windows-msi-fan-control` / `windows-offline-app-network-block`；触发细节 → `references/子技能索引.md`。内存吃紧走独立技能 `resource-guard`。

## 汇报纪律
- 排障中禁用「重大发现 / 大发现」式铺垫与长清单汇报：给**现在在做什么 → 结果 → 下一步要用户做什么**，一句一条，不多铺垫。
- 用户喊速度时（「速度完成任务」）：先闷头干完再汇报，中间只回「在干 / 没卡」。

## 试错纪律（摘要；全表 → `references/试错纪律.md`）

- 含 Windows 路径的代码别用 bash `python -c` 内联，落 `.py` 再跑；写完扫 `ord(c)<32`。
- 改环境变量不生效：先查 explorer/常驻进程的继承链，再查加载器覆盖。
- `glob.glob()` 在 Windows 返回**反斜杠**路径：`p.split('/')[-2]` 会取到 `data` 而不是 profile 名，批量导出/备份会**静默把多份产物写进同一个目录**（跑完看着全绿，只有产物对不上）。先 `p.replace('\\','/')` 再切，或直接 `os.path.basename(os.path.dirname(p))`。
- `execute_code` 内核跨调用保状态：上一格 `sqlite3.connect()` 没 `close()` 的连接占着句柄，下一格 `os.remove()` 同名 `.db` 报 `PermissionError [WinError 32] 另一个程序正在使用此文件`。修法是 `close()`/`reset=True` 重开内核，别换路径绕。
- **别把可能为空的命令替换直接喂给 `py`**：git-bash 里 `py $(find … -name x.py)` 若 find 无命中，`py` 收到 0 个参数会起交互式 REPL，终端卡到超时（实测 180s timeout 才回来）。先存变量判空：`f=$(find … | head -1); [ -n "$f" ] && py "$f"`；找不到就停下来报，不要裸跑。
- **git-bash 下杀 Windows 进程，只有一条路是可靠的**：`taskkill //PID <pid> //F` 报 `Invalid argument/option - '//PID'`（MSYS 把 `//` 当路径）；`cmd //c "taskkill /PID <pid> /F"` 只回 cmd 版权头、进程照活。可靠顺序：① `MSYS_NO_PATHCONV=1 cmd.exe /c "taskkill /PID <pid> /T /F"`；② 仍不动就 `py -c "import os,signal; os.kill(<pid>, signal.SIGTERM)"`。**每种都要回 `tasklist | grep <pid>` 复核消失**——有输出不等于成功。
- **查「某个进程的 exe 到底在哪」别用 `wmic`**：`wmic process where "name='X.exe'" get ExecutablePath` 在这台 Win11 上**直接返回空**（不是没进程）→ 会被误判成「没在跑 / 没装 / 装的是别处那一份」。正解：`powershell.exe -NoProfile -Command "Get-Process X -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Path -Unique"`；判存活用 `tasklist /FI "IMAGENAME eq X.exe" /NH`（**中文系统 tasklist 输出是 GBK，`subprocess` 里要 `encoding="gbk", errors="replace"`**，否则乱码匹配不到名字）。要「等某程序退完再干活」时，查不到进程一律当它**还在跑**（失败安全方向），并连续 N 次都查不到才动手。
- **同一目标试错 ≤2 次**；第 3 次停手，改一次性脚本或让用户点一下。
- **验收一次就够**：结论已有硬证据（`--status` + 状态文件 + 转速变化）就收手交结果，不要为了「再确认一下」把同一链路重跑一轮；用户会直接打断「不要纠结了」。
- 改/重启用户正在用的服务前先确认健康，健康就别碰。
- 中文/长 stdout 落盘再读；`%LOCALAPPDATA%` 在 bash 里不展开，用 `$LOCALAPPDATA`。
