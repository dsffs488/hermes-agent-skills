---
name: hardware-buy
description: "Use when 买电脑/设备选型或装本地AI工具：GPU红线、镜像源、venv隔离。"
whenToUse: "买电脑/选设备、装本地 AI 工具、配镜像源与 venv 时。"
version: 1.0.0
license: MIT
platforms: [windows]
metadata:
  hermes:
    tags: [hardware-selection, local-ai-tooling, deployment]
last_updated: 2026-11-14
category: DSH开发
---

# hardware-buy — 本机算力：选型 → 部署

同一台机器的前后两段：**A 买/升级设备的选型建议** 与 **B 装/首跑本地 AI 工具**（GPU 红线、环境隔离两条主线贯穿两段）。跨域通用规程；各工具的领域用法见各自域技能（media-gen / social-posting）。

## When to Use

- 用户问买什么电脑/设备/升级什么配置（MacBook、GPU、内存、外设）→ A 节。
- 要装/首跑任何本地 AI 工具（venv、镜像源、模型下载、中文路径、显存红线）→ B 节。


## 模型本地化（三条的全文 → `references/模型本地化.md`）

- 模型落工具自带 `models\` 目录、加载时传路径；torch hub 类权重落 `~\.cache\torch\hub\checkpoints\`；装完在报告里写清「模型文件 + 字节数 + 落点」，下次首跑零下载。

## Windows git-bash 环境坑（四条的全文 → `references/windows-git-bash-pitfalls.md`）

- 原生 exe 路径一律 `D:/...` 正斜杠；中文路径经 `python -X utf8` 桥接、别在 bash 引号里塞中文；脚本 print 禁 emoji（gbk 崩）；下载/训练/批处理必须 background + 轮询（terminal 420s / execute_code 300s）。

## 现役部署状态

- 不在此维护台账（会过时）：工具位置 / 首启命令 / 已知坑以哪份文件为准、首跑报告落哪 → `references/部署台账位置.md`

## 参考

- 国行 Apple 官网实时报价抓取（页内 JSON 解析 + 参考价量级）：`references/price-scraping.md`。

> A. 设备选型·B. 本地 AI 工具部署与首跑 → `references/设备选型与部署首跑.md`
