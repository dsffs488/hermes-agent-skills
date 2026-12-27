---
name: dev-workflow
description: "开发工作流：写方案/验证 spike/系统化调试/MCP 构建/桌面 DOM 自动化。触发：写实施计划、做技术验证、排查难复现的 bug、搭 MCP server、桌面 DOM 自动化。技能沉淀走 skill-forge。"
whenToUse: "要写实施方案、做验证 spike、系统化调试、搭 MCP server 或桌面 DOM 自动化时。"
version: 1.0.0
license: MIT
platforms: [windows]
metadata:
  tags: [dev-workflow]
last_updated: 2026-11-14
category: DSH开发
---


# dev-workflow

> 本伞只保留独有子技能：`mcp-server-building`、`hermes-agent-skill-authoring`、`local-llm-deployment`、`skill-approval-gate`、`skill-absorption-evals`、`superpowers-agile`。`spike` 与 `systematic-debugging` 副本已删，直接用内置 `software-development/spike`、`software-development/systematic-debugging`（内置随升级更新）。

合并伞技能。子技能全文在 references/<名>/SKILL.md，用 read 读取。

## 子技能索引

| 子技能 | 触发 |
|---|---|
| **agent-toolchain** | 跑/改/清理自有脚本前先查它的台账（闸门/记忆/技能/环境四组 + 维护铁律 + 脚本生命周期） |
| **hermes-repair** | Hermes 装坏了：版本不可用、双 Python、环境目录堆积、doctor 报错 |
| plan | 先写 markdown 计划再动手；计划里不执行。→ 本技能 `references/plan/SKILL.md` |
| systematic-debugging | 4-phase root cause debugging. → **用官方 `software-development/systematic-debugging`**（本技能已删副本） |
| mcp-server-building | Use when building custom MCP servers. MCP SDK v2 only. |
| hermes-agent-skill-authoring | 写/改 SKILL.md 的 frontmatter 与结构规范（目录名沿用旧名，内容通用）。 |
| references/superpowers-agile.md | Superpowers 方法论蒸馏（obra/superpowers MIT）：完工前五步验证门/并行派工一域一代理+读并行写串行/计划写给没看过仓库的人。凡立计划、派子代理、声称完成时先对照。 |
| references/skill-approval-gate.md | 技能写审批门 GM 自审 SOP（skills.write_approval 开启后所有技能写先进 pending，审批五查再 approve）。凡处理 Staged for approval 提示或收工清队列时先读。 |
| references/skill-absorption-evals.md | 开源技能库吸收（2026-10-15 老板令）：回归用例 evals 三段式 + 版本/溯源字段 + 调用自检 Red Flags，含 12 GitHub + 11 Gitee 候选与出处 URL。改技能、建新技能、补回归门前先读。 |

---

## 原 `llm-dev-ops`（2026-11-20 并入）

> 本地 LLM 部署与评测属于开发工作流的一支（老板 2026-11-20 令合并）

### 原文

合并伞技能。子技能全文在 references/<名>/SKILL.md，用 read 读取。

## 子技能索引

| 子技能 | 触发 |
|---|---|
| local-llm-deployment | 部署本地大模型（Ollama+GGUF）：显存匹配、国内网络下载、模型导入、接入Hermes profile。 |
| serving-llms-vllm | vLLM: high-throughput LLM serving, OpenAI API, quantization. |
| evaluating-llms-harness | lm-eval-harness: benchmark LLMs (MMLU, GSM8K, etc.). |
| python-debugpy | Debug Python: pdb REPL + debugpy remote (DAP). |
| quant-trading-system | A股量化交易系统：数据获取(akshare)、指标计算、回测引擎、交易规则验证。触发：量化/回测/选股/交易系统。 |
