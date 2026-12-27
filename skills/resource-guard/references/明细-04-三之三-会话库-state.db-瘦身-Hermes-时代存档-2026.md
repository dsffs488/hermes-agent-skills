## 三之三、会话库 `state.db` 瘦身（**Hermes 时代存档**；2026-11-02 实测 954MB → 195MB）

> **本节是 Hermes 现行的 sqlite 会话库（`state.db`，2026-11-27 实测 8 会话/135 消息/WAL 模式）**。
> 瘦身走两条：① sqlite 侧按下面 `dbstat` / `optimize` / `hermes sessions *` 命令实测处理（注意 SQLite 3.50.4 的 WAL-reset bug）；② 会话归档脚本 `工作区\scripts\导出\archive_sessions.py`（先打包校验再删目录），禁手写 storage。
> 下面这些 `dbstat` / `optimize` / `hermes sessions *` 命令是 Hermes 现行做法，可照跑（先用 `--dry-run` 看影响）。

**先量病因，别猜**。`dbstat` 表级占用 + `pragma page_count/freelist_count` 才是判据，文件体积本身不说明问题：
```
select name, sum(pgsize)/1048576.0 mb from dbstat group by name order by mb desc limit 15;
```
实测 954MB 的构成：`messages_fts_trigram_data` 471MB + `messages_fts_data` 111MB ＝ **583MB 是搜索索引**，`messages` 正文仅 77MB（18MB 文本），空闲页 249MB。会话只有 47 个 → **删会话是白干**，节点在索引段膨胀。

**① 活体可做（不清空会话、不停 Hermes，10 秒见效）**：
```python
con=sqlite3.connect(state_db, timeout=20)
for t in ("messages_fts","messages_fts_trigram"):
    con.execute(f"INSERT INTO {t}({t}) VALUES('optimize')"); con.commit()
con.execute("pragma wal_checkpoint(TRUNCATE)")   # 顺手把 -wal 收掉（实测 64MB→0）
```
结果：索引 583MB → 75MB，数据表合计 705MB → 195MB，空闲页涨到 758MB。**这一步不需要停机**（WAL 写，不拿独占锁），也不会动任何消息。

**② 只有"文件本身变小"需要独占**：`hermes sessions optimize-storage`（v23 紧凑布局）+ `hermes sessions optimize`（合并段 + VACUUM）。桌面会话在跑时它们会检测到活写入者并拒绝 —— **这是保护，默认不要硬跳**。

**实测各条路的真实收益（别拿命令"跑通了"当瘦身成功）**：

| 命令 | 活写入者在跑时的实际结果 |
|---|---|
| `hermes sessions optimize --force` | 只做 FTS 段合并，**回收 ≈3MB**（VACUUM 部分被跳过） |
| `hermes sessions optimize-storage --force --yes` | 索引迁移成功，**库反而变大**（96.7→105.8MB，多出的空闲页没人收） |
| 外部 `sqlite3` 直连 `VACUUM` + `wal_checkpoint(TRUNCATE)` | **真正回收**，实测 106MB → 54MB |

⇒ **要真正回收就直连 VACUUM，不要指望 `hermes sessions optimize` 系命令**（它们只在无写入者时才跑 VACUUM）：

```python
import sqlite3
con = sqlite3.connect(r"<state.db>", timeout=20)
con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
con.execute("VACUUM")
con.close()
```

WAL 模式下这条路在 gateway 在跑时也能跑通（拿不到锁会报 `database is locked`，重试两三轮即可；实在锁就等空闲）。

**VACUUM 后必须再 checkpoint 一次**：VACUUM 会把改动写进 `-wal`，实测 WAL 涨到和主库一样大（54MB），此时 `hermes doctor` 会报 `Large WAL file` —— 不是坏库，是漏了一步：

```python
con.execute("PRAGMA wal_checkpoint(TRUNCATE)")   # WAL 52MB → 0，doctor 恢复全绿
```

验收三件：`ls -lh state.db*`（主库变小、WAL 接近 0）+ `pragma integrity_check` = ok + `hermes sessions list` 能列出会话。只看大小不算验过。

另：`hermes gateway stop` **在 gateway 自己拉起的进程里跑会被静默拒绝**（exit 1、零输出）——要停 gateway 只能从外部终端跑，或重启 Hermes。

**②b 只差「文件变小」又不想冒险 `--force` 时：先 checkpoint 再在线 VACUUM**

配合 ② 的规则用：**当 gateway 拒绝停（当前会话正在跑，`gateway stop` 要 `--yes` 才肯中断对话）时，不要为了让 `hermes sessions optimize` 过闸而切断自己正在进行的会话。** 实测 85.4MB → 29.9MB，回收 55.4MB，活写入者仍在跑、`integrity_check` ok、`freelist_count` 归 0：

```python
import sqlite3
con = sqlite3.connect(state_db, timeout=30)
con.execute("PRAGMA wal_checkpoint(TRUNCATE)")   # 先把 WAL 并回主库
con.execute("VACUUM")
con.close()
```

**顺序不能反**：先 checkpoint 后 VACUUM。反过来做，VACUUM 写出的新页又落进 `-wal`，主库看起来回收了、磁盘没省。拆成两行分别执行更稳（同连接连做会把 VACUUM 挤进写事务）。

**验收三件，缺一不算成功**：文件变小 + `pragma integrity_check` = ok + `pragma freelist_count` = 0；再加 `hermes sessions list` 仍能列出当前会话。

**判断「还有没有可回收空间」只看 `pragma freelist_count`**：为 0 就是已经紧凑，再跑 optimize 是白跑——实测 11 个经理库 optimize 后 freelist 全 0、体积不再变。

**`--force` 跑完必须看输出里有没有 `Database size: X -> Y`**：有这一行才是 VACUUM 跑成了；只有 `Optimized N FTS index(es)` 就是 VACUUM 被跳过——**别把「命令没报错」当成「回收成功」**。

**会话库偏大的四种成分，先分清再动手**：① `messages` 正文；② `messages_fts*` 搜索索引碎片；③ freelist 空闲页；④ `state_meta` 里的网关运行时记录（`gateway.*` 前缀，单条可达数百 KB）。先跑 `pragma freelist_count` 与各表行数——freelist 占一半以上才值得 VACUUM，否则清的是 FTS 段合并，收益小。

**③ 备份与快照的取舍**：`state-snapshots/*-pre-update` 是 update 自动生成的回滚点，每份都是整库副本（主库 963MB、novel 401MB、overseas 139MB…）。update 跑通一晚、各库 `pragma quick_check` ok 之后，profile 那几份（562MB）就是纯冗余；主库那份留 1~2 天再删。删前先做**逻辑备份**（`sessions`+`messages` 导出 JSONL.gz，实测 9.4MB），比留整库副本划算 100 倍。

**坑**：
- `hermes sessions delete <id>`：bash `read` 从文件读 id 会带 `\r` → 报 "No session"；用 `tr -d '\r'` 洗一遍。
- `hermes sessions archive` **不接受 id**，只按过滤条件批量（`--title` / `--older-than` / `--max-tokens` / `--source <kanban|oneshot|cron|cli|local>`，加 `--dry-run` 先看）。**默认只归档已结束的会话**：未正常结束的会跳过并提示 `still open — Use --include-open`，所以「明明命中了却没归档」先看这句而不是改参数。
- profile 库别一刀切：`novel-manager` 400MB 是 47k 条真实正文，trigram 只占 30MB，属正常，删不得。
- C 盘容量 148GB 是**总量**；可用空间 2026-11-05 实测只有 **7.4GB（95% 已用）**。旧记录「可用 147.87GB」把总容量当成了可用空间，此结论作废——**磁盘确实是瓶颈，且主因是 Hermes 自己的 home 目录占 35GB**，见 §八。

### 批量删会话（只留当前一个）：顺序错了会整批 ABORT

`state.db` 的 `sessions` 上有 `sessions_runtime_ledger_delete_guard`：`BEFORE DELETE`，一旦 `session_admissions.target_session_id` 或 `worker_executions.session_id` 命中就 `RAISE(ABORT, ...)`。**必须先清这两张表，再删 sessions**，否则整批回滚。

**先探清再动手**（不探就漏表）：

```python
c.execute("SELECT name, tbl_name FROM sqlite_master WHERE type='trigger'")   # 触发器清单
# 逐表 PRAGMA table_info，找出带 session_id / target_session_id 列的表
```

**固定删除顺序**：

1. `session_admissions`（`target_session_id`）→ 2. `worker_executions` / `worker_receipts`（`session_id`）→ 3. `messages` → 4. `sessions` → 5. 附属表 `session_model_usage` / `gateway_routing` / `async_delegations` / `system_prompts` / `resumable_subagents` / `conversation_generations` / `gateway_heartbeats` / `session_turn_leases` / `compression_locks` / `gateway_hygiene_state`。

每条 `DELETE ... WHERE session_id != '<保留的>'`，**别手写具体 id 列表**（漏一个就少删一个，不报错）。

- **FTS 不用管**：`messages_fts_delete` / `messages_fts_trigram_delete` 是 `AFTER DELETE ON messages` 触发器，删正文会自动清索引；**手动改 FTS 反而会错位**。
- **`state_meta` 的孤儿 key 要单独清**：`gateway.local_policy.v1:<sid>` 是按会话存的，会话删了它还在（实测残留 44 条）。判据：`WHERE key LIKE 'gateway.local_policy.v1:%' AND key NOT LIKE '%<保留的>%'`。
- **VACUUM 分两条路**：裸 `sqlite3 VACUUM`（WAL 模式）在有活跃 writer 时可能跑通（实测 182MB → 140MB）；但 `hermes sessions optimize-storage` 会主动检测写入者 PID 并**直接拒绝**，提示 "Rewriting the database under a live writer is how every agent ends up refusing turns with the retired state.db-wal error"，并给出恢复步骤。**这是保护，禁 `--force`**。要真回收就得按它说的停：`hermes gateway stop` + 完全退桌面端 + 停 cron，再跑 `hermes sessions optimize-storage`。
- **删前必须整库备份**（`state.db.<事由>-<日期>.db`）：删会话不可逆，备份是唯一回滚点。
- **profile 各有一份 `state.db`**（`profiles/<名>/state.db`）：主库清完后先查各 profile 库有没有自己想留的东西，再决定要不要一并清——它的内容通常是 A2A 派活留下的几句对话，不代表主库。

### schema 版本比进程旧时：直接 SQL 删会被拒，改用官方命令

报错原文：`Refused to delete a session that has gateway runtime history: state.db was upgraded by a newer Hermes, and this older Hermes cannot delete such sessions. Downgrading is unsupported.`

机制：`state.db` 的 `schema_version` 已被**更新版** Hermes 升级过，而当前跑的 gateway 进程版本较旧，库里有它不认识的运行时记录 → 拒删。这不是普通 ABORT，改删除顺序没用。

**正解：不绕 guard、不 DROP 触发器，直接调官方 CLI。** 实测 `hermes sessions delete <session_id> --yes` 能删，且自动清 FTS 与附属表；而同一时刻手写 `DELETE FROM sessions` 会被 guard 挡住。

先判版本是否错位：
```
python -c "import sqlite3;print(sqlite3.connect(r'<state.db>').execute('SELECT * FROM schema_version').fetchall())"
hermes --version
```
两者对不上就别手写 SQL，一律走官方命令。

**归档先行的硬纪律**：删之前必须先把每个会话导成 `.jsonl`（全量可恢复）+ `.md`（可读）+ `index.md`（清单），并核验导出条数与库内条数一致；再整库备份 `state.db.bak-<时间戳>`。三步齐了才允许删——删会话不可逆。

### 归档（archive）≠ 丢弃：先提取再归档

`archive` 只是把会话从列表里隐藏、内容全留。但**归档之前必须先把里面还没落盘的事实抽出来**——一旦归档，下次没人会想起它。老板的原话是「该归档提取了」，顺序是**先提取、后归档**。

固定流程：

1. `select id, title, message_count, archived, started_at, last_activity_at, source from sessions order by started_at` 拉全表，按「干完没」分类
2. **只读每个待归档会话的最后一条 assistant 消息**（`role='assistant' and length(content)>40 order by id desc limit 1`）——结论都在末轮，不必读全会话
3. 从末轮结论里捞三类东西：①已完成的动作与其真实结果（例：日更 cron 已发到第 N 章）→ 写进账本；②与当前记忆冲突的旧口径 → 当场改；③我在别处犯过的错 → 记账本
4. 逐条落盘后再归档；归档后回读 `sessions where archived=0` 确认只剩当前会话

**这一步的产出经常是「发现事故」而不是「清理空间」**：实测在这里查出①同日对同一事发了两封邮件（旧版稿）、②11 个 profile 的记忆文件里家目录写成了不存在的路径。**不要把归档当纯磁盘操作跳过提取**。

**2026-12-18 实测补给（12 库批量归档）**：主库 14 会话 + 11 工位 40 会话 = 54 会话，导出 51 个 jsonl（6455 条消息）+ 每库 index.md + 每会话 .md 后，逐 id `hermes -p <profile> sessions delete <id> --yes` 循环删除（每库 30 秒级），再用 `wal_checkpoint(TRUNCATE)` → `PRAGMA optimize` → `VACUUM` → `wal_checkpoint(TRUNCATE)`：db 147,562,496→61,202,432B（140.7→58.4MB）、WAL 36,515,944→0、12/12 `integrity_check`=ok、`freelist_count`=0。**并发坑**：动手前先查有没有别的 worker 正在删（进程命令行含 `hermes -p <profile> sessions delete`，或看 state.db mtime/会话数在变）——先等它删完再 VACUUM；并且**整库 `.backup` 必须在删前落盘**（jsonl 导出只是逻辑备份，整库副本没留就补不回来）。验收采集：journal 里 jsonl 行数=index 合计、删除后 `select id,title from sessions` 逐个核对保留会话（当前会话 id 删除后必须还能查到）。

### `sessions prune` 只删「已结束」的会话；open 的要 `delete <id>`

`hermes sessions prune --older-than 1h` 的 dry-run 只报 4 个，而库里 14 个会话的 `last_activity_at` 全都早于阈值——**prune 只处理 `ended_at` 非空的会话**，仍 open 的一律跳过（本地 `local-*` 桌面会话、kanban worker 会话都是 open）。所以「过滤条件明明命中却只删了几个」不是参数写错，别去调 `--older-than` 试。

- 判据：`select id, ended_at from sessions` —— `ended_at IS NULL` 的全是 open。
- 全套顺序：`hermes sessions prune --older-than 1h --yes`（清 ended）→ 逐 id `hermes sessions delete <id> --yes`（清 open，**跳过当前会话**）→ `wal_checkpoint(TRUNCATE)` → `VACUUM` → `wal_checkpoint(TRUNCATE)`。
- 各 profile 同理：`hermes -p <名> sessions prune ...`，剩下的再 `hermes -p <名> sessions delete <id> --yes` 循环。
- **全量导出一条命令就够**（不必先写脚本）：`hermes sessions export --format jsonl <输出.jsonl> --yes` → 输出 `Exported N sessions to …`，N 要与库内条数一致。导出文件就是删会话的唯一回滚点，**先导出再删**。
- 想省事可以把 open 会话的 id 一次性列出来循环删，但**保留 id 必须显式排除**：脚本里用 `!= '<当前>'` 过滤，不要手抄一份「要删的 id 清单」（漏一个不报错，少删一个也看不出来）。
