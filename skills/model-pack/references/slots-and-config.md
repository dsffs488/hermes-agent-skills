# 档位与配置（真值 · 改档 · 切换 · 排障）

> ⚠ **平台口径已变（2026-12-27 起）**：主平台切回 **TokenPlus（`https://api.tokenplus.cn/v1`，国内直连不走代理，`key_env: HERMES_PROVIDER_TOKENPLUS_API_KEY`）五档**；MOAT / Command Code 为 **2026-12-14～12-26 历史主平台**，现仅 `moat-剩余`（用剩余算力、非主平台、用完即弃）与 `claude-形状`（MoAT `anthropic_messages`）两段保留。本页正文里出现的「主力走 MOAT / TP 只烧剩余 / L0 免费 flint 池」都是历史口径，不要照抄。当前平台与用模口径以 `SKILL.md` §现行档位 + `config.yaml` 为准；价真值 → `../prices.json`（`updated: 2026-12-27`）。`references/质量分-多榜交叉-20261220.md` 为 2026-12-20 快照（其「37 个 id 分组」与 MOAT 归属均为当时口径）。⚠ 旧记「31 个 id 有 11 个 MoAT 调不通、含 haiku-5.5 / opus-5.5 / sol / kimi-k3.1-pro」**已彻底作废**——那是拿自己登记的 id 子集当全库得出的错判（历史教训）。
> 本页吸收自：`current-slots.md`、`runtime-config.md`、`model-pack-ops.md`（2026-12-08 合并）
> **真值只在一处**：`$HERMES_DATA\config.yaml`（结构见 §1.2，本页不抄 yaml 值）；价 → `../prices.json`；派单表 → `ask.py`。与 config 冲突以 config 为准。

## 1. 现行真值（2026-12-27 核 config.yaml）

### 1.1 五档（provider slug ＝ 选择器表头；2026-12-27 起主平台 = TokenPlus）

> **档位真值只在 `$HERMES_DATA\config.yaml` 的 `providers.<slug>`**（`model`＝现行首选、`models`＝备选池、`base_url`＝端点）；本页不再抄模型 id。现读用 `py $SKILLS\model-pack\scripts\换档.py --list`，换档用 `换档.py <slug> <model-id> [--dry]`（自动同步 6 份工位 profile 并自检）。价见 `../prices.json`，相对 L1 倍率现算 `check_pack.py --ratios`。档位用途：L0 轻量＝草稿/抽取/格式化/批处理；L1 主力＝默认高频活（能读图）；L1w 写作＝写作/翻译/静态图；L2 强判读＝难判读/长文复核；L3 定生死＝关键复核（定完立刻切回 L1）。

**其余三段（config 共 8 段）**：`moat-剩余`（base_url commandcode，模型 `recursive/flint-v1.1:free` / `reflection/beam-contributor:free` / `subquadratic/subq-savant-1.4` / `stealth/crux-alpha:free` / `google/gemini-4-carbon`——**只放 TP 没有的 id**，2026-12-27 去重，混入 TP 已有 id 会让辅助链路按 id 绕过主平台）＝**用剩余算力、非主平台、用完即弃**（硬图可用其中 `google/gemini-4-carbon`）；`claude-形状`（MoAT，`anthropic_messages`）同样非主平台；`千问MaaS`（`maas.qianwenaiapi.com`）只供图像/视频/音频/3D/向量/OCR/翻译，现 `enabled: false`、`_status: retired`（**别删**），不进聊天选择器与主链。

**已撤销的档位**（2026-12-14 撤，历史）：`L1b 高质`、`L2r 独立读图`、`L3b/L3c`；**另：`L2 视频位` 已撤（视频走 codebuddy `--model minimax-m4`，不进 config 档位池）**。MOAT 旧档 `L0 免费` 已由 TokenPlus `l0-轻量` 取代。

**现行绑定**（2026-12-27 核 config）：`model.default` = `deepseek/deepseek-v4.1-flash-1214`，`model.provider` = `custom:l1-主力`；`delegation.provider` = `l0-轻量`，`delegation.model` = `qwen/qwen-3.7-flash`（`max_concurrent_children: 4`，无 `fallback_providers`）。子代理默认走 L0 轻量档（不与基底同级）；升档走 `ask.py` 或 `codebuddy`。

**应急档纪律**：L2/L3 选中后该会话每轮按全量上下文重发 → 用完立刻切回 L1；连续两轮还在强档，先怀疑是忘了切。

**价格**：TokenPlus 实付价（`actual_amount`，人民币计价），真值看 `prices.json`（现 `updated: 2026-12-27`）。**取价链路（铁律 7）**：主平台真源＝TokenPlus portal `https://www.tokenplus.cn/portal/api/v1/models`（免鉴权，`pageSize`≤20 翻页，取 `pricing.*.actual_amount`），跑 `py 技能/model-pack/scripts/抓TP价目.py --write` 回写 `prices.json`；`fetch_prices.py` 只抓旧快照、不当取价源。历史 MOAT 价目在 `references/moat-prices-<日期>.json` 与 `_备份/model-package-20261227-preTokenPlus/prices.json`。报价格必带 `updated` 日期。

### Claude 系在 MoAT（非主平台）：「Claude 形状」provider 段

MoAT 的 Claude 系走 `/inference/v1/messages`（Anthropic 形状，`api_mode: anthropic_messages`），**走 `/chat/completions` 会回 400「not supported on this endpoint」**。该段 2026-12-20 新增、现仍在 config（8 段之一），但 **MoAT 非主平台**（TokenPlus 无 Claude），仅作剩余算力/按需通道：

```yaml
providers:
  Claude 形状:
    base_url: https://api.commandcode.ai/inference/v1
    api_mode: anthropic_messages          # 内置支持的取值，见 agent/agent_init.py::_EXPLICIT_API_MODES
    key_env: HERMES_PROVIDER_COMMANDCODE_API_KEY
    api_key: ${HERMES_PROVIDER_COMMANDCODE_API_KEY}
    models: [claude-opus-5-5, claude-haiku-5-5, claude-sonnet-5-5, claude-fable-5-2]
    model: claude-haiku-5-5
    name: MoAT (Anthropic 形状)
    discover_models: false
```

**默认基底＝`custom:l1-主力` + `deepseek/deepseek-v4.1-flash-1214`（TokenPlus）**（2026-12-27 由 `-1017` 换 `-1214`）。要用 Claude（走 MoAT 剩余算力，需代理台湾节点，见下）时临时指定：

```bash
hermes -z "..." --provider "claude-形状" -m claude-haiku-5-5
```

实调验证（2026-12-20）：`hermes -z "只回复两个字：可用" --provider "claude-形状" -m claude-haiku-5-5 -t ""` → 返回 **可用**。

> 老板口径（12-20）：**暂时不用 Claude** —— 有模板的活不需要这么好的模型，等真要高质量自由生成时再切。

**平台状态（2026-12-27 核）**：**TokenPlus（`api.tokenplus.cn`）＝主平台** —— 五档段 `l0-轻量`/`l1-主力`/`l1w-写作`/`l2-强判读`/`l3-定生死`（`name: TokenPlus`），国内直连不走代理（12-20 实测 46/46 可调；12-14「已停用」为已撤误判）；**MOAT / Command Code** 自 2026-12-27 起非主平台（2026-12-14～12-26 为历史主平台），仅 `moat-剩余` 与 `claude-形状` 两段保留用剩余算力；**七牛（`api.qnaigc.com`）停用**（403 `account_billing_suspended`）；**DS 官方**不在主 config 五档内；**千问 MaaS `retired`**（`enabled: false`，保留别删）。判活按 (平台,id) 查：`py 技能/model-pack/scripts/探测可调性.py`（若仍跑 MOAT 项会消耗 MOAT 剩余额度，属历史平台探测）。

### 1.2 config 结构（字段说明；值以 `data/config.yaml` 为准）
```
model:      default（真实模型 ID）/ provider（绑哪个段，决定按钮显示 slug 还是模型名）/ max_turns
providers.<slug>:  base_url / api_key（${ENV}）/ api_mode / models[]（真实 ID）/ discover_models
delegation: provider / model / reasoning_effort   # 子代理唯一能到的模型
```
显示即真实名（无别名层）；一个 provider 只能一个 base_url，两平台必须拆不同 provider。
- 表头名只能靠 slug 本身（`label`/`display_name`/`title`/`name`/`description` 五键全被忽略）；slug 可带空格与中文，shell 里 `-m` 一律加引号。
- 改档位＝新建 provider + 删旧（逐个 `hermes config unset 'providers.<旧名>.<键>'`）；`config.yaml` 写保护，只能 `hermes config set`。

### 1.3 架构铁律：关键路径上不许有自建常驻进程
本地路由代理（`model_pack_router.py` + `127.0.0.1:8787`）**永久否决**，判据只有一条：**它挂了，正常对话还能不能发出去？不能＝不可接受的单点**。档位必须由 provider 段 + base_url 表达；`ask.py` 这类用一次退一次的脚本可以留。可见集＝`ui-preferences.json` 的 `hermes.desktop.visible-models`（只放五档）；⚠️ 桌面 app 真正读 Electron localStorage（`data/desktop-user-data/Local Storage/leveldb/*.ldb`），该 json 只是镜像。

## 2. 改档与切换

### 2.1 半月更新四步（老板口径：半个月一次）
① 拉真价 + 查 AA 分：跑 `py 技能/model-pack/scripts/抓TP价目.py --write`（TokenPlus 实付价回写 `prices.json`；旧 `fetch_prices.py --md` 只出旧快照不作回写源）；**AA 分回 artificialanalysis.ai 官网核**，AA 的 `$/任务` 按官方价算、**一律用我方采购价重算**。
② 定档：每档比下一档更强且更贵，备用位 AA ≥ 本档主档；**名字带 Pro 不代表强**（`deepseek-v4-pro-0813` AA 23 < 1017 的 32）；只高 11 分却贵 12 倍别当通用升档，改按能力维度定用途。
③ **换档＝改一处真值 + 跑一条命令**（2026-12-27 收敛，取代原「改四处」手工同步表）：

```
py $SKILLS\model-pack\scripts\换档.py <slug> <model-id> --dry   # 先看 diff
py $SKILLS\model-pack\scripts\换档.py <slug> <model-id>          # 实跑
```

脚本自动备份 config、改主 config、同步 `model.default` 与 6 份工位 profile、校验并打印改前→改后摘要。`LEVELS` / `TIERS` / `plugin.js` / 文档一律从 config 现读，不再手工同步副本。

> **面板 `provider` 字段是 slug、不是真实段名**：`plugin.js` 里 `{model, provider: 'l1-主力'}` 的 `provider` 必须与 config 的 provider 段名逐字一致——它靠 `config.set model = '<model> --provider <slug>'` 切档，对不上就切失败。
> **⚠️ 段名一律不得含空格（2026-12-27 事故根因）**：这条切档串是**空格分隔**的，客户端 `pickerModelMutation()` 用 `split(/\s+/)` 要求恰好 `[model, '--provider', provider]` 三段；段名带空格（如旧 `l1-主力`）→ 解析返回 `null` → 客户端不再转成 canonical 的 `session.mutate`，而是把已废弃的 `config.set{key:'model'}` 原样发出 → 网关 busy 守卫硬拒 `use_session_mutation_model` → 面板显示「模型切换失败」。段名用 `l1-主力` 形式；改完跑 `py 工作区\scripts\索引\picker切档自检.py`。
>
> **L0 现为 `l0-轻量`（`qwen/qwen-3.7-flash`，非 0 元免费池）**：现行 config 仅 1 个模型；`l1-主力` 挂 `-1017` 默认 + `-1214` 池内备选。旧「L0 允许挂多个 0 元模型」是 MOAT `:free` 免费池时期（2026-12-14～12-26 历史）判据，勿照搬；`check_pack.py` 判据以其脚本现值为准。
④ 验真：选择器真值（`build_model_options_payload(..., explicit_only=True)`）+ 每档实跑一次（带 `--provider`），缺一条不算完。

### 2.2 选择器可见集（走前端显示设置，不点鼠标）
落点 `ui-preferences.json` 的 `hermes.desktop.visible-models`（`provider::model` 数组），**必须用 `ui_preferences.write_preferences(..., path=store_path())` 写**（带锁 + 原子写 + revision+1）；直接改 json 可能顶掉 revision。`known-models`＝见过的全集：不在 visible 但在 known＝隐藏，不在 known 的新模型＝默认显示 → **收 visible 前先灌 known**。
- 前端 ≠ 全局：只影响本机桌面端选择器，`hermes model`/子代理/经理照旧看全量；要一起管住才动 config 的 `discover_models: false` + `models:` 白名单。验收不开界面：用 `模型显示预演.py` 复现 `resolveVisibleKeys`，数字对不上别落笔；backend 真值对了界面还错 → 问题必在前端 localStorage，改文件是白改。
- **两层分开维护，撤一层不许连另一层一起撤**：`models:` 是「池」（CLI/子代理可选范围），`visible-models` 是「显示」；收窄 UI 时别顺手回滚 `models:`，否则池退化成只剩默认一两个且**不报错**。判据：管眼睛＝前端，管 CLI/子代理＝config。`providers.nous` 白名单**无效**（`_UNCAPPED_PICKER_PROVIDERS` 不设上限）；完整排障 → `hermes-agent/references/model-selection-ui.md`。

### 2.3 切模型 / CLI / 会话级覆盖
- 会话内 `hermes model`；改默认 `hermes config set model.default <id>`；改完**重启 gateway**，否则旧会话仍按旧 ID 发请求。CLI 必须带 `--provider`（例：`hermes -z "问题" --provider "l3-定生死" -m "minimax/m4"`），少了它发给默认 provider → `HTTP 404 model not found`；`provider: custom` 时必须删掉 `model.base_url`，否则还指向 nous。
- **会话级覆盖：config 改了，这个会话不一定跟着变**。会话自己存 `model` + `model_config.provider` + `gateway_runtime{provider,base_url,model}`，任一处是旧值就仍按旧模型计费。切当前会话：先备份 `state.db`，再把四处一起 UPDATE（`sessions.model`／`model_config.provider`／`gateway_runtime.{provider,base_url,model}`／`billing_*`）；只改 `model` 不改 provider/gateway_runtime＝给付费端点发免费模型 ID；改完重启会话/gateway。
- 账单纪律（老板明令）：免费档在时主 agent 自己也要切；开长会话前先查有没有会话在跑付费档。

### 2.4 两个易误判的机制
**推理强度不在 `sessions.model_config` 里**，另存 `state.db` → `state_meta`，key＝`gateway.local_policy.v1:<session_id>`，value 的 `policy.config_json` 解出 `agent.reasoning_effort` 与 `session_pins.reasoning`。铁律：① **找「设置存在哪里」时搜值不搜键**（key 里没有 `reasoning` 字样，`LIKE '%reason%'` 得空集会误判「没持久化」；要扫全库 TEXT 值）；② **UI 显示 `max` 不一定是用户选了 max**：`ultra` 在 OpenAI 兼容线路上被 clamp 成 `max`，先排会话里是否留着 `ultra`。优先级：`reasoning_overrides` > 全局 `agent.reasoning_effort` > 会话 pin；验真值用 Hermes 解析链。
⛔ **不许用「锁死档位」绕开 bug**（老板明令：「有 bug 修 bug，不能通过限制我的选择来解决问题」）：先定位存储位置 → 找出哪一步没提交 → 改数据或修代码；`reasoning_overrides` 只在老板要求「全局锁一档」时才写。两个 CLI 坑：`config set` 嵌套键含 `/` 会写坏 YAML（带斜杠模型名改用 python 改 yaml）；`agent.reasoning_effort` 报「not a recognized config key」但确实会被读。
**切模型慢＝context_length 探测**：判据是 `HERMES_HOME/context_length_cache.yaml`（键 `模型id@base_url: 数值`）里没有目标模型（有缓存毫秒级，没有则每次重探到 5s）。**「切模型慢」几乎总能定性成这一条**；用 `get_model_context_length` 探真值写进去，**只写探测出来的真值**（编数字会让上下文预算算错），**换模型时顺手补一行**。别混淆：切完生成慢/429＝限流；切换动作本身慢＝本条。

## 3. 排障
| 现象 | 原因 | 修法 |
|---|---|---|
| 所有会话「模型服务商正在响应中」 | 会话 `gateway_runtime.base_url` 指向失效地址 | §3.1 |
| 切了报 `HTTP 404 model not found` | 少了 `--provider`，或该 provider 的 `models` 没这个 ID | 补 `--provider`；`hermes config get providers` 核对 |
| 看不到某档／表头改了界面还旧／改了 visible 下拉没变 | `visible-models` 没写／旧 slug 没删／前端 localStorage 旧 | 写 ui-preferences、unset 旧 slug；仍不对就**完全退出 Hermes（托盘退出）再开**；急用直接收窄 `providers.<名>.models`（立即生效），`discover_models: false` 放最后 |
| 账单暴涨 | 缓存命中率掉了／主力档跳到贵档 | 查 `cache_read_tokens` 占比与 `model.default` |
| 「L0–L3 全看不到」 | `model.provider` 绑错段（绑 `custom` 显示模型名，绑档位 slug 才显示档位名） | 先查 `model.provider` |

### 3.1 会话指向失效地址（最要命）
某个会话永远转圈、新开的正常＝它把 `gateway_runtime.base_url` 钉住了；备份 `state.db` 后用 python 把命中失效地址的 `gateway_runtime.*` 与 `provider` 一起 UPDATE 成现行值，再让老板新开会话验证。
七牛/推理模型专项判据（`max_completion_tokens` 参数名被包成 502、`finish_reason=length` 空正文）→ 本页 §2.4 / §3 故障表、`routing-and-channels.md` §3.5；七牛现在无余额，要用时老板先充值。

## 4. 选型判据与备用位
- **判据＝每 1 分 AA 的实付价**（单次价 ÷ AA 分）：同分优先便宜平台，跨档才谈能力；**不比国籍**（国外贵得不合理就不用）。算例 → `selection-and-pricing.md` §3.1。
- **终审走 L3 `minimax/m4`**（2026-12-27 起现行 L3；旧 `google/gemini-4-carbon` 为 MOAT 历史 L3，现仅在 `moat-剩余` 段作硬图/剩余算力备用）；旧比价几句是 12-08 快照，现价见 `prices.json`；opus 不设默认档，Kimi 仅当 L3 判不了时手动切。**Qwen3.8 Max 分数打架**（34 与 56）**不入档**。**`/v1/models` 只是候选池**，新模型必须真跑一次。
- **主会话基底默认 L1**（`model.default` 为 `-1017`），`delegation` 现为 `l0-轻量` `qwen/qwen-3.7-flash`（4 并发、无 fallback）：旧「L0 是 reasoning 模型、长输出退化」针对 MOAT flint `:free` 历史模型；现 L0 轻量为 `qwen/qwen-3.7-flash` 只做草稿/抽取/机械短活，主会话长上下文基底仍走 L1。
- **备用位（不上选择器，故障或能力不足时手动切）**：主平台 TokenPlus 内优先选——L1 池内备选 `deepseek/deepseek-v4.1-flash-1214`，或按能力维度在 TokenPlus 目录内选（价见 `prices.json`）。**七牛已停用（403 billing suspended）**；MOAT 仅 `moat-剩余`（如硬图 `google/gemini-4-carbon`）与 `claude-形状`（Claude 系 messages 端点，需代理台湾节点）用剩余算力、非主平台、用完即弃，不作主链常规备用位。
- **⛔ 禁用判据不看“分数低于 L1”这句话本身**——分数与价随时变，写死清单第二天就错。禁用只留一条可算的判据：**跑 `py 技能/model-pack/scripts/评分.py`（TokenPlus 实价口径；旧 `--moat` 参数为 MOAT 专用历史参数，不再作现役用法）**，每元得分（分/元）落在同维度末位且无专长优势的，不入档。历史上的 `gpt-5.6-luna`、`deepseek-v4-pro`、`gemini-4-argon`（71s 慢）都是这么被筛掉的；但**不要把 `glm-5.3-flash`、`mimo-v2.6-pro` 当成“低分禁用”**——它们分别是 L1w 和 L2 的现役主档，旧的「禁用」写法是只看总分不看每元、不看维度得出的误判，已删。

## 5. 取价与成本核对
- `prices.json` 是唯一价源（tokenplus portal `actual_amount` 实付；七牛价走公开 `web-api.qiniu.com/.../inapi/v2/models`，口径见 `platform-and-recipes.md` §1.2）；OpenRouter／LiteLLM／models.dev 只作范本，**不得取其价当国内实付价**。
- **价格会跳**（实测主力档历史上曾同日调价）：涉及钱的结论先核 `prices.json` 的 `updated` 日期，必要时跑 `py 技能/model-pack/scripts/抓TP价目.py --write` 现抓回写并写明时刻。取价走 API 不信 portal 网页（页面说明常与实际计费不一致）——**抓不到网页不是网络故障，换 API**。
- 成本核对查 `state.db`（按 model 聚合 `input/output/cache_read_tokens`）：`cache_read_tokens` 占比从 ~98% 掉到 50% 以下＝长上下文反复重算、账单翻十倍，优先查是否换了没有缓存价的模型；月度与平台后台对总量，差额不为 0 先查原因。

## 6. 指针
档位与硬规则速览 → `../SKILL.md`；派单/通道/回执/额度 → `routing-and-channels.md`；分项能力 → `selection-and-pricing.md` §2。

# 0.1 现行档位（速览）

> **旧版（2026-12-08）的 tokenplus 四行表已删**——口径作废（平台、模型、价全变）。现行五档一律看本页 §1.1（或直读 `config.yaml` 的 `providers`）。旧表原文在 `../references/changelog.md` 的历史节里查。

