---
name: charter-gate
description: "项目章程：立项边界/验收口径/预算/停机线，active 才能拆卡。"
whenToUse: "要开一个新项目 / 判断该不该立项 / 写验收口径与预算 / 查项目边界时。"
category: DSH开发
version: 1.0.0
license: MIT
platforms: [windows]
last_updated: 2026-12-10
author: 总经理
metadata:
  hermes:
    tags: [项目管理, 章程, 验收, 预算]
    related_skills: [team-protocol, station-roster, kanban-bus, model-pack]
---

# 项目章程 v1（2026-12-10）

## When to Use

- 要开一个**跨工位、多张卡、有预算**的项目
- 拆卡前发现“这单活到底要做到什么程度”说不清
- 老板问“这个项目的边界/验收/预算是什么”

> 本技能管「**项目的边界与契约**」。谁接活看 `station-roster`，多工位怎么协同看 `team-protocol`，卡的机制看 `kanban-bus`。

## 一、该不该立项（三条全中才立）

1. 预计 **≥3 张卡**（1 张卡的活不立章程，与「1 步不建卡」同口径）
2. **跨 ≥2 个工位**
3. 有**可量化验收**（数字或命令，不是「做好了」）

反例：「算 9 个 1+1」不立项——一个 worker 一次干完，只能拆出的就是 1 张卡。

## 二、必填字段（最小 5 个）

| 字段 | 作用 | 例子 |
|---|---|---|
| `charter_id` | 挂接键，启 `CHARTER-<域>-<序号>` | `CHARTER-ops-002` |
| `lead_manager` | 牵头经理（决定权限与验收归属） | `aheng` |
| `out_of_scope` | **不做什么**（最容易被忽略、又最有用） | 「不改本体源码」 |
| `acceptance` | 可机检的验收三元组 `{metric, op, value}` | `真孤儿 == 0` |
| `budget.token_cap` | token 上限（没数字就写 `null`，写 null 也要显式声明） | `6000000` |

完整字段见模板 `templates/charter.yaml`（本目录下，可直接复制改）与现存的 `工作区\_数据\项目章程\CHARTER-ops-002.yaml`。

## 三、什么时候写：立项即写，active 才能拆卡

- `draft` → `active` 后才允许拆第一张卡；**active 是拆卡的硬前置**
- **卡跑完不补写**：事后写 = 写总结，边界和预算就失去约束（历史卡 `charter=null` 标 legacy 不追溯）
- 改口径：新 `version`，不原地改 active 章程（防秋后改验收线）

## 四、怎么和卡挂接（关键：不用 `--project`）

**卡 body 第一行写 `章程：CHARTER-ops-002`。**

为什么不用 `--project`：源码/help 都确认它会把卡安到「项目主仓下的 git worktree + 确定性分支」（`hermes kanban create --help`：「Anchors the task's worktree under the project's primary repo with a deterministic branch」），我们不是 git 项目，用了会出怪结构。也不用 `tenant`（会被环境变量覆盖）。

## 五、存放与台账的关系：分开

- 章程：`工作区\_数据\项目章程\<charter_id>.yaml`，一项目一文件，**签后冻结**
- 台账：`工作区\_数据\协同台账.json`，运行时状态（cards/status/lessons），**频繁变**
- 两者用 `charter_id` 关联：台账的 `charter` 字段填 charter_id

## 六、机检（接 `协同门禁.py`）

已落地的是 C6/C7/C9，**每个都用反例实测过**：写一个不存在的 `charter_id` → `C7 P0`；给坏章程的 `acceptance` 少一个 `op` → `C9 P0`。C8/C10 还没实现（卡数预算与超期未交付），写新脚本时补。

| 代号 | 规则 | 级别 | 现状 |
|---|---|---|---|
| C6 | 卡 body 首行没有 `章程：CHARTER-` → 提示（历史卡不追） | P1 | 已实现 |
| C7 | 引用的 charter 文件不存在或 `status!=active` → 卡不许建 | P0 | 已实现 |
| C8 | 项目卡数 > `budget.card_cap` → 报警；> `alert_at` 先警告 | P1 / WARN | 未实现 |
| C9 | `acceptance` 缺 `{metric,op,value}` 任一项 | P0 | 已实现 |
| C10 | 过了 `period.end` 且 `status=active` 且 deliverables 未齐 → 停，不许自动 close | P0 | 未实现 |

**反例测试卡要能清掉**：卡在非 default 板时先 `hermes kanban boards switch <slug>` 再 `hermes kanban archive <id>`，完事切回 `default`；门禁脚本必须 `WHERE status != 'archived'`，否则归档掉的测试卡会永远报 P0（自己踩过，归到锁/章程的 P0 里最难查）。

## 七、踩坑

1. **事后补章程 = 写总结**：12-10 技能库那个项目就是跑完才想起补，边界和预算已经拦不住任何东西。立项就写。
2. **out_of_scope 比 objective 重要**：没写「不做什么」的项目会无限膨胀（今天一下午从「审查结构」走到「设计协同协议」就是这个原因）。
3. **验收必须可机检**：「提升协同效率」不是验收，「协同门禁 P0=0」才是。
