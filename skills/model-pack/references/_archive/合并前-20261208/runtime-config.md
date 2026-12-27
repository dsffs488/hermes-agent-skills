# 运行时配置（切模型 / 选选择器显示 / 推理强度 / 排障）

> 速查卡在 SKILL.md。改配置、切模型、'改了不生效'时读这里。

## 1. 现在跑什么 / 怎么切（以 config.yaml 为真值）

配置在 Hermes 主目录 `data/config.yaml`，2026-12-03 实测（改前先读它，别抄旧文档）：

```yaml
model:
  default: deepseek/deepseek-v4.1-flash-1017   # = L1 日常主力
  provider: custom
  api_mode: chat_completions
  reasoning: low
providers:
  custom:                       # tokenplus：L1 / L2 都在这
    base_url: https://api.tokenplus.cn/v1
    api_mode: openai
    models: [qwen/qwen-3.7-flash, deepseek/deepseek-v4.1-flash-1017, deepseek/deepseek-v4-pro]
  qiniu:                        # 七牛：L0 + L3 + 海外备用
    base_url: https://api.qnaigc.com/v1
    api_mode: openai
    models: [qiniu/conatus-free, openai/gpt-5.6-luna, openai/gpt-6.2-sol,
             anthropic/claude-opus-5.5, anthropic/claude-haiku-5.5]
  # L0–L3 四档：每档独立 provider 段（slug 即选择器显示名），只挂 1 个模型
  "L0 免费":
    base_url: https://api.tokenplus.cn/v1     # 2026-12-06 从 qnaigc 切到 tokenplus
    api_key: ${HERMES_PROVIDER_L1_F0961795_API_KEY}   # 与 L1 同一把 tokenplus key
    discover_models: false
    models: [teleai/xing4.1-preview:free]
  "L1 日常主力":
    base_url: https://api.tokenplus.cn/v1
    discover_models: false
    models: [deepseek/deepseek-v4.1-flash-1017]
  "L2 读图长文":
    base_url: https://api.tokenplus.cn/v1
    discover_models: false
    models: [qwen/qwen4-max]
  "L3 定生死":
    base_url: https://api.qnaigc.com/v1
    discover_models: false
    models: [openai/gpt-6.2-sol]
delegation:                     # 子代理用最便宜的可用档
  provider: custom
  model: qwen/qwen-3.7-flash
  reasoning_effort: low
```

- **当前在用**：下拉里 4 个基底；默认直连仍是 `deepseek/deepseek-v4.1-flash-1017` @ tokenplus。
- **显示即真实名**：选择器传的就是 `deepseek/deepseek-v4.1-flash-1017` 这种真实 ID，上游直接认，没有别名层。
- **CLI 用法**：`-m "deepseek/deepseek-v4.1-flash-1017" --provider custom`（或 `--provider qiniu`）；档位名（如 `L1 日常主力`）也能选，那只是 provider slug。
- **换模型记住**：`provider: custom` 时必须删掉 `model.base_url`，否则还指向 nous。
- **切换**：`hermes model` 会话内切；改默认用 `hermes config set model.default <id>`（**不要手改 config.yaml**，agent 直接改会被安全策略拒）；改完**重启 gateway**，否则旧会话仍按旧 ID 发请求。
- **⚠️ 会话级覆盖：config.yaml 改了，这个会话不一定跟着变**。每个会话在自己的记录里存 `model` + `model_config.provider` + `model_config.gateway_runtime{provider,base_url,model}`，只要有一处还是旧值就仍按旧模型计费（实测：config 默认已是免费档，某会话却一直跑在 tokenplus 付费档上，`_usage_anchor.prompt_tokens` 累计 48 万）。查真值：
  ```python
  # $HERMES_DATA\state.db
  import sqlite3, json
  rows = sqlite3.connect(DB).execute(
      "SELECT id, model, model_config FROM sessions ORDER BY last_activity_at DESC LIMIT 5").fetchall()
  # model_config._usage_anchor.prompt_tokens = 该会话累计输入 token（判断账单体量）
  ```
  切**当前会话**：先 `cp state.db 工作区\_备份\state.db-model切换前-<日期>.db`，再把四处一起 UPDATE——`sessions.model`、`model_config.provider`、`model_config.gateway_runtime.{provider,base_url,model}`、`billing_provider`/`billing_base_url`。只改 `model` 不改 provider/gateway_runtime，等于给付费端点发免费模型的 ID。改完重启会话/gateway 才生效；桌面端显示不变就重启一次。
- **账单纪律（老板明令）**：老板对 token 账单敏感——「多用经理和子代理的免费模型，不让我受不了账单」「你的模型也切换」。免费档在时**主 agent 自己也要切**，不只子代理；开长会话前按上面的 SQL 查一眼有没有会话在跑付费档且 `prompt_tokens` 已经很大。
- **生成类**（图像/视频/TTS/3D/OCR）：Hermes **无内建工具**，走本机 ComfyUI `127.0.0.1:8188` + 技能 `media-ops`。

> ⚠️ 旧文档写「默认 deepseek/custom/tokenplus」是 11-20 快照，**已作废**。§2 的 deepseek-1017 是 **tokenplus 池里的默认档**，不是全系统现役默认——两个"默认"别混。

### 1.1 选择器只显示想看的模型（2026-11-28 老板定：走前端显示设置）

**首选做法：改前端「编辑模型…」的勾选，程序化写它的存储文件，不点鼠标、不改 config、不重启。**

- 落点：机器级共享偏好 `%HERMES_HOME%\ui-preferences.json`（本机 `$HERMES_DATA\ui-preferences.json`），键 `hermes.desktop.visible-models`（值 = `provider::model` 的 JSON 数组）。它在桌面端 `SHARED_KEYS` 里，是“离开 localStorage 去共享仓”的键。
- **必须用模块写**：`hermes_cli.ui_preferences.write_preferences({KEY: json}, path=store_path())` → 带锁 + 原子写 + revision+1；桌面端 watcher 轮询 revision 自动同步。直接改 json 文件可能顶掉 revision，前端不跟。
- 配套键 `hermes.desktop.known-models`（用户见过的全集）：**不在 visible、但在 known 里的 = 隐藏；不在 known 里的新模型 = 默认显示**。所以裁员只需从 visible 里删，known 不用动。
- provider 前缀就是选择器里的 slug（本机 tokenplus 是 `custom::`，nous 是 `nous::`）；只改目标前缀，其余 provider 的勾选不动。
- 脚本：`工作区\scripts\索引\模型显示勾选.py`（备份→只裁 `custom::`→写回→回读校验）；预演脚本 `工作区\scripts\索引\模型显示预演.py`（不开界面就能算出最终会显示哪些）。（归档说明：上述历史脚本已不在该位置，`$WORKSPACE` 下已检索不到 `模型显示*.py`，仅作历史记录保留，不要按此路径调用。）

**四条纪律（漏一条就白干）**：

1. **先找持久化落点，再动手**：UI 里的勾选/开关类需求，一律先定位它存哪（`SHARED_KEYS` → `ui-preferences.json`；否则 localStorage；配置项 → `config.yaml`），**写设置一次到位，不要用鼠标逐项点**。逐个点既慢又容易点错，老板明确否过这种打法。
2. **收 visible 前先灌 known**：`resolveVisibleKeys` 把「不在 known 里的模型」当新上线**默认显示**。只删 visible 不补 known，新模型会自己冒出来。顺序＝先把当前全部 `provider::model` 并进 known，再收 visible。
3. **前端 ≠ 全局**：前端设置只影响**本机桌面端选择器**；`hermes model` CLI、子代理、经理层照旧看全量。要连它们一起管住才动 config 的 `discover_models: false`——老板的口径是「经理和子代理都用主力，看到就看到」，所以默认只改前端、不动 config。
4. **验收不用开界面**：用预演脚本复现 `resolveVisibleKeys` 规则打印最终显示集合（当前 providers ∩ visible，扣除 provider 级 sentinel `slug::`）；数字对不上就别落笔。

**改了 visible-models（revision 已 +1）下拉却没变怎么办**（实测踩过）：写入成功 ≠ 界面立刻采用——桌面端还有一层 localStorage 缓存，且选择器组件可能已经缓存了旧列表。**排查顺序**：
① 先用 `build_model_options_payload(load_picker_context(), explicit_only=True)` 看后端真值是不是真少了（这一步是唯一可信的判据）；
② 后端已少、界面还多 → 重启桌面端，或让老板重新打开选择器；
③ 等不了就直接收窄 **config 的 `providers.<名>.models`** —— 对下拉立即生效，而且连 CLI / 子代理一起管住；
④ 最后才动 `discover_models: false`。

> 老板报「下拉里还是一堆模型」时，别先解释机制，先查①②，再直接做③——他要的是少几个选项，不是听原理。

**次选（仅当需要连 CLI / 子代理一起管住时）**：config 层写 `discover_models: false` + `models:` 列表 = 硬白名单，连 `hermes model` 也只显示这几档；`model_catalog.excluded_providers: [slug]` 隐藏整个 provider 行。

- `providers.nous` 白名单**无效**：nous 行由门户 curated 目录生成，代码里明确不设上限（`_UNCAPPED_PICKER_PROVIDERS`），写白名单实测不裁 —— nous 只能用前端勾选。
- 改 `data/config.yaml` 前先备份到 `工作区\_备份\`，改完 `yaml.safe_load` 回读 + 断言（api_key 未丢、`model.default` 未动），再跑 `build_model_options_payload(load_picker_context(), explicit_only=True)` 验证输出条数。

**两层分开维护——撤一层不许连另一层一起撤**：`config` 的 `models:` 是「池」（CLI 能选到的范围），`visible-models` 是「显示」（老板看到几个），两件事互不替代。收窄 UI 时**不要顺手回滚 config 的 `models:` 列表**，否则 `custom` 池会退化成只剩默认那一两个，`hermes model` 里再也切不到其它档，且**不会报错**，直到有人要用才发现。真要退回「只改前端」的状态，只撤 `discover_models: false`（放开自动发现），`models:` 里的 9 档留着无害——它们是可选池，不是白名单。

反过来也成立：只写 `visible-models` 动不了 CLI 和子代理，它们仍看全量。判据是「这件事管的是谁」——管老板的眼睛＝前端；管 CLI/子代理/经理的可选范围＝config。两边都改就要两边都验（前端用预演脚本、config 用 `build_model_options_payload` 数条数），别只验一边就宣布做完。

## 1.2 推理强度（reasoning effort）的存储与诊断

**它不在 `sessions.model_config` 里**。另存一处：

```
state.db  →  state_meta 表
  key   = 'gateway.local_policy.v1:<session_id>'
  value = JSON → ['policy']['config_json'] → JSON 字符串 → 再 json.loads
          → {'agent': {'reasoning_effort': 'medium', ...},
             'session_pins': {'reasoning': true}}
```

读法（只读模式，别直接开写）：

```python
import sqlite3, json
con = sqlite3.connect('file:$HERMES_DATA/state.db?mode=ro', uri=True)
for k, v in con.execute("select key,value from state_meta where key like 'gateway.local_policy.v1:%'"):
    cfg = json.loads(json.loads(v)['policy']['config_json'])
    print(k.split(':',1)[1][:24], (cfg.get('agent') or {}).get('reasoning_effort'),
          (cfg.get('session_pins') or {}).get('reasoning'))
```

### 三条诊断铁律

1. **找“设置存在哪里”时，搜值不搜键**。`state_meta` 的 key 是 `gateway.local_policy.v1:...`，里面根本没有 `reasoning` 字样——用 `key LIKE '%reason%'` 查会得到空集，进而误判“设置根本没持久化”。正确做法是**扫全库所有 TEXT 列的值**：逐表逐列 `WHERE <col> LIKE '%<关键词>%'`，命中的才算真位置。（本次实测就是靠这一步才从“会话设置不落盘”的错误结论里爬出来。）
2. **`sessions` 表只存模型路由**（`model` / `model_config.provider` / `gateway_runtime`），不存推理强度；两层各管一事，别因为一层没有就断定另一层也没有。
3. **UI 显示 `max` 不一定是用户选了 max**。`ultra` 在 OpenAI 兼容线路上会被 clamp 成 `max` 发出（`EFFORT_LADDER` 里 ulra 在 max 之上，回退到最近更弱档）。所以“我没选 max 却看到 Max”先排两件事：① 那个会话里是不是留着 `ultra`；② 是不是进了 `Ultra→Max` 的夹紧显示。

### 验真值（别靠读配置就下结论）

````python
# 用 Hermes 自己的解析链算出“实际发出去的 effort”
from hermes_constants import resolve_reasoning_config
from agent.reasoning_effort import clamp_effort, route_supported_efforts, requested_effort
rc = resolve_reasoning_config(cfg, model)              # cfg = yaml.safe_load(config.yaml)
wire = clamp_effort(requested_effort(rc),
                   route_supported_efforts('custom', model, 'chat_completions', base_url))
````

优先级：**per-model `reasoning_overrides` > 全局 `agent.reasoning_effort` > 会话 pin**。要改全部会话的上限就动前两项；会话里 `/reasoning` 会写 `session_pins.reasoning=true` 把它铉住。

### ⛔ 不许用“锁死档位”绕开 bug（老板明令）

遇到“设置老是回弹/切会话就变”时，**禁止**往 `agent.reasoning_overrides` 里把某个模型钉死某一档来“止血”——那不是修 bug，是拿胶带堵住老板的选择权（原话：“有 bug 修 bug 不能通过限制我的选择来解决问题”）。正确路径：先定位真实存储位置（上节）→ 找出是哪个会话/哪一步没提交 → 改数据或修代码；`reasoning_overrides` 只在老板主动要求“全局锁一档”时才写。

### 两个 CLI 坑

- **`hermes config set` 的嵌套键含 `/` 会写坏 YAML**。形如 `agent.reasoning_overrides.deepseek/xxx` 会被当分隔符拆成 `deepseek:` 子键加残留引号，生成看似合法但语义全错的结构。带斜杠的模型名一律用 python 改 `config.yaml` 再 `yaml.safe_load` 回读验证，不用 `config set`。
- **`agent.reasoning_effort` 会报“not a recognized config key”，但它确实会被读**（`resolve_reasoning_config` 直接取）。看到这个警告不要以为没生效，用上面的解析链实测。

### 1.3 切换模型慢：context_length 探测，不是网络也不是模型本身

**症状**：点一下切模型，要等好几秒才生效；切回去再切过来，还是慢。

**别混淆三件事**（它们的表现都是「慢」，修法完全不同）：

| 现象 | 真因 | 入口 |
|---|---|---|
| 切完**生成**要等很久 / 429 | 免费档 fair-share 限流 | §0 那条 |
| 切完发请求报 404 | 免费期结束、模型下线 | §1 换模型 |
| **切换这个动作本身**要等几秒 | **context_length 探测** | 本节 |

**机制**：桌面端每次切模型都调 `GET /api/model/info`，该接口要解析目标模型的上下文长度（`agent.model_metadata.get_model_context_length`，内部是**多次串行 provider 探测**）。路由层给了硬预算 `_MODEL_INFO_PROBE_BUDGET_S = 5.0`（`hermes_cli/web_routers/models.py`），超时就返回 `0`＝unknown，界面那几秒的等待就是它。

**缓存是判据**：`HERMES_HOME/context_length_cache.yaml`，键格式 `模型id@base_url: 数值`。

```yaml
context_lengths:
  tencent/hy4-flash:free@https://inference-api.nousresearch.com/v1: 1048576
  stepfun/step-5:free@https://api.tokenplus.cn/v1: 1024000
```

缓存里有 → 毫秒级（实测 0.199s）；没有 → 每次切都重探（实测 2.3s，探测失败则 5s 超时）。**「切模型慢」几乎总能定性成：目标模型不在这份缓存里。**

**诊断 + 修法（一步到位）**：

```python
# 用 Hermes 自己的解析链探真实值，别猜
import sys, re
sys.path.insert(0, r'<code_tree>')
from agent.model_metadata import get_model_context_length
key = re.search(r'api_key:\s*[\'\"]?([A-Za-z0-9\-_.]+)', open(r'<HERMES_HOME>/config.yaml', encoding='utf-8').read()).group(1)
print(get_model_context_length(model='<模型id>', base_url='https://api.tokenplus.cn/v1',
                               provider='custom', api_key=key, config_context_length=None))
```

把返回值写进 `context_length_cache.yaml`（key = `模型id@base_url`）。**只写探测出来的真值**——编一个数字会导致上下文预算算错，比慢更糟。写前备份该 yaml。

**注意**：探测成功不保证自动落盘。做完一遍 `get_model_context_length` 后**回读 yaml 确认多了一行**；没写进去就手工补。

**换模型时连带做**：换到新模型后顺手补一行缓存，否则第一次切过去还要白等一个 5s。这条属于「换模型的收尾动作」，和 §0.2 的「逐个 profile 实跑」一起做。

### 1.4 ID、显示名与多模态的边界（读源码确认过，别再试错）

- **模型 ID 可以带空格**：`/model` 取参数是 `cmd_original.split(None, 1)` 后对剩余整串 `.strip()`（`hermes_cli/cli_model_switch_mixin.py`），所以 `L1` 不会被切碎。代价：shell 里 `-m` 一律加引号，脚本里裸用会断——写进纪律，别指望运气。
- **选择器没有独立的显示名字段**：`hermes_cli/inventory.py::build_model_options_payload` 里 provider 的 `models` 是纯字符串数组，**看到什么就发什么**。所以「显示层好看、底层仍是真实 ID」只能做在 `pack` 代理的别名层（收到显示名先查表换回真实 ID 再透传），不是 Hermes 原生能力。
- **`vision_analyze` 没有独立模型配置**：`config.yaml` 里的 `vision` 只是 toolset 开关（`platform_toolsets` / `known_builtin_toolsets`），看图走**当前会话模型**的多模态能力。推论：**基底选纯文本模型 = 当场看不了老板发的图**。这是「主力位必须多模态」硬门槛的机制原因，不是偏好。
- **取价走 API，不信 portal 网页**：`api.qnaigc.com/v1/models`、`api.tokenplus.cn/v1` 才是计费真值；portal 页面上的价格说明常与实际计费不一致，且 `portal.qiniu.com` 这类域名可能解析到内网、抓取工具直接判私有地址拒掉——**抓不到网页不是网络故障，换 API 就行，别花时间排代理**。


---

## 6. 取价与复算（脚本化，禁止手抓当唯一来源）

```bash
cd $SKILLS/model-package
python scripts/fetch_prices.py            # portal 实付价 + 三源健康检查 + 折合表
python scripts/fetch_prices.py --md       # 只打表 + 跳过交叉（外网不通/赶时间）
python scripts/fetch_leaderboards.py      # 多榜交叉：AA + Vals + LMArena + OpenRouter 用量
python scripts/fetch_leaderboards.py --no-net   # 断网用本地缓存重算
```

- **权威取价**：tokenplus portal `models?page=N&pageSize=20` → 取 `input_price/output_price/cache_price` 的 `actual_amount`（实付）+ `sales_amount`（基础价）+ 高峰期系数。
- **交叉校验**：OpenRouter / LiteLLM / models.dev —— 免费无 key，只作字段口径范本 + 境外宏对比；**国内平台 ID 不在其中，不得取其价当实付价**。
- **榜分手工入账**：脚本只算价，榜分以 `leaderboard-ledger.md` 为准（带 URL + 抓取日 + 证据等级）。
- **快照留痕**：每次运行写 `price_snapshot_<日期>.json`（优先 `工作区\_tmp\模型价格\`，无权限退 scratch），复算结果注明抓取时刻 + 时段口径。
- **价格会跳，昨天的价不能拿来算今天的账**：同一模型可一夜翻倍（实测主力三档同日 ×2、缓存价同步翻倍，30 天 69 亿 token 的账从 101 元变 202 元）。台账旧价只用于看趋势，**凡涉及钱的结论必须本回合现抓一次**，并在回复里写明抓取时刻。
- **七牛（qnaigc）取价**：`/v1/models` 只有 ID 没有价；价格走 `web-api.qiniu.com/api/proxy/ai-inference/inapi/v2/models`（公开、无需鉴权）。单位换算、峰谷口径、`retirement_at` 过滤、海外模型（gpt/claude）不在公开池但可调通、跨平台 ID 归一化 —— 全部见 [references/qiniu-pricing.md](references/qiniu-pricing.md)。

