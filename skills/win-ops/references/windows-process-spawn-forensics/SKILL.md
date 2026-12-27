---
name: windows-process-spawn-forensics
description: "排查『某 exe 被谁启动/神秘弹窗（如 wsl.exe 未安装提示）』：预取锚时间→日志关联→入口扫雷→实测证伪→哨兵抓现行。"
whenToUse: "要查某个 exe 被谁启动或神秘弹窗是谁触发的时用。"
version: 1.0.0
platforms: [windows]
---

> 本技能只管谁启动了某 exe（预取 + 哨兵抓现行）；已死进程归因见 `windows-crash-forensics`，被系统强杀取证见 `windows-process-kill-forensics`。

> ⛔ 历史参考：`D:\Hermes` 已于 11-14 删除，勿照跑。

# 进程启动取证（谁弹了这个窗 / 谁跑了这个 exe）

适用：用户报告某控制台窗口反复弹出（典型：未装 WSL 时任何程序裸调 `C:\Windows\System32\wsl.exe` 会弹“按任意键安装，60 秒超时”黑窗）、某进程来源不明、想定位调用者。先给用户定心丸：这类存根弹窗按 ESC/等超时**不会装任何东西，无害**。

## 步骤（按成本从低到高）

1. **时间锚点——Prefetch mtime**：`ls -la --time-style=full-iso /c/Windows/Prefetch/ | awk '$6 ~ /2026-10-16/ {print $6,$7,$9}' | sort`。`.pf` 文件 mtime = 该 exe 最后一次执行时刻，据此锁定案发分钟，再拿窗口前后所有 pf 对照同时段活动程序。坑：
   - `--time-style=full-iso` 下日期是 $6、时间 $7、文件名 $9——**别拿 $2 过滤**（那是权限位，会静默过滤成空）。
   - Prefetch 只记最后一次的 mtime，**不能统计历史次数**；需要次数/调用者时走步骤 5/6。
   - 读 Prefetch 需管理员令牌（本机 $USER 可直接读）。

2. **日志关联——谁在这个时刻在干活**：查 `$HERMES_DATA\logs\agent.log` 该时间窗的 tool 执行记录。要挖“那一刻具体跑了什么命令”，查 `state.db` 的 messages 表。坑（都踩过）：
   - `timestamp` 列是 **epoch 秒的浮点、以文本存**——用 `'2026-10-16 04:27'` 这类日期串 BETWEEN 查询返回空。先 `SELECT timestamp ... LIMIT 3` 看格式，再把本地时刻换成 epoch 秒、以**字符串**边界查询。
   - `tool_calls` 列 JSON 的真实形状是 `[{'function': {'name': ..., 'arguments': '<JSON字符串>'}}]`——顶层没有 `args`/`name`，取 `c['function']` 再 `json.loads(arguments)`。
   - 命令文本可全文反查：`WHERE content LIKE '%wsl%' AND role='tool'`（terminal 摘要行含 `ran \`命令\``）。用它证明『agent 侧无人调用过该 exe』。

3. **别信 4688 审计能兜底**：`Get-WinEvent @{LogName='Security';ID=4688}` 看着有事件，但策略可能只审高权限创建——本机全天仅 13 条且全是开机 lsass/wininit 记录，用户态启动**一条不录**。先数总量（`Measure-Object`），量级对不上就判定不可靠，别拿它当证据链，也别硬编码 `$_.Properties[9]` 之类的索引（schema 版本不同会取出 SID 等错字段）。

4. **入口扫雷（静态排除）**，一条命令串全查：
   - `where.exe <name>`——PATH 上有几个替身（如 hermes 自带 git-bash 与 System32 并存）。
   - 启动脚本：grep hermes 根目录 `*.bat`、`bin/*.cmd`、`~/.claude` 等 Run 键目标脚本内容里的该 exe。
   - 计划任务：`Get-ScheduledTask` 遍历 `.Actions.Execute/Arguments` 匹配。
   - 注册表：`HKCU:\...\CurrentVersion\Run`。
   - 快捷方式：WScript.Shell COM 解 `.lnk` 的 TargetPath，扫 Start Menu/Desktop（用户手滑点开坏链接的经典源）。
   - Windows Terminal `settings.json` 的 defaultProfile/profiles（WT 是 Win11 默认控制台宿主，坏 profile 会让任何开窗命令变弹窗）。

5. **实测证伪头号嫌疑**：用 prefetch 时间窗内的关联活动（如渲染验证会话在批量跑 soffice）提出假设后，**当场复现 + 高频轮询**：`Get-CimInstance Win32_Process -Filter "Name='wsl.exe'"` 每 ~0.5s 一轮覆盖整个复现窗口。不出现即排除——排除要在报告里明说，别留着嫌疑吓人。

6. **抓现行：哨兵**。静态线索全断时，布后台轮询器记“下次启动的整条父链”：用 `../../scripts/spawn_watcher.ps1`（参数化进程名，轮询 400ms，新 PID 即记 CommandLine + 上溯 6 层父进程到日志）。存根弹窗会滞留 60 秒等人按键，亚秒轮询**必中**。日志落在 scratch，回来 `read` 即结案。

## 已知无害弹窗速查
- `wsl.exe` 存根（未装 WSL 的机器被任何程序裸调）：黑窗“未安装适用于 Linux 的 Windows 子系统…按任意键…60 秒超时”。不装任何东西，超时自关。源头若查不到，也可反向用本流程定位调用程序后治本。
