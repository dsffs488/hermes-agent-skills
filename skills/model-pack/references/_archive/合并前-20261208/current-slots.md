# 现行档位全表

> ⚠️ **2026-12-07 晚更新**：档位与派单已按分项证据重排，**以 `SKILL.md` 0.1/0.2 和 `references/dimension-evidence-20261207.md` 为准**。本页保留作历史与排障；其中“L2 不是通用升档 / 终审 M4 / 英文 1017”等旧结论已作废。

> 从 SKILL.md 下沉（2026-12-07），原文未改。

## 0.1 现行五档（已落地，表头逐个实跑通过）

> **实现方式：用 provider 表头当档位名**（2026-12-03 定稿）。每个档位是独立的 `providers."Lx 用途"` 段，slug 就是选择器里显示的字，下面只挂 1 个模型。
> ❌ **已废弃，并列为永久禁令**：本地路由代理（`model_pack_router.py` + `127.0.0.1:8787`）。判据只有一条——**这个进程挂了，正常对话还能不能发出去？不能，就是不可接受的单点**。今后任何“把模型请求绕经本机常驻服务”的档位方案一律否决：档位必须由 provider 段 + base_url 直接表达，**不新增进程、不新增端口、不新增启动顺序依赖**。老板明确否过这种做法（“他一挂连正常使用都不行了”），别再提第三次。
> 选择器**可见集** = `ui-preferences.json` 的 `hermes.desktop.visible-models`，只放这 5 条（L0/L1/L2/L3/L3b）；`custom`/`qiniu` 保留但不显示（老会话兼容）。
> ⚠️ **改这个文件经常白改**：桌面 app 真正读的是 Electron localStorage（`data/desktop-user-data/Local Storage/leveldb/*.ldb`，UTF-16LE），`ui-preferences.json` 只是镜像。而且**按钮上显示 slug 还是模型名取决于 `model.provider` 绑哪个段**——绑 `custom` 就显示「DeepSeek V4.1 Flash 1017」，绑 `L1 日常主力` 才显示档位名。老板报「L0-L3 全看不到」时先查 `model.provider`，不是档位丢了。完整排障顺序见 `技能/autonomous-ai-agents/hermes-agent/references/model-selection-ui.md`。

> **价格唯一源 = `prices.json`（每次用前重抓；快照与算例见 `references/cost-per-point.md`）**。下面表只是速览，任何数字冲突以 `prices.json` 为准；刷新跑 `python scripts/fetch_prices.py`。价格日波动大，**表头不带日期就等于在骗自己**。

| 表头（provider slug） | 模型 | 平台 | AA 分 | 单次¥(20K+8K) | 用途 |
|---|---|---|---|---|---|
| `L0 免费` | `teleai/xing4.1-preview:free` | **tokenplus** | 星火 4.1 预览（reasoning） | **0** | 短任务 1.3 秒；**长输入 + 短输出能干活**（实测读 6.5KB 文档写 3 句总结、2 次调用 13 秒，含准确报出字节数）；**长输出/多条目结构化输出会退化成推理**（整章英文审校只吐 “Let me look…”，写 2000 词正文也失败）。2026-12-06 从七牛切来；**L0 槽现有 3 款**：`:free`（限时）/ `xing4.1-preview`（0）/ `xing4.0-29b-a4b`（长期零价、无 free 标注）。经理/子代理临时轻活可切 L0；交付仍须验 |
| `L1 日常主力` | `deepseek/deepseek-v4.1-flash-1017` | tokenplus | **32** | **0.033** | 主力：主会话/经理/子代理默认（1M / 读图 / 有缓存价；Vals 59.66） |
| `L2 读图长文` | `qwen/qwen4-max` | tokenplus | **43** | **0.207**（6.3×） | **不是通用升档**：1M 上下文 + 视频，读整套图纸/长合同 |
| `L3 定生死` | `minimax/m4` | tokenplus | **47** | **0.260** | 硬活/定生死先上 M4（与 L3b 同模型、按用途分档）；判不了才手动 Kimi/opus |
| `L3b 最强复核` | `minimax/m4` | tokenplus | **47** | **0.260**（缓存 0.166，7.9×） | **终审默认**：只审不写；1M、图/视频输入，实测可调 |

> ⚠️ **七牛账户 2026-12-07 因账单状态停用**（403 `account_billing_suspended`）：`gpt-6.2-sol` / `opus` / `haiku` 暂不可用。应急暂用 `minimax/m4`，英文暂用 L1 1017；充值恢复后切回。

**L2/L3/L3b 是应急档**：选中后**不是只答这一问**，而是这个会话之后每一轮都按 6–100 倍重发全量上下文。铁律：**应急档用完立刻切回 L1**；连续两轮还在用强档，先怀疑忘了切。

\* 按 20K 输入 + 8K 输出、我方采购价折算，不是 AA 官网的 `$/任务`（那个用各家官方价，与我们实付差 6.7 倍）。

### 0.1.1 性价比判据与 12-07 新模型（选型只看这个）

- **判据＝每 1 分 AA 的实付价**（单次价 ÷ AA 分）。同分优先便宜平台；跨档才谈能力。**不比国籍**：国外模型贵得不合理就不用，不是禁用；国内够用时默认国内。
- **12-07 tokenplus 实价**（元/百万 token，输入/输出/缓存）：M4 `5/20/0.3`、Qwen4 Max `4.7/14.1/0.235`、Kimi K3.1 Pro `8.19/42.84/0.819`、1017 `0.64/2.56/0.0128`、GLM-5.4 `6.8/23.8/1.7`。完整表与算例 → `references/cost-per-point.md`。
- **终审选 M4**：AA47、20K+8K 约 ¥0.26（缓存 0.166）、1M、图/视频输入；同分的 Kimi 贵一倍，sol 57 分贵 3 倍，opus 59 分贵 6 倍。**M4 是当前性价比拐点**。
- **opus 不设默认档**：只手动偶尔体验；误触一次 1.66 元。Kimi 仅当 M4 判不了时手动切。
- **Qwen3.8 Max 分数打架**（34 与 56 两个版本口径），**不入档**；要用先拿 3 份真实稿 A/B。
- **价格日波动**：1017 在 12-04 是 0.32/1.28，12-07 已到 0.64/2.56（两天翻倍）。**任何报价/选型前先重抓** `prices.json`，旧表只能当量级参考。
- **`/v1/models` 只是候选池**：命中不等于可调。新模型必须真跑一次（`minimax/m4` 实测 203 in/2 out、缓存命中 192，可用）；探测用 L1 key 直连 `api.tokenplus.cn/v1/models`，再发一条最小 chat 请求。

64. **档位默认（2026-12-07 定，覆盖 12-06 的免费档切换）**：主 profile、4 个经理、`delegation.model` **全部默认 L1**（deepseek-v4.1-flash-1017），**不再钉在 L0 免费档**。L0 只允许 `ask.py -t free` 的临时短活（≤800 词、单条目、无长上下文）。
   **为什么**：主会话每轮重发全量上下文，L0 是 reasoning 模型，长输入/长输出会把预算烧在思考上、正文退化（整章审校只吐“Let me look…”，写 2000 词正文也失败）。免费档省下的钱，全赔在返工里。

- **为什么 L2 不当"通用升档"**：它只比 L1 强 11 分却贵 12 倍；真正值得跳的是 L3（强 25 分）。L2 的价值在**能力维度**（1M 上下文 + 视频输入），不在分数。
- **AA 分取自 artificialanalysis.ai 官方页面**（Index v5.0.2，2026-12 核）：DeepSeek 32（高配 29 / 非推理 19）、Qwen4 Max 43、GPT-6.2 Sol 57、Claude Opus 5.5 59、Kimi K3.1 Pro 47。
- **备用位（不上选择器，故障或能力不足时手动切）**：L1→`anthropic/claude-haiku-5.5`（AA 37）；L2→`moonshot-ai/kimi-k3.1-pro`（AA 47）；L3b→`moonshot-ai/kimi-k3.1-pro`（同分但贵 2 倍）；L3→`anthropic/claude-opus-5.5`（AA 59，**只手动偶尔体验，不设默认档**）。
- **⛔ 禁用**（AA 低于 L1 或价格失控）：`openai/gpt-5.6-luna`（**AA 23.8，比 L1 还弱**）、`deepseek-v4-pro`/`-0813`（23）、`glm-5.3-flash`（28）、`gpt-5.4-pro`、`gemini-4-argon`（实测 71s）；`xiaomi/mimo-v2.6-pro`（AA 30、价 3 倍主力）同删。
- **换模型（模型包更新时做一次，约 1 分钟）**：
  ```bash
  hermes config set 'providers.L3 定生死.models' '["新模型ID"]'
  # 再把 "L3 定生死::新模型ID" 写进 ui-preferences 的 visible-models
  ```
- **切换**：下拉选表头即可；CLI `hermes -z "问题" --provider "L3 定生死" -m "minimax/m4"`（**少了 `--provider` 会发给默认 provider，报 404 model not found**；旧示例里的 `openai/gpt-6.2-sol` 已随七牛 403 停用，照抄必 404）。
- **表头改名**只能改 slug 本身：`label` / `display_name` / `title` 三个字段 Hermes 全部忽略（实测）。slug 可带空格与中文。

