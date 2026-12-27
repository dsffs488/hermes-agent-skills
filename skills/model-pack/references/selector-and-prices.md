# selector and prices

> 本文件由 `SKILL.md` 下沉（原 §0.24–§0.24d：选择器显示口径、MOAT 价格真源与峰谷、滚动别名、原始 id）。要在桌面端改选择器显示时读。**⚠ 平台口径声明（2026-12-27）：本文件的 MOAT 价格真源、峰谷、滚动别名、「裸名才可用/日期后缀 400」与 `moat_value.py` 排行均为 2026-12-14～12-26 MOAT 主平台期历史口径**（MOAT 现非主平台，仅 `moat-剩余`/`claude-形状` 两段用剩余算力）。现行主平台＝TokenPlus（`https://api.tokenplus.cn/v1`，国内直连不走代理），价真值见 `prices.json`（`updated: 2026-12-27`），取价跑 `py 技能/model-pack/scripts/抓TP价目.py --write`；现行 L1 用 `deepseek/deepseek-v4.1-flash-1214`（池内备选 `-1017`；2026-12-27 起，见 `changelog.md` v9.0.1）。

## 0.24 模型选择器显示口径（2026-12-14 老板定：原始表头 + 只列会用到的模型）

老板的原话：「不想用这些标识复杂的了，就用原始的表头，然后中显示我会用到的模型，其实用什么基地我都清楚的」。四条落地规则：

1. **分组标题取 `providers.<键>.name`**（`Hermes/src/hermes-agent-main/hermes_cli/providers.py`（`_user_pdef` 第 546 行） `_user_pdef(name, entry.get("name") or name, …)`）。只改显示名就改这个字段，**绝不动键名**——键名牵动 `custom:<键>` 引用、11 工位 config、`slot_map.json`。现配置（2026-12-27 核 config.yaml）：5 档（`l0-轻量`/`l1-主力`/`l1w-写作`/`l2-强判读`/`l3-定生死`）的 `name` 全设为 `TokenPlus`（`moat-剩余`/`claude-形状` 两段 name 为 `MoAT (...)`），千问是 `千问 MaaS`（历史曾为 `Command Code`）。
2. **同 base_url 的多档在 UI 合并成一个显示组**（实测 `list_picker_providers` 返回 slug=第一个档「L0 轻量」（MOAT 历史期为「L0 免费」），models 是 5 档并集）。所以 `visible-models` 的 key 必须写**合并组 slug**，写成 `L1 主力::…` 会静默失效、界面回落到默认可见规则（每 provider 前 50 款）。
3. **不想让某组出现，三把刀按顺序**：① `model_catalog.excluded_providers`（内置 provider 用，如 `nous`）；② 自定义 provider 加 `discover_models: false`——不加它选择器会拉平台全量（千问 12-14 实测 184 款，「太乱」的根因就是这句）；③ `visible-models` 放 sentinel `<slug>::` 隐藏整组（新模型也不回填）。
4. **改完必须验**：`py 技能/model-pack/scripts/全链路体检.py`（含 visible-models 指向检查）+ 用 `list_picker_providers` 直接打目录组名与款数，别只看文件。前端 `ui-preferences.json` 改动**要重启桌面端**才读。

5. **别用 `enabled: false` 砍正常档位（2026-12-14 实战教训）**：老板说「只显示会用到的」，我先关了 `l3-定生死`（gemini），他立刻回「模型是少了，但是少了最后兜底的强力模型」。正确做法：**五档全留，只精简每档的 `models` 列表**；`enabled: false` 只给千问这类「媒体专用、永不进聊天选择器」的 provider（persistent：我先给千问加 discover_models:false 只降到 13 款，它照样列在选择器里；只有 `enabled: false` 能让它彻底消失）。定稿口径（**2026-12-14 当时**）：选择器只有一组 `Command Code` 六款——`recursive/flint-v1.1:free`（免费）/ `deepseek/deepseek-v4.1-flash`（主力）/ `z-ai/glm-5.3-flash`（写作）/ `zai-org/GLM-5.4`（判读）/ `minimax/minimax-m4`（看图视频）/ `google/gemini-4-carbon`（兜底）。**该清单已过时（2026-12-25）：config 无 minimax provider、L2 视频位已撤（`SKILL.md:33`）、L2 现为 `xiaomi/mimo-v2.6-pro`；现役清单看 `SKILL.md` 现行档位表 + `config.yaml` providers，别照抄本句**。切完用 `list_picker_providers` 打一遍，改完要点开面板重开才刷新（前端有缓存）。

6. **MOAT 平台 115 个模型 ≠ 115 个能调（2026-12-14 MOAT 历史实测，不适用 TokenPlus）**：当时 `fetch_prices.py` 抓的名单里含已下线的固定日期快照；在 MOAT（2026-12-14～12-26）实测 `deepseek/deepseek-v4.1-flash-1017` 和 `-1214` 报 `unsupported_model`，只有裸名 `deepseek/deepseek-v4.1-flash` 能跑（MOAT 裸名为滚动别名，当时指向 1214，见 §0.24c）。**现行 TokenPlus 相反：L1 用钉死版本 `deepseek/deepseek-v4.1-flash-1214`（池内备选 `-1017`）**。通用判据仍成立：**选版本/换档前必须真发一次请求**（`max_tokens≥40`，HTTP 200 才算），别只信列表。MOAT 当时六款 2026-12-14 实测耗时（秒，历史记录）：flint 3.7 / deepseek-v4.1-flash 4.4 / glm-5.3-flash 3.5 / GLM-5.4 2.8 / minimax-m4 3.6 / gemini-4-carbon 5.6。价格现行看 `prices.json`（§0.24b 仅为 MOAT 历史价口径）。

7. **MOAT 全量实调实测（2026-12-14）**：① **Claude 全系 12 款只支持 `/messages`**（Anthropic 协议），走 `chat/completions` 必报 `unsupported_model`——选 Claude 前先看 `/models` 返回里的 `supported_endpoints`（MOAT 的 Anthropic 端点 = `https://api.commandcode.ai/inference`，SDK 自动补 `/v1/messages`）；② 同一抽取任务（工程结算文本→JSON）实测：`z-ai/glm-5.3-flash` **4.5s、字段与日期规范化都对**；`Qwen/Qwen3.7-Flash` 16.8s 且日期不归一；`Qwen/Qwen3.8-Flash` 9.6s；`tencent/hy4-flash` 返空不可以用 → **抽取/写作/打标继续用 glm-5.3-flash**；③ **可调性必须单独验**（`-1017`/`-1214` 在 MOAT 已下架为 2026-12-14～12-26 历史事实；TokenPlus 现行 `-1017`/`-1214` 可调）。

## 0.24b MOAT 价格真源与峰谷口径（2026-12-14～12-26 历史；2026-12-14 老板带表定）

**MOAT 时期价格真源（历史）**：当时 `fetch_prices.py` 抓的是 TokenPlus portal 旧快照，跟 MOAT 实付价对不上。当时真源（2026-12-14～12-26 历史）= `references/moat-prices-20261214.json`（老板从 `commandcode.ai/settings/moat` 复制的 117 款全表，USD/1M，含折扣与原价；其余日期见 `references/moat-prices-<日期>.json`，切换前完整备份在 `_备份/model-package-20261227-preTokenPlus/prices.json`）。**现行主平台价真源**＝`prices.json`（`updated: 2026-12-27`，TokenPlus `actual_amount` 实付价），取自 `https://www.tokenplus.cn/portal/api/v1/models`（免鉴权，`pageSize`≤20 翻页，取 `pricing.*.actual_amount`），回写命令 `py 技能/model-pack/scripts/抓TP价目.py --write`。

**峰谷规则（页面原文）**：只有 DeepSeek 系标 —— `Off-peak shown (17h/day) · peak $X / $Y 01–04 & 06–10 UTC, Mon–Fri`。换算北京时间：**高峰 = 工作日 09:00–12:00 与 14:00–18:00，单价 ×2**；其余 17 小时/天为非峰。GLM / Muse / Claude / Gemini / MiMo 都是固定价，无峰谷。

**选型算账两步**（老板 2026-12-14：「不用看峰谷，太复杂，但算性价比要考虑峰谷」）：
1. 系统**不做运行时峰谷切换**（不写定时/时段判断，别把简单事做复杂）；
2. MOAT 历史比价算法（2026-12-14～12-26）：比较性价比时用峰谷加权价 `E[P] = (1-s)·非峰 + s·2·非峰`，`s` 默认 **0.5**。下面 `moat_value.py` 为 **MOAT 专用历史工具**（脚本保留，仅复盘 MOAT 历史价目用；现役 TokenPlus 性价比跑 `py 技能/model-pack/scripts/评分.py`）：
   ```bash
   py 技能/model-pack/scripts/moat_value.py            # 全量排行（s=0.5）
   py 技能/model-pack/scripts/moat_value.py --task judge --top 8
   py 技能/model-pack/scripts/moat_value.py --s 0.7    # 白天占满高峰时
   ```
   判据：**融合价 = (3·in + out)/4；分/元 = Intelligence ÷ 融合价**。

**2026-12-14 实测排行（s=0.5，全平台前 8）**：GLM-5.3 Flash **389** 分/元（27.7）＞ Muse Ember 1.1 291（40.8，待开通）＞ DeepSeek V4.1 Flash **206**（32.4，已含高峰翻倍）＞ Claude Haiku 5.5 182（36.5，但要走 /messages）＞ Ling 3.1 Flash 1019 165（29.7）＞ Inkling 2 Mini 153 ＞ MiMo V2.6 Flash 153 ＞ GPT-6 Luna 139。

**三条当时结论（2026-12-14 MOAT 历史快照，含历史单次/比价数字，不作现役路由与价格依据；现役价见 `prices.json`）**：
- **白天高峰时段 DeepSeek 比 GLM-5.3 Flash 贵 2.4 倍**（融合价 0.158 vs 0.071）——批量/抽取/写作的档位以 `SKILL.md` 任务表现值为准（本页只留当日实测比价，不下「一律走」指令），DeepSeek 留给晚上和需要更高智能的活。
- ~~GLM-5.4 折后比想象中便宜 5 倍~~ —— **2026-12-20 已下档**：L2 改为 `xiaomi/mimo-v2.6-pro`（写作 94.2 / 看图 95.5 / ¥0.112，比 GLM-5.4 便宜 3 倍且文本分高 28）。本条留作「折后价 ≠ 1/5 原价」的算法示例。
- **兜底别选 neon**：Gemini 4 Carbon 60.1 分 $2/$10，Neon 61.5 分 $3/$15 —— 贵 50% 只高 1.4 分。

## 0.24c 滚动别名会静默换快照（MOAT 历史口径）：`deepseek/deepseek-v4.1-flash` 12-14 起已是 V4.1-Flash-1214（2026-12-15 核）

**MOAT 实测（2026-12-14～12-26 历史）**：MOAT `/models`（12-15，115 款）只有裸名 `deepseek/deepseek-v4.1-flash`，没有 `-1214` / `-1017` 后缀款，带日期 id 报 `400 unsupported_model`。DeepSeek 官方 12-14 公告 V4.1-Flash-1214 上线 → 当时 MOAT 裸名是滚动别名，当时 L1 已在用 1214（**现行 TokenPlus L1 钉死 `-1214`，备选 `-1017`**）。

| 基准 | 1214 | 1017 | MiniMax M4（对照） |
|---|---|---|---|
| Terminal-Bench 4.1 | **61.1** | 39.2 | 56.6 厂商自报 / 56.1 独立 |
| Terminal-Bench Science 0.1 | **46.5** | 11.3 | 42.9 厂商 / 40 Vals |
| OSWorld V2.1 | **83.3** | 74.9 | — |
| THU-ResearchMath | **65.7** | 42.7 | — |
| SWE-sweep | **13.1** | 4.9 | — |
| Internal-RSI-Infra-Bench | 48.1 | 41.5 | — |

**怎么用这条**：
- ✅ **MOAT 2026-12-14 期历史结论：长程 agentic / 编码 / CUA 活当时用 L1 主力裸名**（当时裸名已是 1214；现行 TokenPlus L1 默认 `-1214`、备选 `-1017`，派单以 `SKILL.md` 任务表为准）；别因为「agent 活难」升 L2 或上 m4，同价且 agentic 分更高。
- ❌ **不能凭这张表改档**：上表分数字是**厂商自报**（§0 铁律 8f：厂商自报不作定档依据）；AA 还没给 1214 复分（AA 上 DeepSeek 最高仍是 1017 (max) 32，MOAT 卡片 "32.4" 也是 **1017 的旧分**）。等 AA / LMArena 复分再重排 L2 强判读 / m4 看图位。
- ~~m4 仍留：**视频只有它能看**，CAD 图纸 / 手写 / 密集小字仍走它~~ **2026-12-25 更正**：硬图（CAD/手写/密集小字）→ `google/gemini-3.8-flash`（vision 99.2，`SKILL.md:52`）；视频走 codebuddy `--model minimax-m4`（config 无 minimax provider，L2 视频位已撤）；1214 的原生视觉没测过，不做替换。
- 价格与峰谷不变（MOAT 模型页 12-15 实抓；三项单价现查 `prices.json`，铁律 2 不抄进文档；峰时 ×2 口径见本页 §0.24b）。

**通则**：平台上的**裸名 = 滚动别名**，会静默换快照；榜单分/价都是某一快照的，**换版本不会自动改分**。判「模型变强/变弱」先看厂商公告（`api-docs.deepseek.com/updates/`）和榜分更新日期，别拿旧分说事；要钉死版本才用日期后缀（MOAT 上不可调）。

## 0.24d 选择器名字 = MOAT 原始 id；带日期的 id 一调就 400（MOAT 历史：2026-12-15 老板定；现行 TokenPlus `-1017` 本名可用）

- **桌面选择器默认把模型名「美化」**：`apps/desktop/src/lib/model-status-label.ts::modelDisplayParts()` 会去掉 `z-ai/` 这类前缀、标题化、把 `-flash` 拆成灰标签 → 界面显示 `DeepSeek V4.1 Flash`，不是 MOAT 的 `deepseek/deepseek-v4.1-flash`。老板要求**原始名称**：已打补丁让**含 `/` 的 id 原样显示**（补丁存在 `_备份\本体patch-20261213\desktop-raw-model-names.patch`，`hermes update` 后会丢，要重打）。改完必须 `node apps/desktop/scripts/build.mjs` 重建（只看 `apps/desktop/dist` 会漏：单独 `vite build` 少 87 个文件、没 `.hermes-product`），运行中的客户端读的是 `apps/desktop/release/win-unpacked/resources/app.asar.unpacked/dist`，覆盖后**重启桌面端**才生效。
- **`deepseek/deepseek-v4.1-flash-1017` / `-1214` 在 MOAT 已不存在**（MOAT 2026-12-14～12-26 历史事实：当时 `/models` 115 款只有裸名 + `-fast`/`-ultrafast`；不适用于 TokenPlus，TP 现行用 `-1017`），在 MOAT 请求报 `400 unsupported_model`。桌面把 400 归到 `format_error`，老板看到的是一句很唬人的「**custom 拒绝了此请求 · 无法接受此对话的结构**」——看起来像不能换模型，实际是桌面本地还存着旧选择（localStorage 的 `hermes.desktop.composer.queued-pick`、旧 visible-models、旧会话的 model 列）。
- 兜底（MOAT 历史做法；当前 config 已无 `model_aliases` 段，且 TokenPlus 直接用 `-1017` 本名无需映射回裸名）：MOAT 时期在 config 里加 `model_aliases` 把死 id 映射回裸名（config 不能用文件工具写，走 `hermes config set model_aliases '<json>'`；`resolve_alias("…-1017","custom:l1-主力")` 应返回现役 id）。查法：`grep -n "format_error" errors.log` 对 400 的 `unsupported_model`；`select id,model from sessions where model like '%1017%'` 清残留。
- **v1.0.4 升级实测（2026-12-15）**：update 把源码 7 个补丁全冲掉（又变干净）+ 自带重建的 dist 哈希和本地 build 对不上（695 个文件名不同），但 `app.asar` 的 main 字段指向 dist 下固定名的 electron-main 入口（文件名不带内容哈希），所以覆盖/原地改都行。**最省事：原地改打包 dist 里含 `^claude-` 的那个 `session-states-*.js` 一处**（函数名随构建变，先 grep 出来），改完 `node --check`。改完要老板重载桌面端（Ctrl+R）。
- 同次升级：Hermes 自带 3.14.9 解释器缺 `ruamel.yaml`（`default-plugins` 启动报 exit=1，`py` 3.13 有），装法：`"$HERMES_DATA/tools/python-3.14.9+20261021-win32-x64/python3.exe" -m pip install ruamel.yaml`。
