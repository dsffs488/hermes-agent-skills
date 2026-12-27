# 硬闸诊断与实战判据（体系为什么没用上 / 数 task_runs / 修正型 vs 机制型 / 拆轮 / 外部模型方案）

> 来源：`station-roster/SKILL.md` 原 §四「硬闸」中 249–352 行**原样下沉**（2026-12-18 技能瘦身，零删改）。
> 什么时候看：老板说「经理主管一个都没用」要拿数字回答、体检脚本报错先核判据、判某工位是不是真在干活、被批评「加法不是乘法」、一批活分几轮做、外部模型（codebuddy）给的方案要不要采信 → 看本文件。硬闸本体（主 agent 只留四类活）在 `../SKILL.md` §四。

### 诊断「体系为什么没用上」——四条可机检查询

老板说「经理主管一个都没用」「全公司只有我一个人」时，别辩解，直接查这四条，用数字回答：

```
python -c "import sqlite3;c=sqlite3.connect(r'$HERMES_DATA\kanban.db');\
print(c.execute('select created_by,count(*) from tasks group by created_by').fetchall());\
print(c.execute(\"select count(*) from tasks where status='done' and (result is null or result='')\").fetchone())"
```

| 查什么 | 表/字段 | 「体系在用」的判据 | 退化时说明什么 |
|---|---|---|---|
| 谁在建卡 | `kanban.db` → `tasks.created_by` | 出现 `aheng`/`mobai` 等在役工位名 | 全是 `default` = 经理层空转，我一人派到底 |
| 卡有没有验收 | `tasks.result` where `status='done'` | 空 result 接近 0 | 大面积空 = worker 自报完成就算完，我事后还得重看一遍（算力翻倍） |
| 工位是否真接活 | `tasks.assignee` 分布 | 各域工位都有量 | 少数工位独占 = 路由退化或死卡 |
| 项目群是否在用 | `state.db` → `hosted_room_events` 按 `room_id` 计数 | 今天有消息 | 群建好 0 消息 = 项目制只活在文档里 |

- 看板 `看板.py` 头部的「跑0 待2」是**列表缓存**，可达 1–2 分钟延迟；判「卡到底起没起」直接查 `tasks.started_at` + `worker_pid`，别因显示「待领」就去重派（会导致两张重复卡）。

**体检脚本也报“11 个工位全错”时，先核判据再动手——很可能是判据写反了，不是系统坏了。** 实测：`经理体检.py` 曾把「`memories` 必须等于主记忆目录」当合格，导致 11 个在役 profile 全部报 ✗（看着像整个记忆隔离体系崩了），而真实设计要求恰恰相反。

| 项 | 真值（以本技能 references 的验收表为准） |
|---|---|
| **经理记忆** | **独立目录**（`os.path.isjunction(...) == False`），各带自己的域视角（如「# 鲁班 · 工程经理记忆」）；tag 各 profile md5 必须不同 |
| **技能** | 共享（`skills.external_dirs` 含 `$SKILLS`） |

- 判「记忆合格」的正确写法：`目录存在 and realpath != 主记忆 and 有 MEMORY.md`。**「指向主记忆」才是唯一不合格情形**——那会让所有经理共用一份 L0，域视角全丢。
- **`_backup-*` / `._归档` 这类历史目录要排除**，它们不是在役工位，每轮都报「未独立/缺 external_dirs」= 固定噪音（同 HALLMARK 判据：低基数下噪音比漏报更贵）。
- 排查顺序：`ls profiles/<名>/memories/` 看标题 → 对比 `profile-provisioning.md` 验收表 → 再定是改系统还是改判据。**先改判据的代价是零，先改系统的代价是拆掉一个本来正确的设计。**

### 工位「有配置」≠「在干活」：数 `task_runs`，不数会话（2026-12-14 改判据）
工位是否真在干活，判据是**看板 `task_runs` 里有没有它的 `done/completed` 记录**：

```
import sqlite3
c = sqlite3.connect(r'$HERMES_DATA\kanban.db')
c.row_factory = sqlite3.Row
for r in c.execute("select t.assignee, count(*) tasks, "
                   "sum(case when exists(select 1 from task_runs r where r.task_id=t.id) then 1 else 0 end) with_run "
                   "from tasks t group by t.assignee order by tasks desc"):
    print(r['assignee'], r['tasks'], r['with_run'])
```

- **会话数不是判据**：历史实测有工位有 2 次 `done/completed` 的 run，而对应 `profiles/<名>/state.db` 的 sessions 是 **0 行**（active/archived 都 0）；当天 17 个会话全在 `data/state.db` 且 `profile_name='default'`。照「数会话」判，会把真干过活的工位判成空转——12-14 那次「8 个工位从没干过活」就是这么误判的。
- 一次真派工会留下 session（实测 `hermes -p chouqu -z …` 与一张 chouqu 卡各给 chouqu 加 1 行），但 session 会随时间消失（自动归档/库重建），**task_runs 不会**。
- 真空转的形态：`task_runs` 全 0 **且从没建过卡**（chouqu/paiban 在 12-14 前就是 0 张卡）。先查 `a2a_agents` 有没有它、路由有没有给它派活，别先怀疑通道。
- 真探活一条命令：`python 技能/work-dispatch/scripts/a2a探活.py --all "只回两个字：在线"`（在役 6 工位 6/6 才算通，单个 10–45 秒）。

```
import sqlite3, pathlib, time
cut = time.mktime(time.strptime('2026-12-11', '%Y-%m-%d'))
for d in sorted(pathlib.Path(r'$HERMES_DATA\profiles').iterdir()):
    db = d / 'state.db'
    if not db.exists(): continue
    c = sqlite3.connect(str(db))
    n = c.execute('select count(*) from sessions where started_at>=?', (cut,)).fetchone()[0]
    tot = c.execute('select count(*) from sessions').fetchone()[0]
    c.close()
    print(f'{d.name:10} 今天={n}  历史={tot}')
```

- 退化后**不要只写「明天再验证」**：交接单/台账里写下的「下次要做」第二天几乎不会被执行（实测连续两天写着「跑探针卡验证其余工位」，两天都是 0 派工，直到老板点名）。**写下的同一分钟就落成账本项或一张卡**，否则等于没写。
- 验证工位只要真活，不要探针：拿一件本来就要做的事（续写一章、跑一轮机检、出一张对账表）建成卡派过去，既验了通道又出了活。
- 派出去的验收两层：①建卡后 60 秒内 `看板.py --running` 能看到 `assignee + pid`；②跑完**回读它落盘的文件**（词数/哈希/行数），别只信卡上的 summary 或 worker 自报的机检结果。

**自检还不够——要机械稽核**（否则 execute_code 可以把能力工位的活全改名「运维」合法吞掉）：
- 业务交付件必须挂在卡号下（产物路径含卡号，或卡 comment 有路径）。
- default 卡占比每周统计，>40% 判退化。
- execute_code 算业务数必须回填卡 comment（输入/公式/结果）。
- 违规台账 `$WORKSPACE/_数据/违规台账.json`，连续 2 次 → 停手复盘并写进 SOUL。
- 局限说清：V5 有两个源——`[messages]`（读 default profile 的 `state.db.messages` 里 `tool_name in (write_file,patch,skill_manage)` 且 `effect_disposition='applied'` 的落地行，精确到工具名和时间戳）和 `[mtime]`（保底，同名文件被写进卡里就漏）。**worker 的写入分得开**：worker 写在各自 `profiles/<名>/state.db`，主会话写 `$HERMES_DATA/state.db`，不混。证不了的只有「读了三个文件想了想就当自己已经派了」——那一半靠台账 + 每周抽检。
- **根治只有一条**：收窄主会话写权限（只读 + 建卡），业务文件改动一律走 worker。这是老板级决策，不自行实施；没实施前，V5 是唯一留痕。

### 修正型任务=加法，机制型=乘法（老板口径）

老板批评过：「算数不用乘法一个个加也能得出正确结果，但我们要用乘法」。
- 找出一批错、逐个修 —— 这是**加法**：同样的问题下周还会冒出来，因为**写入时没有校验**。
- 每次交付前问一句「这类错误会不会再犯」，会 → 立刻派一张卡把**校验做成脚本/门禁**（`体系一致性门禁.py` 这类），不做就是没干完。
- 派卡写验收时要**卡死「拿改前的备份跑出旧错」**：门禁类脚本很容易写成空跑返回 0，必须让它对 `_备份/` 里的旧版本报错才算通过。
- **门禁脚本的输出契约**：通过路径与失败路径必须打**同一行摘要**（如 `汇总：P0=x P1=y`），否则被下游脚本消费时会读成「运行失败/无输出」（实测：协同门禁全过时 `return 0` 提前退出没打汇总行，任务闸把它读成失败，看着像退 0 其实是控了个空）。改门禁后拿真正的上游入口（`任务闸.py`）跑一次，别只直接跑门禁本身。
- **反向自测两条都要有**：①塞一个假错 → 必须报；②真实通过 → 必须静默（只打摘要行）。只验②不验①，可能已被白名单吃成瞎子；只验①不验②，可能天天误报。

### 分步走的活：**一批活按「独立交付物」拆轮，不按内部步骤拆**

老板说「慢慢做，不能着急」时，**不是把活拖长，也不是把一个交付物的内部步骤拆成多张卡**——那违反 `team-protocol` §一 的拆卡唯一判据（一个交付物一张卡）。

正确做法：**一批包含多个独立交付物的活**，按交付物分批推进：派一批 → 等回执核数字 → 再派下一批。例如「改 11 个工位的 config」是 1 个交付物（1 张卡）；「先改工位、再验证、再写报告」是 1 张卡内部的步骤，不拆。

> 2026-12-14 修：原文「每一步一张卡」与 `team-protocol`「按交付物拆、不按段数拆」直接冲突，按 team-protocol 为准改写。

- 每轮只推进一个或一组相关的卡，收口写清「下一步是哪张卡」，不要一口气改十个文件再统一汇报。
- 免费额度按天算、不按次算时，**慢是允许的，退步不允许**：宁可今天跑 3 张卡，也不要把未经验证的一批改动一次性落地。

### 外部模型给的方案：清早先核真假，再拆成卡（否则又被我一人干完）

免费外部模型（codebuddy `hy4.1-flash`）跑审查/读源码很划算，但它会自信地报假问题：实测报过「provider 引用悬空会接错模型」（源码一行 `custom_provider_slug()` 就证伪：键名转小写+空格→连字符+`custom:` 前缀，本来就是对的）和「21 条真断链」（实为相对基准不统一，零脚本丢失）。

- **每条「高」级结论先自己复现一次**：读相关源码/跑一次实际调用/`Path.exists()` 逐个核。核不掉的不得进报告，更不得照着改。
- **它给的方案我可以否决**，但否决要写理由进台账（`工作区\_数据\待处理-*`）：「重建快照会丢 superseded 历史版本」「删内建空壳白删，sync 会重建」这类。
- **结论别只留在分析里**：每轮产生的建议立刻分三处——已做（贴证据）/ 建卡（卡号）/ 明确否决（理由）。允许烂在报告里的建议=下次还得重审一遍，是加法不是乘法。

