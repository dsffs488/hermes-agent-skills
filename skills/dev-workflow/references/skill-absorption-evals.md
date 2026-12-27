# 开源吸收：技能版本/回归门/调用契约（2026-10-15 老板令）

**老板原话**：“除了 github，码云还有很多社区都有开源的技能可以学习吸收 …… 你所有的技能都可以学习优化”。

## 侦察结论（本机差距三处）
机制层（渐进式披露、T1–T3 分级、curator、write_approval）**不落后**；真正的差距是：
1. **技能无版本 / 无上游溯源字段** —— 搬运技能无法查上游，也无法做版本比对基线。
2. **技能无回归门（没有 evals）** —— 改技能只看“写没写成”，不看“改坏了没有”。
3. **技能发现缺强制调用契约** —— 索引写了，但没写“不调用时的自检”。

## 三条落地（已采纳，写入本技能）

### 1. 回归用例 evals（三段式）—— 已落地范式
- 结构（借 `iflytek/skillhub` `builtin-skills/evals.json`）：`{slug, version, updated, source, cases:[{id, prompt, acceptance[], forbidden[]}]}`。
- **位置**：`references/evals/<技能名>.json`。⚠️ skill_manage 的 `write` 只认 `assets/references/scripts/templates` 四个顶目录，写 `evals/` 会**整批 abort**。
- 跑法：改完技能自问——acceptance 每条都命中了吗？forbidden 有命中吗？**有命中即不许进 T1/默认档**（人工准入 + 回归门）。
- 已落地：`model-pack/references/evals/model-pack.json`（4 例：生图默认档 / 文本选型算分 / 取价复算 / 专用位子优先）。新增 T1 技能时按此补。

### 2. 版本 + 上游溯源字段（frontmatter 可选三字段）
- `version:` / `updated: YYYY-MM-DD` / `source: {repo, commit, path}`（自研写 `source: local`）。
- 借 `skillhub/builtin-skills/catalog.json` 的 `skills[].slug|version|license|upstream{}`。

### 3. 调用自检段（Red Flags + 宣告格式）
- 借 `obra/superpowers` 的 `using-superpowers`：正文放 3–5 条 Red Flags（“这次先不读技能”的借口 → 现实反驳）+ 要求显式宣告「Using <skill> to <purpose>」。

## 出处（带 URL，均 2026-10-15 实测）
- `iflytek/skillhub`（5,215★ Apache-2.0）https://github.com/iflytek/skillhub —— `builtin-skills/{catalog.json, evals.json}` + scanner/cli/server。
- `obra/superpowers`（299,257★ MIT）https://github.com/obra/superpowers —— 多 harness 插件清单 + Red Flags 表。
- `microsoft/skills`（3,116★ MIT）—— 175 技能 + `tests/` + `hooks/` 工程化布局。
- `t1yOS/t1y-skills`（Gitee 1★）—— 自带 `evals/` 的小体量正面样本（自称有/无技能通过率 100% vs 93%）。
- `jiojio688/skill-tracker`（Gitee）—— 扫会话日志做技能调用热度/重复治理（对应本机 T1/T2 升降级）。
- `oschina/gitee-cli`（Gitee 48★ MIT）—— 技能正文骨架「前置检查→执行步骤→判断逻辑→示例→错误处理」+ 安全约定。
- 全量 12 GitHub + 11 Gitee 候选与未取得项：`$WORK_DIR\工作记忆\_技能整备\开源技能库侦察-20261015.md`。

## 未做（缺口，待派工）
- `_catalog.json` 统一索引（脚本从各 SKILL.md 汇总）尚未生成。
- T1 高频技能的 evals 只覆盖 `model-pack` 一个；工程报价/结算、小说流水线、Obsidian 笔记待补。
- 技能调用热度台账 `_stats.json` 未开（可从 session 日志汇总，喂 curator 做升降级）。
