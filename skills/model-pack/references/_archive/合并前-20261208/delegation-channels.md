# 执行通道：派单表怎么真正落地

> SKILL.md §0.2 只说「哪类活派给谁」。**这一页说「用什么把活送过去」**——缺这一层，派单表退化成纸面规则。

## 1. 四条通道，能力边界是硬的

| 通道 | 能到什么模型 | 结果进不进对话上下文 | 适用 |
|---|---|---|---|
| Python/脚本 | 不调模型 | — | 算术、对账、格式化、查表、提量 |
| `delegate_task` 子代理 | **只能** `delegation.provider` / `delegation.model` 那一个 | 进（子代理 summary 回到父上下文） | 并行搜集、批量读文件、机械抽取 |
| `ask.py -t <类型>` 串行点射 | 任意（L0–L3 全表） | **不进**，必须落盘再读回 | 所有需要上升档位的活 |
| **`codebuddy` CLI** | 自带模型池（`minimax-m4` 优先 / deepseek-v4.1-flash / kimi-k3.1-pro / glm-5.4 / hy4std） | 不进，只落盘 | **重活/长活**：联网核实官方原文、跨文件一致性、长报告、批量改写 |

### 1.3 codebuddy CLI = 第四条通道（重活专用，优先用）

```bash
# prompt 与 cwd 必须分开（它会删自己 cwd 下的 *.txt）
cd /d/agent/工作区/_tmp/<事项> && codebuddy -p "$(cat ../<事项>-prompts/<任务>.md)" --model minimax-m4 --add-dir "<目标目录>" --tools "Bash" -y > <out>.md 2>&1
```

- 非交互，1–20 分钟；**联网核实类常拖到 15 分钟以上**，必须 `background=True` + `notify_on_complete`
- 能自己 curl 官网 / 读财报 PDF / 跨文件比对 / 写几十 KB 报告——比 `ask.py` 单次点射重一个量级
- **额度策略**：额度有期限时优先派它（老板明文：额度不用完等于亏），不要为省算力自己硬干

**三个坑（都踩过）**：
1. **它会把它 cwd 下的 `*.txt` 当 scratch 删掉**（一次丢了 5 个 prompt）→ prompt 写成 `.md`、放在 cwd 之外；prompt 末尾补一句「`<prompt目录>` 不是你的，不许删」
2. **判定看输出文件字节，不看退出码**——它几乎总是 exit 0，失败时 `<out>.md` 是 0 字节或只有 `cat: No such file`
3. **它会反过来纠正你的 prompt**：喂错事实（例：说部委是 21 个）它会按官方原文改成 26 个并写理由——方向性纠错要重视，但每条结论仍要自己复核

**喂料规矩（决定质量）**：只喂**原始依据 + 成品原始导出**（合同 docx / XML 直提 / 官方文档），**绝不给它你的结论、期望值、你算的数**——给了它只会背你的课文，失去交叉校验的意义。

**验收规矩**：它自报的「已改完/共 N 处」不算数；必须自己 grep/读回核查，并用写死的判据脚本跑一遍（新事实与旧事实都要查）。

### 1.1 `delegate_task` 没有 model 参数（硬限制）

工具 schema 只有 `action/context/goal/images/message/output_schema/subagent_id/tasks`——**没有 model、没有 provider**。子代理固定继承 `config.yaml` 的 `delegation.provider` 与 `delegation.model`。

后果两条，都很致命：
- **想靠委派升档是不可能的**。「派个子代理用强模型审一下」这个念头本身就是错的，机制上做不到。
- **基底模型 == delegation.model 时，派活等于复制自己**（默认配置就是这种形态：基底 L1、delegation 也是 flash 级）。既然派出去和自己一样弱，理性选择就是跳过——于是「多模型配合」永远不发生。

要按任务换模型，唯一通道是 `ask.py`；要并行且每卡不同模型，只有 `kanban_create(..., model=, provider=)`（dispatcher 拉起，异步、每卡独立上下文，`worker_executions` 表可查有没有真跑过）。

### 1.2 `ask.py` 输出不进上下文

它是子进程，stdout 只回到 terminal 结果里。长输出会被截断，所以标准姿势是**落盘 + 读回**：

```bash
cd /d/agent/工作区 && python scripts/其他/ask.py -t <类型> "<prompt>" > _tmp/<活名>.md 2>&1
echo "退出码:$?"; wc -c _tmp/<活名>.md
# 然后 read_file 读回，确认内容非空、真的回答了问题
```

不落盘直接看 stdout，长回答会被截断成半句话，然后你拿半句话当分析结果。

## 2. 派活回执（闸门必须机器可校验）

**自填的「[用模] xxx」字符串没有约束力**——不调工具也能打标，第二天没人能查。真闸门要求回执**复制自工具自己的输出**：

```
[用模] reason→qwen4-max | 13.2s | in=203 out=1069 | 0.0160 元
```

（2026-12-04 起 `ask.py` 统一打这一行；`[ask.py]` 旧格式已废弃。）

这行的耗时/输入输出/金额来自真实调用，编不出对得上的数。

**三条硬检查，缺一条＝没派**：
1. 退出码 0
2. 落盘文件字节数 > 0
3. `read_file` 真读回了内容

**豁免也要留痕**：判断这活不该派（草稿、内部自用），写 `[豁免] <清单条目>/<一句话理由>`，让老板能抽查。默认多派，豁免要解释。

**复核闭环**：`review` 挑出的问题，改完必须再跑一次，或逐条列「未采纳项 + 原因」。只审一遍不回修＝走过场。

## 3. 诊断「到底派没派」（read-only，先取证再下结论）

`$HERMES_DATA\state.db` 是唯一真值：

| 表 | 看什么 |
|---|---|
| `session_model_usage` | 各模型实际跑过多少会话——**这一列只有主力模型名 = L2/L3 从没真跑过** |
| `worker_executions` | kanban 派工跑了多少次，0 = 按任务 pin 模型从没搭过 |
| `async_delegations` / `resumable_subagents` | 子代理派了多少轮 |

现成脚本：`python 技能/model-package/scripts/usage_report.py`。

**别用会话 dump 文件做统计**：`data/sessions/request_dump_*.json` 里带着完整系统提示（含工具清单），grep `delegate_task` 会全命中，得出一堆假调用记录。只查 state.db。

## 4. 改了提示词，当轮不生效

系统提示在会话开始时固化。改 `SOUL.md`（或 profile 的 SOUL）后，**从下一个新会话起才生效**；当前会话仍按旧版本执行。报「已修好」时必须同时说明生效时机，否则老板会当场验证并发现没变。

## 5. 通病：规则写在提示里，工具却做不到

**症状**：一条常驻规则反复不被执行（「该派强模型的活从来没用强模型」）。

**第一诊断方向不是执行力，是可行性**：先去查工具 schema 与 config 里那个动作**到底存不存在**。存在不存在的假承诺，等于给执行者出了一个无解的题，理性结果就是静默跳过。

排查顺序：
1. 工具 schema 有没有这个参数（`delegate_task` 没有 model → 升档承诺作废）
2. config 里的实际取值（`delegation.model` 只有一个）
3. 环境里有没有别的通道能做到（`ask.py` / `kanban model pin` / `a2a`）
4. 有 → 把规则改写成「触发条件 + 执行通道 + 可校验回执」三件套；没有 → 删掉这条规则，别留着骗自己
