---
user-invocable: true
name: quant-trading-system
description: "A股量化交易系统：数据获取(akshare)、指标计算、回测引擎、交易规则验证。触发：量化/回测/选股/交易系统。"
whenToUse: "要做 A 股量化、akshare 取数、指标回测或选股交易系统验证时用。"
category: operations
triggers:
  - 搭建/继续量化交易系统
  - A股数据获取、回测、选股筛选
  - 验证交易规则（买入/卖出/仓位）
---

# A股量化交易系统

把用户的「个人交易系统构建指南」规则代码化，用真实历史数据回测验证。脚本原在 `$WORK_DIR\量化交易（示例文件已在 2026-11 清理中移除，仅示格式）\`（该目录已不在盘上，用前先确认实际位置，别按老路径找）。

## 数据源（关键坑，先读这条）

- **东方财富 push2his K线接口会封IP**：`https://push2his.eastmoney.com/api/qt/stock/kline/get` 单次 curl 可通，但短时间多次请求返回空、Python urllib 直连被拒（RemoteDisconnected）。全市场扫描必然触发，别用它。
- **用 akshare 新浪源**（稳定，多源容错）：
  - 指数：`ak.stock_zh_index_daily(symbol="sh000001")`（sh=沪/sz=深，如 sh000300 沪深300）
  - 个股：`ak.stock_zh_a_daily(symbol="sh600519", adjust="qfq")`（前复权）
  - ⚠️ akshare 返回的 `date` 列是 `datetime.date`，和字符串 `beg`/`end` 比较前先 `df["date"] = df["date"].astype(str)`
- 依赖：`pip install akshare`（1.18.x，含 pandas/numpy）

## 核心脚本

> ⚠️ **2026-12-12 核实：下表 3 个文件本机都不存在**（`技能/dev-workflow/references/quant-trading-system/` 下只有本 SKILL.md，全盘也搜不到 `quant_core.py` / `backtest_regime.py`）。**本技能当前是设计稿，不是可执行能力。** 要用先按下面的「指标与回测」口径现写，或先问老板脚本是否在别处。

| 文件 | 作用 |
|------|------|
| quant_core.py | 数据获取 + 技术指标(MA) + 大盘环境判断 + 单股MA20回测 |
| backtest_regime.py | 大盘环境过滤对比：无过滤 vs「可操作区才建仓」 |
| README.md | 用法 + 回测结果记录 |

用法：`python quant_core.py [--code 600519]` / `python backtest_regime.py [代码] [起始日期]`

## 指标与回测（numpy 手写，无需 pandas 指标库）

- MA：`np.convolve(arr, np.ones(n)/n, mode="valid")`，前面补 NaN
- 大盘环境分级（用户规则）：收盘≥MA20 且 MA20 向上=可操作区；站上但走平/跌破但向上=谨慎区；跌破且向下=休息区
- 回测逻辑：收盘站上 MA20 且 MA20 向上买入，跌破 MA20 或止损-10% 卖出

## 已验证结论（2026-08-13 回测，2022至今约3.5年）

策略「可操作区才建仓」经真实数据验证**有效**：

| 标的 | 无过滤 | 可操作区过滤 |
|------|--------|-------------|
| 沪深300 | +4.0% | +12.3% |
| 宁德时代 | +38.4% | +50.3% |
| 比亚迪 | -22.9% | -13.5%（少亏） |

- 单 MA20 趋势策略胜率低(20-35%)，靠"小亏大赚"吃趋势；震荡市频繁假突破
- 大盘过滤在震荡/下跌股显著少亏、多数股提升收益；超级牛股上会"少赚"（风险收益权衡，非bug）
- 关键：**选股标准比择时更重要**——下跌趋势股怎么过滤都亏

## 重要边界

用户的交易指南明确：「本金未到位（手头655元），系统待启用，启用条件=账户资金达2万元」。量化系统是**规则储备 + 验证工具**，不是实盘交易指令，不要擅自下实盘单。
