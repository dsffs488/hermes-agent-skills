# 指针：模型包价目台账

> ⚠️ **本文件不存任何价格数字。**
>
> | 要什么 | 去哪 |
> |---|---|
> | **实价（唯一真相源）** | `$SKILLS\model-pack\prices.json`（schema 3，带 `updated` 字段） |
> | 现役档位与派工表 | `../SKILL.md` |
> | 各槽位说明 | `slots-and-config.md` |
> | 榜分与证据等级 | `$HERMES_DATA/memories\事实库\模型与价格\leaderboard-ledger.md` |
> | 调用配方 | `platform-and-recipes.md` |
> | 定档论证 | `decision-notes.md` |
> | 全量价目与候选池 | `$HERMES_DATA/memories\事实库\模型与价格\catalog.md` |

## 为什么不在这里写价

1. **分叉**：2026-11-25 实测，两边各存一份，两天就差一行（`llm-dev-ops`/`dev-workflow`）。
2. **过期**：2026-12-03→04 实测，同一模型原价一天回调一半（1017 从 2.0/8.0 → 1.0/4.0）。**任何不带日期的价格表都是错的。**

## 规矩

1. 要价格 → 读 `prices.json`（现行主平台 TokenPlus 实付价，文件头现 `updated: 2026-12-27`）；引用必带 `updated`。
2. 要抓新价 → 跑 `py 技能/model-pack/scripts/抓TP价目.py --write`（真源＝TokenPlus portal `https://www.tokenplus.cn/portal/api/v1/models`，免鉴权、`pageSize`≤20 翻页、取 `pricing.*.actual_amount` 回写 `prices.json`）。`scripts/fetch_prices.py` 只抓 TP 旧快照，不当取价源。历史 MOAT 价目在 `references/moat-prices-<日期>.json` 与 `_备份/model-package-20261227-preTokenPlus/prices.json`（MOAT 主平台期 2026-12-14～12-26 已成历史，现仅 `moat-剩余`/`claude-形状` 段用剩余算力）。
3. **不许在文档正文手写倍率/单价/单次价**，只能写"价见 prices.json"。
4. 引用价格必须连 `updated` 日期一起引用，否则下一个读的人会当成现值。

