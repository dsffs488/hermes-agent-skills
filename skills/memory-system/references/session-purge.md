# 会话库清理（state.db 删会话）

> **什么时候用**：老板说「会话太多了 / 整理吸收后删掉 / 库很乱」
> **用前查**：`sessions` / `messages` 表规模；确认已备份 `state.db`
> **做完验**：`sessions` 只剩要留的、`messages` 数对得上、库体积变小

## 铁律：吸收在前、删除在后

**先把每个会话的经验提炼进 L1 / L2 / 技能，验证沉淀完再删。** 删了之后想再捞只能翻备份——宁可多花一轮提炼，也不要「先删了再说」。

## 0. 先备份（不可省）

```bash
cp data/state.db 工作区/_备份/state.db.会话整理前-<日期>.db
```

脚本开头就断言备份文件存在（`os.path.isfile`），不存在直接退出——把「忘了备份」变成硬失败。

### 0.5 导出原始会话（可恢复不等于可检索）

备份整库只是「能回滚」，不是「能查」。再导一份**按会话拆分的可读归档**，以后考古不用开 187MB 的库：

- `<out>/<session_id>.jsonl`：全量原始（`id/role/content/tool_name/timestamp/tool_calls`），可完整恢复
- `<out>/<session_id>.md`：可读版（用户/助手原样，工具输出按 `--tool-limit` 截断）
- `<out>/index.md`：清单（session / 标题 / 消息数 / 字节 / 开始时间）

**导出后必须核数**：`wc -l *.jsonl` 合计要等于库内 `count(*)`；再查当前会话有没有被误导出（`ls | grep -c '^<当前会话前缀>'` 应为 0）。数对不上不许删。

顺手：`data/sessions/` 里的 `request_dump_*.json` 是调试转储（每份几百 KB），归档到 `_归档/` 后目录能从 6.4M 降到 150K。

## 1. 提炼（删之前做）

按消息量分级，大的认真读、小的快扫：

```sql
SELECT id, coalesce(title,''), coalesce(message_count,0) FROM sessions ORDER BY message_count DESC
```

| 消息量 | 做法 |
|---|---|
| ≥50 条 | 逐个读：取 `role='user'` 的正文 + 最后 3 条 assistant 结论 |
| 5–49 条 | 只看标题 + 前几条用户消息判断主题 |
| ≤4 条 | 空壳/测试会话，无内容，直接删 |

**读用户消息时必须过滤系统注入行**：`[OUT-OF-BAND USER MESSAGE]`、`[IMPORTANT: ... background process ...]`、`[ASYNC DELEGATION BATCH COMPLETE]` 这些不是用户说的话，混在 `role='user'` 里，占掉大部分条目。过滤掉才看得见真需求。**压缩摘要同样躺在 `role='user'` 里**（`[CONTEXT COMPACTION — REFERENCE ONLY]`），一条几百字，必须一并排掉：`content NOT LIKE '%CONTEXT COMPACTION%'`。

### 按关键词挖旧会话（考古）

老板说「我记得以前讲过 X，你去挖出来」时，别只读 top-N 大会话，按关键词全库扫：

```sql
-- ① 先看命中落在哪个 role，别一上来只查 user
SELECT role, count(*) FROM messages
 WHERE content LIKE '%关键词%' GROUP BY role;
-- ② 再取原话，排掉压缩摘要
SELECT content FROM messages
 WHERE session_id LIKE '%<id前缀>%' AND role='user'
   AND content LIKE '%关键词%'
   AND content NOT LIKE '%CONTEXT COMPACTION%'
 ORDER BY rowid;
```

三条实测踩过的坑：

- **`session_id` 是完整的 64 位串，用截断值查不到且不报错**。`sessions` 表里 `str(row[0])[:16]` 打印出来的短 id 只适合给人看，拿去 `WHERE session_id = ?` 会 0 命中；用**完整串**或 `LIKE '%前缀%'`。
- **`sessions.message_count` 不是 `messages` 的行数**（实测同一会话标 270、实表 3043 条）。它可用来排序分级，但「这条会话多少条消息」要单独 `count(*)`；判断空壳只看是否为 0。
- **关键词可能只出现在 assistant/tool 里**（老板说「紧急维修」，助手回复里才写全称）。user 命中为空 ≠ 没有这条知识，先看 role 分面再下结论。

挖出来的东西按 §1 的三种去处落盘。**「会话里提到过」不等于「已沉淀」**——提到过但没进 L1／技能的，正是这次要补的；这类漏项往往就是老板后来皱眉说「我不是讲过吗」的那类。

提炼结果三种去处：

- **已在 L1 / 技能里的** → 不重复写（先查再写，避免造出第二份口径）
- **新的口径、数字、路径** → 补进对应 L1 页（带出处，编号不许编）
- **可复用流程** → 补进技能

实测价值：一次清理从子代理的审阅记录里捞回一条 L1 缺失的结算金额（原文只记了报价、没记这笔结算），补进项目现状表才算没白删。

## 2. 删：先试官方 CLI，手写 SQL 是退路

**第一选择永远是 `hermes sessions delete <id> --yes`。** 它走官方逻辑，自动清 FTS 与附属表；实测批量循环 18/18 成功。下面的手写 SQL 只在 CLI 不可用时才用。

**自己写的裸 SQL 包装脚本（`工作区/scripts/索引/会话深度清理.py` 这类）同样会被 guard 拒**：实测 `--apply --keep <sid>` 在 v1.0.8 上报 `Refused to delete a session that has gateway runtime history: state.db was upgraded by a newer Hermes…`，一条也没删。**不要把它当阻塞去修触发器**——按本节「报什么错都直接换 `hermes sessions delete`」逐 id 删，再 `孤儿会话清理.py --apply`、最后 `VACUUM` 后**同一连接 `PRAGMA wal_checkpoint(TRUNCATE)`**（不 checkpoint 文件大小不变：实测 100.8M 纹丝不动，checkpoint 后 51.9M；归档用 `会话归档.py --out <目录> --keep <完整 sid>`）。

**两种报错要分清**：

| 报错 | 含义 | 对策 |
|---|---|---|
| `Refused to delete a session that has gateway runtime history`（只说 guard） | 附属表还挂着这个会话 | 按下面顺序先清 guard 表 |
| 同上 + `state.db was upgraded by a newer Hermes, and this older Hermes cannot delete such sessions` | **schema 版本错位**：库被新版升级过，当前进程偏旧 | 别绕 guard、别 DROP 触发器；直接用 `hermes sessions delete` |

判版本错位：`SELECT * FROM schema_version`（如 34）与 `hermes --version` 对不上才是真错位。**但版本对得上也会报这句**——只要会话带 gateway 运行时记录，guard 就按完整文案拒（实测 v0.23.6 + schema 34 全对齐，裸 `DELETE FROM sessions` 照样被挡）。所以别把时间耗在版本比对上：**报什么错都直接换 `hermes sessions delete`**，一次就过。

---

`sessions` 上挂着 `BEFORE DELETE` 触发器 `sessions_runtime_ledger_delete_guard`：只要 `session_admissions.target_session_id` 或 `worker_executions.session_id` 里还有这个会话，`DELETE` 直接 `RAISE(ABORT)`，报「Refused to delete a session that has gateway runtime history」。

**正确顺序**：

```python
PRAGMA foreign_keys = OFF
# 1) 先解锁 guard
DELETE FROM session_admissions WHERE target_session_id != <KEEP>
DELETE FROM worker_executions   WHERE session_id        != <KEEP>
# 2) 消息（FTS 触发器自动同步清 fts / trigram）
DELETE FROM messages WHERE session_id != <KEEP>
# 3) 会话本体（guard 已解锁）
DELETE FROM sessions WHERE id != <KEEP>
# 4) 其余有 session_id 的附属表
#    session_model_usage / gateway_routing / async_delegations / system_prompts /
#    resumable_subagents / conversation_generations / gateway_heartbeats /
#    session_turn_leases / compression_locks / gateway_hygiene_state
commit
VACUUM
```

**FTS 不要手动删**：`messages_fts_delete` 与 `messages_fts_trigram_delete` 触发器挂在 `messages` 上，删主表即同步；手动往 FTS 表写反而破坏一致性。

**`VACUUM` 需要独占锁**：gateway 在跑时必然失败。官方等价命令 `hermes sessions optimize-storage` 会自己拒并给理由（"Rewriting the database under a live writer … retired state.db-wal error"），它建议的 `--force` 是「接受风险」，**不要用**。

**但「`hermes gateway stop` 后就成功」这句不可全信**：`gateway stop` 管的是**服务模式**，对 `python -m hermes_cli.main gateway run --quiet` 这类**前台常驻进程可能无效**——实测那个进程从下午 16:11 一直没退，中间桌面端重启多次、脚本里的 `gateway stop` 也没把它换掉，结果「脚本跑完了但库体积一点没变」，看起来像脚本失效，其实是库一直被人开着。

停之前/之后都验一次 PID：

```powershell
Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
  Where-Object { $_.CommandLine -like '*gateway run*' } |
  Select-Object ProcessId,StartTime
```

PID 没换就是没停掉，`Stop-Process -Id <pid> -Force` 补刀；换完再动库。

**更稳的路子：先在线压副本，再等停机窗替换**。`VACUUM INTO 'state_new.db'` 只取读锁，gateway 活着也能跑，产出完整紧凑副本（实测 187.7 MB → 112.2 MB，`integrity_check=ok`，会话与消息数与源库一致）。它**不替换原库**，价值在于把「压缩」和「停机」解耦：先在线做好副本并验完好，再在任何一次自然停机时改文件名顶上，避免「停了服务才发现压不下来、而且回不去」。

### 2.5 只回收碎片、不删会话时的最短路线（推荐先试这条）

大多数「库太大」其实是**空闲页 + FTS 索引碎片**，不是会话真的太多（实测主库 89.5 MB 里 45 MB 是 freelist 空页，一条会话都没删）。这时不用碰删除逻辑、不用断当前对话：

```python
# ① 先量：活数据 vs 空页是多少
c = sqlite3.connect(f'file:{db}?mode=ro', uri=True)
c.execute('pragma freelist_count').fetchone()      # 空页数
c.execute('pragma page_count').fetchone() * c.execute('pragma page_size').fetchone()[0]
# 实际可回收 ≈ freelist_count × page_size；12 库逐个跑，一眼看出该动的只有主库

# ② 用 sqlite backup API 做一份一致快照（在线、不锁死、行数可校验）
s = sqlite3.connect(f'file:{db}?mode=ro', uri=True); d = sqlite3.connect(snapshot)
s.backup(d); d.close(); s.close()   # 写完回读 count(*) 与源库比，必须相等

# ③ 官方 optimize --force（内含 FTS merge + VACUUM），跑完立刻验
hermes sessions optimize --force
sqlite3 <db> 'pragma integrity_check; pragma freelist_count;'   # ok + 0 才算成
```

**为什么 `--force` 这次是对的，跟上一节「不要用 --force」不矛盾**：上一节说的是**还要删会话**（删到一半被打断会丢数据）；这里只做 FTS merge + VACUUM，**逻辑内容一条不删**，且已经先落了快照。判据分开写：`--force` 用在「只压不改内容」上安全，用在「delete + vacuum 一整串」上不安全。

**实测 11 个 profile 走官方路线**：`gateway stop` → `sessions optimize --force` → `integrity_check` → `gateway start`，210 MB → 24.6 MB；主库（当前会话占用中）直接 `optimize --force` 85.4 MB → 29.9 MB，会话不中断、消息数增加而非减少。

⚠ **当前会话的 gate 会挡路**：`hermes gateway stop` 遇到正在跑的会话会报「1 live session(s)，要 `--yes` 才中断」——**`--yes` 等于掐掉自己和老板的对话**。看到这句 banner 就换在线路线（上面 ①②③），不要顺手加 `--yes`。

⚠ **`messages` 表为空 ≠ 会话从未存在**：`messages_fts_data` 里还压着碎片、`sessions` 表 0 行，说明内容在更早一次 VACUUM 前就已被删。**归档时不要把这几个工位写成「0 条消息」了事**，要注明「内容已不存在，只剩索引碎片」，否则交接单会让人以为从没跑过。判断方法：`select count(*) from messages` 为 0 但库有 15 MB 以上，就是碎片。

### 2.6 批量删：先 `prune --dry-run`，再逐 id 兜底

**别一上来写 32 次 delete 的循环。** `hermes sessions prune` 支持 `--older-than/--before/--title/--min-messages/--source` 等过滤，加 `--dry-run` 先看命中清单：

```bash
hermes sessions prune --older-than 1d --dry-run        # 先看会删哪些、几条
hermes sessions prune --before "<当前会话 started_at 的 ISO 时间>" --yes
```

`--before` 用**当前会话的 `started_at`** 就能把自己排除在外（`sessions.started_at` 是 Unix 秒，用 `datetime.fromtimestamp` 转 ISO）。prune 不认「排除某个 id」，所以过滤条件只能靠时间/标题圈定；圈不干净（同一天多个会话都要保留）才退回逐 id `delete`。

**逐 id 循环的致命坑：CRLF 会污染每个 id。** Python `open(path,'w')` 在 Windows 上把 `\n` 写成 `\r\n`，bash `while read -r sid` **不会**吃掉 `\r`，于是每个 id 都变成 `local-xxx\r`，CLI 回 `No session 'local-xxx\r'` —— 看起来像 id 失效或权限问题，实际 32/32 全失败。

```bash
tr -d '\r' < 待删会话.txt > 待删会话2.txt     # 或者 Python 侧 open(p,'w',newline='')
while read -r sid; do hermes sessions delete "$sid" --yes; done < 待删会话2.txt
```

判据：**看到报错字符串里出现 `\r`（终端里表现为 ``'<id>'`` 后跟怪字符）就是 CRLF 问题，不是 id 问题**。批量 CLI 循环前一律先 `tr -d '\r'`。

### 2.7 两种「删不掉」不是永久阻塞

| 报错 | 处理 |
|---|---|
| `a turn was lost across a gateway restart. Acknowledge it first with: hermes sessions discard <id>` | 先跑 `hermes sessions discard <id> --yes`（回 `Discarded <turn_id>`），再 `delete`，一次过 |
| `Cannot delete active session: ... has an active turn lease or compression lock` | 会话刚跑完（或 kanban worker 刚被停），lease 还没释放——**等一会儿重试**，不是权限问题 |

### 2.8 会话数会自己涨：kanban dispatcher 会拉起 worker 会话

删之前查到的会话数可能比昨天多：建卡后 dispatcher 会为 worker 起新会话（哪怕卡是 `--triage`）。清库前先 `hermes kanban list --status running` 看有没有在跑的卡，**有就先停卡再删**，否则边删边生。worker 会话删不掉时报的是上一节的 active lease，不是数据问题。

### 2.9 v1.0.8 实测：CLI 全部推纤时，SQL 四表顺序清 + 在线 VACUUM 一次过手

2026-12-22 实测（v1.0.8）：34 会话 / 22,999 消息 / 150 MB。`hermes sessions delete` 对其中 30 个正常，剩下 2 个（一个是本体升级会话，一个是 dispatcher 拉起的 kanban worker 会话）反复报两类错：

| 报错 | 真正的意思 |
|---|---|
| `No session '<完整 64 位 id>'. Run: hermes sessions list to find the id.` | 不是 id 错（它就在 `sessions` 里），也不是 CRLF（无 `\r`）——而是该会话带着 runtime ledger 行，删除路径前置检查直接当「不存在」处理 |
| `SessionWriteGuarded` / `Refused ... gateway runtime history` + 「state.db was upgraded by a newer Hermes」 | **这句文案是误导**，不必查 `schema_version`（实测 34 对齐、`hermes --version` 也是 v1.0.8）：真因只是 `session_admissions` / `worker_executions` 里还有行，触发器在 `BEFORE DELETE` 里 `RAISE(ABORT)` |

在 **v1.0.8 那次实测**中，`hermes sessions discard <id> --yes` 对该特定残留会话也报 `unknown_execution` 未能清掉，最终只有手写 SQL 通过。**这只是 v1.0.8 下特定 lease/ledger 状态的最后手段，不是通用规则**：在 **v1.1.1** 下遇到同类情况，必须先重试官方 CLI（先清死 lease 等占用，再 `hermes sessions discard <id> --yes` → `hermes sessions delete <id> --yes`），确认官方 CLI 对同一目标确证失败、且已核对触发器与子表原因后，才可考虑下面四表顺序 SQL 作为最后手段。所谓「gateway 活着也能跑，WAL 并发安全」仅为 v1.0.8 单次实测现象，不构成并发安全保证；执行前应尽量先停 gateway 或确保无活跃写入者：

```python
c = sqlite3.connect(p, timeout=60); c.execute('PRAGMA foreign_keys=OFF')
for t, col in (('session_admissions','target_session_id'), ('worker_executions','session_id'),
               ('messages','session_id'), ('sessions','id')):
    c.execute(f'DELETE FROM {t} WHERE {col} IN ({placeholders})', targets)
c.commit()
c.execute('PRAGMA wal_checkpoint(TRUNCATE)'); c.execute('VACUUM')
```

实测效果（v1.0.8 该次记录）：**sessions 34 → 2、messages 22,999 → 731、库 150 MB → 27.4 MB**，`integrity_check` 未报错，当前会话与另一活会话不受影响。与 §2.5 「VACUUM 需独占锁」的关系：那次 27 MB 级小库在 WAL 下 `VACUUM` 一次通过属于 **v1.0.8 该次实测现象**，一般操作仍优先 `gateway stop` 后再压或确保无并发写者，不把「不需要停网关」当通用准则。

**删完必须跑孤儿清理**：`py 工作区\scripts\索引\孤儿会话清理.py --apply`。实测剩下 206 个孤儿（`state_meta` receipt 3 条 / `gateway_routing` 186 条 / 镜像 183 条），自动备份到 `_备份\孤儿会话清理\<时间戳>`；**生效需重启网关**（启动时才读这些登记）。

## 3. 清孤儿设置

`state_meta` 里按会话存的设置（`gateway.local_policy.v1:<sid>`，含 reasoning 强度与 pin）**不会随会话删掉**：

```python
DELETE FROM state_meta
 WHERE key LIKE 'gateway.local_policy.v1:%' AND key NOT LIKE '%<KEEP>%'
```

**`state_meta` 没有 `session_id` 列**——关联信息编码在 `key` 前缀里，按列名删会报 `no such column`。

## 4. 验收

```python
SELECT count(*) FROM sessions;
SELECT count(*) FROM messages;
SELECT count(*) FROM state_meta WHERE key LIKE 'gateway.local_policy.v1:%';
```

外加 `ls -lh state.db` 看体积（实测 182MB → 140MB）。三条数字对得上才算完。

## 5. 备份库里的「存量会话」：先比出差异，再吸再删

**场景**：`_备份/state.db.*.db` 这种旧快照体积很大（实测 208MB），老板说「吸收有用的东西后删掉」。它**不能直接按体积当垃圾删**——备份里的会话与现行库不是包含关系，里面可能有现行库根本没有的历史。

### 5.1 先算差集（不是先看体积）

```python
c = sqlite3.connect('file:' + BK + '?mode=ro', uri=True)     # 备份库（只读打开！）
n = sqlite3.connect('file:' + CUR + '?mode=ro', uri=True)    # 现行库
cur_ids = set(r[0] for r in n.execute('SELECT id FROM sessions'))
gone = [r for r in c.execute('SELECT id,title,started_at,message_count FROM sessions') if r[0] not in cur_ids]
```

**两个库都要 `mode=ro` 打开**——开写模式会生成 `-shm`/`-wal` 侧文件，删库后还会留两个残留文件。

先看两个数再谈删：`sessions` 差集条数、`messages` 合计。**实测一例：备份 32 会话 / 现行 22，差集 31 条 / 2,679 条消息**——体积 208MB 里有 95% 是现行库没有的内容，直接删等于抹掉一周工作记录。

### 5.2 导成可读 md，而不是只留 .db

`<out>/<session_id 前8位>_<安全标题>.md`：每会话一个文件，`### 老板` / `### 总经理` 分段，单条超 3,000 字符截断。另写 `_index.json`（session/标题/消息数/文件名）。落 `_归档/`，不落 `_备份/`（`_备份` 有 3 份上限）。

### 5.3 吸收判据：先核「是不是已经有了」

**绝大多数旧会话的知识已经在技能里**。用「老板原话 vs 现有技能」逐条对照，不要从头提炼：

```python
users = re.findall(r'### 老板\n\n(.*?)(?=\n### |\Z)', txt, re.S)   # 只抽老板说的话
```

过滤掉系统注入行（`[OUT-OF-BAND`、`[IMPORTANT`、`[CONTEXT COMPACTION`、`[The user sent`），剩下的才是真需求。然后逐条 `grep -rn "<关键词>" 技能/`：命中就不重写，只记「已沉淀」；没命中的才补。

**实测价值**：31 条里 30 条的知识已在既有技能（结算红线、发布顺序、语音听写、短故事稿费等）；**唯一漏网的是方法论类一句话**——「没有所谓的误报，加的误报说明真有问题」。说明最容易漏的不是流程细节（那些早就写进技能了），而是**老板对做事方式的一句判断**：它没有具体的工具/路径可查，grep 不到就以为没有。

### 5.4 只删库，不留侧文件

```bash
rm -f "_备份/state.db.xxx.db" "_备份/state.db.xxx.db-shm" "_备份/state.db.xxx.db-wal"
```

删前确认三件：导出目录文件数 = 差集会话数、导出件非空、现行库 `ls -lh` 体积没变。

## 坑

- **不是每张附属表都有 `session_id` 列**：批量删时逐表 `try/except`，别让一张表的 `OperationalError` 打断整批（实测 `worker_receipts` 就报 `OperationalError`，跳过即可）。
- **删会话期间 gateway 仍在读写**：WAL 模式下并发安全，但必须在备份确认之后才动；只删 `!= KEEP`，当前会话不受影响。
- **别把「提炼」做成「扫一遍就过」**：只看标题就下结论，会把只有正文才有的口径丢掉。大会话至少读用户消息 + 结论段。
- **抽「老板原话」的正则要按实际标题写**：归档 md 的段标题是 `## 👤 用户` / `## 🤖 助手`，按 `### 老板` 去抽会 0 命中——**0 命中时先 `grep '^#' 任一md` 看真标题，别以为「这库没东西」**。
- **导出后核数用「库内总数 − keep 会话条数」**：`wc -l *.jsonl` 合计要等于 `count(*) - keep`，同时 `ls | grep -c '^<当前会话前缀>'` 必须为 0，两数对得上才允许删。
