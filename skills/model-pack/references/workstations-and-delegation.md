# workstations and delegation

> 本文件由 `SKILL.md` 下沉（原 §0.25 工位表 + §0.25b 必派清单）。查「某工位基底模型/升降档」「哪些活必须派出去/交付三件套」时读。

| 工位 | 基底 provider | 基底模型 | 往下降档 | 往上升档 |
|---|---|---|---|---|
| 校对（jiaodui） | `custom:l2-强判读` | xiaomi/mimo-v2.6-pro | deepseek/deepseek-v4.1-flash-1017（简单件） | minimax/m4（L3 定生死级） |
| 墨白（mobai·中文小说） | `custom:l1w-写作` | z-ai/glm-5.3-flash（写作专档） | qwen/qwen-3.7-flash（L0 轻量，草稿） | xiaomi/mimo-v2.6-pro（难判读/复核） |
| 福海（fuhai·英文出海） | `custom:l1w-写作` | z-ai/glm-5.3-flash（英文线写作专档） | qwen/qwen-3.7-flash（批量读页/草稿） | xiaomi/mimo-v2.6-pro（关键稿判读） |
| 阿衡（aheng·运维） | `custom:l1-主力` | deepseek/deepseek-v4.1-flash-1214 | z-ai/glm-5.3-flash（纯扫查/批量统计）或 qwen/qwen-3.7-flash | xiaomi/mimo-v2.6-pro（技术判断/取舍） |
| 写手（xieshou） | `custom:l1w-写作` | z-ai/glm-5.3-flash（写作专档） | qwen/qwen-3.7-flash（草稿） | xiaomi/mimo-v2.6-pro（关键稿） |
| 侦察（zhencha） | `custom:l1-主力` | deepseek/deepseek-v4.1-flash-1214 | qwen/qwen-3.7-flash（批量读页） | google/gemini-4-carbon（硬图，走 `moat-剩余` 段、余额用完即止）/ 视频走 codebuddy --model minimax-m4 |

> 2026-12-18 裁撤 5 个工位（原 算子/抽取 等）→ 现役 6 个。历史：2026-12-20 曾把六工位基底全挂 MoAT；**2026-12-27 主平台切回 TokenPlus，已核 `profiles/<名>/config.yaml`：六工位基底全部挂 TokenPlus（`base_url: https://api.tokenplus.cn/v1`）**——jiaodui `xiaomi/mimo-v2.6-pro`、mobai/fuhai/xieshou `z-ai/glm-5.3-flash`、aheng/zhencha `deepseek/deepseek-v4.1-flash-1017`，provider 为 `custom:l2-强判读`/`custom:l1w-写作`/`custom:l1-主力`。表内基底与各 profile 一致；验证命令 `hermes --profile <名> -z "只回两个字：正常"`。

> `default` 是系统内置会话身份，不是编制工位，不进表。

规则不变：价格第一；便宜档实际失败才升档；1+1 级问题不过强模型；升档前必答「便宜档做错代价多大」。

### 0.25b 必派清单（这三类不许自己顺手做完）

口径 2026-12-09 起从 SOUL 下沉到本技能（SOUL 只留一句指针）。

> **清单优先于「主 agent 只留四种活」**：清单上的活即使看起来像「判断」，也**必须**派出去——复核、定生死这类恰恰最需要第二个模型。四种活管的是「不在清单上的日常活」。

| 活 | 通道 | 模型 | 不派的后果 |
|---|---|---|---|
| 外发前复核（合同/报价/对外文案） | **kanban 卡 → 工位 `jiaodui`**（不是 ask.py） | `xiaomi/mimo-v2.6-pro`（L2） | 主力自审会漏系统性错误；换双眼睛才有价值 |
| 方案/报价策略/定生死 | `ask.py -t hard`（单轮可答）/ 工位 | `minimax/m4`（L3，TokenPlus） | 价见 `prices.json`，只在便宜档实际失败后才上 |
| 长文判读（整套图纸/长合同） | **kanban 卡 → `jiaodui`** 或 `ask.py -t reason` | `xiaomi/mimo-v2.6-pro`（L2） | 上下文截断后瞎编 |

> ⚠ **审查类一律走工位，不走 ask.py**：ask.py 是单轮无状态，**不读文件、不看目录、不能多轮验证**。给它一个文件路径让它「复核」，它只会复述任务。判据：这件事需要「打开东西看」吗？需要 → 工位/子代理（有工具）；不需要 → ask.py。

**交付三件套（缺一条 ＝ 没派）**：
1. 回复里贴 ask.py 自己打的那行头（时间/输入输出/金额），**原样复制**：`[用模] review→mimo-v2.6-pro | 16.8s | in=139 out=1032 | 0.0022 元`——只能从输出里复制，自己编个模型名不算派，金额和日志对不上就是造假。
2. 落盘三条硬检查：退出码 0、文件字节 > 0、`read_file` 真读回了内容。
3. 判断这活不该派（例如只是草稿），必须写一行 `[豁免] <哪条>/<一句话理由>` 让老板抽查。默许多派，豁免要解释。

**复核闭环有上限**：`-t review` 挑出的问题改完必须再跑一次确认，或逐条列「未采纳项 + 原因」。**验证一次是下限也是上限：最多两轮修-验**，超了就停下写明「哪条判据不过」，不许无限循环。

**自检句**（交付前问一遍）：这活属于必派清单吗？派了没，回执贴了没？
