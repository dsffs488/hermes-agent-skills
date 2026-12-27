---
name: kanban-bus
description: Use when 查任务进度/派工/看板卡住。看板即派工总线。
whenToUse: "要查任务进度、要看哪个工位在跑、要建卡派工、卡住/反复失败要定位时。"
category: DSH开发
version: 2.0.0
license: MIT
author: Hermes 总经理
metadata:
  hermes:
    tags: [kanban, dispatch, 看板, 派工]
    related_skills: [station-roster, team-protocol, dispatch, finish-gate]
---

# 看板（Kanban）— 派工总线

任务从「想做」到「做完」的唯一通道：卡上的 `assignee` 是哪个 profile，dispatcher 就拉起哪个工位去干。

| 要问什么 | 去哪个家 |
|---|---|
| 拆不拆卡、六要素、锁、台账、板隔离 | `team-protocol` |
| 谁接活（assignee 怎么选） | `station-roster` |
| 用什么模型、多少钱 | `model-pack` |
| 收尾三态、在办账本（唯一进度真源） | `finish-gate` §7 |

本页只管**卡的机制**：数据怎么读、状态怎么走、建卡填什么、并发怎么不撞、怎么判活判死、怎么收口。

## 一、一条命令看全貌

```
py $WORKSPACE\scripts\索引\看板.py            # 跑/待/卡/审/完 + 耗时
py $WORKSPACE\scripts\索引\看板.py --running  # 只看在跑
py $WORKSPACE\scripts\索引\看板.py --stuck    # 卡住 / 连败≥2
py $WORKSPACE\scripts\索引\看板.py --today    # 最近完成的 15 张
py $WORKSPACE\scripts\索引\看板.py --json     # 机器可读
```

- 数据源 `$HERMES_DATA\kanban.db`（default 板，只读）；域板各在自己的 `Hermes\data\kanban\boards\<slug>\kanban.db`（engineering / novel / ops / overseas）。
- **时间列是 Unix 秒**：`created_at` / `started_at` / `completed_at` 要按日期筛就写 `datetime(created_at,'unixepoch','localtime') >= '<当天日期>'`；拿日期字符串直接比得 0 行是口径错，不是没卡。`tasks` 表**没有 `updated_at` 列**（直接按它筛会报 no such column）；`kanban_show` 返回字段里的 `updated_at` 是展示层字段，不是表列（见 §六）。
- 回答「今天干了什么」以这张表为准，比印象和会话记录靠谱。
- **盘点「有没有没干完的卡」不要靠 grep 输出猜**：`hermes kanban list` 里完成态显示 `✓ … done`（**不是 `completed`**），拿 `grep -v completed` 过滤会把已完成的卡全留下、看起来像一堆积压。正确做法是**逐状态查**：`triage / todo / ready / running / review / blocked / scheduled` 七个非终态各跑一次 `hermes kanban list --status <s>`，全部 0 才算清空；`--status` **只接受这批合法值**，写 `in_progress` / `completed` 直接 argparse 报 `invalid choice`。

## 二、状态机

```
todo ──(parents 全 done)──> ready ──(dispatcher 拉起)──> running ──> done
                                                        ├──> blocked ──(unblock)──> ready
                                                        └──> review ──(verdict)──> done / 退回
```

| 状态 | 含义 | 谁动它 |
|---|---|---|
| `todo` | 等前置卡 | parents 全 done 后自动升 ready |
| `ready` | 可派 | dispatcher 每 tick 自己扫，**不手动拉起** |
| `running` | 有 worker 在跑 | 占并发名额 |
| `blocked` | 等人 / 等外部 | `hermes kanban unblock` 打回 ready |
| `review` | 已交、待人过目 | `kanban_request_review` / `kanban_request_changes` |
| `done` / `archived` | 终态 | 只有这两个是终态 |

**blocked 不是终态**：本库 `max_retries` 全为 NULL（无上限），blocked 卡下一 tick 仍会被拉起。要真停就 `reclaim` + `block` 两件都做（见 §六）。

## 三、建卡（`kanban_create`）

| 参数 | 怎么填 | 坑 |
|---|---|---|
| `title` | 一行说清交付物 | — |
| `assignee` | **必须是存在的 profile** | 不存在 = 死卡：永远停在 ready、不报错。先 `hermes profile list` |
| `body` | 六要素 + 产物绝对路径 + 验收判据 | 六要素见 `team-protocol` §二 |
| `priority` | 越高越先，默认 0 | **CLI 只收数字**：`--priority high` 直接 `unrecognized arguments` 报错，写 `--priority 10` |
| `parents` | 前置卡 id | 不满足就一直留在 todo |
| `model` + `provider` | 给这张卡换模型 | 用非 profile 默认 provider 时两个都要写 |
| `max_runtime_seconds` | 单卡时长上限 | NULL = 不受 `enforce_max_runtime` 管 |
| `skills` | 强塞给 worker 的技能名 | 名字要在该 profile 上存在 |
| `board` | 域板 slug | 卡不能跨板依赖 |
| `triage` | true = 先落 triage 等拆 | — |
| `idempotency_key` | 防重复建卡 | 同 key 的非归档卡已存在则返回原卡 |

**CLI 旗标名 ≠ 参数名**（`hermes kanban create`）：

| 想要 | 旗标 | 坑 |
|---|---|---|
| 长 body | `--body-file <路径>` | 几百字塞进 `--body` 一行容易引号打架；正文先写 `工作区\_tmp\卡-*.md` 再 `--body-file` |
| 标题 | **位置参数**：`hermes kanban create "<标题>"` | 没有 `--title` 这个旗标；把它当旗标写，命令报错不建卡（exit 也不一定是 1，看输出里有没有 `Created t_xxxxx`） |
| 挂技能 | `--skill <名>`，**可重复** | 写成 `--skill a,b` 会被当成一个不存在的技能名 |
| 时长上限 | `--max-runtime <秒>` | 不是 `--max-runtime-seconds` |
| 建卡即设状态 | `--initial-status <状态>` | **没有 `--status`**：写 `--status done` 报 `unrecognized arguments: --status`。想让卡不被 dispatcher 立刻抢走，用 `--initial-status blocked`，干完再 `complete --force` |

卡 body 里必须写死的两件事：

1. **回执三件套**——① 产物绝对路径 ② 关键数字（词数/行数/金额/通过项） ③ 验收命令的实际输出。**只强制这三件，不强制 JSON**：回执本来就短，多出来的括号引号是噪音，长回执还容易漏字段。
2. **只写「怎么算」，不写「应该是多少」**：验收判据写 `wc -l A.txt`（去掉署名行），不写「A 应为 3 行」；汇总卡都要它自己去读、去数、自己填。卡里出现具体数字当作应得结果 = 给了它照抄的机会。
   - 例外：演练 / 测试卡可以预填，但验收时必须自己核产物，不能拿回执当真。

**建卡前把 body 里每个路径 `ls` 一次**：写错路径，worker 会一路 FileNotFoundError，最后可能自己编一个「通过」交差。已写错的立刻发更正 comment 并在卡里写明真实路径。

## 四、并发

```yaml
kanban:
  max_spawn: 3                    # 单板并发上限（running + 本 tick 派出的）
  max_in_progress: 3              # 主机级、跨板总并发
  dispatch_interval_seconds: 30   # 默认 60s
```

- **口径**：`max_spawn` 是**单板并发上限**（不是每 tick 预算）；`max_in_progress` 是**主机级**上限，其它板 running 的卡也算进来，还有 `max_in_progress_per_profile` 可单独卡一个 profile。不设 `max_spawn` / `max_in_progress` = 不限；只不设 `max_in_progress` 时按内存推算默认（`MemTotal/512MB`，夹在 2–8 之间），网关日志会打出来。
- **caps 以 config.yaml 现值为准。** 上限改了下个 tick 就生效：caps 每 tick 重读，日志打 `kanban dispatcher: <cap> a -> b (config changed; applies without a restart)`——**看到这行才算生效**；`dispatch_interval_seconds` 改了要重启网关。
- **僵尸卡堵队**：`running` 卡会一直占名额，直到 worker 调 complete / block / request_review。查 `select id,assignee,started_at from tasks where status='running'`，跑很久又没心跳的用 `hermes kanban complete --force <id>` 关掉（MCP 的 `kanban_complete` 没有 `force` 参数）。
- **验证并行只看区间重叠，且必须按卡号取卡**：

```python
overlap = min(a.completed_at, b.completed_at) - max(a.started_at, b.started_at)   # >0 才是真并行
```

不要凭「标题像」或「时间相近」挑两张卡去比——那可能根本不在同一批。

**防撞判据**：

1. **建卡前查重**：已有同 title / 同交付物的卡就不再建。撞车后两张都在 ready，**只留先启动那张**，另一张 complete 并写「重复卡，进度看 <id>」——两个 worker 写同一个输出目录会互相覆盖。
2. **ready 别急着判死**：先出 `logs/<id>.log`（0 字节）几十秒后才 spawn worker，看到「待领」先等 60 秒，别为「没反应」重建一张。**一次建多张卡也一样**：`max_spawn` / `max_in_progress` 现值 3，第 4 张会安静地留在 ready 等空位——不是死了。建完不空 `sleep` 阻塞：转去做与该卡无交集的活；仅在必须当场验证认领时做一次 `hermes kanban list | grep <id>`（不循环轮询）确认谁 running、谁在排队，再回老板。
3. **同 profile 的浏览器任务必须串行**：卡 body 出现 `hop.py` / `番茄.py` / `browser` / `登录态` 就是浏览器卡。
4. 卡在跑、body 含浏览器动作时，**别动它那个浏览器页签**（只读不导航、不 reload、不新开 tab），取数走 token + 直连 API，或等卡 done。
5. 多张卡要改同一个文件 → 卡上写同一把锁（`team-protocol` 六要素 #4）。
6. 跨会话分工、交接单 → `team-protocol` §八。

## 五、判活与判死（running ≠ 在干，也 ≠ 卡死）

**一张 running 卡背后两个进程，看板只显示第一个**：

| 进程 | 是什么 | 在哪看 |
|---|---|---|
| `tasks.worker_pid` | 提交器，只把 claim 交给 owner，**从不执行 agent** | 看板显示的 pid |
| `worker_bound` 事件的 pid | 真正的执行体，活是它干的 | `kanban_show` 的 events |

- 判活看三样：`worker_bound` 的 pid、owner 的 `state.db` 里 session 状态、心跳是否在推进。**提交器没了不等于活失败**。
- 每个 profile 有自己的库：会话在 `Hermes\data\profiles\<assignee>\state.db` 的 `sessions`（`ended_at` / `message_count` / `tool_call_count`），输出在 `profiles\<assignee>\logs\agent.log`。任务目录 `logs\<task_id>.log` 只有一行 `Session: ...` 是正常的。
- **超时不看秒表**：`dispatch_stale_timeout_seconds` 默认 0（=关闭）；`max_runtime_seconds` 为 NULL 的卡不适用超时。单次 API 调用 90–114 秒、一张校对卡跑 10–15 分钟都不叫卡死。
- `tasklist //FI "PID eq <pid>"` 在 git-bash 下返回空是假阴性 → 用 `tasklist | grep <pid>`。
- **唯一可靠的卡死证据**：执行体 pid 消失 + 心跳停止 + `claim_expires` 过期，三条同时成立。缺一条先当成在跑，去干别的活。

**判「工位不干活」之前，先把 run 失败率和卡完成率一起看**：

```sql
select status,count(*) from task_runs group by 1;                              -- run 层（偏高）
select coalesce(assignee,'(空)'),count(*),sum(status='done') from tasks group by 1;  -- 卡层
```

两个数字背离时**以卡层为准**：`task_runs` 里大量 crashed 常常只是状态机记账失真（崩过的卡 `status=done`、产物在盘、`task_comments` 里有完整结论）。这时该去修记账 / 判活，**不许自己上手接管活**。
自警信号：`created_by='default'` 占大多数 + `task_runs` 里 `profile='default'` 也在跑 = 主会话既建卡又当工位。

## 六、收口

| 态 | 工具 | 什么时候 |
|---|---|---|
| 完成 | `kanban_complete(summary=..., metadata=..., artifacts=[...])` | 产物落盘、自验通过 |
| 送审 | `kanban_request_review` | 交付件要人或校对工位过目（不是 block） |
| 阻塞 | `kanban_block(kind=...)` | `needs_input` / `dependency` / `capability` / `transient` |

三态语义与先后顺序 → `finish-gate`。看板这一侧只认这几条：

- **产物在盘 + 验收过才 complete**。卡上写「完成」不算：只认 `kanban_show` 的 result/run summary + 磁盘文件存在且非空。工位自报的话分两类——「我做了什么」看文件/退出码直接信，「我发现的问题」必须自己复核（它说某行重复就自己 `grep -c`）。
- **崩了先看产物，绝不重派**：崩溃可能发生在交付之后，重派会覆盖一份已通过的稿子。同一秒多张卡被判 `owner admission settled interrupted` = 调度层事件：只核新 pid 心跳、产物目录 mtime、有没有新文件，三样都在就什么都不做。
- **回执 summary 可能是占位串或测试串**：判完成看落盘报告与 `task_comments`，不看 `tasks.result`；遇到假 summary 补一条「复验」comment（产物绝对路径 + 亲手核过的源数据），别改 summary、别重跑卡。
- **等卡回执别等通知**：卡完成不会主动推回主会话（除非该 task 在 `kanban_notify_subs` 有订阅，新建卡通常没有）。轮询 `select status,completed_at from tasks where id='<id>'`；`done` 之后 `tasks.result` 常是空串，真回执在 `task_comments`（`select body from task_comments where task_id='<id>'`）和 `task_events` 里。干活期间看产物目录有没有新文件最省——文件按章号一个个冒出来就是活着的证据。
- **`complete` 必须一次带证据，且证据要进 `--result` / `--summary`**：裸 `hermes kanban complete <id>` 会被直接拒——`cannot complete: completion blocked: <id> has no result or summary evidence. Pass --result/--summary describing what was done (an empty completion is not evidence)`；早先的经验「卡关掉了但结论不进卡、之后补不上」也说明别分两步。**`comment` 不算证据**：先写一条几行长的完成 comment 再 `complete`，照样拒，因为校验只看 `--result`/`--summary` 字段。所以先写好一句话（产物绝对路径 + 关键数字 + 验收命令输出）再一次提交；手里还没证据就先去看产物，**只把卡关掉、不写结论 = 下一个会话不知道这张卡到底交付了什么**。
- **worker 交不出 `kanban_complete`**（参数被剥、自己报 blocked）：先验产物，再 `hermes kanban complete --force <id> --summary "..." --metadata '{...}'`。**别先 unblock**——打回 ready 会再拉一个新 worker 白跑一轮。父卡 done 后，`parents` 指向它的子卡自动进 ready。细则见 `team-protocol` §七.9。
- **给自己刚建、自己已经干完的卡记账，必然撞上 `a live worker is running it`**：dispatcher 每 tick 扫 ready，卡建好几十秒内就被 claim 并 spawn worker（哪怕你根本没想让它干）。这时 `complete` 被拒、`reclaim` 又会让它回 ready 再被抢——直接 `complete --force`，它关掉那个 worker 的 run 并完成卡。**不要等 worker**：等它＝它把你的活重做一遍，花的是真钱。同理，补建「已做完的活」的卡时先把 body 写成交付记录（产物路径＋证据数字），别写成待办指令，否则 worker 会照着再干一次。
- **自己建、自己正在干的卡要当场占卡**：dispatcher 每 tick 扫 ready，卡建好几十秒内就被 claim 并 spawn worker（实测建卡后立刻出现 `pid=`，紧接着 `Managed worker lost: EOFError` + `reaped N zombie worker(s)`）。**还没干完的卡不能用 `complete --force`**（那会把卡直接关掉），正确姿势是建完立刻把卡绑给主会话：`sqlite3` 连 `kanban.db`（`timeout=15` + `PRAGMA busy_timeout`）跑 `UPDATE tasks SET status='running', claim_lock='manual:<会话标识>', claim_expires=<now+6h>, worker_pid=NULL WHERE id='<id>'`；被 reap 的僵尸 pid 若还活着先 kill 掉。**assignee 写 `default` 的卡会被派工率判成「直派绕过工位层」**——派工率判据见 `finish-gate` §7 与 `派工率体检.py`，正解是把清单里还没做的真活派给对口工位，别为过闸造假卡或把活塞给不匹配的工位。
- **通知会迟到**：先看 `task_events` 的时间戳（`select kind,payload,created_at from task_events where task_id='<id>' order by created_at desc limit 3`）再看 `tasks.status`——通知只说明那一瞬间，不是现在的状态。已被后继卡接替的，回一句「已处理 / 已被 X 接替」，不重跑、不重拍。
- **暂停**：① `hermes kanban reclaim <id> --reason "..."` 收回 claim；② 紧接 `hermes kanban block <id> "..." --kind needs_input` 把卡封在 blocked（只 reclaim 会变 ready、又被 dispatcher 拉起）；下游子卡不动；恢复 `hermes kanban unblock <id>`，**别删盘上的半成品**。
- Windows 杀进程：`taskkill //PID` 会被 MSYS 转成路径 → 用 `MSYS_NO_PATHCONV=1 cmd.exe /c "taskkill /PID <pid> /T /F"`；仍不动就 `py -c "import os,signal; os.kill(<pid>, signal.SIGTERM)"`（实测唯一稳的兜底）。**三条路都要用 `tasklist | grep <pid>` 复核进程确实消失**：`cmd //c "taskkill ..."` 只回 cmd 版权头、进程照活，看到输出别当成已杀。细则 `win-ops` §试错纪律。
- **换工位：`reclaim` 不等于改派**。`reclaim` 只收回 claim，卡回 ready 会被任何人再抢，包括原来那个空转的 profile。要真换人必须紧跟一条 `hermes kanban reassign <task_id> <profile> --reclaim --reason "..."`——**`profile` 是位置参数，写成 `--assignee xieshou` 报 `unrecognized arguments`**（`--help` 的签名为 `reassign [-h] [--reclaim] [--reason REASON] task_id profile`）。没有 `delete` / `cancel` 子命令，清垃圾卡只能 `archive`。`show <id> --json` 的顶层是 `{"task": {...}}`，取值写 `j.get("task", j)` 才不会把外层当字段。
- **静默空转的文件层判据**（比查 pid／心跳快，实测两次判准）：间隔 3–5 分钟连查 3 次，目标文件的 `mtime` 和字节数**一个都不变**，且 `show` 里 `last_failure_error` 与 `updated_at` 都是 `None` → 判空转，直接 reclaim + reassign。长文档整份重建卡落在能力不匹配的 profile 上，跑 20+ 分钟零字节变化是常态，改派对口工位后 3–5 分钟就完成。
- **清陈旧卡链（活已由主会话/外部模型一轮做完的那种）的顺序是固定的**：先 `hermes kanban runs <id>` 看 OUTCOME——出现 `timed_out` + `Iteration budget exhausted (90/90)` 后面又跟一条 `(running)`，就是同一张卡被反复拉起空烧，别再等它「自己跑完」；再 `hermes kanban reclaim <id> --reason "作废：…"` 收掉在跑的 worker；最后 `hermes kanban complete --force --result "<产物绝对路径 + 为什么作废>"`。`--result` 传给多个 id 是**同一份文字**，要分开写就逐条跑。
- **`hermes kanban diagnostics` 报 `No active diagnostics` 不等于没有僵尸**：它只报 stranded-in-ready 一类，`running` 却无心跳的 default 卡查不出。核僵尸用 `hermes kanban stats`（一张表给 by-status + by-assignee 的 done/ready/running/todo 数，比 `list | grep` 快）+ `hermes kanban runs <id>`。
- **按依赖关卡链：先父后子**。子卡 parents 未 done 时 `complete` 会被拒——`cannot complete <id>: unsatisfied parent dependencies: … complete the parents first, or hermes kanban unlink <parent> <child>`；一条 `complete a b c` 里混着父子时父卡成功、子卡失败，按拓扑序重跑或先 unlink 那条边。
- **重启网关会杀光 running worker**：重启前先 `看板.py --running`，被杀后立刻 `hermes kanban unblock`。

## 七、pin 卡到非默认 provider

现象：`hermes kanban set-model <id> <model> --provider "<带空格的名>"` → worker 30–60 秒退出，事件写 `Kanban execution unknown; retained by owner`（看着像锁冲突，是假象）。

两条真因：① provider 名带空格 → worker 拉起时被拆词，立刻非零退出；② 工位 profile **不读主目录 `.env`**，`profiles\<名>\.env` 里没有该 provider 的 key → 401。

做法：主 config 与**每个要用的 profile config** 里各登记一个**无空格别名**；`model.provider` 写 `custom:<别名小写>` 且与 providers 键对齐（`custom:tp` 对 `TPX` 报 `Unknown provider`）；key 行复制进 `profiles\<名>\.env`；先 `hermes --profile <名> -z "reply with exactly: OK"` 跑通再 unblock；**改过 profile 默认模型后必须 `hermes kanban set-model <id> none` 清掉卡上的旧 override**，否则卡仍走旧 override。profile 的 config.yaml 可以直接 patch，主 config 只能 `hermes config set --force`。

---

复核 2026-12-20（本机实测）：`看板.py` 四个开关、config 现值 3/3/30、`tasks` 列名（无 `updated_at`、`max_retries` 全 NULL）、CLI 子命令（reclaim / block --kind / unblock / complete --force / set-model）与 `dispatch_once` 的 caps 语义。
