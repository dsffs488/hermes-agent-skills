# 模型包·版本沿革（v2.0 → 现行）

> 由 SKILL.md 头部下沉（2026-10-21 精简）。**改选型的判据与过程证据一律留在本文件**，SKILL.md 只留现行结论。

v2.0 定稿 **2026-10-15**：选型口径从「价目 + 印象」升级为 **权威榜单能力分 ÷ 平台人民币实价**，十六个位子全部重定档。
榜单原始数据/URL/证据等级 = `数据层 `记忆\事实库\模型与价格\leaderboard-ledger.md``；全量价目台帐 = `数据层 `记忆\事实库\模型与价格\catalog.md``；调用配方/限额/避坑 = `references/platform-and-recipes.md`。
链路配置（provider/key/fallback/delegation）不在本包 → 见 `model-routing`。
**v2.1（2026-10-15 晚）**：折合算分换公式——`榜分 ÷ 融合价`（融合价=(3·输入+输出)/4，行业通用 3:1 blended 口径），并用**平台 portal 实证**解开了旧“两口径”迷雾（基础价 vs 数据宝优惠实付 vs 高峰期×2）；新增缓存修正 / 高峰口径 / 时段期望三列。开源侦察出处 = `$WORK_DIR\工作记忆\_模型选型\开源-性价比换算侦察.md`（22 候选）；取价已脚本化 = `scripts/fetch_prices.py`（见 §5）。
**v2.2（2026-10-15 晚·终检收口）**：补齐三个缺口位子——**⑭ OCR/文档解析、⑮ 翻译、⑯ 代码**（真实官方价 + 榜单/豁免口径）；全库一致性纠偏：词元优选 **37→36**、删除已下线行 `qwen/qwen-3.5-plus`、口径表统一到融合价公式。
**v2.3（2026-10-17）**：登记 **DeepSeek-V4.1-Flash-1017** 官方快照（厂商 C 级分大涨：DeepSWE 77.0 / HLE 42.6 / TB4.0 42.3；**AA 未复分**；词元优选上架实付 0.82/3.28、实测可调 → 定为**⑯ agentic 试验位**，主力/性价比位不动，全证据=`数据层 `记忆\事实库\模型与价格\leaderboard-ledger.md`` §17）；**② 文本默认并为与主力同 ID**（v4-flash 融合价同 0.875 却全面被 v4.1-flash 支配、AA 条目已 deprecated）；portal 36→37；清除 v2.2 遗留的重复表行。
**v2.4（2026-10-19 季度复核）**：价基本零变（词元优选 37 款，唯 `stepfun/step-5-preview` 7/20→4.9/14 降价；千问云 354→355）；**AA 已给 `deepseek-v4-1-flash-1017` 独立条目 II 45.0965**、LMArena WebDev **1670±17（#12/147）** → **⑯ 代码位默认升为 `deepseek/deepseek-v4.1-flash-1017`**（每元 **1163.8** vs 旧默认 `kimi-k2.7-code` **253.6**，**4.59×**），旧默认降质量档备选；① 主力 / ② 文本按算分**不动**（1017 每元 31.4 < 45.10）；① 质量档补录 1017（MMMU-Pro 未取得 → 纯视觉仍首选 qwen3.8-max）。全证据=`数据层 `记忆\事实库\模型与价格\leaderboard-ledger.md`` §18。
**v2.5（2026-10-19 老板口径）**：**① 多模态主力位换为 `deepseek/deepseek-v4.1-flash-1017`**——AA 主榜已建独立条目 **II 45.0965 / MMMU-Pro 0.8064 / HLE 0.4333**（开源权重榜 **第2**）＋ LMArena WebDev 1670±17 #12，比旧默认（39.46/0.7699）**能力 +14.3%**（价 +64% → 每元 31.4）；旧默认 `deepseek/deepseek-v4.1-flash`（每元 **45.10**，全位子最高性价比）**降为①省钱档**。② 文本位暂不动（ID 同旧默认，待定）。全证据=`数据层 `记忆\事实库\模型与价格\leaderboard-ledger.md`` §18.7。

## v2.5.1（2026-10-21 · 冷热分层精简）

**老板判定**：向量模型（文本向量/多模态向量/重排）后续无使用场景；**视频位不是不用，只是暂没钱大规模跑 → ⑤ 保留并补成本门槛**。

改动（**零信息损失**：被压缩的原文全部下沉本目录）：
1. **⑪⑫⑬ 从 §1 主表移入 §1.1「冷位登记」** —— ID/价/质量档仍全列，`slot_map.json` 标 `status=cold`，`resolve.py` 照常可取；恢复条件写死在 §1.1。
2. **① ② ⑯ 三行压缩**（1022/727/696 字 → 约 500/390/380 字）：删去重复的价口径论证、榜单交叉验证长注，关键数字全保留；完整原文 = `decision-notes.md` §1、§4。
3. **表后 7 段引用块 → 4 条精要**：v2.0 四处分档变更、主力/文本位交叉再验（883 字）下沉 `decision-notes.md` §2–§3。
4. **头部沿革 5 段（v2.0–v2.5）下沉本文件**，SKILL.md 头部只留现行结论 + 台账分层指针。
5. **§2 触发表**：删「知识库/长文检索」「图文混检」两行 → 一行冷位指向；⑤ 行补成本速算（10 秒 5 元 / 1 分钟 30 元 / 3 分钟 90 元，先跑 4 秒验 prompt）。

效果：SKILL.md 16,971 → 12,9xx 字符（每次 load 约省 3–4k token），选型结论、位子 ID、价格、榜分**一字未改**；`check_slot_sync.py` 退出码 0。

## v2.5.2（2026-10-21 · ⑮ 翻译位降冷位，实测驱动）

**判据（老板原话）**：「如果这个模型翻译得非常地道，强于你，就留下，反之不留。」

**实测**：`qwen-mt-flash` vs 主力 `deepseek/deepseek-v4.1-flash-1017`，中英双向 6 例（网文/文学/口语/职场/合同/术语+口语），脚本 = `hermes/cache/scratch/trans_test.py`。

| 例 | 内容 | 胜方 | 关键差异 |
|---|---|---|---|
| A | 中文网文→英 | 主力 | mt 把「这一趟下去（下墓）」译成 `descended into it`（钻进棺材内），**语义错** |
| B | 英文口语→中 | 主力 | mt「这点确实值得肯定」vs「值得佩服」；`shipping`→「做出来」丢交付义 |
| C | 工程合同→英 | **mt** | mt `retention money` / `inclusive of taxes` 是国际合同标准术语；主力 `quality guarantee deposit` 中式直译 |
| D | 中文文学→英 | 主力 | mt `the liveliness of her life` 怪；主力 `the bustle of this life` 地道 |
| E | 英文职场→中 | 主力 | mt 留引号直译「立刻放下手头所有事」，翻译腔；主力「这事儿不急」自然 |
| F | 中→英 术语+口语 | 平 | mt 术语准（retention money）但动词生硬；主力 `signed off on` 地道但术语弱 |

**结论：1 胜 4 负 1 平；mt 唯一优势（中→英合同术语）恰是我们没有的需求**（工程线只对内、海外为英文原创）。且价：mt 融合 **1.0125** > 主力 **0.875**。⑮ 从未取得榜分（WMT 已废总榜，官方 SOTA = C 级自述）。

**动作**：⑮ 移入 §1.1 冷位（三档 ID/价保留）；§2 触发表「中英互译」改走位子②；slot_map `15_translate` 标 `status=cold`；恢复条件增第 ④ 条（术语表/翻译记忆约束的超大批量）。表头 13 在役 → **12 在役 + 4 冷位**。

## v3.2（2026-11-25 · 模型池瘦身 11→9）

**老板令「动手吧」**：从 `cordis.patch.yml` 摘掉 `deepseek/deepseek-v4-pro`（6/12、AA 23、每元 3.1）与 `qwen/qwen-3.8-max`（9.45、AA 未收录、LMArena WebDev #20 但贵 1.7× 于 qwen4-max）。池内 11→9；备份 + `更新检查.py pre` 全绿后重启生效。

**同时修正默认通道（老板 2026-11-25 定）**：patch 里的 `agent-default-model` 一度被改成 `deepseek-account/deepseek-flash`（账号平台通道，20:40 变），已改回 `tokenplus / deepseek/deepseek-v4.1-flash-1017`。**官方账号通道只作最后备选**，日常一律走 tokenplus。

## v3.1（2026-11-25 · 按四榜数据重选位子）

**结论：默认档零改动**（1017 四源前 1/3 + 用量第一 + 最便宜，换任何候选每元得分都掉 6–20 倍）。改的是**升档规则**：

1. **⑯ 代码位换档**：`kimi-k2.7-code` 退役（LMArena WebDev #84 / 1475.0，已被反超）→ quality 改 `qwen4-max`（WebDev #9 / 1752.1，AA 43），新增 `quality_agent` = `kimi-k3.1-pro`（WebDev #17 + Vals Terminal-Bench 63.6，长程 agent）。
2. **① 质量档**：`kimi-k3.1-pro` + `qwen-3.8-max` → `qwen4-max` 首选、kimi 保留最高分备选（v2.9 已落）。
3. **② 零成本/③ 纯文本/④ 多模态备选不动**：xing4.0（0 元）、glm-5.3（每元 6.2）、minimax/m3.1-flash（每元 16.6，多模态）。
4. **批量脏活**：不再单列 glm-5.3-flash（每元 53.8 但三榜低一档），统一走 1017。

**为什么默认不换**（给老板的账）：候选里每元得分最高的是 glm-5.3-flash 53.8（AA 28 / Vals 49.5 / WebDev 1611，三榜都低）；qwen4-max 能力 +34% 但每元 6.1（贵 9 倍）；hy4-flash 便宜 6% 却低 18% 且两榜未收录。**换默认 = 为边际分付 9 倍钱，或为省 6% 钱降 18% 能力，两头都不划算。**

## v3.0（2026-11-25 · LMArena 接入 → 四榜交叉）

**触发**：老板「人类盲投你想个办法进去」。

**障与解法**：`lmarena.ai` 全站 Cloudflare（patchright 无头/有头均 403，`Just a moment...`）→ 改走**官方 HF 镜像** `lmarena-ai/leaderboard-dataset`（每日更新；`text/latest` 发布 11-22、`webdev/latest` 发布 11-23），完全绕过 CF，parquet 直读。

**四榜结果（平台可售）**：1017 = AA 32 / Vals 59.66(#2) / LMArena WebDev 1658.6(#22) / OR 用量 #1；qwen4-max = AA 43 / Vals 61.66 / LMArena WebDev **#9**；kimi-k3.1-pro = AA 47 但 LMArena Text #45（两榜分歧）；hy4-flash 三榜里两榜未收录。

**结论**：
1. 主力 1017 不动（四源全在前 1/3 + 用量第一）。
2. 质量档首选 qwen4-max 坐实（三榜同向），注明 WebDev 票数 1794 置信度中等。
3. kimi 的分歧写入：AA 高但人类盲投中游，代码强于通用对话。
4. hy4-flash 仍只算候选（AA/LMArena 均未收录）。
5. LMArena Text 收录滞后到 0910 版，1017 只在 WebDev 榜单里——「Text 未收录」≠ 差。

**工具**：`scripts/fetch_leaderboards.py` 升级为四源（HF parquet 走 pandas/pyarrow），输出 `four_board_<日期>.json`。

## v2.9（2026-11-25 · 三榜交叉 + 质量档换首选）

**触发**：老板令「多看几个榜单，第一排行榜可能存在刷榜的嫌疑」。

**做法**：`scripts/fetch_leaderboards.py` 抓三源（AA v5 203 模型 / Vals AI 62 条 / OpenRouter 周用量前 10），与平台 40 款匹配成对照表。

**结论与改动**：
1. 主力 1017 不动——AA 32（平台可售第4）、Vals 59.66（第2）、OpenRouter 周用量（第1），两榜分歧由用量补证，非刷分；每元 57.1 仍是表内第二。
2. **质量档首选由 `kimi-k3.1-pro` + `qwen-3.8-max` 改为 `qwen/qwen4-max`**（AA 43 / Vals 61.66，融合 7.05、每元 6.1），kimi 保留为「最高分」备选（AA 47、每元 2.8）。
3. `tencent/hy4-flash` 不进默认档：AA 未收录、只有 Vals 49.16 + OR #2，单榜不满足两榜同向；融合 0.525 仅便宜 6%、能力低 18%。
4. `tencent/hy4`（AA 35 / Vals 57.87）双榜不如 qwen4-max，不进质量档。
5. 批量脏活口径修正：不再推荐 `glm-5.3-flash`（每元 53.8 但能力双低），批量统一走 1017。
6. 刷榜排查：平台可售范围内 AA 与 Vals 排序一致，无「单榜冒尖、另一榜崩」的模型。

**未取得**：LMArena 全站 403（Cloudflare 挑战，curl 与 urllib 均被拦）→ 本轮缺人类盲投榜，待有浏览器通道再补。

## v2.8（2026-11-25 · 价格刷新 + 候选登记 + 脚本修复）

**触发**：老板问「模型包是不是要更新了」；portal 实抓（2026-11-25 20:19）发现主力自 11-20 再次降价、平台新增 2 款。

**改动**：
1. 主力 `deepseek/deepseek-v4.1-flash-1017` 实付 0.399/1.596 → **0.32/1.28**（融合 0.6983 → 0.56），每元得分 45.8 → **57.1**（II 口径）；档位不动。
2. 其他变价：`deepseek-v4-flash-0731` 0.9/2.7 → 0.48/1.44；`deepseek-v4-pro-0813` 1.7955/5.3865 → 1.44/4.32。
3. 平台新增 **`tencent/hy4`**（3.6/10.8，text+image+video，770B MoE）与 **`tencent/hy4-flash`**（0.3/1.2，text+image，224B/12B 激活）→ 门户 **40 款**（上版 38）。hy4-flash 融合 0.525 为全表第二低的多模态价，但 **AA v5 无分** → 只登记候选，不占默认档（铁规：无榜分不进默认档）。
4. 修断链：SKILL/catalog 里 ``记忆\事实库\模型与价格\leaderboard-ledger.md`` 指向不存在的路径，改指 `记忆\事实库\模型与价格\leaderboard-ledger.md`。
5. 修 `scripts/fetch_prices.py` 三处失效：`HERMES = SKILL.parents[2]` 在技能迁出 Hermes 后算到 `D:\` 根（PermissionError，脚本整体跑不了）；默认代理端口 7892 → 7890；榜分表仍是已作废的 v4 旧分 → 换 AA v5（2026-10-29）。
6. profile 模型池实为 **11 档**（文档原写 7 档），补记 `qwen-3.7-flash`、`glm-5.3-flash`、`qwen4-max`、`mimo-v2.6-flash`；平台模态统计 40 款 = 可读图 24 + 纯文本 16。

**未做（需老板定）**：AA / LMArena 榜分重拉——AA 站国内直连不通，需开机场代理（当前 7890 未监听）。

## v2.6（2026-10-29 · AA v5 重算 + 老板三条硬门槛）

**老板令**：① 主力只能是多模态；② 不烧钱；③ 能力分只用国外权威第三方（AA/LMArena 等），厂商自报分不作依据。

**触发**：AA 于 10-27 发布 Intelligence Index v5.0（9 项评测，多为私有数据集），全部 v4.3/v4.4 分数失效。
实测发现旧默认 `deepseek-v4.1-flash` 已被 AA 标记 **deprecated**、v5 = N/A。

**改动**：
1. §0 选型口径重写为「三条硬门槛（第三方证据 / 多模态 / 可调用）→ 再比每元得分」，C 级厂商自报**一律不作定档依据**（v2.3 用 DeepSeek 自报分推 1017 属违规，已纠正方法）。
2. ① ② ⑯ 三位统一到 `deepseek/deepseek-v4.1-flash-1017`（v5 II 32，开源第1，每元 22.3）。
3. `deepseek-v4.1-flash` 降为「极限省钱手动位」，标 `status=deprecated_by_AA`。
4. 新增结论：**平台代理会阉割多模态**（MiMo/GLM 在平台只剩 text），选主力必须核平台模态。
5. 链路同步：GM(`tokenplus-gm`)、5 经理(`tokenplus`)、delegation 全部切 1017；fallback 仍千问云 flash。

**成本影响（平台实付价）**：0.875 → 1.435 元/M（+64% 相对）；按中等用量月差约 13 元、重度约 134 元。
**依据**：`数据层 `记忆\事实库\模型与价格\leaderboard-ledger.md`` 顶部 v5 段（2026-10-29 实抓）。
**v2.7（2026-11-02）**：老板令「模型的评分要多维度的看，多看几个权威的平台的分数，单一平台分数造假的可能性较大」。三处变更——① **口径**：§0 新增第 0.5 条「多平台交叉」（定档需 ≥2 个独立权威榜同向；打架取低值；必记榜单时效；缺失如实写未收录，禁用同门型号顶替）；② **价目**：按 TokenPlus portal `actual_amount` 全量重抓 **39 款**（新增 mimo-v2.6/flash/pro、glm-5.3-flashx、kimi-k3.1-pro 等）——`1017` 降 **4.5 折 0.82/3.28 → 0.45/1.8**（融合 0.7875，每元 40.6），而旧默认 `deepseek-v4.1-flash` 仍 0.5/2（融合 0.875）**反超主力**且 AA 无分 → **双杀退役**；③ **交叉结论**：AA v5 与 Vals Index 2.2（2026-10-30）排名同向、无打架 → 主力位不动；并纠正旧印象「1017 代码弱」——Vals 分项 Vibe Code **87.7** / Code Migration **68.5** 均为候选内第一，只有 **Terminal-Bench 4 = 31.8** 弱，故仅在长程 terminal agent 场景升 kimi-k3.1-pro（63.6）。证据与 URL = `leaderboard-ledger.md` §2026-11-02 多榜交叉复核。


## v7.6.0（2026-12-15 · DeepSeek V4.1 Flash 滚动别名滚到 1214）

- 事实：MOAT 只有裸名 `deepseek/deepseek-v4.1-flash`（`-1214`/`-1017` 均 400 `unsupported_model`）；DeepSeek 官方 12-14 公告 V4.1-Flash-1214 上线、API 名与价不变 → **L1 主力零成本升级到 1214**。价格仍 $0.06/$0.24 非峰、$0.12/$0.48 峰、cache $0.0012（MOAT 模型页 12-15 实抓）。
- 自报分（仅记录，不作定档依据）：TB4.1 61.1（1017 39.2；M4 自报 56.6）、TBS 46.5（11.3；M4 42.9）、OSWorld V2.1 83.3、THU-ResearchMath 65.7、SWE-sweep 13.1。AA 未复分（DeepSeek 最高仍 1017 (max) 32，MOAT 卡片 32.4 = 1017 旧分）。
- 档位不动；只加 SKILL §0.24c（滚动别名通则 + 怎么用），slots-and-config / 42 页 L1 行加注。

## v9.0.0（2026-12-27 · 主平台由 MOAT 换回 TokenPlus）

- **决定**：算力主平台由 Command Code / MOAT 换回 **TokenPlus（词元优选）**（`https://api.tokenplus.cn/v1`，`key_env: HERMES_PROVIDER_TOKENPLUS_API_KEY`；国内平台，直连不走代理）。**理由**：老板定「MoAT 跨国充值费率太高」。MOAT 主平台期（2026-12-14～12-26）自此转为历史。
- **当时五档（TokenPlus，`name: TokenPlus`；L1 与 L3 已由 v9.0.1／v9.0.2 更新）**：`L0 轻量`＝`qwen/qwen-3.7-flash`｜`L1 主力`＝`deepseek/deepseek-v4.1-flash-1017`（池内备选 `deepseek/deepseek-v4.1-flash-1214`）｜`L1w 写作`＝`z-ai/glm-5.3-flash`｜`L2 强判读`＝`xiaomi/mimo-v2.6-pro`｜`L3 定生死`＝`minimax/m4`。
- **MoAT 段保留烧剩余算力、非主平台、用完即弃**：`MoAT 剩余`（base_url commandcode，模型 `recursive/flint-v1.1:free` 等免费池 + `deepseek/deepseek-v4.1-flash` + `google/gemini-4-carbon` + `xiaomi/mimo-v2.6-flash`/`mimo-v2.6-pro` + `z-ai/glm-5.3-flash`；硬图可用其中 `gemini-4-carbon`）；`Claude 形状`（MoAT，`api_mode: anthropic_messages`，走剩余算力/按需通道）；`千问MaaS` 保持 `enabled: false`、`_status: retired`（别删）。config `providers` 共 8 段。**当晚修正**：`MoAT 剩余` 去重，只留 TP 没有的 5 个 id（flint / beam / subq-savant / crux / gemini-4-carbon）——原先并列的 `deepseek/deepseek-v4.1-flash`、`mimo-v2.6-flash`、`mimo-v2.6-pro`、`glm-5.3-flash` 与 TP 段重复，会让辅助压缩链路按 id 命中 MoAT 段。
- **`delegation` 现值**：`provider: L0 轻量`、`model: qwen/qwen-3.7-flash`、`max_concurrent_children: 4`、无 `fallback_providers`；`model.default`＝`deepseek/deepseek-v4.1-flash-1017`，`model.provider`＝`custom:l1-主力`。六工位 profile 基底均已挂 TokenPlus。
- **价真值与取价链路（铁律 2 / 7）**：`prices.json`（`updated: 2026-12-27`，主平台 48 个 llm，实付价 `actual_amount`）；历史 MOAT 价目在 `references/moat-prices-<日期>.json` 与 `_备份/model-package-20261227-preTokenPlus/prices.json`。主平台取价真源＝TokenPlus portal `https://www.tokenplus.cn/portal/api/v1/models`（免鉴权，`pageSize`≤20 翻页，取 `pricing.*.actual_amount`），脚本 `py 技能/model-pack/scripts/抓TP价目.py --write`；`fetch_prices.py` 不当取价源。`moat_value.py`、`评分.py --moat`、`探MOAT全库.py` 标为 MOAT 专用历史工具（保留脚本）。
- **文档同步**：references 下 14 份 `.md` 同步现役口径并标历史日期（其中 `decision-notes.md` 原已整篇归档且无 MOAT 残留，未改正文；`changelog.md` 仅追加本条，历史条目不动）。

## v9.0.2（2026-12-27 · L3 定生死首选由 `minimax/m4` 换 `moonshot-ai/kimi-k3.2-flash`；质量证据快照换外部多站 12-27）

- **依据（老板口径：真人盲测权重最高 + 多站综合）**：LMArena 真人盲测（HF `lmarena-ai/leaderboard-dataset` 的 `latest-*.parquet`，2026-12-27 抓）Text **1460.3**(#48/2414 票) vs 1440.3(#87/5232)、WebDev **1779.8**(CI 1761–1799，#5) vs 1731.7(#17)、Vision 1287.8 vs 1266.1、Text-Factuality 1472.5 vs 1454.5；AA Index 42.9 vs 43（持平）；BenchLeader 64.9 vs 66.3（±5.8 内＝持平；coding 72>70、agentic 67>55）；SuperIndex 70.0 vs 71.3；**代码维 94.1 vs 85.2**、写作 92.5 vs 91.1（`quality-evidence.json` 2026-12-27）。→ 真人盲测 4 榜全胜 + 代码/写作领先 + 融合价约 m4 的 40% → 换首。**争议保留**：m4 中文维 95.4（kimi 榜内无中文分）、kimi 票数少（1421 vs 3070）、15 项共同基准 m4 赢 8 项 —— 三条都写进 `SKILL.md` 档位注记。
- **同步五处**：①`config.yaml` `providers.L3 定生死.models`＝`[moonshot-ai/kimi-k3.2-flash, minimax/m4]`（用 `hermes config set`，config 受写保护闸）②`scripts/check_pack.py` `LEVELS` ③`desktop-plugins/model-pack/plugin.js` `PACK` ④`SKILL.md` §现行档位 ⑤`prices.json` `tier`（kimi＝`L3 定生死`、m4＝`L3 定生死(备选)`；备份 `_备份/prices.json.bak-20261227-L3换kimi前`）。L3 在 `slot_map.json` 里**没有位子**，故不涉位子表；`MoAT 剩余`/`Claude 形状` 段不涉。顺带把 `providers.L1 主力.model` 对齐到 `-1214`（原先 provider 默认还写 1017，与 v9.0.1 不一致）。
- **证据层重建**：`build_evidence.py` 新增快照目录入参（`py scripts/build_evidence.py leaderboards-<日期>`；不传＝默认 12-20 保历史可复算）；新快照 `data/leaderboards-20261227/`＝ HF `latest_*.parquet`（text/webdev/vision/text_factuality）+ 沿用 12-20 的 aa.json/livebench.json（缺的 AA 行在脚本里补 `Kimi K3.2 Flash 42.9`）；`ALIAS_TEXT`/`ALIAS_AA`/`ALIAS_LB` 加 `moonshot-ai/kimi-k3.2-flash`、`moonshot-ai/kimi-k3`；报告新增 `multi_site` 段（4 家聚合站数字 + 权重顺序 + 抓取路径）。证据备份 `_备份/quality-evidence.json.bak-20261227-多站快照前`。
- **本机探针降级为旁证**（老板 12-27 明令「不要自己测试」）：只判可调性/格式/成本，不产出质量分；方法固定在 `SKILL.md` 铁律 13 + `references/质量分-多榜交叉-20261220.md` §九/§9.6，`check_pack.py --full` 真打一次仍只作门槛 ③。



## v9.0.1（2026-12-27 · L1 主力由 `-1017` 换 `-1214`）

- **老板口径**（原话）：「为什么主力不是1214…1214对比1017提升的不少，就贵了一点点，你为什么选择别的当作主力，非常的不好，要好好选择」→ 主力换成 `deepseek/deepseek-v4.1-flash-1214`。
- **依据**：外部榜 1214 LB 81.9 / AA 61.3，1017 LB 78.9（+3 分）；两版在 TP 均已实调 200；价差约 +10%（**价见 `prices.json`，勿抄数字**）。**反思**：v9.0.0 把 1017 放首位是因为当时只有 1017 在 TP 验通过 + 它更便宜，属「只算钱没算质量」，本条目纠正。
- **同步范围（8 类）**：①`config.yaml`（`model.default` + `providers.L1 主力.models` 首位，备份 `_备份/config.yaml.bak-20261227-l1-1214`）｜②`scripts/check_pack.py` `LEVELS`｜③`desktop-plugins/model-pack/plugin.js` `PACK`｜④`references/slot_map.json`（①②⑯ 位 default + note）｜⑤`scripts/抓TP价目.py`（`TIERS` 标签 + `L1` 常量）｜⑥`工作区/scripts/其他/ask.py` `TASK_MODEL` 10 处（**`ROUTES` 平台映射不动**，-1017/-1214 都在 TP）｜⑦引用方与测试期望：`$VAULT/工具/知识库审查/audit_kb.py`、`工作区/scripts/索引/检查器自测台.py`、`工作区/scripts/索引/记忆回归.py`｜⑧文档：`SKILL.md`、`slots-and-config.md`、`routing-and-channels.md`、`decision-and-budget.md`、`selection-and-pricing.md`、`workstations-and-delegation.md`、`station-roster/references/roster-and-projects.md`、`dispatch/references/明细-02-2-…`、`章程/_源文件/章程-定制.md` + 章程 docx（run 级替换，1017=0 / 1214=2 复核）。
- **保留**：`-1017` 与裸名 `deepseek/deepseek-v4.1-flash` 仍在池内作备选（同在 TP 段）；MOAT 期（12-14～12-26）历史记录不动。
- **检查器修正**：`check_slot_sync.py` 由子串匹配改词界 `(?!-[\w.])` —— 原先 `…-flash` 会误命中 `…-flash-1017`/`…-flash-1214`，恒投假 DRIFT。
- **事实库**：写 #2763「现行默认模型（2026-12-27）」并 supersede #2479（旧分工口径）；#2718（12-07 档位快照）标历史指向 #2763。

**v9.0.4（2026-12-27 · 段名去空格 = 修「模型切换失败」根因）**：老板报「面板手动切 1214 显示模型切换失败」→ 定位为**契约漂移**：切档走空格分隔的老串 `<model> --provider <段名>`，而段名写成 `L1 主力`（含空格）→ 客户端 `pickerModelMutation()`（`apps/desktop/src/api/canonical-protocol.ts:97`）要求恰好三段，解析返回 `null` → 客户端**静默回落**到网关**已废弃并硬拒**的 `config.set{key:'model'}`（`gateway/session_busy_controls.py:114-120` 无条件 `AuthorityRefusal('use_session_mutation_model')`）→ 面板渲染成「模型切换失败」。
- **处置（配置侧，无需重编译）**：七个 provider 段名去空格 → `l0-轻量 / l1-主力 / l1w-写作 / l2-强判读 / l3-定生死 / moat-剩余 / claude-形状`；`name` 恢复为档位标签（同名会被选择器合并成一行、并让 `custom:<name-dashed>` 身份 pin 失效）；`delegation.provider` 改回规范身份 `custom:l0-轻量`。
- **同步范围（7+16 处）**：①`config.yaml`（7 段，备份 `_备份/config.yaml.bak-20261227-<redacted>`）②`desktop-plugins/model-pack/plugin.js` PACK ③`check_pack.py LEVELS` ④`工作区\scripts\索引\检查器自测台.py` 判据 ⑤`工作区\scripts\索引\任务闸.py` 检查列表 ⑥文档 16 个 md（备份 `_备份\docsync-20261227-段名去空格\`）。
- **新增回归门禁**：`py 工作区\scripts\索引\picker切档自检.py`（5 项：段名无空白 / 规范身份一致 / 选择器真值 17 条切档串可解析 / plugin.js PACK 对齐 / 旧写法残留；任一失败 exit 1），已接进任务闸。
- **上游修法（源码已改，待下次打包生效）**：`pickerModelMutation()` 改宽容（`--provider` 后拼回整段，含空格）+ 回归用例；补丁副本 `_备份\patches\20261227-客户端宽容化空格provider.patch`；`vitest` 全绿、`node scripts/build.mjs` 通过。
- **上游不一致（待上报）**：`技能/autonomous-ai-agents/hermes-agent/references/providers-and-models.md:93` 称 slug 可含空格且"survive into the picker"，与桌面端三段解析实现矛盾。
- **教训**：标识符不进文本协议；解析失败禁止静默回落老动词；改段名＝改身份（`custom:<name-dashed>`），改完必须跑自检。
