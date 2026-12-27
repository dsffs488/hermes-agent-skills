# 模型包运维手册（v6.2 · provider 表头方案）

> 这份是**操作手册**：怎么改、怎么验、坏了怎么修。选型理由看 SKILL.md §0。
> 老板口径：「我半个月就让你更新一次模型包」——照 §3 走，别临场发挥。

## 0. 架构铁律：关键路径上不许有自建常驻进程

**踩过的坑**：曾用一个本地 HTTP 路由代理（`127.0.0.1:8787`）把多个模型转发到两个平台。它一挂，**整个 Hermes 所有会话都转圈「模型服务商正在响应中」，连正常用都用不了**。

- **规则**：任何挡在「模型调用」这条主链上的自建进程（代理、转发器、本地网关）都不许用。它可以省一点配置麻烦，代价是给整台机器加一个必须活着的单点。
- **正确做法**：用平台原生机制（provider / base_url / model_aliases），没有进程可挂。哪怕配置多几步，也比「某天代理没起来就全线瘫痪」强。
- **只读辅助可以留**：`ask.py` 这类**用一次起一次、跑完就退**的脚本没问题——它不是常驻服务，挂了只影响那一次调用。

## 1. 现行结构（无代理）

Hermes 的模型选择器**按 provider 分组显示，一个 provider 一个 base_url**。所以「档位」就做成 provider 本身：

```
选择器表头（= provider slug）        上游
L0 免费          ──┐
L1 日常主力       ──┼→ 各自 base_url 直连 → tokenplus / 七牛
L2 读图长文       ──┤
L3 定生死        ──┘
```

| 层 | 在哪 | 改什么 |
|---|---|---|
| 表头名 + 该档模型 + 平台 | `data\config.yaml` 的 `providers."Lx 用途"` 段 | `hermes config set`（见 §3）。**`config.yaml` 被 Hermes 写保护，patch/write_file 直接改会被拒，只能走 config set** |
| 选择器列哪几条 | `data\ui-preferences.json` 的 `hermes.desktop.visible-models` | 必须与 config 同步 |
| 选择器「已知模型」集合 | 同文件的 `hermes.desktop.known-models` | **也要同步，漏了面板里选不中新档** |
| 自检脚本的档位清单 | `scripts/check_pack.py` 顶部 `LEVELS` | **硬编码，加档不改就永远 `[FAIL]`** |
| 任务派单 | `工作区\scripts\其他\ask.py` 的 `TASK_MODEL` / `ROUTES` / `PRICE` | 换模型时改 |
| 面板/状态栏（可选） | `data\desktop-plugins\model-pack\plugin.js` 的 `PACK` 数组 | 硬编码，不读 config |

## 2. 四条铁律（都踩过）

1. **表头名只能靠 provider slug 本身，没有 label 字段**。`label` / `display_name` / `title` / `name` / `description` 这五个键 Hermes 全部忽略（`config set` 会回 `unknown config keys ignored`），payload 里 `label` 永远 `None`，界面显示的就是 slug。
2. **slug 可以带空格和中文**（`L1 日常主力` 实测可写、可显示、可切换）。老版本手册说「显示名不许带空格」是错的——那时是因为自造的显示名不是上游认的模型 ID；现在表头是 provider 名，模型仍然是真实 ID，两者不冲突。
3. **一个 provider 只能一个 base_url**。所以两个平台必须拆成不同 provider（`L1` 在 tokenplus、`L3` 在七牛），同平台的多个档位可以各建一个 provider 指向同一个 base_url，互不影响。
4. **CLI 调用必须带 `--provider`**。`hermes -z "…" -m "openai/gpt-6.2-sol"` 少了 `--provider "L3 定生死"` 会发给默认 provider → `HTTP 404 model not found`。

## 3. 更新流程（半个月一次，四步）

### ① 拉真价 + 查 AA 分

```bash
cd $SKILLS/model-package/scripts && python fetch_prices.py --md
```

- 七牛公开广场接口（免登录）：`https://api.qnaigc.com/v1/market/models?sort=rank&order=desc`（国内）、`https://openai.sufy.com/v1/market/models?overseas=true`（海外）。
- **AA 分必须回 artificialanalysis.ai 官网核对**，别只信本包里的旧数字：直接看 `artificialanalysis.ai/models/<模型>` 的 Intelligence Index。
- ⚠️ **AA 的 `$/任务` 不能直接搬**：它按各家官方价算，而我们买到的价可能只有官方价 1/6.7（tokenplus 对国产有补贴）。**一律用我方采购价重算**「元/任务」。

### ② 定档双维：AA 分与实付价都要单调上升

- 每档必须比下一档**更强且更贵**；备用位 AA 必须 ≥ 本档主档，否则叫降级不叫备用。
- **名字带 Pro 不代表强**：`deepseek-v4-pro-0813` AA 23 < `v4.1-flash-1017` AA 32；`gpt-5.6-luna` AA 23.8 < `deepseek-v4.1-flash` 32。配之前一定查分。
- **分数不是唯一维度**：某档分数只高 11 分却贵 12 倍，就别当「通用升档」，改按**能力维度**定用途（如 1M 上下文 + 视频 → 读图长文）。
- 中文写作没有可信榜，只能拿真稿让老板定。

### ③ 改两处（顺序不能反）

```bash
# 1) provider：表头 + 平台 + 模型（key 传明文，config set 会自动存进 .env 并换成引用）
hermes config set 'providers.L3 定生死.base_url' 'https://api.qnaigc.com/v1'
hermes config set 'providers.L3 定生死.api_key'  '<明文key>'
hermes config set 'providers.L3 定生死.api_mode' 'openai'
hermes config set 'providers.L3 定生死.models'   '["新模型ID"]'
hermes config set 'providers.L3 定生死.discover_models' false
```

```python
# 2) 选择器可见集合（value 必须是 json 字符串，传 list 会被 _validate 拒；path 必须是 Path 对象）
import sys, json
sys.path.insert(0, r'$AGENT_HOME\Hermes\src\hermes-agent-main')
from hermes_cli import ui_preferences as U
U.write_preferences(
    {'hermes.desktop.visible-models': json.dumps(["L3 定生死::新模型ID", ...])},
    path=U.store_path())
```

3. 顺带改 `ask.py` 的 `TASK_MODEL` / `ROUTES` / `PRICE`（三处要一致）。
4. **必须改 `scripts/check_pack.py` 顶部的 `LEVELS`**——加档不改它，自检永远报 `[FAIL] visible-models 期望 = [...]`，而报错指向的是选择器，很容易被误导去反复改 ui-preferences，其实问题在脚本。
5. 可选：改 `desktop-plugins/model-pack/plugin.js` 的 `PACK` 数组（侧边栏面板），改完 ⌘K → Reload desktop plugins。

> **档位改名 = 新建 provider + 删旧 provider**：slug 就是名字，改名没法原地改。删旧的要逐个 `hermes config unset 'providers.<旧名>.<键>'`（5 个键）。

### ④ 验真（缺一条不算完）

```bash
# 选择器真值
python -c "import sys;sys.path.insert(0,r'$AGENT_HOME\Hermes\src\hermes-agent-main');from hermes_cli.inventory import build_model_options_payload as b, load_picker_context as l; [print(r.get('slug'), [m if isinstance(m,str) else m.get('id') for m in (r.get('models') or [])]) for r in b(l(), explicit_only=True).get('providers',[])]"

# 每档实跑一次（4 档 4 条，不可省）
hermes -z "只回答两个字：验证" --provider "L3 定生死" -m "minimax/m4"
```

## 4. 故障排查

| 现象 | 原因 | 修法 |
|---|---|---|
| 所有会话一直「模型服务商正在响应中」 | 会话记录的 `gateway_runtime.base_url` 指向一个已不存在的本地地址 | 见下方「会话指向失效地址」 |
| 切了报 `HTTP 404 model not found` | 少了 `--provider`，或该 provider 的 `models` 没这个 ID | 补 `--provider`；核对 `hermes config get providers` |
| 选择器里看不到某档 | `visible-models` 没写这条 / 前端 localStorage 旧 | 写 ui-preferences；仍不对就**完全退出 Hermes（托盘退出）再开** |
| 表头改了但界面还旧 | slug 改名后旧的 provider 没删，或前端缓存 | 逐个 unset 旧 slug 的键；完全重启 |
| 账单暴涨 | 缓存命中率掉了 / 主力档跳到贵档 | 查 `state.db` 的 `cache_read_tokens` 占比；核对 `model.default` |

### 会话指向失效地址（最要命的一种）

现象：**新开会话正常，但某个会话永远转圈**。原因是会话把自己的 `model_config.gateway_runtime.base_url` 钉住了，config 改了也不跟着变。

```python
import sqlite3, json
c = sqlite3.connect(r'$HERMES_DATA\state.db'); cur = c.cursor()
for sid, model, mc in cur.execute('SELECT id, model, model_config FROM sessions').fetchall():
    if not mc: continue
    d = json.loads(mc); gr = d.get('gateway_runtime') or {}
    if '127.0.0.1' not in str(gr.get('base_url') or ''): continue   # 换成本次要清的失效地址
    gr.update({'base_url': 'https://api.tokenplus.cn/v1', 'provider': 'custom',
               'model': 'deepseek/deepseek-v4.1-flash-1017'})
    d['gateway_runtime'] = gr; d['provider'] = 'custom'
    cur.execute('UPDATE sessions SET model=?, model_config=? WHERE id=?',
                ('deepseek/deepseek-v4.1-flash-1017', json.dumps(d, ensure_ascii=False), sid))
c.commit()
```

**先备份 `state.db`**（`cp state.db 备份目录/state-清理前-<日期>.db`）。改完让老板新开会话验证。

### 分层定位：界面没刷新时，先问「你看到哪几个名字」

| 层 | 怎么查 | 不符就 |
|---|---|---|
| ① config | `hermes config get providers` | `hermes config set` |
| ② backend 真值 | `build_model_options_payload(load_picker_context(), explicit_only=True)` | 文件写错或缓存 |
| ③ 前端 localStorage / gateway 内存 | 外部改不到 | **完全退出 Hermes（托盘退出）再打开** |

判据：② 对了界面还错，问题必在 ③，接着改文件是白改（gateway 启动只读一次 config；前端 localStorage 是权威，`ui-preferences.json` 只是镜像）。

## 5.5 「刚更新完模型包就连不上」先查参数名，不是查网络（2026-12-04 实测）

七牛的 **GPT-5/6 与 o 系只接受 `max_completion_tokens`**，发 `max_tokens` 时：

- 有时 `HTTP 400 Unsupported parameter: 'max_tokens' is not supported with this model`
- 有时被包成 **`HTTP 502 Model resources are currently busy`** —— 这个假象最容易引人去查代理、查 key、查模型是否下架，全错。

判据（一条命令分真伪）：

```bash
# 同一模型、同一 key，只改参数名
curl -s https://api.qnaigc.com/v1/chat/completions -H "Authorization: Bearer $K" \
  -H 'Content-Type: application/json' -d '{"model":"openai/gpt-6.2-sol","messages":[{"role":"user","content":"1"}],"max_completion_tokens":16}'
```

返回 200 就说明模型没下架、网络没问题，是**调用方参数名错**。涉及位置：`ask.py::call()`（已按模型名自动切参数）、`check_pack.py` 逐档实跑（已同步）。**新增任何自写调用点都要过这一条**。

另：`GPT-6.2-sol` 不接受 `temperature` 一类采样参数，一并别发。

## 5.6 输出为空 ≠ 模型挂：先看 `finish_reason`（2026-12-05 根治）

**症状**：`[用模] review→claude-opus-5.5 | 34.9s | in=887 out=2000 | 0.29 元`，一行正文都没有。换个上限 4000 还是空，out 每次都顶满。

**根因**：opus / gpt 这类会先长篇思考，**思考 token 计入 completion_tokens**。上限给小了，钱全花在思考上，正文一个字没开始。不是模型挂、不是 key 错、不是代理断——那三个方向查了全是白查。

**判据（一眼定真伪）**：`choices[0].finish_reason == "length"` 且 `message.content` 为空 → 上限被思考吃光。若 `reasoning_content` 有内容、`content` 空，说明模型活着但话没说完。

**根治三条（缺一条就还会复发）**：

1. `ask.py::call()`：`max_tokens` 默认 **None = 不传上限**，绝不预先掐小；正文为空且 `finish_reason=length` 时**自动摘掉上限重发一次**（`retries` 内）。
2. `check_pack.py` 逐档实跑：同样不传上限，空正文按 `finish_reason` 判，`length` 报「上限被思考吃光，不是模型挂」。
3. 新写任何调用点（自检脚本、批量脚本、临时探针）**都不许写死 `max_tokens: 2000` 这类小值**；要么不传，要么 ≥32000。

**已验证**：改后同一份 1622 字符大纲，opus 返回 `out=5323`、正文 8258 字节、耗时 62.6s、0.7353 元。改前 2000/4000 两次共 0.85 元全是空的。

**别再用「调大默认值」冒充修复**：2000→4000→32000 这种改法只是把崩点往后推。机制是「不设 + 空则重试」，不是「猜一个够大的数」。

## 6. 成本核对（不需要脚本）

没有代理日志了，直接查 Hermes 自己的账：

```python
import sqlite3
c = sqlite3.connect(r'$HERMES_DATA\state.db')
for r in c.execute('''SELECT model, COUNT(*) n, SUM(input_tokens) i, SUM(output_tokens) o,
                      SUM(cache_read_tokens) cr FROM sessions GROUP BY model ORDER BY i DESC'''):
    print(r)
```

**判据**：某会话的 `cache_read_tokens` 占比从 ~98% 掉到 50% 以下，说明长上下文反复重算，账单会翻十倍——优先查是否换了没有缓存价的模型。

月度核账再和平台后台（tokenplus / 七牛控制台）对一次总量，差额不为 0 先查原因再扩大使用。
