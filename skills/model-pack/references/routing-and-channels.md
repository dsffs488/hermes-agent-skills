# 路由与通道（角色 · 派单 · 回执 · 额度）

> 本页吸收自：`task-routing.md`、`delegation-channels.md`、`multi-model-collaboration.md`（2026-12-08 合并）
> 真值指针：派单表 → `工作区/scripts/其他/ask.py`（`TASK_MODEL`/`LEVEL_MODEL`）；价 → `../prices.json`（`updated` 超 7 天重抓）；配置与改档 → `slots-and-config.md`。

## 1. 角色与通道（谁走哪条）

**四条通道并列，不存在「唯一通道」**：L2/L3 级活可走 `ask.py`，也可走 `codebuddy --model minimax-m4`（重活/长活首选）。

| 角色/通道 | 能到哪个模型 | 进主上下文 | 干什么 | 不许干什么 |
|---|---|---|---|---|
| 主模型（我） | 基底＝`config.yaml:model.default`（现 L1 `deepseek/deepseek-v4.1-flash-1214`，TokenPlus） | — | 拆任务、写 prompt、调度、验收、落盘、汇报 | 不许自审刚交的件；不许闷头跑批量 |
| `ask.py -t <域> -L <级>` | 任意档（L0–L3 全表） | **不进**，落盘再读回 | 单条/短活/指定档位 | 不许跑长活（180s 超时）；不许做纯算术 |
| `delegate_task` | **只能** `config.yaml:delegation.model` | 进（summary 回父） | 并行读文件、机械抽取 | **不许指望它升档**（schema 无 model/provider）；现值＝L0 轻量 `qwen/qwen-3.7-flash`（与 L1 基底不同级） |
| `codebuddy` CLI | 自带池：**免费 `hy4.1-flash`（旧名 `hy4flash-free` 仍可调）、`kimi-k3.2-flash`**（2026-12-25 核 `--help` 列表）；付费池 `minimax-m4`/`qwen4-max`/`glm-5.3-flash`/`kimi-k3.1-pro` 等 | 不进，只落盘 | **分析类活默认通道**（老板 2026-12-13：无限量供应，利用它省算力）：读源码、审 diff、跑测试、整库体检、多轮核对 | 不许当主力写交付件；不许前台跑；prompt 不许放它 cwd |
| `kanban_create(model=,provider=)` | 每卡可不同模型 | 独立上下文 | 异步 + 每卡不同模型 | 无实跑记录（`worker_executions`＝0），别当已验证通道 |
| Python/脚本 | 不调模型（0 元） | — | 算术、对账、格式化、查表、提量 | 纯算术不许派给模型 |

### 1.1 codebuddy 调用式（2026-12-08 实测；prompt 必须在 cwd 之外）
```bash
cd /d/agent/工作区/_tmp/<事项> && codebuddy -p "$(cat ../<事项>-prompts/<任务>.md)" \
  --model minimax-m4 --add-dir "<目标目录>" --tools "Bash" -y > <out>.md 2>&1
```
- 1–20 分钟（联网核实常 15 分钟+）→ **必须 `background=True` + 完成通知**（前台跑会被 600s 上限杀进程、留 0 字节输出）。
- **cwd 必须先 `mkdir -p`**：`cd` 到不存在的目录会 `exit 1` 且一行活都不干（`bash: cd: …: No such file or directory`），输出文件也是 0 字节，事后很难分辨是失败还是没开始。标准写法：`mkdir -p <cwd> && cd <cwd> && codebuddy …`。
- **思考档 `--effort medium`**：老板指定重活一律用 M4 中等思考。可见值 `minimal|low|medium|high|xhigh|max`；长活、批量改写、整库体检都加上，短活可不加。
- 三个坑：① 它会删自己 cwd 下的 `*.txt` → prompt 写 `.md` 且放 cwd 外，末尾补「`<prompt目录>` 不是你的，不许删」；② 判定看输出字节不看退出码（几乎总 exit 0，失败时 0 字节或只有 `cat: No such file`）；③ 它会按官方原文纠正你 prompt 里的错事实——方向性纠错要重视，逐条仍要自核。
- `--add-dir` 就是**写权限**：跑完 `find -newermt` 比对目标目录，超白名单回滚；声明不算证据，看 mtime + diff。
- 喂料：只喂原始依据 + 成品原始导出（docx/XML 直提），**绝不给我的结论、期望值、我算的数**；prompt 里若带我方数字，加一句「以上为我方现有认识，与你查到的官方原文不一致时按原文写，并指出我哪里错」。
- prompt 必备要素：任务 + 原始依据 + 列语义 + 硬数字 + 验收口径 +「我方认识待你核实」+「只删自己建的临时文件」。
- 验收：自报「已改完/共 N 处」不算数，自己 grep/读回 + 写死判据脚本跑一遍（新旧事实都查）。清场只删自己建的临时文件；它 cwd 里的 `sse_*.html`/`gov*.html`/`*.json` 是证据链，验完再清。
- 未实测参数（`--output-format json`／`--json-schema`／`--max-turns`／`--effort`／`--fallback-model`／`--autocompact`、detached session `--bg`／`codebuddy ps|logs|attach|kill`）见 `codebuddy --help`，**不写进流程**。

### 1.2 网关 API 通道（群聊发言，2026-12-09 打通）

**用途**：用命令在桌面端群聊里说话，不点 UI。`@handle` 会触发对应成员接话。

```bash
python $WORKSPACE\scripts\索引\群聊ws.py list            # 看群（只认网关里的，SQL 直写的不认）
python $WORKSPACE\scripts\索引\群聊ws.py say 小说线 "@mobai 今日任务：…"
python $WORKSPACE\scripts\索引\群聊ws.py log 工程线 --limit 20
```

**实现原理**（自己写客户端时要照这个，踩一个就 403/4001）：

1. `hermes gateway attach --json` 拿 `{url: ws://127.0.0.1:<port>/api/ws, ticket}`（ticket 30 秒有效）
2. **ticket 走 WebSocket 子协议**，不是 URL 参数：`subprotocols=["hermes-gateway-v1", f"hermes-gateway-ticket.{ticket}"]`
3. **ticket 一次性**：同一进程连两次，第二次 403。每次 rpc 都要重新 `attach`
4. JSON-RPC 调 `groups.list` / `groups.send` / `groups.log`
5. **`groups.send` 的 payload 必填 `text` + `thread_id`**（服务端 `_USER_PAYLOAD_FIELDS`），只给 text 报 `invalid_params`

**权限边界**：
- attach 的 ticket 有**读**权限（list/log）和 **submit**（send）
- `groups.create` 要 **`session:control`**，命令侧拿不到（`ticket.mint` 报 `unsupported_purpose`）→ 建群只能桌面端手动点一次
- **SQL 直写 `hosted_rooms` 网关不认**（内存缓存），必须重启才显示；财务线/夜间批就是这么"看不见"的

**分工**：改成员名单用 `群聊.py`（写 DB，重启生效）；说话用 `群聊ws.py`（立即生效）。

### 1.3 会话 API（列/建会话，不点 UI）

```bash
python $WORKSPACE\scripts\索引\会话.py list      # 列最近会话
python $WORKSPACE\scripts\索引\会话.py new "标题" # 新建会话（返回 session_id）
```

- `session.create` 参数：`{"title": "..."}`，可选 `hidden`（不在侧栏显示）、`skills`（预载技能）
- `session.list` / `session.info` 可用
- **不能**用 API 往会话里塞一条用户消息（`session.mutate` 只支持 archive/delete/edit_policy/effort）——新会话的「交接」靠 SOUL 里的交接单指针 + 老板切过去说一句话触发
- 想真交接就把交接单写到 `工作区\_tmp\交接单-*.md`，SOUL 的「现在在哪」节有指针，新会话会读到

## 2. 任务派单与回执（哪类活给谁、怎么验）

### 2.1 能力域 × 复杂度（`-L` 只换模型，不改 prompt）
| 域 | s | m（默认） | l | x |
|---|---|---|---|---|
| math 数学/公式 | DS | DS | MiMo-P | M4 |
| write 写作（中/英/小说/文案） | GLM-5.3F | GLM-5.3F | GLM-5.3F | MiMo-P |
| translate 翻译 | GLM-5.3F | GLM-5.3F | MiMo-P | MiMo-P |
| code 代码/补丁 | DS | DS | MiMo-P | MiMo-P |
| extract 抽取/分类/打标 | GLM-5.3F | GLM-5.3F | GLM-5.3F | MiMo-P |
| analyze 分析/判断/审稿 | DS | DS | MiMo-P | M4 |
| summarize 摘要/长文 | DS | DS | MiMo-P | M4 |
| format 格式化/排版 | GLM-5.3F | GLM-5.3F | GLM-5.3F | MiMo-P |
| vision 看图/视频 | **按难度分**（见下表） | | | |

> **2026-12-14 重写**（原表全是 1017/Qwen4/flash 那批）。
> **2026-12-27 更正**：主平台＝**TokenPlus**（`https://api.tokenplus.cn/v1`，国内直连不走代理）；MOAT 主平台期（2026-12-14～12-26）已成历史，MOAT 仅 `moat-剩余`/`claude-形状` 两段用剩余算力、非主平台、用完即弃；七牛停用（403 billing suspended），千问 MaaS `retired`。判活按 (平台,id) 查，见 `探测可调性.py`。
> 代号对应：`DS` = `deepseek/deepseek-v4.1-flash-1214`（L1 主力，池内备选 `-1017`）｜`GLM-5.3F` = `z-ai/glm-5.3-flash`（L1w 写作）｜`MiMo-P` = `xiaomi/mimo-v2.6-pro`（L2 强判读）｜`K3.2F` = `moonshot-ai/kimi-k3.2-flash`（L3 定生死，2026-12-27 起）｜`M4` = `minimax/m4`（L3 定生死·备选）。
> **以 `ask.py` 的 `TASK_MODEL` 为机器真值**，本表是它的可读版；两者不一致时以 `ask.py` 为准并回来改表。

**vision 内部再分档（2026-12-09 老板定 + 实测）**：

| 图类型 | 用什么 | 依据 |
|---|---|---|
**普通图片/网页截图/界面截图/文字识别** | L1w `z-ai/glm-5.3-flash`（静态图 vision 专档）或 L1 主力 `deepseek/deepseek-v4.1-flash-1214`（也能读图） | 对齐 `SKILL.md` 铁律 3（静态图/截图/图表走 L1w）；L1 读图档位能力保留 |
|硬图：CAD 图纸 / 手写 / 密集小字 / 需要精确读数 | `moat-剩余` 的 `google/gemini-4-carbon`（MoAT 剩余算力，非主平台） | 对齐 `SKILL.md` 铁律 3：硬图暂走 `moat-剩余` 的 `gemini-4-carbon`，余额用完即止（永久方案待定）；`minimax/m4` 不在 vision 榜，别派它看图 |
|**视频** | 走 codebuddy `--model minimax-m4`（config 无 minimax provider，不在档位池） | 唯一支持视频输入的通道 |

判据一句话：**静态图/截图/图表 → L1w `glm-5.3-flash`；硬图（CAD/密集小字/手写）→ `moat-剩余` 的 `google/gemini-4-carbon`（余额用完即止）；视频走 codebuddy `--model minimax-m4`**。

复杂度判据：`s` 单条/≤800 词/机器可校验；`m` 800–3000 词/人眼可快核；`l` 长文多步跨段推理；`x` 对外发布/定生死/错了赔钱，必须独立复核。旧别名：`en`/`copy`→write；`reason`→summarize l；`hard`/`review`→analyze x；`free`/`cheap`→L0 轻量短活。
铁律：写作走 L1w `z-ai/glm-5.3-flash`、代码走 L1 主力；纯算术走 `calc`、读小字走本地 `ocr`（Python/本地 0 元；通用模型会编型号/编号）。L0 现为 `l0-轻量` 单模型 `qwen/qwen-3.7-flash`（TokenPlus，非 0 元免费池），只做短/机械活与草稿，价见 `prices.json`。

### 2.2 活类型 → 通道 → 模型 → 验收
喂料通则见 §1.1；另：待核断言标「我方现有认识」、复核附列语义、改写给硬数字与范式、长轨迹 user 全文／assistant 截 300 字。

| 活 | 通道 | 模型 | 验收要点 |
|---|---|---|---|
| 学术核实（法规/文号/口径） | codebuddy + `--tools "Bash"` | minimax-m4 | 每条带文号/条款号/URL，抽 2 条自 curl；「未核实」分真查不到（保留+写清查了哪些源）vs 没查（加 `Bash` 重派） |
| 批量改写 | codebuddy 串行，按「改哪些文件」分组 | minimax-m4 | 逐文件 diff + 抽 1 篇人工读 + `grep` 旧说法为空；**同一文件绝不拆给两个任务** |
| 独立复核 | codebuddy 或 `ask.py -t review` | minimax-m4 / Qwen4 | 逐条核实再采纳；认出三类误判（模板如此／表结构差异／我导出不全）；改完重跑，最多两轮 |
| 代码补丁 | `ask.py -t code`；多文件/跑测试走 codebuddy | DS / minimax-m4 | 验收命令 exit 0；diff 最小化，不许顺手重构 |
| 看图 | 简单图走 L1w `glm-5.3-flash` 或 L1 主力 / 硬图（CAD·手写·密集小字）走 `moat-剩余` 的 `google/gemini-4-carbon` / 视频走 codebuddy `--model minimax-m4`（config 无此 provider） | GLM-5.3F / DS / MoAT 剩余 gemini-4-carbon / codebuddy minimax-m4 | 读数逐个对原件；型号/编号/小字走本地 OCR |
| 算术对账 | Python | 不调模型 | exit 0 + 合计交叉核 |
| 长文判读（长合同/图纸/长轨迹） | codebuddy；短的 `ask.py -t summarize -L l` | minimax-m4 / Qwen4 | 结论带文件名+时间戳出处，抽 3 条回原文核 |
| 跨文件一致性 | codebuddy 整库体检（只读） | minimax-m4 | 每条带文件+行号，抽 5 条核 |

### 2.3 回执闸（机器可校验，缺一＝没派）
```bash
cd /d/agent/工作区 && python scripts/其他/ask.py -t <域> -L <级> "<prompt>" > _tmp/<活名>.md 2> _tmp/<活名>.err
echo "退出码:$?"; wc -c _tmp/<活名>.md   # 再 read_file 真读回
```
- ask.py 输出**不进上下文**：正文走 stdout、统计走 stderr，`> out 2>&1` 时正文为空也显示退出码 0 → **必须验字节**。
- 贴**工具自己打的那行**：`[用模] 类型→模型 | 耗时 | in= out= | X 元`（2026-12-04 起统一格式）；自填模型名无约束力。codebuddy 不打这行 → `--output-format json` 落盘 + `wc -c` + 读回。
- 三条硬检查：退出码 0 ／ 落盘字节 > 0 ／ `read_file` 真读回。
- 豁免留痕：`[豁免] <清单条目>/<一句话理由>`；默认多派，豁免要解释。
- 复核闭环：review 挑出的问题改完必须再跑一次，或逐条列「未采纳项 + 原因」；只审不回修＝走过场。

### 2.4 诊断「到底派没派」+ 规则不可执行
`$HERMES_DATA\state.db` 是唯一真值（`python 技能/model-pack/scripts/usage_report.py`）：`session_model_usage`（只有主力模型名＝L2/L3 从没真跑过）／`worker_executions`（0＝按卡 pin 从没搭过）／`async_delegations`+`resumable_subagents`（子代理轮数）。**别用 `data/sessions/request_dump_*.json` 统计**（带完整系统提示，grep `delegate_task` 全命中＝假记录）。
**通病「规则写在提示里、工具却做不到」**：先查可行性再谈执行力。① schema 有没有这个参数（`delegate_task` 无 model → 升档承诺作废）② config 实际取值（`delegation.model` 只有一个）③ 有没有别的通道能做到（ask.py / kanban pin / codebuddy / a2a）④ 有 → 改写成「触发条件 + 执行通道 + 可校验回执」；没有 → 删掉这条规则。
**改提示词当轮不生效**：`SOUL.md` 会话开始时固化，下一个新会话才生效；报「已修好」必须同时说生效时机。

## 3. 额度与失败模式

### 3.1 429 分两种，处置相反
- 按模型限（`rate limit`/`Too Many Requests`）：换同档另一款，或错峰重试。
- 按账号/UID 限（七牛 `UID rate limit reached for TPD (oversea) for UID`）：**换模型无效**（sol/opus/haiku 同一 UID 会一起 429），只能等配额重置，期间换到 TokenPlus（主平台）或 `moat-剩余` 段（非主平台，仅烧剩余算力）的同族 id。判据：错误体出现 `UID`＝账号级，别挨个换模型重试。

### 3.2 四条硬规则 + 预算闸
1. **基底永远 L1**：每轮重发全量上下文，L2/L3 当基底账单倍数现算 `py 技能/model-pack/scripts/check_pack.py --ratios`（不抄倍率数字）。
2. **L2/L3 产出直接交付，不经基底改写**；要改退回原模型改。
3. **基底＝任务模型时就地做完**，不重复调用。
4. **预算闸**：单次 ≥0.5 元告警（预算阈值，非单价）；单任务累计达 `2 × 当前档单次`（单次成本按 `prices.json` 现值现算）停手报老板。全包只许这一个口径。

### 3.3 额度优先级（codebuddy 额度会到期，不用白不用）
必派 codebuddy：整库体检、批量改写、逐条联网核实、大篇重写、长轨迹归纳、需长上下文或 1–20 分钟长活、独立复核、记忆系统重设计/技能升级这类大改。
留给主模型/ask.py/Python：单件、需判断、需连续试错（GUI/CAD/调试）；180s 内短活；纯算术/对账/格式化/提量（0 元）；全部验收与派单决策。
**并发纪律**：**不同文件域可以并行**（实测同时 6–8 个进程各占 300–400MB 没问题）；**同一批文件必须串行**。派前比对两单的 `--add-dir` 是否重叠，重叠就在其中一单的 prompt 里把那批文件写进「⛔ 排除清单」并说明下一轮再做。
**额度不是越用越好**：老板口径「可以多用，但不能浪费，我的时间与精力是要钱的」。每单派前问一句「这单产出能减少老板以后多少时间、或能直接换钱吗」，答不上来的不派；也不要每完成一个就汇报，攒齐一次性给。
排队：同一批文件串行，跑完验完再派下一个；前一单查回的实值（文号/数值）先改进下一单 prompt。**预算闸不适用 codebuddy**（走自己额度、到期不滚存），但整库体检这类大活派前仍要报范围与预估时长。

### 3.4 缓存前导纪律（改 ask.py 别破坏）
内置 `HEAD`（交付纪律三条）+ 类型专属 `TAIL` 作 system，**逐字节稳定——禁时间戳/序号/随机**；任务内容一律放 user。前缀一致才吃得到缓存价（读约正价 1/20）。同类型多任务走 `--batch 批次.json --out-dir <目录>`：共享前导 + `--stagger 0.6` 错峰。`--system` 只是**追加**在前导之后，塞易变内容会打碎缓存。请求默认 180s 超时、429/5xx 重试 1 次，**别改回 600s**。

### 3.5 max_tokens 与端点硬顶
- 推理模型把 thinking 计入 `max_tokens`：给少了正文空、照样计费；**要 N 字正文给 ≥3N**。老板要求「不设上限、跑完就要」，别为省钱掐上限。机制是「不传上限 + 空正文且 `finish_reason=length` 自动摘上限重发」，不是「猜一个够大的数」。
- 七牛国内端点 8192 输出硬顶：长正文走海外端点（`ask_key.py --site oversea` → `openai.sufy.com`），`--max-tokens` 突破不了。判据：`out=8192` + 空正文＝撞顶，别改 prompt 也别换模型；`ask.py` 无 `--site`。

### 3.6 失败模式
超时／被杀、prompt 被删、输出空：判据与补救见 §1.1、§2.3。

| 模式 | 识别信号 | 补救 |
|---|---|---|
| 跑偏 | diff 出现任务书外的文件 | prompt 写死「只改这几个文件，其余只读」+ 备份回滚 |
| 互相踩 | 两任务 diff 覆盖同一段落 | 见 §2.2 批量改写：按文件分组拆派 |
| 越界写 | 声称没改但文件变了 | 见 §1.1：`--add-dir`＝写权限，`find -newermt` 比对 + 回滚 |
| **kill 不彻底（幽灵任务）** | `process_manage(action='kill')` 返回 killed，目标目录却还在被改 | 它只杀 bash 侧 session，**codebuddy 的 node 子进程是独立进程，会自己跑完**。判据：`tasklist \| grep -c node.exe` 的数量 > 在跑任务数；或 `Get-CimInstance Win32_Process -Filter "name='node.exe'"` 找父 PID 已死的孤儿。补救：`taskkill /PID <pid> /T /F` 杀进程树，再核目标目录 mtime；**若它的改动本身正确且有备份，让它跑完更划算**，杀它等于白烧一次额度 |
| 编来源 | 文号/DOI curl 不到或与原文不符 | 抽 2 条自 curl；抽中一条编的，整批退回重核 |
| 「未核实」占位 | 只给 `--tools "Read"` 就退回「用前查官网」 | 见 §2.2 学术核实：加 `Bash` 重派 |
| 只标不改 | 报告写了问题、交付物没动 | 查回的实值必须落进交付物 |

### 3.7 备用通道（fallback）与其单价代价

**`delegation` 可以挂 fallback provider**，主通道 429/故障时自动接：

```bash
hermes config set delegation.fallback_providers '["l1-主力"]'   # 示例写法（TokenPlus 段）；现 config 未配 fallback_providers，勿照跑覆盖现值
```

> **2026-12-27 现状**：主 config `delegation` 为 `provider: custom:l0-轻量`、`model: qwen/qwen-3.7-flash`，**无 `fallback_providers`**。五档段名为 `l0-轻量`/`l1-主力`/`l1w-写作`/`l2-强判读`/`l3-定生死`（旧 `DS 官方`/`TP 主力`/`TP`/`TPX`/`DS` 段已不在 config）；`claude-形状` 段仍在 config，但属 MoAT 非主平台（`anthropic_messages`），不作默认 fallback。配 fallback 时填**仍存在的 provider 段名**，填已删段名会 `Unknown provider`。

前提：该 provider 已在 `providers` 段配好，且 key 用对应端点实测回 200（`max_tokens>=300`；推理模型给小了会 `content=''` 但仍有 `reasoning_tokens`，那不是 key 坏）。

**但备用不等于用**——下表为 **2026-12-14～12-26 MOAT 主平台期的历史跨通道比价**（非峰口径、历史倍数，仅作历史示例；现役 TokenPlus 价见 `prices.json`）：

| 通道（历史） | deepseek-flash | 相对当时 MOAT |
|---|---|---|
| MOAT 折后（当时主平台，现历史） | 历史价见 `references/moat-prices-<日期>.json` | 1× |
| DeepSeek 官方 | 历史记录 | 2.5×（历史） |
| TokenPlus | 现价见 `prices.json` | 7.5×（当时历史值，已失效） |

⇒ **现行（2026-12-27 起）日常一律 TokenPlus 主平台**；MOAT 为 2026-12-14～12-26 历史主平台，现仅 `moat-剩余`/`claude-形状` 两段用剩余算力、非主平台、用完即弃。上表只作「同一模型不同通道价格差」的历史示例；当前 `delegation` 未配 `fallback_providers`，一切以 `config.yaml` 现值为准。老板问「某平台怎么没怎么用」时，按**现行 TokenPlus 主平台口径 + 历史价格复盘**如实说明。

另：新建 provider 改 `.env` **只在进程启动时加载**，当次会话里调用会 401（key 被当字面量），要重启或开新会话才生效——当天先回退到已生效的 provider，别反复改配置试图生效。

## 0.2 任务表（速览）

> 重复的档位/模型 id 表已删除，改指针：档位与现行模型 id 真值读 `$HERMES_DATA\config.yaml` 的 `providers`（`py 技能/model-pack/scripts/换档.py --list`）；派单机器真值见 `ask.py` 的 `TASK_MODEL`；价见 `../prices.json`。纯算术/对账走 `calc`（Python，0 元）；读小字走 `ocr`（本地 OCR）；`-L s|m|l|x` 选复杂度。


## codebuddy CLI 的四个硬坑（实测）

1. **它会把自己 cwd 下的文件当 scratch 删**。实测丢过 4–5 个 `*.txt` prompt，还丢过 `out2.md` 输出（跑完了活，日志没了，人以为任务失败）。**做法**：prompt 一律用 `.md` 写在**独立目录**（`工作区\_tmp\kb-prompts\`），`cwd` 设成另一个空目录，**输出重定向到 cwd 外面**（如 `> /d/agent/工作区/_tmp/xxx-log.md`）。判断它干没干活要看**目标文件的 mtime 与内容**，不能看它的日志在不在。
2. **`--tools` 写多值时可能静默失败**。写 `"Bash,Read"` / `"Read,Bash,Grep"` 实测要么 0 字节要么行为异常；**只用单值**（`--tools "Read"` 或 `--tools "Bash"`）。要同时读多目录，改用 `--add-dir` 多次叠加 + 单值 `--tools "Read"`，prompt 里直接给绝对路径。
3. **免费档 `hy4.1-flash` 慢但能干活**：1–6 分钟，长审查活可到 10–15 分钟，必须 `background=true`。**它干活了不等于有日志**——见第 1 条。判活看产物字节与内容。
4. **文件的 `Read` 工具很稳，`Bash` 工具不可靠**（同一模型同一轮：让 `Bash` 数目录返回 `1`，让 `Read` 读文件返回正确内容）。要它真看本地内容就 `--tools "Read"` + `--add-dir` 给目录，prompt 里写绝对路径；**不要用 `Bash` 当读盘手段**，也不要把“让它跑命令并汇报数字”当成可信回执。

### 多轮审查的正确用法（免费档性价比最高的玩法）

免费档单个回答质量一般，**但多轮交叉可以逼近强档**，而且 0 元。有效模式是“三面 + 复核 + 定论”：

1. **本体导出**：先用 Python 生成客观事实导出（目录树、frontmatter、表结构、行数、官方文档结构），**不要在导出里写自己的结论**。
2. **分工初审**：每个领域一份导出一轮，prompt 里写清“只报你能指出位置的问题、宁少勿滥、最多 25 条”。
3. **复查轮（关键）**：把它自己的报告当输入，用 `--add-dir` 给真实目录 + `--tools "Read"`，要求**逐条核实“成立 / 误报 / 部分成立”并给真实文件证据**。这轮是质量分水岭：初审的假问题在复查轮会自己变成“误报”，还会抓出初审漏的。
4. **交叉轮**：把三份复查报告一起喂，只让它做「越界 / 冲突 / 排序 / 触发场景」，不要重报旧条目。
5. **定论轮**：拿自己用源码/实测得到的硬证据去推它（如“`custom_provider_slug` 源码是什么、所以这个引用悬空吗”），要它明确改口。

**铁律：它的输出是“待验的对象”，不是结论。** 同一批问题里它会把真问题、真问题加上错归因、纯假问题混在一起。落盘前用三种手段证伪：跑 Python 复算、读源码、调一次真实函数。**没有独立证据的条目一律不写进报告**。

**m4 / codebuddy 额度（2026-12-13 老板改口径：无限量供应）**：老板原话「**codebuddy 无限量供应，记得利用来节省算力**」，一句之内强调两次。所以：**凡是「读源码 / 审 diff / 跑测试 / 整库体检 / 多轮核对」这类吃 token 的分析活，默认派给 codebuddy（免费档 `hy4.1-flash`），不要在主会话里自己读**。主会话的算力要留给判断、验收、跟老板对话。

旧的「正常不用、只有重活才启用」已作废——那是 m4 额度紧张时的口径，现在有无限量供应就不成立。判定顺序变成：

| 活 | 派不派 |
|---|---|
| 读源码找根因、审别人（含自己）的 diff、多轮交叉核对、跑一整套测试 | **必派**，即使它要跑 5 分钟 |
| 判断、验收、跟老板对话、需要连续试错的 GUI/调试 | 自己干 |

**代价对比**：codebuddy 免费档跑 5 分钟 = 0 元且不占主线，而主会话读 20 个源文件 = 烧主力 token 且挤占判断时间。所以「我自己读更快」在这个场景是错的——快的是那一次读，贵的是主线被占住。

用前仍要试一次确认额度还在（免费档偶尔排队），且产出物仍按 §2.3 当「待验对象」处理，不是结论。

**看图分档**（2026-12-27 对齐 `SKILL.md` 铁律 3）：静态图/截图/文字识别 → L1w `z-ai/glm-5.3-flash`；硬图（CAD 图纸/手写/密集小字）→ `moat-剩余` 的 `google/gemini-4-carbon`（余额用完即止）；视频走 codebuddy `--model minimax-m4`（config 无此 provider）。读数逐条对原件，小字走本地 `ocr`。
