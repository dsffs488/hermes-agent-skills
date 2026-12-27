# cron（定时任务）整轮失败：排障顺序、两条补跑道、分类器缺口

## 资料位置

- 作业定义 `Hermes\data\cron\jobs.json`；每次运行的起止/状态/错误 `Hermes\data\cron\executions.db`（`started_at` / `finished_at` / `status` / `error`）；输出 `cron\output\<job_id>\<日期>.md`。
- 失败 incident：`hermes cron incidents` / `hermes cron incidents ack <incident_id>`。
- 源码：`src\hermes-agent-main\cron\{scheduler.py, scheduler_preflight.py, unreachable_retry.py, jobs.py}`。

## 排障顺序：先定性「当时机器发生了什么」，再看代码

1. 读 `executions.db` 该 job 最近十几条：`started_at → finished_at` 的**耗时**、`status`、`error` 原文。跑 10–20 分钟才失败 vs 2 分钟就完，是两类问题。
2. **「Connection error.」一类多半不是模型/网络服务，而是机器被重启或关机。** 查事件日志：
   ```powershell
   powershell -NoProfile -Command "Get-WinEvent -FilterHashtable @{LogName='System'; Id=1074,1076,41,6008} -MaxEvents 12 | ForEach-Object { \$_.TimeCreated.ToString('s') + ' | ' + \$_.Id + ' | ' + \$_.Message }"
   ```
   - **看 1074 的发起进程判性质**：`StartMenuExperienceHost.exe` + 当前登录用户 = 有人从开始菜单点了重启/关机；`MoUsoCoreWorker`/`TiWorker` = Windows Update 自动重启；脚本/计划任务名 = 脚本。
   - 别只看「计划外」字样（交互式触发也显示计划外）。
   - **失败时刻常在 1074 之前 20–60 秒**：关机先断网 → 模型调用报连接错 → 系统随后才记 1074。时间轴对不上不等于重启说错了。
   - 排掉计划任务：`Get-ScheduledTask | Where-Object {$_.Triggers.StartBoundary -like '*T00:0*'}`；查 `Get-ScheduledTaskInfo` 看 `LastRunTime`/`NextRunTime`（一次性任务跑过就没有 NextRunTime，不是没触发）。
3. 之后再对照「有没有自动补跑」的规则（下节）：**为什么没补上**往往决定该修哪一层。

## Hermes 自带的两条自动补跑道（都有门槛）

1. **`catch_up`（missed slot）**：只有整条 slot **从未启动过**（到点时机器关着）才会补。run 只要启动过（哪怕马上失败），该 slot 不算 missed → 不会再补。
2. **`unreachable_retry` 梯度**：失败后 +300s/+900s/+1800s 各重跑一次；state 持久化在 `jobs.json`（`jobs.py` 的 `plan_retry` 写 `next_run_at`），**进程/网关重启后 `is_retry_fire` 仍会放行**——重启/开机后的第一个 tick 就能接上。
   门槛 `is_model_unreachable_failure(exc, agent)`：① `session_api_calls == 0`（零成功调用，防有产出的 run 重复花钱）；② `_is_transient_provider_resolve_error(exc)` 为真。

## 分类器缺口（裸 RuntimeError 认不出 → 梯度永不触发）

- `scheduler.py` 的 `_final_response_from_result` 把错误 **flatten 成裸 `RuntimeError(result["error"])`**（无 `__cause__`/`__context__`、类名无信息）。
- `cron/scheduler_preflight.py::_is_transient_provider_resolve_error` 只按：异常类名集合 + 模块属 httpx/httpcore/aiohttp 时的报文 needle + DNS needle。→ 裸 `RuntimeError("Connection error.")` 恒判 False，看起来像「补跑机制不存在」。
- 修法（本体 patch，见 SKILL.md §0.4）：加一组 `_WRAPPED_TRANSPORT_NEEDLES = ("connection error", "connection reset", "connection aborted", "server disconnected", "remotely closed", "all connection attempts failed")`，循环里加 `isinstance(cur, RuntimeError) and any(needle in msg for needle in _WRAPPED_TRANSPORT_NEEDLES) → True`。**收窄到 RuntimeError** 才不误伤 ValueError/OSError（独立审查提的）。
- 复验：`PYTHONPATH=$AGENT_HOME/_tmp_scripts py -m pytest tests/cron/test_unreachable_retry.py tests/cron/test_scheduler_storage_retry.py -q`；再 4 行实测分类器（`RuntimeError('Connection error.')→True`、`RuntimeError('bad api key')→False`、`ValueError('connection error')→False`）。

## 别做的方向

- 别先把「cron 连接错误」归到模型/供应商：换模型、改 no-agent 脚本都治不了「机器被关」。**先把根因敲到事件日志上，再决定改配置还是改代码。**
- 别把 job 时间往前挪过午夜：日更上限按自然日 00:00 重置。
- **生效时限**：patch 只在下一次网关启动后才被加载（看网关进程 `CreationDate` / `gateway_state.json` 的 `code_sha`）。网关起于 patch 落盘之前 → 下一跳仍跑旧代码。没截止时间就写「下次网关启动/机器重启生效」；有截止时间（下一跳就在几小时内）走**守候式自重启**：
  - **`hermes gateway restart` 在有活跃会话时会拒绝**：exit 1，`✗ Refusing to restart the gateway: 1 live session(s) would be interrupted`（列出生话的 pid/模型）。所以「延迟 60 秒跑一次」的 `ping -n 61` 方案**常失败**——回复回合还没结束。`--yes` 会掐断当前回合，别用。
  - 正解：落一个 detached 守候脚本（`powershell -NoProfile -Command "Start-Process -WindowStyle Hidden -FilePath 'py' -ArgumentList '<脚本路径>'"`），每 60 秒查 `kanban.db` 的 `select count(*) from tasks where status='running'`：=0 时调 `hermes gateway restart`，rc≠0（有活跃会话）就下一轮再试，rc=0 退出；设截止时间（如 8 小时）防无限跑。日志写 `$AGENT_HOME\Hermes\restart.log`。
  - **重启会掐掉在办卡（running worker）**，所以必须等 running=0 再重启；被杀后要 `hermes kanban unblock`。
  - 别在会话里同步调 `hermes gateway restart`（等它返回就把当前回合掐断），也别 `taskkill Hermes.exe` / 用 `restart-hermes.bat`（后者会 `git switch local-stable-*`，未提交 patch 有被顶走的风险）。
  - 验收：`restart.log` 里 `rc=0` + 网关进程 `CreationDate` 晚于 patch 落盘时间（或 `gateway_state.json` 的 `code_sha` 变了）。
- 别自建 cron 绕过（红线：禁自建 cron）；改 cron 配置先报老板。

## 汇报口径

带：executions.db 的起止时刻、error 原文、事件日志 1074 时刻 + 发起进程、**推演哪一级 retry 会接上**、生效条件。
