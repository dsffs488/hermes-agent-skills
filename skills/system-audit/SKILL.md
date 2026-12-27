---
name: system-audit
description: Use when 体系该不该动/价格变了/本体升级后。一条命令查全套。
whenToUse: "要判断体系是否该动、价格快照是否过期、本体升级后哪里失配、工位与技能索引是否一致时；或老板说「整理三样」「体检」时先跑进化体检。"
category: 元治理
version: 1.1.0
author: Hermes 总经理
license: MIT
metadata:
  hermes:
    tags: [evolution, 体检, 价格, 升级, 体系维护]
    related_skills: [agent-toolchain, model-pack, memory, skill-forge]
---

# 体系进化

## When to Use

- 老板说「进化」「体系该检查了」「模型包是不是过期了」
- **Hermes 本体升级后**（必须跑一次）
- 报价/选型前怀疑价格变了
- 每月固定自检一次
- 发现「哪都不顺手」，不知道先修哪

## 一条命令

```
py $WORKSPACE\scripts\索引\进化体检.py
```

输出 N 项（以脚本输出为准），✗ 的就是该动的，exit 1 = 有项待动。

**脚本全绿 ≠ 体系没问题**：体检只看文件和配置，不看进程状态、备份堆积、事实利用率、工位记忆体量；这几类在脚本之外补查——具体命令、判据、实测值 → `references/全线体检-超出脚本覆盖的六项.md`。

一条硬规矩先说在这里：**「干净」也要给数字**（「138/138 全有」而不是「都正常」），否则分不清真查过还是转发脚本结论。

## 三样整理必须主会话单线程，不建派工卡

理由不是「难」，是**并发写会互踩**：`state.db`（会话/消息/FTS）、`记忆库.db`、`技能库.db` 三处都是单写者更安全，worker 并行会互相覆盖、把索引写成半成品。

- **要干就别建卡**：建 `triage` 卡后 dispatcher 会拉起 worker 把同一件事再干一遍（实测 `t_df04c96a`，两边同时动会话库）。确实要留痕就 `--initial-status blocked` 建卡，干完再 `complete --force`。
- **收尾前跑 `任务闸.py`**：它已带 `派工机检.py --strict`（V5 计入退出码）。为消 V5 而补建的「留痕卡」会反过来把 `派工率体检` 打成 `default 直派 > 40%` FAIL——两张卡都算 default 直派。整理类任务的正确姿势是：**不建卡、不补卡**，行为与制度一致（主会话直干有正当理由）。
- **V5 白名单**要覆盖 `技能/<skill>/templates/**.md`（2026-12-22 已补进 `_rule_doc_kind`）：模板/任务是制度文案，不是业务原稿，漏判会让 `novel-factory/templates/续写任务书.md` 每次改写都白挨一条。同类漏判：`技能/<skill>/**/scripts/*.ps1`（2026-12-24 已把 `.ps1` 补进「技能/工具脚本」判据）——技能目录下的 ps1 工具与 .py 工具同类，改它（例如给 .ps1 补 UTF-8 BOM）不该算业务文件改动；再被 V5 误报就先看 `_rule_doc_kind` 白名单缺哪种后缀。
- **僵尸会话删不掉**（报 `active turn lease` / `Runtime history`）时不要反复重试：根因是 `session_admissions` 的 runtime ledger 行 + `BEFORE DELETE` 触发器，`hermes sessions discard` 也报 `unknown_execution`。解法与顺序见 `memory-system/references/session-purge.md`。
- **交接单必须自带「复验命令块 + 现状基线数字」**，光写「做完了」下一个会话判断不出数字是不是漂了。两段就够：① 五行命令（开工体检 / 任务闸 / 体系一致性门禁 / 章程同步检查 / 进化体检）连预期输出一起写；② 一行基线（会话库体积与条数、各缓存体积、备份体积、技能文件数、L0/USER 占用率）。落盘 `工作区\_tmp\交接单-<日期>-<主题>.md`，新会话开场第一条读它。基线写上去以后，任何一项对不上就是有人动过，不是「我记得是这么多」。

| # | 检查 | 不过时该怎么办 |
|---|---|---|
| 1 | 价格新鲜度（prices.json 几天前） | **抓 TokenPlus 官方 portal 价目（`https://www.tokenplus.cn/portal/api/v1/models`，免鉴权，`pageSize` 上限 20 逐页翻 total）→ 跑 `py 技能/model-pack/scripts/抓TP价目.py --write` 回写 `prices.json` + `updated`=当天**（取实付价，详见 `model-pack` 铁律 7；现价与日期以 `prices.json` 的 `updated` 为准）。`fetch_prices.py` 抓的是 TP 旧快照，**只出快照、不当取价源**；历史 MOAT 价目页（`commandcode.ai/docs/moat`）仅属 2026-12-14～12-26 历史口径，不再作现价源；快照回写步骤存档见 `references/价格回写-fetch_prices快照.md` |
| 2 | 技能索引落后 | `py $WORKSPACE\scripts\索引\技能索引.py` |
| 3 | 各现役 profile 有没有模型配置（份数现数，读 config `a2a_agents`） | `hermes -p <名> config get model` 对一遍 |
| 4 | 两个解释器都缺的包 | `py -m pip install <包>`，重的（torch/marker）用到再装 |
| 5 | L0/USER 余量 >85% | 按「细节下沉」删或压（见 memory 技能）。**注意 L0 有多个来源**：本体 `MEMORY.md` 与技能 `memory.py write` / 工作区 `记忆.py write` 可能写同一个文件，同一个数字三处不同（实测同一轮里看到 4805 / 4847 / 5117 三个值）。能对不上的原因只有一个：另有入口在写它。**要报数字前先确认自己刚读的是磁盘现状。** |
| 6 | 看板卡住/连败 | `看板.py --stuck` 看原因，unblock 或归类 |
| 7 | 台账 🔴 未决 | `$WORKSPACE/_数据/三样问题台账.md` 挑一条修 |
| 8 | 工位利用率（在役工位有没有真活） | 跑 `py 工作区/scripts/索引/工位利用率体检.py`：按看板 assignee 数真活卡（演练/探活卡不计），0 真活才裁 → 备份 `_备份/profiles-裁撤-<日期>` → 同轮改 `协同门禁.py` ROSTER / 群聊名单 / 全部引用 |

八项全绿也只是脚本层通过。补看进程与定时任务真值、备份堆积、事实利用率、工位记忆体量 → `references/全线体检-超出脚本覆盖的六项.md`。

**改完 MEMORY / USER / 体系页 / 技能，再跑这一条**（`任务闸.py` 收尾时已自动调，不用记）：

```
python $WORKSPACE\scripts\索引\体系一致性门禁.py
```

机械检查以 `plan` 数组为准（路径存在性 / 跨文件口径 / fact-raw 对库 / name≈目录名 / 描述里的数量 / 废弃标记 / .bak 残留 / **过时工具名** / **技能引用断链**），打印「文件:行号 问题」，**有 P0 退 1**。它只管「写进去时有没有写错」，不替代上面的进化体检；P1/P2 是提示，可留档。

**数检查项别数错**：清单长度以 `plan` 数组为准，报告里用 `[n/len(plan)]` 打印分母。实测吃过一记——清单已加到 9 条，正文还写着「7 条检查」，后来的人照着 7 去数，以为第 8/9 条没跑。**改完数一眼输出里的分母**，对不上就是文案没同步。

**第 8 条「过时工具名」是防“规则后代”的**：扫 L0/USER/L1 全部现行页，抓四类——命令名已换代（旧脚本名被当现行）、工具已弃用（如会话级 todo 已改账本）、标准已作废（旧体量硬限）、环境状态描述已变（“解释器缺包”这类早已补齐的说法）。带「已弃用·作废·老脚本·v1·旧页·历史」豁免词的行不计。**为什么必须机器扫**：人眼只能抓当天看到的那两页，而旧命令往往已经渗到五六页和技能 references 里（本会话一次改完记忆 5 页 + 技能 5 处）。

> 门禁自身反向验证（`--only N --file <旧备份>`）/ 数检查项别数错 / 第 8 条防「规则后代」→ `references/门禁反向验证与数检查项.md`
> 引用/路径审计三类漏扫（目录型/点文件/无协议 URL）与 `_路径判据.py` 共用 → `references/审计脚本三类漏扫与共用判据.md`
> 体检报「问题」先核实再动手（三类实测假阳）/ 「加豁免」不是万灵药 / 台账 🔴⚪ 语义 → `references/体检假阳性与豁免判据.md`

## 成本可见：每张卡 / 每工位 / 每天的 token

```
python 工作区\scripts\索引\血耗报表.py           # 按工位（默认）
python 工作区\scripts\索引\血耗报表.py by-task    # 按卡（带卡号/标题/工位/会话绑定状态）
python 工作区\scripts\索引\血耗报表.py by-day     # 按天
python 工作区\scripts\索引\血耗报表.py by-day --after 2026-11-01
```

⚠ 视图是**位置参数**（不是 `--by-day`）；日期用 `--after`。

**桥怎么搭**：`kanban.db` 的 `task_runs.metadata.worker_session_id` → 对应 profile 的 `state.db` 的 `session_model_usage`（字段 `input_tokens/output_tokens/cache_read_tokens/cache_write_tokens/reasoning_tokens`）。worker 写在各自 `profiles/<名>/state.db`，`default` 在 `$HERMES_DATA/state.db`，要逐个 ATTACH；同一会话多行（按 model/provider/api_mode 拆）**必须 SUM**。缺 `worker_session_id` 的 run 单列「未绑定会话」，不要静默丢弃。

**能算 token，算不出钱**：全库 `cost_status=unknown`、`estimated_cost_usd=0`，因为 `$AGENT_HOME/Hermes/src/hermes-agent-main/agent/usage_pricing.py` 没有模型定价条目。出报表时**照实标 UNKNOWN**。要估钱就按 `prices.json` 的 TokenPlus 现价三项价**分别乘**——in、out、cache_read 各用自己的价（运行时现读，单价不抄进文档，铁律 2 → `model-pack`），别用单一 input 价硬乘；峰谷价模型按 `prices.json` 与平台当前时段实付价核算（旧「峰时 in·out 加倍、工作日 09–12/14–18」与 `references/moat-prices-*.json` 属 MOAT 2026-12-14～12-26 历史口径）。

**固定开销怎么量、怎么拧**（`hermes prompt-size` 一条命令分项：系统提示 / 工具 schema / skills index / memory / user；实测 70.7K B/轮）：

- `compression.threshold_tokens` **必须设绝对值**：`null` = ctx×50%（1M 上下文 → 52 万）→ 永不触发压缩，单会话能长到 20 万 token/轮。
- `compression.proactive_prune_tokens=48000`：历史过 48K 时**不调模型**清旧工具结果（默认 0=关）。
- `platform_toolsets.cli` 删不用的工具集（kanban 14 工具 25.8K 字符、connections 3.7K 字符）；建卡改走 `hermes kanban create`。
- `auxiliary.compression.reasoning_effort=low`；**不要**把 `auxiliary.compression.model` 指给 ctx 小于主模型的便宜档（文档要求摘要模型 ctx ≥ 主模型，小了会掉摘要）。
- 配置只能 `hermes config set` 改，改完 `hermes config get` 回读。

**老板问「模型消耗速度是不是有问题」时的四步**（全只读 state.db，0 成本）：

```sql
select session_id, model, task, api_call_count, input_tokens, output_tokens,
       cache_read_tokens, reasoning_tokens, first_seen, last_seen
from session_model_usage order by last_seen desc;
```

1. 按 `task` 拆开：`''` = 主对话；`vision` / `background_review` / `title_generation` 是附带任务（实测 vision 8 次调用吐出 39k output，其中 reasoning 34k）。
2. **上下文有多长 = `cache_read_tokens ÷ api_call_count`**（实测一条 209 次调用的会话均值 21.8 万 token/次 → 4,300 万 cache token）。**总 token 大 ≠ 贵**：cache_read 占 96–98% 的 token 量，但 cache 单价远低于 input（倍率运行时从 `prices.json` 读）——折成钱后三项分别按各自单价求和（历史 MOAT 24h 美元拆分示例已删，价见 `技能/model-pack/prices.json`，日期以文件头 `updated` 为准）。**别照「成本大头在缓存」说**，要三项分别乘。
3. 金额 = in×in价 + out×out价 + cache×cache价（三项价运行时从 `prices.json` 读，日期以文件头 `updated` 为准；峰谷价模型按平台当前时段实付价核算）。
4. 结论给三件：近 24h 调用数 / 三类 token / 估算金额；最贵的那条会话（标题 + 调用数 + 金额）；省法（峰谷价模型避开高峰时段跑长活——旧 MOAT 峰段 09–12/14–18 属历史口径、跑完一段开新会话、把 200 次 terminal 的杂活派出去）。

判据：看某一轮为什么贵，看 `input_tokens`（未命中）与 `output_tokens`（含 reasoning）比看 `cache_read` 有用；`cache_read` / `api_call_count` 大只是在说「会话很长、每轮都在重放上下文」。

## 规矩要落成闸，不要靠记性

**同一条规矩第二次被违反，就不许再写一遍「我记住了」——必须做成退 1 的脚本。**

判据（这条规矩要不要落闸）：**违反它的后果不可逆 / 涉钱 / 涉法律 → 必须落闸**；只是偏好、随时能纠正的 → 写进文档就够。

一条规矩落成闸要三样，缺一都不算建成：

1. **入口**：谁在什么时机调它（开书第一步？上传前？代签前？删除前？收尾？）。没有入口的脚本等于没建。
2. **判据**：能机械判的字段，写清可机检的数字或命令即可，用词不必固定；门禁按关键词族/语义判，别逼人套固定字面词。
3. **验收**：造反例证明它真能拦（空白模板、敷衍值、已知旧版本的输入），不是只跑「当前状态 = 0 条」——那和空跑长得一模一样。

**反模式：把规矩写成更多文档页。** 文档只保证「我看得见」，不保证「我会照做」；L1 里早写着的硬规矩照样被跳过，事故就是这么发生的。分工是：**文档管解释与出处，闸管执行。**

门禁清单的唯一真值是 `任务闸.py` 的 `run_consistency_gate()` 元组与 `main()` 尾部调用，本页不逐条复述；各闸的入口按触发时机挂在收尾 / 建卡 / 上传申签 / 代签 / 删前 / cron 等处。

**闸的入口可能在 cron prompt，不在脚本里**：脚本退 2 而每日任务的 prompt 不问退出码，这条闸就等于没入口——落闸时把「谁读退出码、看到非 0 先干什么」一起改到 cron prompt（`hermes cron edit <id> --prompt …`，改完从 `Hermes/data/cron/jobs.json` 回读确认）；只改脚本不改 prompt 等于装了个没人看的信号灯。

**闸自己也需要被验。** `任务闸.py` 的收尾链路里串了 `检查器自测台.py`：它对每个检查器的判据跑正反例、算误报率与漏报率，任一非 0 退 1。新加一条门禁就顺手在自测台给它写一组用例——否则新门禁是「能运行」，不是「判得准」。

> 落闸/闸验收细则（闸「跑了」≠读了数据、拿不到数据必须退 1、Windows 路径三防线、判据过时 vs 真坏、覆盖范围跟分层口径走）→ `references/闸验收-读不到数据与路径判据.md`
> 诊断「为什么老是一个人干」：三件事先量 + 四层逐层查（制度>记忆/技能>设置）→ `references/诊断一个人干-四层排查.md`

## 铁律：本体不动

> 退役脚本 = 定时炸弹：写盘前加环境变量闸（不要只删）、闸自己必须实测 → `references/退役脚本-写盘前闸.md`

**Hermes 本体（程序源码）不改，保持干净。** 进化只发生在四层：

1. **记忆**（L0/L1/L2 + SOUL/公司章程）
2. **技能**（新增/拆分/改口径）
3. **模型包**（价格/档位/工位表）
4. **配置**（profile 模型/端口/a2a，用 `hermes config set`）

要用本体功能就直接用（project / kanban / group / a2a / cron 都是它自带的，很好用），但要改它源码 → 走 `hermes-repair`，不改。

> 价格回写脚本（`fetch_prices.py` 只出快照，不写 `prices.json`）+ 改完重算档位倍率 → `references/价格回写-fetch_prices快照.md`
> 整理三样时检查器管不到的三处（经理 USER.md，份数现数 / 会话库 FTS 碎片 / `.hub/index-cache`）+ optimize 正确流程 + 章程同步检查 → `references/整理三样-检查器管不到的三处.md`
> 改字数类漂移：先改 USER/MEMORY 实质内容 → 算 `len()` → `章程同步检查.py --fix` 抹 docx → 复查 `✓ 章程与现状一致`。唯一源就是 docx 本体（组装脚本已停用，`章程-定制.md` 已不在，别再找 md 源）；docx 维护口径 → `61-记忆与技能` §八。

## Hermes 升级后的特殊流程

1. 跑 `进化体检.py`（会报依赖缺口）
2. 跑 `py 依赖体检.py` 看完整缺口
3. 新 venv 默认**无 pip、无第三方包** → 所有 Office/PDF/浏览器脚本改用 `py`
4. 重跑 `三样体检.py` 确认本体/记忆/技能全绿
5. 更新台账（新发现的问题落一行）

## 组织：项目与群

- **项目** `hermes-ops`（`p_9dd633e4`）已建，挂 `技能` + `工作区/scripts` 两个目录——体系相关的会话归这里。
- **不建运维群**：运维是「阿衡 → 我 → 老板」单线，有 a2a + 看板就够；群多了反而多一个要去看的地方。业务群（工程/小说/出海/交付审）照旧。
