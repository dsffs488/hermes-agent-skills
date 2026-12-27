# 多模型协作分工约定

> **定位**：SKILL.md 说「哪类活派给谁」，task-routing.md 说「ask.py 怎么打」，**本页说「谁干什么活、走哪条通道、怎么喂料、怎么验收」**。
> **归属**：模型包（老板口径：「多模型分工其实就是多模型协作，这个归属于模型包」）。
> **证据基准**：2026-12-08 实测；引文档处标 `文件:行号`；标「help 可见」的参数只核过 `codebuddy --help`，未实测，不写进流程。

## 1. 六个角色，边界是硬的

| 角色 | 通道 | 能到哪个模型 | 结果进不进主上下文 | 干什么活 | 不许干什么 |
|---|---|---|---|---|---|
| **主模型（我）** | 对话本身 | 基底 L1 `deepseek-v4.1-flash-1017`（`Hermes/data/config.yaml:1-4`） | — | 拆任务、写 prompt、调度、验收、落盘、汇报 | 不许自己闷头跑批量（`dispatch/SKILL.md:33`）；不许自审自己刚交的件（`dispatch/SKILL.md:44-52`） |
| **ask.py** | 子进程串行点射 | 任意档（真值 `工作区/scripts/其他/ask.py:99-126`） | **不进**，必须落盘再读回（`delegation-channels.md` §1.2） | 单条/短活/需要指定档位 | 不许跑长活（请求 180s 超时，`task-routing.md:53`）；不许拿它做纯算术 |
| **delegate_task** | 子代理 | **只能** `delegation.model`（现值 `deepseek-v4.1-flash-1017`，`config.yaml:61-64`） | 进（summary 回父上下文） | 并行读文件、机械抽取 | **不许指望它升档**（schema 无 model 参数，`delegation-channels.md` §1.1）；现值＝基底 → 派出去等于复制自己 |
| **codebuddy CLI** | 独立进程 | `--model minimax-m4`（`codebuddy --help` 支持列表含 `minimax-m4`） | **不进**，stdout 落盘 | 重活/长活/长上下文/联网核实/整库体检/批量改写 | 不许前台跑；不许并发拉满；不许把 prompt 放它 cwd |
| **kanban model pin** | `kanban_create(model=, provider=)` | 每卡可不同模型 | 独立上下文 | 需要异步 + 每卡不同模型 | 现无实跑记录（查 `worker_executions`，`delegation-channels.md` §3），别当已验证通道用 |
| **Python/脚本** | 本地 | 不调模型 | — | 算术、对账、格式化、查表、提量（`task-routing.md:30`） | 不许把纯算术派给模型烧钱 |

**codebuddy 调用式**（2026-12-08 实测）：

```bash
codebuddy -p "$(cat <prompt文件>)" --model minimax-m4 --add-dir "<目录>" --tools "Bash" -y
```

非交互、**1–20 分钟**（联网核实类更久）、**必须 `background=True` 跑**。

## 2. 活类型 → 通道 → 模型 → 喂料 → 验收

| 活 | 通道 | 模型 | 喂什么 | 绝不喂什么 | 验收 |
|---|---|---|---|---|---|
| **学术核实**（法规/文号/统计口径/条款） | codebuddy + `--tools "Bash"`（能自己 curl 官网） | minimax-m4 | 原始条文、官网入口、待核的断言（标成「我方现有认识」） | 我的结论、我算的数、「应该等于多少」 | 每条结论带文号/条款号/URL；抽 2 条自己 curl 复核；它标的「未核实」分两类：真查不到（保留并写清查了哪些源）vs 没花时间查（加 `Bash` 重派，`dispatch/SKILL.md:64,69`） |
| **批量改写**（多文件同一批内容） | codebuddy **串行队列**，按「改哪些文件」分组 | minimax-m4 | 原文、范式参考文件、硬数字（字数/条数/格式） | 我的改写稿、我的问题清单 | 逐文件 diff；抽 1 篇人工读；`grep` 旧说法应为空。**同一文件绝不拆给两个任务**（今天实测：多任务改同一批内容会互相踩） |
| **独立复核**（审我刚做的件） | codebuddy，或 `ask.py -t review` | minimax-m4 / `qwen/qwen4-max`（`ask.py:116`） | 成品**原始导出**（XML/docx 直提，不经我加工）+ 列语义（哪列是合同量、哪列是上报量） | 我算的合计、我认定的问题清单 | 逐条核实再采纳；认出三类误判：①模板设计如此 ②表结构差异 ③我导出不全（`dispatch/SKILL.md:55-63`）。改完重跑一轮，**最多两轮修-验** |
| **代码补丁** | `ask.py -t code`；多文件/要跑测试走 codebuddy | 1017（`ask.py:105`）/ minimax-m4 | 报错原文、相关文件路径、验收命令 | 我猜的修法 | 跑验收命令 exit 0；diff 最小化，不许顺手重构 |
| **看图** | `ask.py -t vision` | `minimax/m4`（`ask.py:110`） | 原图 | 我的读数 | 读数逐个对原件。**读铭牌型号/证书编号/小字走本地 OCR**，通用模型会一本正经地编（`decision-rules.md:95`） |
| **算术对账** | Python | 不调模型（0 元） | 原始导出 | — | 脚本 exit 0 + 合计交叉核。**不许派模型算**（`task-routing.md:30`） |
| **长文判读**（长合同/整套图纸/超长会话轨迹） | codebuddy；短的用 `ask.py -t summarize -L l` | minimax-m4 / `qwen/qwen4-max`（`ask.py:124`） | 原文或轨迹切片（user 留全文、assistant 截 300 字，`dispatch/SKILL.md:47-51`） | 我的归纳 | 结论带「文件名+时间戳」出处；抽 3 条回原文核 |
| **跨文件一致性检查** | codebuddy 整库体检（只读） | minimax-m4 | 全库路径 + 判据 | 我的问题清单 | 报告每条带文件+行号，抽 5 条核。今天实测：给「全库体检」这种大任务它能出 **598 行**报告；给「一个文件三处错」这种小任务它做到带文号/条款号/DOI |

**主模型自留**：单件、需要判断、需连续试错（GUI/CAD/调试）、以及**全部验收与派单决策**。

## 3. 五条硬约束

1. **不给结论**。只喂**原始依据 + 成品原始导出**（从 XML/docx 直提，不经我加工）；绝不给我的结论、期望值、我算的数——给了它只会背我的课文。证据：今晚它推翻我两处——「国务院组成部门 26 个」（我 prompt 写 21）、「公积金上限 2026-09-20 起不再写死 12%」（我写 5%–12%）。同口径见 `dispatch/SKILL.md:55-58`。
   **推论（必须写进 prompt）**：凡 prompt 里带我自己的数字/条款/结论，加一句「以上为我方现有认识，**与我们说的不一致时按你查到的官方原文写**，并在回报里指出我哪里错」。
2. **不信自报**。回执必须机器可校验：ask.py 贴它自己打的 `[用模] 类型→模型 | 耗时 | in= out= | X 元`（`delegation-channels.md` §2），且**退出码 0 + 落盘字节>0 + 真读回**三条缺一＝没派（`delegation-channels.md` §2）。codebuddy 不打这一行 → 用 `--output-format json`（`codebuddy --help`：one final result）落盘 + `wc -c` + 读回；它自报「已核实/已改完」一律抽检。
3. **必须落盘**。ask.py 与 codebuddy 的输出都不进主上下文，不落盘直接看 stdout 会被截断成半句话（`delegation-channels.md` §1.2）。codebuddy 前台跑会被 600s 上限杀进程并留 **0 字节输出文件**，看起来像「它什么都没干」（`dispatch/SKILL.md:67`）→ 必须 background。
4. **必须独立验收**。审自己刚做的件必须换一双眼睛（`dispatch/SKILL.md:44-52`）。外部结论**逐条核实再采纳**，但**方向性纠错要重视**——今晚两处纠错都是它对、我错。改完重跑一轮，最多两轮修-验，超了列「哪条判据不过」停下。
5. **prompt 用 `.md` 且放在它 cwd 之外**。codebuddy 会删自己 cwd 下的 `*.txt`（当 scratch 清理），今晚因此丢了 **5 个 prompt 文件**。做法：prompt 放 `$WORKSPACE\_tmp\<事项>-prompts\*.md`，**cwd 设另一个目录** `$WORKSPACE\_tmp\<事项>\`，输出重定向回 cwd；prompt 末尾写「只删你自己创建的临时文件，这个目录里的文件不是你的」。
   ⚠️ 与 `dispatch/SKILL.md:76`「cwd 设在该目录」冲突，**以本页为准**。

## 4. 额度优先级（codebuddy 的 minimax-m4 额度会到期，算力不用白不用）

**必须派 codebuddy，不许自己干**：
- 整库/全量体检、批量改写、逐条联网核实、大篇重写、长轨迹归纳（今天实测：全库体检出 598 行报告；小任务做到带文号/条款号/DOI）
- 需要长上下文或 1–20 分钟长活的
- 需要「换一双眼睛」的独立复核
- 记忆系统重设计、技能升级这类大改（老板明说后面都要用它）

**必须留给主模型 / ask.py / Python**：
- 单件、需要判断、需连续试错（GUI/CAD/调试）——派出去等于把判断权交出去
- 180s 内能完的短活（`task-routing.md:53`）
- 纯算术/对账/格式化/提量 → Python，0 元，不占额度
- 全部验收与派单决策

**排队纪律**：一次只派一个，串行；跑完一个验一个再派下一个（`dispatch/SKILL.md:73`）。前一单查回的实值（文号、条款号、正确数值）先改下一单 prompt，让后一单站在前一单的核实结果上。

**预算闸不适用**：codebuddy 走自己的额度（到期不滚存），不是 tokenplus 元成本；`task-routing.md:72` 的「单任务累计 2 × 当前档单次」只管 ask.py 那条线。但整库体检这类大活派之前，仍要把范围与预估时长报老板。

## 5. 失败模式：识别信号与补救

| 模式 | 识别信号 | 补救 |
|---|---|---|
| **超时/被杀** | 前台跑满 600s、输出文件 0 字节 | 改 `background=True` 重派。联网核实单篇 10–20 分钟是正常量级，别当失败反复重派 |
| **删文件（prompt 丢失）** | `codebuddy -p "$(cat X)"` 报 `No such file or directory`，进程 exit 0、输出 0 字节 | 立刻查 prompt 目录是不是它的 cwd；prompt 改 `.md` + 移出 cwd；被删的 prompt 从任务书重写，不凭记忆补 |
| **输出空** | exit 0 但 `wc -c` = 0 | 三查：①prompt 文件还在不在 ②是不是前台被杀 ③是不是它干完没写盘（prompt 里要求它在 cwd 写 `<活名>.md` 报告） |
| **跑偏** | diff 里出现任务书外的文件 | prompt 写死「只改这几个文件，其余只读」；用备份回滚，不让它继续改 |
| **互相踩** | 两个任务的 diff 覆盖同一段落 | 按「改哪些文件」分组拆派，同一文件绝不拆给两个任务（今天实测） |
| **越界写文件** | prompt 写了「不许改现有文件」，它还是改了（且声称自己没改） | **实测**：`delegation-channels.md` 19:57 被改而当日只有一个会话，唯一可能是它。根因：`--add-dir` 就是**写权限**。补救：① 每单跑完对 `--add-dir` 目录做 `find -newermt` 比对，超出白名单就回滚；② 声明不算证据，**永远看 mtime + diff**；③ 不许它同时改两个目录 |
| **编来源** | 给了文号/条款号/DOI 但 curl 不到或与原文不符 | 抽 2 条自己 curl；**抽中一条编的，这批结论全部退回重核**，不逐条挑 |
| **「未核实」占位** | 只给 `--tools "Read"` 时退回「本文未核实，用前查官网公告」 | 加 `Bash` 重派（`dispatch/SKILL.md:64,69`）；真查不到的保留，但必须写清查了哪些源、为什么查不到 |
| **只标不改** | 报告里写了问题，交付物没动 | 补查回来的实值必须**落进交付物**，只写在报告里等于没查（`dispatch/SKILL.md:69`） |

## 6. 一页流程

1. 判活类型 → 查 §2 定通道与模型。
2. 写 prompt（`.md`，放 cwd 外）：任务 + 原始依据 + 列语义 + 硬数字 + 验收口径 + 「我方认识待你核实」+「只删你自己创建的临时文件」。
3. 派：codebuddy 走 background；ask.py 落盘 + `wc -c`。
4. 验：退出码 + 字节 + 真读回 + 抽 2–5 条回原文核。
5. 采纳：逐条核实；方向性纠错优先；三类误判要认出。
6. 落进交付物；改完重跑一轮，最多两轮。
7. 清场：只删自己创建的临时文件；它 cwd 里的 `sse_*.html` / `gov*.html` / `*.json` 是**证据链**，验完再清（`dispatch/SKILL.md:75`）。

## 7. 可选参数（`codebuddy --help` 可见，2026-12-08 核，**未实测，暂不写进流程**）

`--output-format json`（one final result，可用于机器回执）· `--json-schema <schema>`（结构化输出校验）· `--max-turns <n>`（防跑飞）· `--effort <minimal|low|medium|high|xhigh|max>` · `--fallback-model`（仅 `--print`）· `--system-prompt-file` / `--append-system-prompt` · `--autocompact <auto|tokens>`。CLI 另有 `--bg` 与 `codebuddy ps|logs|attach|kill`（detached session，与本侧 Bash 的 `background=True` 不是一回事，未实测，暂不用）。

## 8. 与现有文档的接口

- 档位与价格 → `../SKILL.md` §0.1、`../prices.json`（看 `updated` 字段；超 7 天重抓，`catalog.md:22`）
- ask.py 派单表真值 → `工作区/scripts/其他/ask.py:99-126`（`TASK_MODEL` / `LEVEL_MODEL`）
- 通道机制与回执闸 → `delegation-channels.md`（2026-12-08 19:57 已由并发会话补上 codebuddy 第四条通道，§1.3）；**本页与它的分工**：它讲「通道机制」，本页讲「喂料 / 验收 / 额度优先级 / 失败模式」。
- ⚠️ **它内部自相矛盾，待修**：`delegation-channels.md` §1.3 的调用式写 `cd <prompt所在目录>`（＝prompt 在 cwd 内），与它同一节「坑①」的「prompt 放在 cwd 之外」和今天的实测冲突 → **以本页 §3.5 为准**（prompt 目录 ≠ cwd）。
- 批量活必须派、喂料规矩、codebuddy 派工纪律 → `dispatch/SKILL.md:33-76`
