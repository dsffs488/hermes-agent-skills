# 用 CodeBuddy CLI 免费档批量出英文小说初稿

> 免费档模型结论与调用方式见 `model-pack`；本页只留批量脚本与运行坑。

## 一、为什么用它
- **免费**（hy4.1-flash 是 CodeBuddy 免费档，不烧 tokenplus 钱）
- 质量：实测同 prompt 下与付费强模型（kimi-k3.1-pro）差距可接受，钩子/句子都够网文用
- 适合：要量产 30 章、50 章的初稿；写完再用 1017/贵模型精修关键章

## 二、调用方式
```bash
# 走封装，中文/长 prompt 一律用 -PromptFile（UTF-8 文件），不塞命令行
powershell -ExecutionPolicy Bypass -File $WORKSPACE\scripts\协作\codebuddy.ps1 ^
  -PromptFile $AGENT_HOME/collab\产出\ch_brief.txt -Model hy4.1-flash -Mode acceptEdits -MaxTurns 20 -Workdir $AGENT_HOME/collab\产出
```
- `-Mode acceptEdits`：允许它写文件（让它把整章写到指定路径）
- `-MaxTurns 20`：写一章要 10+ turn，给少了会 "Max turns exceeded"
- 单章 2-4 分钟，30 章串行 1.5-2 小时 → **后台跑**

## 三、每章 brief 的骨架（关键：别让模型读整本 bible，会跑偏）
1. 角色声明："commercial dark romance web novel, NOT literary fiction/legal thriller"
2. **HARD RULES**：第三人称限知(Marisol)/字数 1800-2200/对白25-40%/禁 em-dash·suddenly·murmured·whispered·not-X-but-Y/必含三个锚点字面串/西班牙语≤8词
3. **DARK ROMANCE SOUL**：男主用具体小动作施力、女主恐惧在身体里、第4章起每章一个"收紧"动作+一次"一步之遥"对峙+"不该觉得安全"瞬间
4. **本章节拍**：把 bible §6 该章节拍压成一段写进 prompt（不让它自己去 bible 里找）
5. **章末钩**：明确"落在具体物件/一句原话，不落在感慨"
6. 要求写到指定路径 + 回复 DONE

## 四、批量脚本与运行坑
`$AGENT_HOME/collab/产出/batch_hsw.py`（HSW 专用，含 30 章节拍+锚点表）。跑 `py batch_hsw.py 起章 止章`，**已写过的章（>3000B）自动跳过**，所以可断点续跑、可分段跑（先跑 1 批验证再跑全量）。产物落 `协作/产出/hsw-rw/chNNN.md`。质检：`py 协作/产出/qc_hsw.py [目录]`（词数/em-dash/禁词/锚点/slop 一键体检，出不合格清单）。

**三个实测坑（都会让你白等或白跑）：**
1. **`-Mode plan` 不写文件**——只在 stdout 打正文。要它把整章落到指定路径，必须 `-Mode acceptEdits`，且 brief 里明确写「Save the chapter to <绝对路径> using your file write tool, then reply DONE」。
2. **单章耗时波动大（2–6 分钟）**，会超过 foreground terminal 的 180s 上限 → **必须后台跑**（`background=true, notify=true`），别在前台等；脚本内 subprocess timeout 给 420s 兜底。
3. **同一时刻别跑两个 codebuddy 批量**（互相抢 node/积分，容易双卡）——前一批进程真的退出（node 进程消失）再起下一批。

## 六·附：出稿后必做机器质检（不止人手看）
跑 `qc_hsw.py`，逐章过：字数 1800–2300、`—`（真 em-dash）为 0、CJK 为 0、禁词 0、本章三个锚点字面串齐全、slop ≤3。**不合格章单独重跑**（移走旧文件 → batch 脚本会重出）。注意 slop_check 的 em-dash 计数会把 `--` 也算进去，以 `grep '—'` 的真 em-dash 为准。

## 五、平台格式冲突（重要）
- **Hopwriter 要 `Author's note:`**（每章开头白烂话）
- **Inkitt 明确禁 author note / 目录 / 外链**
- ⇒ 批量出稿**不带 author note**，投 Hopwriter 时再单独加（或维护两版）。
