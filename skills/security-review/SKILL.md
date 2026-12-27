---
name: security-review
description: "按信任边界做安全审计：找真漏洞、给源证据与复现、给最小修复；默认只给指导不自动全审。审代码、权限或密钥暴露时用。"
whenToUse: "要按信任边界查真漏洞、要源证据与最小修复时。"
last_updated: 2026-11-06
version: 1.0.0
category: 系统运维
---

# Security Audit

> **什么时候用**：审代码 / 审权限 / 查密钥暴露
> **用前查**：先划信任边界：谁能碰到什么
> **做完验**：每个漏洞有源证据 + 复现步骤 + 最小修复

Find vulnerabilities that violate a real trust boundary, then give owners the source evidence, safe reproduction, priority, and smallest effective fix. This is a defensive, source-first workflow. A candidate without a concrete affected principal, resource, or security outcome is not a confirmed finding.

> **插件互补（2026-11-27 整合）**：本机这套＝**单点复审**（guidance/full 双模式、6 阶段、source-first 只读、默认不改目标源码）。已装的 `hermes-security` 插件 7 件套＝**全量审计生命周期**：`threat-model`（画边界）→ `define-security-policy`（仓库策略）→ `security-review`（全量审计，Deep mode、部署产物/私网暴露、分步编排+delegation fallback）→ `validate-finding`（独立核实漏洞）→ `fix-finding`（显式授权才改）→ `verify-fix`（修复后闭合验证）→ `security-diff-review`（变更集归因 introduced/inherited）。**要全量审计/渗透/漏洞闭环，用插件 7 件套；要快速单点复审，用本机这套。** 两者不互相替换。**2026-11-27 已吸收**：插件 Deep mode 的「部署产物与私网暴露」方法论已并入本机（见下方小节），但插件的多轮 deep-pass 编排与 sealed scan 状态机本机没有，仍走插件。

## 三步（默认 guidance 模式；别自动全跑六阶段、别自动建目录写报告）

1. **划边界**：low-trust 主体是谁、从哪进、本该由哪道控制挡住、越界后受害的主体/资源是什么——这四件缺一件就不是 finding，是建议。
2. **取源证据（只读）**：静态分析定源路径；**只有**在 OS 级沙箱（无外网、空环境、目标只读、cgroup 限额）齐备时才跑最小复现——函数 harness / 已有单测 / 小 fixture / 隔离 loopback 客户端，**到最小越界结果就停**。不碰线上端点、共享基础设施、他人数据；沙箱四件套缺一项就报 `needs_validation` 并给安全验证计划。
3. **给最小修复**：说清代码必须保的那条不变量＋最后可信决策点上的最小改动＋回归测试。审计只描述修复，**不改目标源码**（除非显式授权）。

> 执行安全与沙箱四件套、六阶段全量流程的三处口径 → `references/执行模式-术语-沙箱.md`｜`references/全量审计六阶段.md`


## 模式选择（一句话）

只回答安全问题 / 单点复核 = guidance，直接答；用户明说「全量审计 / 渗透 / 端到端复审 / 要报告文件」= full audit，走六阶段并写产物。拿不准就先问一个问题再动手。

> 判据：可信度 ≠ 严重度（硬锚）→ `references/核心原则.md`
