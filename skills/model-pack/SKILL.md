---
name: model-pack
description: "模型包：档位真值、换档一条命令、查价、硬规则；细则在 references。"
whenToUse: "选模型 / 查该派谁 / 切档 / 算价格 / 确认现在跑什么模型时。"
category: DSH开发
version: 10.0.0
license: MIT
platforms: [windows]
last_updated: 2026-12-27
---

# model-pack · 一个真值 + 一条命令

> 2026-12-27 事故复盘：换档曾要同步 10 处副本 + 3 个检查器，折腾 2 小时。现收敛为「改 config.yaml 一处 + 跑换档.py 一条命令」。**任何文档、脚本、profile 都不得再抄模型 id。**

## 1. 真值在哪

- **档位唯一定义** = `$HERMES_DATA\config.yaml` 的 `providers.<slug>`：`model`＝现行首选、`models`＝备选池（首选必须在池内且居首）、`base_url`＝端点。现读用 `py $SKILLS\model-pack\scripts\换档.py --list`，不凭记忆列 id。
- `model.default` 必须等于 `providers.l1-主力.model`（`model.provider: custom:l1-主力`）。主平台＝TokenPlus（`https://api.tokenplus.cn/v1`，国内直连不走代理）；`moat-剩余` / `claude-形状` 为非主平台剩余算力段，`千问MaaS` 为 retired 专档（别删）。
- 6 份工位 `$HERMES_DATA\profiles\*\config.yaml` 的同名段由 `换档.py` 同步，不手工改。
- 段名一律不得含空格（2026-12-27 事故根因：空格分隔切档串解析失败）。

## 2. 换档

先 `--dry` 看 diff，再实跑；全程只改一处、只跑一条命令：

```
py $SKILLS\model-pack\scripts\换档.py --list
py $SKILLS\model-pack\scripts\换档.py l1-主力 deepseek/deepseek-v4.1-flash-1214 --dry
py $SKILLS\model-pack\scripts\换档.py l1-主力 deepseek/deepseek-v4.1-flash-1214
```

`换档.py` 自动：①备份 `config.yaml` 到 `Hermes\data\_备份\`；②改主 config `providers.<slug>.model` 并把该 id 放回 `models` 池首位；③同步 `model.default`（若该段是默认段）；④同步 6 份 profile 同名段的 `model`/`models`；⑤自检（首选在池内、段名无空格、`model.default` 命中某段）；⑥打印改前→改后摘要。`--dry` 只打印不落盘。

**`--dry` 的 diff 同时是漂移检测器**：diff 里出现「本以为已经一致」的 profile/字段，说明那几份早就漂了（手改过、或上次换档漏同步），不是噪音——当次一并修正，汇报里写「发现 X 份漂移已修」。所以 `--dry` 不能省，也不能只看目标文件对不对。

## 3. 查价

- `prices.json` 是唯一价源（文件头带 `updated`，报价格必带日期），由 `py $SKILLS\model-pack\scripts\抓TP价目.py [--write]` 生成——**不手写价格，不把单价/倍率抄进文档**，一律写指针「价见 `prices.json`」。
- 要倍率现算 `py $SKILLS\model-pack\scripts\check_pack.py --ratios`。

## 4. 三条硬规则

1. **成本第一**：价格第一、质量第二、时间第三；同分取最便宜，绝不用贵档干便宜活（算术走 Python、有模板的活走便宜档）。
2. **便宜档实际失败过才升档**：不靠预判「这活难」，升档前必答「便宜档做错这个，代价多大」。
3. **主平台 TokenPlus**：主链与辅助链路都走 TokenPlus；`moat-剩余` 只烧完剩余算力、非主平台、不进主链。

**细则指针（文件名＋一句话，按需读，不复制 id）：**

- `references/slots-and-config.md` — 档位沿革、config 结构、切档排障与选择器机制。
- `references/decision-and-budget.md` — 升档判据、失败分级与预算闸。
- `references/selection-and-pricing.md` — 选型四问、分项证据与性价比算法。
- `references/platform-and-recipes.md` — 取价链路、调用配方与失败码。
- `references/routing-and-channels.md` — 四条通道与 codebuddy 调用式。
- `references/catalog.md` — 价目台账指针（价真值 `prices.json`）。
- `references/decision-notes.md` — 定档论证与历史裁决。
- `references/selector-and-prices.md` — 选择器显示口径与 MOAT 历史价口径。
- `references/workstations-and-delegation.md` — 工位基底、必派清单与交付三件套。
- `references/qianwen-maas.md` — 千问 MaaS 专档与媒体流水线。
- `references/rules-in-practice.md` — extra_body / `custom:` provider / 区域封锁细则。
- `references/铁律详解.md` — 铁律逐条详解与长例（含历史段）。
- `references/质量分-多榜交叉-20261220.md` — 多榜交叉评分法与站点风评。
- `references/changelog.md` — 版本变更与历史沿革。
