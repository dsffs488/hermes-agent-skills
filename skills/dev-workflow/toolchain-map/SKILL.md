---
name: toolchain-map
description: "工具链台账：跑/改/清理自有脚本时先查这里。"
whenToUse: "要跑工作区里的自有脚本、新增脚本、或 Hermes 升级后复查工具链时。"
version: 1.2.0
license: MIT
platforms: [windows]
metadata:
  tags: [dev-workflow, scripts, toolchain]
  hermes:
    tags: [dev-workflow, scripts, toolchain]
    related_skills: [finish-gate, memory, skill-forge]
last_updated: 2026-12-19
category: 开发工作流
---

# 我的工具链（脚本总目录）

## 跑脚本用 `py` 还是 `python`（业务脚本一律 `py`，`python` 只跑 Hermes 自身）

| 解释器 | 指向 | 带什么包 |
|---|---|---|
| `python` | `Hermes\data\installs\...\venv\Scripts\python.exe`（3.14.9） | Hermes 自身依赖；包清单以 `references/state-db稽核与依赖实测对照.md` 现状为准；**没有 pip**，**业务脚本一律 `py`**（规则唯一家 → `41-工具与路径` §五） |
| `py`（无 shebang 的脚本） | Python **3.13.13** 系统 `AppData\Local\Programs\Python\Python313\python.exe` | 341 包，docx/openpyxl/pywin32/pytest/xlrd/pandas/cv2 齐全 + 自带 pip |
| `py`（脚本首行有 `#!`） | Hermes 自带 **3.14.9** `Hermes\data\tools\python-3.14.9+*/python3.exe` | 通道已作废：无 shebang 的 `py` 走 3.13.13；勿手工在 `Hermes\data\tools\` 下建带 shebang 脚本 |

事实：Windows `py` 读首行 shebang，有 `#!` 走 3.14.9、无则 3.13.13；判据：`py -c "import sys;print(sys.executable)"` 与 `py 某脚本.py` 里 `sys.executable` 不一致即踩坑。
- **写新脚本一律不加 shebang**（Windows 上无用，还会改解释器）；写探测/子进程代码时**不要信 `sys.executable`**，它反映父进程、受 shebang 摆布。
- 已落地两道根治：① 上面说的清理（115 个文件，原文备份可回滚）；② `sitecustomize.py` 剥 PYTHONPATH 注入。**新写脚本被这两道覆盖，不用再各自加保护。**

**装包只走 uv**（venv 无 pip；`uv` 不在 PATH，命令用全路径，见下）：

```
$HERMES_DATA/tools/uv-0.13.5-win32-x64/uv.exe pip install --python <Hermes venv>/Scripts/python.exe --link-mode=copy \
  --index-url https://pypi.tuna.tsinghua.edu.cn/simple <包>
```

uv 在 `$HERMES_DATA/tools/uv-0.13.5-win32-x64/uv.exe`。装完必跑 `py 工作区/scripts/索引/依赖体检.py` 复核。

判据：
- **业务/技能脚本一律用 `py`**（系统 3.13.13、341 包；规则唯一家 → `41-工具与路径` §五）。`python`（Hermes 自带 3.14.9）只用于 Hermes 自身场景（如任务闸子检查器）与依赖 Hermes venv 包的脚本（如 weixin 插件类），不拿来跑业务脚本；旧文档里写 `py` 的本来就对
- 报 `No module named 'xxx'`：先跑依赖体检看是哪个解释器缺，再决定装到哪边——**不要急着当环境报错绕路**

### 解释器差异 / PYTHONPATH 污染（已下沉）

> 写任务闸内跑的脚本前必读：任务闸已删 shebang，现跑 3.13.13（有 PyYAML）；「单独跑正常、挂进闸里就挂」的旧事故与 `_mini_parse` 兜底写法、`py` 的 lxml 坏死与 `PYTHONPATH` 指向已删目录 → `references/yaml-fallback-解释器差异.md`、`references/pythonpath污染与lxml.md`。

### 多步／长输出脚本：落盘跑，只打结论

- **bash heredoc 里贴 Python 别写反斜杠转义**：`py - <<'EOF'` 里的 `f.split('\\')[-1]` 会报 `SyntaxError: unterminated string literal (detected at line N)`（heredoc 把 `\\` 先吃掉一层），同一坑踩过两次。改用 `os.path.basename(p)`、正斜杠 `p.split('/')[-1]`，或把脚本写进 scratch 再跑。
- **别把几十行的 CDP／多步脚本塞进 `execute_code` 直接跑**：中间输出一多就被上下文压缩掉，事后只看得到「已执行」看不到成败，自己误判成卡死（表现为用户反复催「继续啊」）。做法：脚本写到 `scratch/xxx.py` → `subprocess.run(['py', path], capture_output=True, text=True, timeout=290)` → 只 `print` 关键行（sid／cid／状态码／计数），**每行带 `flush=True`**，这样超时了也有进度可读。
- **一次调用只推进一步，把新拿到的 id 写进 `xxx_ids.json` 再读回**：变量不跨调用存活，丢了不必重跑整条链。
- 报错只打 `stderr[:300]`，别整段回贴（同样会被压缩）。

### 两个常被误报为「缺包」的

`cdpkit` 是本地文件 `$WORKSPACE/scripts/fanqie/cdpkit.py`（不是 PyPI 包）；`weixin` 是 Hermes iLink Bot 插件模块（pip 装不到）。报缺是扫描器没过滤本地/插件模块，不是真缺。

### 常驻运维小工具（`工作区\scripts\索引\`）

| 脚本 | 用途 |
|---|---|
| `依赖体检.py` | 扫全部 py 的 import，**子进程 `-E` 逐个真导入**（`-E` 忽略 PYTHONPATH，测出来才是纯净环境结果），报「可导入/缺失/跳过」+ 缺失项的 pip 包名；`--lock` 生成 `技能/requirements-lock.txt`，`--full` 连 torch 也测。**不给缓存**——缓存里存过脏模块名会让整批假报缺失；`DH_DEBUG=1` 打印每个模块的解释器路径与 stderr |
| `后台任务.py` | 读 `$HERMES_DATA/processes.json` + psutil 校验存活，列所有后台进程（PID/状态/已跑时长/命令）；`--all` 含已退出 |
| `代理测速.py` | 下载速度 + TLS 握手 + 画质判据（≥8 Mbps 才够 1080p 直播）；换节点后跑一次对比 |
| `进化体检.py` | 7 项体系体检（价格/索引/工位/依赖/L0/看板/台账），全绿才 `体系是最新的` |
| `规则落地体检.py` | 8 项「这条规则谁在拦」机械检查（hooks 脚本在＋`hooks_auto_accept`、delegation 免费档与并发、L0/USER 字数、工位一致、`删前查引用` 有 `--why`、机检白名单收窄、SOUL 只留红线指针）；`--config <路径>` 供自测台反例注入。整理 Hermes 三样时复跑（SOP §3.5） |
| `钩子-开工体检.py` / `钩子-任务闸.py` | shell hook 包装脚本：跑真脚本、把末尾结论包成 `{"context": ...}` 打 stdout（纯文本会被丢）；任务闸那份另落盘 `工作区\_tmp\任务闸-最近一次.txt`。配置与坑见 `hermes-repair` 技能的 `shell-hooks-开工体检与任务闸.md` |
| `体系一致性门禁.py` | 查路径存在、跨文件口径、数字对库、残留与技能引用断链等；**改完 MEMORY·USER·体系页·技能后跑一次**。细则见 `references/技能库语料对账.md` 与 `system-audit` |
| `章程同步检查.py` | SOUL/USER 的段数·字数 ↔ 章程 docx 正文比对；改了 SOUL 一段话就必然字数变，报 P1 多半是这条。`--fix` 仅自动修 SOUL/USER 字数数字，改完复核「✓ 章程与现状一致」 |
| `血耗报表.py` | 每张卡 / 每个工位 / 每天的 token 用量；成本列只能标 unknown（无定价表） |
| `派工机检.py` | V1–V5 事后机检（交付件裸奔/锁冲突/default 占比/完成卡无卡/主会话无卡改业务文件）。V5 双源：`[messages]` 精确（读 default 的 `state.db`）+`[mtime]` 兜底；mtime 的 worker 归属读各工位 `state.db` **和** `工作区\_归档\会话归档-*\<profile>\*.jsonl`（会话归档删库后仍能认回 worker，只认真实工位目录）；`--strict` 才计入退出码，`--hours N` 调 messages 窗口 |
| `脚本存在性检查.py` | 扫技能 md 里 `py xxx.py` 点名的脚本本机在不在；已挂任务闸。缩写路径可能被误报为缺失，写这类全盘扫描器前必读 `references/全盘扫描器BASE与路径坑.md` |

### 扫描器 / state.db / 依赖实证（已下沉）

- 写全盘扫描器：BASE 少一个根误报差 6 倍、四条硬要求 → `references/全盘扫描器BASE与路径坑.md`
- `state.db messages` 稽核「谁改了什么」四条硬坑 + 2026-12-09 36 个高频包两解释器对照 → `references/state-db稽核与依赖实测对照.md`

### 高频脚本的真实路径（别照 SOUL/L0 里写的路径硬跑）

SOUL 的「高频入口」和 L0 常驻里写的路径会过时（脚本按主题搬进了子目录）。实测 2026-12-11 一次坑掉 3 个失败调用（账本/看板/记忆读写三个入口早已从 `协作\`、`记忆\` 搬到下面这些位置）：

| 想跑的 | 实际位置 |
|---|---|
| 账本 | `工作区\scripts\索引\账本.py` |
| 看板 | `工作区\scripts\索引\看板.py`（子命令只有 `--running/--stuck/--today/--json`，**没有 `list`**） |
| 开工/任务闸体检 | `工作区\scripts\索引\开工体检.py`、`任务闸.py`、`进化体检.py` |
| 记忆读写 | `技能\memory-system\scripts\记忆.py` |
| 平台查重 | `工作区\scripts\写作\平台查重.py`（参数是 `py 平台查重.py <书名或id> --to <目标平台>`） |

**判据：跑核心入口脚本前先 `find 工作区 -name '<脚本名>' -not -path '*/__pycache__/*'` 落实路径，别信 SOUL/L0 抄的路径。** 报 `can't open file` 不是脚本坏了，是路径漂了。

## 语言选型判据（写新脚本/被问「要不要加语言」时按这个答）

**先查现状再答，不靠印象。** 一条命令落实：`node --version; npm --version; pnpm --version; rg --version; py -c "import playwright,httpx,bs4"`（Go/Rust 未装，无需探）。

实测基线（2026-12-27）：`py` 3.13.13、`python` 3.14.9、node 26.12.1、npm 11.20.0、pnpm 12.15.0、git 2.56.1、rg 15.2.0、ffmpeg n9.0.1、PowerShell 5.1；uv/go/rustc/jq/pwsh 不在 PATH。

| 任务性质 | 用什么 | 理由 |
|---|---|---|
| Office/PDF/图像/表格（docx/xlsx/pptx/PIL/pymupdf） | **Python**，215 个技能脚本里 147 个靠它 | Node/Go 生态在这块是空白 |
| 看网页（静态 / 已登录 / 要渲染 JS / 要过反爬） | Python playwright + httpx + bs4，或 `browser_exec` 真浏览器 | **瓶颈是反爬和登录，不是语言**——换语言一行代码都帮不上 |
| 要交付前端产物（HTML/JS、Obsidian 插件、Hermes 桌面端） | **TypeScript**（Node 26 已在位，不用装；Node 26 直跑 `.ts`，**不必装 tsc**） | Obsidian 插件纯 TS，没得选 |
| Windows 专有（COM/注册表/WMI/服务） | **PowerShell**（`powershell.exe` 5.1 在，`pwsh` 7 无，别写 pwsh 命令） | 原生零依赖，换机换 Office 版本不坏 |
| 胶水/批量/管道/文本流 | **Bash**（git-bash 已在位） | 比 Python 起进程快 |
| 分发单文件高性能 CLI | Go —— **挂起**，真需要时 10 分钟装 | 只这一个场景值得 |
| 其余新语言提议 | 不因「更酷」引入，只在确有触发条件时再评估 | 见下 |

**拒 Rust 的三条**：① 看网页零收益（爬虫生态 Python/Node 完胜，Rust 这块空白）；② 编译慢，改一行等半分钟，一人维护就是折磨；③ 它唯一正当理由是「高性能单文件分发」，本业务不存在这场景。

**核心反例（被问「Python 可靠性差要不要换语言」时）**：可靠性 = **固定解释器 + 锁版本 + 环境隔离**，不是语言数量。本轮实证——所谓「75 个 Office 脚本坏了」全是 shebang 漂解释器 + PYTHONPATH 注入残包，一条 `sitecustomize.py` + 一份 `requirements-lock.txt` 全修好（体检从大面积缺失 → 42 可导入 / 0 缺失）。加语言 = 把 1 个坑变 4 个（4 套工具链、4 套依赖、4 条调试路径，全一个人养）。

**同病要一并查**：`Hermes\data\tools\` 下并行版本目录——和 Python 双解释器是同一类隐患，发现即报，别只修 Python。

**2026-12-20 实测的全机器 node 全景（3 个，分属不同工具，不算重复）**：

| 路径 | 版本 | 谁在用 |
|---|---|---|
| `C:\Program Files\nodejs\node.exe` | v26.12.1 | 系统 PATH，手工敲 `node` 拿到这个 |
| `Hermes\data\tools\node-26.15.1-win32-x64` | v26.15.1 | Hermes 本体（升级时自拉） |
| `~/.workbuddy\binaries\node\versions\22.23.4-6` | **v22.23.4** | codebuddy，**实际在跑的那几个进程是它** |

隐患：PATH 顺序决定裸 `node` 拿哪个（`node --version` 给 26.12.1，但 workbuddy 业务跑 22）。给 Hermes 跑构建**必须显式用 tools 下那个 26.15.1**，别用裸 `node`。旧的 `node-26.12.1`（tools 下）备份已于 2026-12-22 清理（释放 117M）。

## When to Use

- 要跑工作区里的自有脚本，但忘了哪个脚本干什么、在哪个目录
- 新增脚本要登记，或删脚本要留痕
- **Hermes 升级后**：复查工具链是否全部可用
- 清理脚本大扫除前，先查这里的账

> 实体在 `$WORKSPACE\scripts\`，**路径不动**（章程、记忆、其他脚本都按这个路径引用，搬家会断链）。
> 本技能是**台账与维护手册**：哪个脚本干什么、什么时候跑、升级后要复查什么。
> 新增脚本 → 在 `references/script-ledger.md` 对应组登记；删脚本 → 划掉并说明去向，避免升级遗漏。

## `py_compile` 会在技能库里留下 `__pycache__`，把门禁打红

验语法用内建 `compile()` 可避免在 `技能/<款>/scripts/__pycache__` 落 `.pyc` 触发 `体系一致性门禁.py` [7] 残留报 P2：

```
py -c "import warnings;warnings.simplefilter('error');src=open(r'<脚本>',encoding='utf-8').read();compile(src,'x.py','exec')"
```

非得用 `py_compile` 的话，验完立刻 `find 技能 -name __pycache__ -type d -exec rm -rf {} +`，再跑一次门禁确认 P2=0。

## 清理杀伤半径：只删轮转归档，不删网络缓存

`Hermes\data\cache\uv\` 里只有 **`archive-v0`** 可安全删——uv 自己轮转的旧版本解包目录，删了重新解包即可。**`git-v1`/`simple-v27`/`sdists-v10`/`wheels-v7` 一律不动**：下载缓存，国内重下要命。2026-12-22 实测：删 `archive-v0` 后 uv 738M → **261M**（释放 477M），其余四个子目录体积一字未变。

**体积核对以 `du -sh` 为准，不认 `os.walk` 求和**：uv 缓存用硬链接去重，`os.walk` 会把同一 inode 重复计（实测两边差 153M）。

删除类派工卡给出可删路径与禁删同级路径，并核对删前删后体积（`du -sh`）。只写「清理 X 目录」会被理解成整棵清空，而这类目录里往往只有一个是轮转归档、其余是重建要付网费的缓存；写清边界，worker 才会主动报偏差、验收也好核。

## `$SKILLS` 是符号链接，不是目录副本

`$SKILLS` → `Hermes\data\skills`（NTFS symlink；`ls -ld` 显示 `lrwxrwxrwx`，两边 `os.path.realpath` 同一条）。

**任何按路径字符串比对的东西——白名单、豁免名单、引用核对、断链检查——都必须先 `os.path.realpath(p).lower()` 归一再比。** 实测代价：给 `派工机检.py` 加 V5 人工确认通道时，ack 的键按 `$SKILLS\...` 写，被检条目却已经过 `realpath` 归一成 `Hermes\data\skills\...`，一条都没命中，看着像匹配逻辑写反了，白查一轮。

同理：怀疑「技能有两份、内容不同步」时先做 realpath 对比——本机不存在双份，别花时间查同步。

## 维护铁律（升级/清理时必做）

1. **默认一次性（老板 2026-11-30 定）**：临时 py 是消耗品，做完就该死，不归档、不登记；须留到期的用 `清扫脚本.py --mark` 或 `# EXPIRES` 头注二选一。
2. **只有反复用的才固化成技能**：同一件事写第三遍脚本，就该进技能的 `scripts/`（技能自带脚本，成为自包含项目），而不是继续散在 `工作区\scripts`。
4. **长期脚本要登记**：`references/script-ledger.md` 对应组里必须有它，否则升级时必忘；删掉也要同步划掉。
7. **升级现有脚本，不新建第二个同类**：功能重叠时改老的（加参数、加状态字段），别造平行脚本——两份口径迟早打架，删一个还要全量 grep 引用。**2026-12-06 实例**：一天内为同一件事（读番茄状态/点 SPA 按钮）新造了 7 个 py，被老板当场点出。已合并成 `$WORKSPACE/scripts/fanqie/番茄.py` 与 `$WORKSPACE/scripts/协作/hop.py` 两个入口，旧脚本归档在 `_归档/scripts-20261206-浏览器入口合并/`。**判据：同一目标第三次写脚本之前，先 `ls` 该目录看有没有能加参数的老脚本。**
8. **脚本会「静默死掉」：文件在、路径对、没人引用它，但它 import 的模块早被删了。** 存活判据必须按**「能 import 能跑」**，不是「文件存在」——`脚本存在性检查.py` 只证明文件在，`删前查引用.py` 只回答「谁引用我」，**两者都查不到「我引用的东西没了」**。所以：
   - **删/改名任何被脚本 import 的模块前必须双查**：① `py 工作区/scripts/索引/删前查引用.py <路径>`（路径字符串引用）；② `search_files 'import <模块名>'`（import 语句引用）。**只做①会漏**——本地模块（如 `cdpkit`）在脚本里是 `import cdpkit` + `sys.path` 拼目录，代码里不出现完整路径，路径扫描器看不见它。
   - **工作区自有脚本也要纳入 `py 工作区/scripts/索引/依赖体检.py`**，别只体检技能脚本；体检范围外的脚本烂多久都没人报。
   - **坏脚本处置顺序**：查下游（cron prompt / `README-脚本说明.md` / 其他脚本的 import）→ **有下游就先把指向改到替代脚本** → 再归档到 `_归档/废弃脚本-<日期>/`。有下游直接删＝亲手造断链。归档后在 `README-脚本说明.md` 里改指针，并在条目里写明「替代已废的 X（它依赖什么、为什么跑不动）」。
9. **改「平台／前缀／端口」这类映射型代码，静态 dict 的重复键会静默胜出。** 同一个 key 在 Python dict 字面量里写两次不报错，**最后一条生效**——迁移到一半的映射表因此“照样能跑”，看着验收通过其实是覆盖顺序侥幸命中，下次谁调一下顺序就 401/连错服务器。判据三条：①跑 AST 数键，`Counter` 查出重复键必须清零（`ast.parse(src)` 里找该 `Assign` 的 `Dict.keys`）；②真值只认“从权威台账读”（价目/服务清单/配置文件），静态表只留台账里**没有**的项并注明它为何特殊；③改完逐档真调一次并打印**可核对的副作用**（本币成本、返回的 endpoint、日志里的 base_url）——打印不出来就是没命中新配置。
10. **别人（尤其并行子代理）在迁移中途产出的只读审计报告，交付时必已部分过时。** 不要按报告逐条改，先对每条自己重跑一遍原文片段 grep 看还在不在；重点是分清三类：已改完的（跳过）、老板授权保留的（标合法，**不是**残留，误删会丢能力）、真实残留。报告里的「需人判」项就是并行写口径冲突的产物，结论要么统一到当下口径、要么上报等拍板。

## 路由（细则已下沉 references/，先定位再读那一份）

| 干什么 | 读哪份 |
|---|---|
| 代理天天断的根因三层·explorer 缓存·修法三层·429 两种判读·验证修复 | `references/proxy-incident-history.md` |
| 维护铁律其余条目：升级后自检·语法自检·归档淘金·整理轮 py 五步·归档淘金铁例 | `references/maintenance-rules.md` |
| 解释器：跑脚本前先认哪个 python | `references/interpreter.md` |
| 脚本台账：闸门组·记忆组·技能组·环境组·派活与模型调用·业务脚本 | `references/script-ledger.md` |
| 技能查询.py 用法与排序参数 | `references/技能查询-用法与修复.md` |
| 技能库语料对账：零元门禁脚本、路径扫描器的假阳性、批量改路径的回滚规矩 | `references/技能库语料对账.md` |
| 2026-11-29 大扫除记录 | `references/cleanup-record.md` |
| yaml 兜底解析 / 任务闸裸解释器差异 | `references/yaml-fallback-解释器差异.md` |
| PYTHONPATH 注入坏 lxml / 指向已删目录 | `references/pythonpath污染与lxml.md` |
| 全盘扫描器 BASE 缺根的误报 | `references/全盘扫描器BASE与路径坑.md` |
| state.db messages 稽核四坑 / 两解释器包对照 | `references/state-db稽核与依赖实测对照.md` |
| 删前查进程占用 / 批量删文件 | `references/删前查占用-进程与批量删.md` |
| 代理分层 / 下载镜像 / CDP 杂项 | `references/代理分层-下载镜像-杂项实测.md` |
| 会话库 prune 与 optimize | `references/会话库整理-prune与optimize.md` |
| bundled 技能 opt-out / 全目录搜索炸上下文 | `references/杂项-bundled技能与全目录搜索.md` |
| 检查器反向自测与判据错型 | `references/检查器反向自测与判据.md` |
| ask.py 落盘解析 | `references/ask落盘解析.md` |
| 大 py 多点微创 | `references/大py微创-execute_code.md` |

## references

> 逐文件说明见上表；原入口全文备份在 `$AGENT_HOME\_归档\备份-20261208\技能瘦身-20261208\dev-ops_agent-toolchain\SKILL.md`。
