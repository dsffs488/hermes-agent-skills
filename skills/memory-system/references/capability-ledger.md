# 能力台账（技能/插件/脚本的分类中文说明）

> 老板反复要求「记忆中分类说明插件/技能，不然多了不知道干嘛」「中文说明，英文看得累」。
> 这条机制的 DB 思路来自「把记忆搬进 SQLite」这一通用做法；本机 `记忆库.db` 本就是**主存储**（md 是快照），
> 所以正确做法是**在现有主库加一张表**，不是新建派生库、也不是另写一份 md 清单。

## 什么时候建

用户装了插件/建了技能/攒了脚本，开始问「这东西干嘛的」「哪个管 X」「是不是有现成的别重造」时。
判据：能力数量多到记不住，且散在技能库 / 插件列表 / 脚本清单三处 → 需要一张统一可查的表。

## 表结构（加在 `记忆库.db`，不动 fact/know/tag/decision）

```sql
CREATE TABLE capability (
  id TEXT PRIMARY KEY, kind TEXT, category TEXT,
  purpose_zh TEXT, when_to_use TEXT, source TEXT, status TEXT,
  descr_raw TEXT, installed_at TEXT,
  access_count INTEGER DEFAULT 0, last_used TEXT, related_fact INTEGER, notes TEXT
);
-- kind: skill | plugin | script | mcp | tool
-- source: official | verified | community | self | bundled   ← 来源维度
-- status: enabled | disabled | available | archived          ← 生命周期维度，绝不塞来源值
```
**status 与 source 是两个维度，别混**：`status` 只放生命周期状态（能不能用/是否归档），`source` 只放来源等级（官方/社区/自建）。实测踩过：生成脚本里写 `status = x.get('tier','installed')`，把 `official`/`community`/`verified`/`installed` 这些**来源值**灌进 status，一张表里 status 同时出现 7 种值、无法据此判断死活。**修法分两步**：① 改生成脚本源头（`tier` 写进 source、`status='available'` 写死），否则重跑又污染；② 规范化存量（`UPDATE capability SET status='available' WHERE status IN (来源值...)`，source 列本就填对、别动）。只清数据不改脚本＝治标不治本。
FTS5 虚拟表 `capability_fts(id, purpose_zh, when_to_use)` 供中文检索；建表脚本走 `工作区\scripts\索引\建能力台账.py`（幂等，`INSERT OR IGNORE`）。

## 录入规则（写 purpose_zh / when_to_use 时）

- **purpose_zh 一句话中文，≤40 字**，说清「干嘛的」；不要机翻堆英文缩写。
- **when_to_use 一句话中文，≤30 字**，说清「什么时候用它」。
- **category 用封闭集合**，不许自创：记忆/派工/安全/知识库/模型路由/监控/办公/工程/小说/出海/系统/脚本/网络/其他。
- 不确定用途写 `待确认：<原文摘要>`，**不许编**。
- **装新插件后要补录它的技能**：骨架脚本只跑过一次，之后装的插件技能不在台账。遍历 `data/plugins/<插件名>/` 下所有 `SKILL.md`，id 用限定名 `<插件名>:<技能名>`（如 `hermes-security:security-review`），避免和本机同名技能撞主键；category/purpose_zh 当场补中文，别留 `待分类`。补完 `记忆检索.py --cap <中文词>` 抽测一条确认 FTS 命中（`--cap` 是 v1 脚本专有功能，v2 `记忆.py` 未迁移）。
- 英文 `descr_raw` 只作对照保留，不删——用户看中文，但原文可用于复核。
- **批量录入派经理**（`delegate_task`），我抽检 10 条再落库；录入 JSON 放 `_tmp\capability-中文补全.json`，回读校验条数与 kind 分布。这是典型的「机械但量大」活，别自己逐条写。

## 检索入口

- `记忆检索.py --cap <词>` 查 capability 表（v1 脚本专有，v2 `记忆.py` 不含此功能）：FTS5 优先、失败退回 LIKE（purpose_zh/descr_raw/id/when_to_use）。
- 骨架灌完后 purpose_zh 为空时，`--cap` 仍要能用（LIKE 兜底显示 descr_raw）——别等中文补齐才接检索。

## 三层治理（把沉睡字段用起来）

1. **分类**：category + `--cap` 一条命令出中文说明。
2. **热度**：用能力时 `access_count+1`、更 `last_used`；30 天未用的进 `资产自检.py` 死资产名单——「装了不用」自动暴露，不用老板点。
   - **用量信号从 `state.db` 反推**（`工作区\scripts\索引\能力台账用量反推.py`）：`messages` 表里 `tool_name='skill_view'` 的行，从 `content` 字段正则抽 `"name":"xxx"` 得技能名，累加次数 + 取最新 `timestamp` 作 `last_used`；`skill_manage` 的 memory 操作单独记到 memory 技能。只读 state.db、只改 capability 两个计数字段。⚠ 这只覆盖**显式 skill_view**，靠触发词自动加载的技能不在内——计数 0 不等于没用，别据此停用技能。
   - **`资产自检.py` 第四节读 capability 台账**（按 kind/category 分组出中文说明+状态+用量）；别再读别的平台的 `package.json` 插件清单（那是借来的死代码，装的是谁家的插件都查不到）。
3. **校准**：方案二选一/我推翻自己判断时记 `decision`（含 confidence），`记决策.py --校准` 定期看 auto 档正确率，低于 85% 收紧阈值。

## 坑

- **别新建 DB**：本机 DB 已是主存储、FTS/备份/索引/agent 都指着它；加表成本最低、检索链现成。
- **别 `os.remove(DB)`**：会丢 `ts/importance/superseded_by/access_count/source_session`；建表/重建都走幂等脚本。
- **插件名不要从 `plugins list` 显示文本解析**：表格会把名字截断成 `browser-browse…` 带省略号；从 `data/plugins/<id>` 真实目录名取。
- **加表先备份**：`git diff`/DB 快照留底，`DROP TABLE capability` 可回滚。
- 方案先行：记忆系统重设计属判定类操作，**先出方案让用户拍板，不闷头改**（见 SOUL）。
