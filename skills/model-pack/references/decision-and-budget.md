# 决策与预算（升档判据 · p* 门槛 · 硬闸 · 复核纪律）

> 本页吸收自：2 份已归档旧碎片（升档判据/派工、选型六步与复核纪律；2026-12-08 合并后已删除）
> 真值指针：价 → `../prices.json`；配置 → `data/config.yaml`；派单表 → `ask.py` 的 `TASK_MODEL`；选型与性价比 → `selection-and-pricing.md`。

## 1. 升档四类判据（先分类，再决定换模型还是换路子）

| 类 | 例子 | 动作 |
|---|---|---|
| a 输入缺失/损坏 | 缺照片、图纸版本不对、单价表过期 | 换路子：补输入 |
| b 工具缺失/报错 | ezdxf 读不出代理实体、LibreOffice 未装 | 换路子：修工具 |
| c 规格不清 | 不知按哪个定额/格式 | 换路子：问老板 |
| d 推理错误 | 输入齐全、工具正常，判断或代码错 | **才允许换模型** |

**升档不是老板的动作，是任务表的路由结果**（老板口径 2026-12-03：「我应该很少会升档」）。老板永远在 L1 当主编，`reason`/`hard` 由任务表自动派 L2/L3；人只手动切两种情况——① L1 不可用 ② 怀疑主编判断、要独立复核。

**四个位置**：L0 轻量（`qwen/qwen-3.7-flash`，现用于 `delegation`，不作主会话基底）、L1 主力（多模态 + 有缓存价）、L2 判断类、L3 定生死；档位是保险不是日常，**多设即摆设**。

**任务表按「输入形态 + 能否机器校验」分，不按难度分**：`calc`→Python、`ocr`→本地 OCR、`vision`→L1w `z-ai/glm-5.3-flash` / L1 主力（`deepseek/deepseek-v4.1-flash-1214`，能读图；只有 CAD/密集小字/手写才升硬图 `moat-剩余` 的 `google/gemini-4-carbon`，余额用完即止；视频走 codebuddy `--model minimax-m4`，config 无 minimax provider 不进档位池）、`extract/translate/format/write/copy`→L0 轻量或 L1w `z-ai/glm-5.3-flash`、`code`/`math/summarize/analyze`→L1 主力、`reason`/`review`→L2 `xiaomi/mimo-v2.6-pro`（定生死才 L3 `minimax/m4`）。**真值以 `SKILL.md` 任务表与 `ask.py` 的 `TASK_MODEL` 为准**（`ask.py` 脚本本体本次未改，若路由残留旧 MOAT 型号以 `SKILL.md` 与 config 为准）。**L2 强判读为 `xiaomi/mimo-v2.6-pro`**（写作 94.2 全表最高、看图 95.5；价见 `prices.json`）。

**看图必须拆两类**：判断场景/位置/缺项 → 多模态模型；读铭牌型号、证书编号、小字 → 本地 OCR（通用模型读小字会编，结算照片靠它必错）。

**单一真相源**：显示名→真实 ID 只在 router 的 `ALIAS` 一处；换档只需改 `ALIAS` + config，不动任务表。

## 2. p* 门槛（什么情况下升档才划算）

```
p* = (c_w + v) / (c_s + v)        c=单次调用费, v=单次校验成本
```
- **有自动校验器**（能跑测试/能对账，v≈0）：`p* ≈ 1 / 相邻档倍率`。**倍率必须现算**：`py 技能/model-pack/scripts/check_pack.py --ratios`（按当前 prices.json 打印每档相对 L1 的倍数，带 updated 日期）。算出倍率后：`p* = 1/倍率`，弱档成功率低于它就别试，直接上强档。
- **要人眼判断**（v≈c_强）：`p* ≈ (1 + 1/倍率) / 2`。查 bug、谈合同、定报价直接上 L2/L3，别拿弱档试。
- **⚠ 这里不再记录任何历史倍率数字**（2026-12-12 清理）。原因：1017 在 0.32/1.28 ↔ 0.64/2.56 之间反复切（12-04 促销 → 12-07 收摊 → 12-12 又回来），写完第二天就错 35%+，而且过去三份裁决互相打架，越修越乱。**判据只有一条：先跑 `--ratios`，用输出的数字，报数时带 prices.json 的 updated 日期。**（旧版这里有一张按 0.64/2.56 算的表，含 qwen4-max 6.53×、m4 7.81× 等，已删——那些数字现在都错。）
- **别上 `gpt-5.6-luna` / `deepseek-v4-pro`**：AA 比 L1 还低（23.8 / 23），是降级不是升级。
- **同源失败不许重试**（同一组差异单元格 / 同一个异常栈 / 同一个缺文件），停手报老板。

## 3. 四条硬闸

① **连续两次失败特征相同 → 停手不升档**（先按 §1 分类，多半是 a/b/c 不是 d）。
② **同档最多重试 1 次且必须改输入**（原样重跑＝白花钱）。
③ **升档每次 1 档，最高到 L3**；L3=M4，**只做复核不复写**（从零重写＝同一件事付两遍钱）；七牛的 `opus`/`sol`/`haiku` 现在无余额不可用，要用时老板先充值。
④ **单任务累计达 `2 × 当前档单次` → 停手转人工**（见 §4）。

**12-03 审查补出的三条**：贵模型写的活被便宜基底改写＝白花钱（L3 产出直接交付）；基底＝任务模型时就地做完；L2/L3 是「低频但大批量」，一次判读 300 张图约 20 元。

## 4. 预算闸（唯一口径）

**全包只许这一个预算口径（2026-12-08 统一）：单任务累计达 `2 × 当前档单次` → 停手转人工。** 单次成本按 `prices.json` 现值（20K 输入 + 8K 输出口径）现算（价见 `prices.json`，不抄单价/单次价数字）。

- 旧版另写的「**L2 单任务 5 元 / L3 10 元**已作废**——它不是第二套闸，只是「一次判 300 张图」这类**明确的单次大批量活**的报批上限，需单独报批。
- **单次预计成本 > ¥5 必须先报**；批量/长文生成前报预估量级（字数 × 单价）让老板拍板。
- 验收必须附「月度预期账单」（按 §7 三段实测用量算）。

## 5. 复核纪律（最多两轮修-验）

- **复核闭环**：review 挑出的问题改完必须再跑一次，或逐条列「未采纳项 + 原因」；只审不回修＝走过场。**最多两轮**（修→验→再修→再验），第三轮还不过就转人工。
- **一个强模型审到底，不做多模型交叉**（老板原话「强模型做的事情用一个就行了」）。
- **它每条结论都是自报，必须 grep 原文核实再改**：实测 10 条里 6 条成立、1 条（单位换算方向写反）是硬伤。**先改零风险的文本硬错**（单位、预算闸、逻辑反向、失效的降级链），重新取价或改界面形态的留给老板拍板。
- **改完双检**：`check_slot_sync.py`（应 `OK 无漂移`）+ 残留 grep（旧说法应为空）。
- **用强模型审这套规则的做法**：① 组装输入 `cat 任务头 + SKILL.md + 关键 references` 合成一个文件（约 2.7 万字符 / 2.1 万 token，一次喂完，**不要分片**）。② 任务头必须附「已验证环境事实」（`delegate_task` 无 model 参数、`session_model_usage` 实测全是 L1、两平台缓存价差异等）——不附事实，强模型会按理想世界审。

## 6. 派工与 profile

```yaml
delegation:            # 子代理默认档（2026-12-27 真值，4 并发、无 fallback_providers）
  provider: custom:l0-轻量
  model: qwen/qwen-3.7-flash   # TokenPlus L0 轻量（非 MOAT）
  max_concurrent_children: 4
```
- 子代理**只读自己那片**（成本按 `prices.json` 现算），只写 `staging/<task_id>/`，主代理合并；超时重跑覆盖同路径防重复写表。验收**以清单行数编号为准**。
- `delegation` 现配 `l0-轻量`（`qwen/qwen-3.7-flash`）：只派草稿/抽取/机械短活；需要更强判断的子任务不要指望 `delegate_task` 自动升档（schema 无 model 参数），改走 `ask.py` / `codebuddy`。
- **经理是独立 profile，不是 delegation 的事**：模型写在该 profile 自己的 `config.yaml` 的 `model.default`（`hermes -p <名> config set model.default <id>`），默认跟主力同模型；换模型只能走 `ask.py` / codebuddy。
- profile 的 `config.yaml` 是**覆盖式**的（实测 21 行，**没有 `providers:` 段**）：主 config 用 `provider: custom`；经理 profile 必须用 `provider: openai` + 自己的 `.env`（`OPENAI_API_KEY` + `OPENAI_BASE_URL`），写 `custom` 直接报 `resolved without credentials`。**缺 `.env` 的 profile 换模型那一刻才暴露** → 复制一份能用的 `.env` 给所有 profile。切完逐个实跑 `hermes -p <名> -z "只回答两个字：可以"`；`经理体检.py` **查不出模型能不能用**。
- **免费档的代价是排队，不是零成本**：fair-share 限流是分钟级的（`RateLimitError` 带 `retry_after`，实测 200–350 秒）。老板抱怨「切模型要等好久」先查这条再查本地，给取舍「每省的钱 vs 等的时间」由老板定；完整取证口径在 **hermes-agent 技能**的 troubleshooting 参考里。并发上限 10、一批不超 8 个；免费档工具能力弱，派工时把约束写死。

## 7. 算账先取真值（别估算，查 state.db）

```sql
SELECT model, COUNT(*) n, SUM(input_tokens) i, SUM(output_tokens) o,
       SUM(cache_read_tokens) cr, SUM(reasoning_tokens) rt
FROM sessions GROUP BY model ORDER BY SUM(input_tokens) DESC;
```
- **`cache_read_tokens` 通常是压倒性大头**（实测 45 个会话：输入 1010 万 / 输出 189 万 / **缓存读 5.89 亿**）。只比挂牌单价会得出完全相反的结论——同模型跨平台 8.68 元 vs 46.58 元。
- **`state.db` 只是本机残留，不是全量账单**：实测本机 6.4 亿 vs 平台后台 69 亿，差 10 倍。它只用来算**用量结构**（三段占比 / 单次平均上下文），总额以平台后台日志为准。
- 算省钱量级：三段分别乘各自单价再加总，**别用混合单价糊一个数**。
- **账单的保险丝是缓存命中率，不是单价**：`cache_read / (cache_read + input)` 应稳定在 98%+；每周核一次。跌破 90% 先查上游是否改了缓存策略或 TTL，别急着换模型——那会在没人察觉的情况下把账单抬十倍。

## 8. 强推理模型：max_tokens 会被思考吃光

L3（以及任何 reasoning 模型）用 API 直调，`max_tokens` 是**思考 + 正文共用的预算**。给 9000 时 Opus 5.5 把 9000 全花在 reasoning 上、`content` 空串、`finish_reason: length`——等于花了钱没拿到结果。
- 写长文时 **`max_tokens ≥ 24000`** 且提示写「直接输出成品，不要复述分析过程」；**要正文 N 字就给 ≥3N**，只验通不通才用 `max_tokens=8`。
- 判据：`reasoning_tokens` 接近 `max_tokens` 且 `content` 为空 → 加预算重跑，别以为模型干不了这活。只要结论不要长文时反过来压：`reasoning_effort` low + 小 `max_tokens`。

## 9. 变更与位子生命周期

- 本包是**单一真相源**：改选型/改价只改本包 + 数据层两个台账，标日期与依据；**其他技能只写一行指针，禁止复制价格表**。
- **季度复核 / 换档重算必走四道闸（顺序不能跳）**：① 核榜单版本号（跨版分不可比，拿不准整表重抓）② 核模型是否 deprecated ③ 核平台模态（`input_modalities` 为准）④ 核平台实付价（一律 `actual_amount`）。
- **单位易错 100 倍**：价目表按「元/百万 token」，口语是「元/万 token」——`元/M = 元/万 × 100`；算出个位数或上万元先怀疑单位错。
- **对老板汇报用直白话**：不说「省钱档/质量档/位子①」。格式固定：「**默认就一个：X（价 Y，分 Z）**；要更强换 W（贵 N 倍，只在封面/成品时用）」。
- **位子生命周期＝在役 → 冷位（只降级不删）**：判定闲置需两条硬证据——`slot_map.json` 的 `consumers` 为空，且工作目录 `*.py/*.sh/*.ps1` grep 该 ID 零命中。证据齐才移进冷位，**禁止直接删**。换档同步改 SKILL.md 表 + catalog + slot_map 三处。
- 历史索引（不是现行）：旧 12 位子表 → `记忆/事实库/模型与价格/legacy-slot-map.md`；v4.1 实现文档 → `_archive/`；版本沿革 → `changelog.md`。

## 10. 档位自检（报「质量差 / 做一半停」时第一动作）

先查两处真值，别先怀疑提示词或技能：`grep -n "default:\|delegation" -A2 Hermes/data/config.yaml`
- **`model.default` 必须是 L1 及以上**（现 `deepseek/deepseek-v4.1-flash-1214`）。主会话基底每轮重发全量上下文；L0 轻量定位是草稿/抽取/机械短活（`delegation` 用它没问题），不作主会话长上下文基底。
- 改 `model.default` 只对**新会话**生效；子代理/经理下次启动生效。收口判据：新会话顶栏模型名是 L1 + 一条 `[用模]` 回执。

## 11. 备用位状态（2026-12-08 核）

`claude-haiku-5.5`（AA 37）／`moonshot-ai/kimi-k3.1-pro`（AA 47）／`claude-opus-5.5`（AA 59）——**七牛侧 403 `account_billing_suspended`，全部不可用，仅记录**；要用时老板先充值。`kimi-k3.1-pro` 在 TokenPlus 另有价（见 `prices.json`，`unlisted: true`），**2026-12-20 实测 TokenPlus 可调（200）**，但同分比 M4 贵近一倍 → 不设默认档，只在长文档评审偶尔用。**平台级故障不单独做切换设计**——老板有 WorkBuddy 额度兜底。

---

## 12. 补遗（2026-12-08 从旧碎片并入，原文未改）

### 12.1 p* 门槛的通用判据（承 §2）
- **通用判据 `p* ≈ 1 / 相邻档倍率`**（v≈0 时）：档间 3 倍就要 33% 成功率、5 倍就要 20%。旧的两档世界是 10 倍，所以门槛才只有 10%——**阶梯做缓了，门槛自动抬高，这就是「不能随便多试几遍」的数学原因**。
- 老板遇到的「Kimi 5 遍不如 GPT-6 一遍」属于人眼判断那类：人审场景门槛 ~0.55–0.6，弱档显然达不到。

### 12.2 子代理与 profile 补充（承 §6）
- **4 个经理 profile 默认跟主力同模型**；要省钱可在各自 profile 单独设 `model.default`。
- **派子代理现走 L0 轻量**：`delegation.model` 现为 `qwen/qwen-3.7-flash`（provider `l0-轻量`），与主会话基底（L1 `deepseek/deepseek-v4.1-flash-1214`）不同级；要换模型走 `ask.py` / `codebuddy`。
- **并发纪律**：`delegate_task` 上限 10，一批不超 8 个，跑完再下一批（限流时排队）。
- **免费档工具能力弱于主力**：派工时把约束写死（只做这一步、别改文件、哪里不许写），别指望它自己拿握分寸。
- **机械批量用 `qwen/qwen-3.7-flash`，判断活派 L1**。

### 12.3 算账的字段坑（承 §7）
- `sessions.model_config` 里的 `_usage_anchor` 是 **float（累计 token 数）不是 dict**，`anchor['prompt_tokens']` 会 TypeError；要分项就用 §7 的列。

### 12.4 max_tokens 的补充判据（承 §8）
- 只验通不通用 `max_tokens=8`；**要看到真实文字给 `max_tokens ≥ 64`**。

### 12.5 变更与复核补充（承 §9）
- 收口前跑 `python scripts/check_slot_sync.py`（**非零＝有技能还咬旧 ID**）。
- 改这套规则前先备份：`cp -r model-pack _归档/model-pack.bak-<时间戳>`。
- 库整理规则 → `技能/memory-system/references/技能与库整理规则.md`。
