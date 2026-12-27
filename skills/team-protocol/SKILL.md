---
name: team-protocol
version: 1.0.0
description: "经理协同协议：拆卡判据、六要素任务书、锁、台账、防撞。多工位协同前必读。"
whenToUse: "要派活给多个工位 / 要判断一张卡该不该拆 / 卡堵住要查全局 / 建协同台账时。"
category: DSH开发
license: MIT
platforms: [windows]
metadata:
  hermes:
    tags: [协同, 派工, 看板, 拆卡]
    related_skills: [station-roster, kanban-bus, model-pack, dispatch]
---

# 协同协议

> **管什么**：多个工位怎么协同。**谁接活**看 `station-roster`，**卡的机制、建卡字段、收口**看 `kanban-bus`，**派不派**看 `work-dispatch`，**用什么模型**看 `model-pack`。
> **何时用**：要派跨工位的活不确定拆不拆 / 卡排一长串怀疑效率低 / 要查谁在干什么、堵在哪 / 要给一批卡建项目账。

## 一、拆卡判据（已决定派之后）：一个交付物一张卡，不按段数拆

> 要不要派、要不要建卡 → `work-dispatch`（本节不抢「要不要建卡」，只管「已决定派之后怎么拆」）。

**拆卡判据是「有几个独立交付物」，不是「链有多长」。**

- 一个交付物 → 一张卡。读文件 → 改 → 自查是同一交付物的内部步骤，**不拆**（worker 一个上下文就做完了）。
- **拆卡有固定成本**：每张卡 ≈ 一次 worker 启动（几万 token 重建上下文）+ 一次编排 + 一次拆卡 aux 调用。
- **反例（老板原话）**：「算 9 个 1+1」不要拆成 9 张卡——一个 worker 一次算完，拆 9 张是纯浪费。
- **只有「并行真能省时间」才拆**：两个子任务互不依赖，且各自耗时 > 拆卡成本。
- **串行链长只作观测**：`协同门禁.py` 的 C4 是 INFO，不参与退出码，不强制拆。

一句话：**能一个 worker 干完的不拆；拆了要能并行省时间，否则是负收益。**

## 二、六要素任务书（建卡必填）

| # | 要素 | 写法 |
|---|---|---|
| 1 | 原始依据 | 绝对路径，**只给原始文件，不给结论** |
| 2 | 交付物 | 绝对路径，卡上必须写死后落哪 |
| 3 | 验收判据 | 可机检的数字或命令（「真孤儿 0」「数字对上 75,919」） |
| 4 | 锁 | `锁：<绝对路径>`，多卡改同一文件时必须同值 |
| 5 | 所属域 | 决定 assignee（域表见 `station-roster`） |
| 6 | 前置卡 | 依赖谁，没有就并行 |

缺 3/4 是硬伤：没验收 = 交付不了；没锁 = 两张卡互相覆盖。

**门禁看可机检判据，按关键词族/语义匹配，不锁死固定字面词**：

| 要素 | 命中条件 |
|---|---|
| 依据/交付路径 | body 里出现绝对路径（盘符开头，如 `D:\…`）——路径必须写全，别写「见附件」 |
| 验收判据 | 写明可机检判据（数字或命令）即可，词形不限 |
| 项目章程 | body 出现 `章程：CHARTER-<域>-<序号>`——新卡必填，章程在 `工作区\_数据\项目章程\` |

验收段给可机检数字或命令即可，标题用词不限。完工卡还要写「未选项」（这次没做的、拿不准的、要老板拍板的）。

卡 body 另有三条硬约束——授权边界（「只允许改 X，不许新增段落」）、上游产出自带噪声分类列、锁值统一 → `station-roster` 的 `references/card-building-playbook.md`。

## 三、协同工具与台账

```
py 工作区\scripts\索引\协同看板.py            # 工位负载 / 串行链 / 堵点 / 项目账
py 工作区\scripts\索引\协同看板.py --board ops --hours 72
py 工作区\scripts\索引\协同门禁.py            # C1 六要素 / C2 归属 / C3 依赖环 / C4 链长(观测) / C5 锁冲突 / C6-C9 章程
py 工作区\scripts\索引\协同门禁.py --task t_xxx
```

- **协同看板**：一屏看四件事——工位负载（谁被压死）、串行链（多长）、堵点（等前置 / running 无心跳 / ready 超 10 分钟没人领）、项目账。**退出码 1 = 有堵点。**
- **协同门禁**（P0 退 1）：C2 assignee 不在在役 6 工位白名单（名单与端口读 config `a2a_agents`，另含 `default`）／C3 依赖环／C5 两张未完成卡同锁／C7 章程不存在或非 active／C9 章程验收条缺 metric·op·value。C1 六要素缺项、C6 没写章程是 P1（历史卡不追，新卡必须齐），C1b 完工卡没写「未选项」是 P2，C4 只观测。
- **两者都挂进 `任务闸.py`**：收尾链路以 `任务闸.py` 的 `run_consistency_gate()` 为准，任一 P0 退 1 不许收尾；脚本缺失或异常返回 0，不拦无辜的收尾。
- **台账** `工作区\_数据\协同台账.json`：一个项目一行（id / name / board / manager / charter / cards / budget_tokens / status / lessons），手工维护，看板自动读它出项目账。
- **追加台账防撞号**：多卡并发各按「最后一条 +1」会抢同一个 id——追加前用 `py -c "import json;print([p['id'] for p in json.load(open(r'$WORKSPACE\_数据\协同台账.json',encoding='utf-8'))['projects']])"` 看现有 `projects[].id`，取不重复的新 id。
- **脚本/SQL 坑**：依赖表叫 `task_links`（列 `parent_id` / `child_id`），别按直觉猜表名（先 `PRAGMA table_info`）；已归档卡仍留在表里，要 `WHERE status != 'archived'`；归档别的板上的卡得先 `boards switch <slug>` 再 `hermes kanban archive <id>`，完事切回 `default`。

**查板直接 sqlite**：真值 `$HERMES_DATA\kanban.db`（`kanban_show` 回整张卡费 token）；`tasks` 看状态、`task_runs.summary/metadata`（`metadata.must_fix` 是审稿意见全文）、`task_comments.body` 是评论。

## 四、协同全部走看板

`triage 卡 → decomposer 拆 → parents 依赖 → 卡 comment → result/summary`。要讨论、要结论、要交付走 `kanban_comment`（持久可回读）；一次性点对点问答走 `a2a_call`（见 `station-roster`）。

## 五、并行加速：板隔离

一块板 = 独立 DB + workspace + dispatcher loop，板间任务不撞。

- **一个项目 = 一块板 + 一份章程**（`charter-gate`）；板内用 `parents` 协同，板间并行。
- 代价：卡不能跨板依赖。
- 现行板：`default` + 四块域板 `engineering` / `novel` / `overseas` / `ops`（各板牵头经理与 slug 表 → `station-roster` 的 `references/roster-and-projects.md`）。投卡传 `board="<slug>"`，协同看板与门禁自动扫全部板。
- 建板：`hermes kanban boards create <slug> --name "<中文名>"`（一次性，落 `kanban/boards/<slug>/kanban.db`）；空板不接活也不会自己死。清板：`hermes kanban boards rm <slug>` 默认归档到 `boards\_archived\`，要硬删加 `--delete`；完事 `boards list` 确认只剩现行板。

## 六、路由精度

decomposer 只按 `profile.yaml` 的 `description` 挑 assignee——写不清「不接什么」就全塞给范围最宽的工位。完整判据与案例 → `station-roster` §路由为什么总挤到一个工位。

## 七、踩坑

1. **`tasks.result` 为空不是 bug**：summary 写在 run 行；门禁挡的是「三者全空」，硬挡 result 会挡掉所有正常只传 summary 的 worker。
2. **C1/C6 只查未完成的卡**：已交付的卡 body 改不了，继续报 P1 是纯噪声；门禁已跳过 `done`/`archived`——别为「清零」手改历史卡，也别改回去。
3. **门禁通过时也必须打「汇总：」行**：`任务闸.py` 只 grep `汇总：` 判结果；成功分支提前 `return 0` 不打汇总，收尾时会显示「运行失败/无输出」。凡是输出被上级脚本消费的体检脚本，成功分支也要打固定汇总行。
4. **`账本.py set` 第 2 个位置是枚举状态，不是汇报文字**：`set <id> <active|waiting|done|dropped> "一句话状态" "下一步"`。把一大段汇报当第 2 参传 → `status` 变成那段话，`sync` 照报成功但 L0「在办」段不变。改完必须 `grep <条目名> Hermes\data\memories\MEMORY.md` 回读，别信 sync 的成功输出。
5. **worker 报 `blocked` 先分两半**：活没干完 vs 活干完了关不上卡（`kanban_complete` 丢参数）。判据：报 blocked 前它有没有留 `complete_summary.txt` / `complete_metadata.json`，或交付文件 mtime 是今天。活干完了走 CLI `hermes kanban complete --force <id> --summary "…" --metadata '{…}'`，**别先 unblock**（打回 ready 会白跑一轮）。派写手/审稿卡时 body 里直接写「结论贴本卡评论」。细节 → `kanban-bus`。

## 八、多会话防打架（几个会话同时活着时）

1. **动手前查有没有人接手**：`看板.py --running`；同一文件两边改会互相覆盖。
2. **同一文件不许两边改**：改前先看 mtime，比自己上次动作新就先读再改。
3. **卡在跑就是锁**：那张卡被某个 worker 占着，别绕过它直接改同一交付物。
4. **交接单写「做到哪一步 + 下一步」**：新会话开场读最新 `工作区\_tmp\交接单-*.md` 接上，不要从头猜。
