# 去 AI 味：写稿禁令与改造接法

> 来源：2026-12-10 HSW 被编辑点名 "Please avoid submitting AI-generated work" 后的实证改造。
> 结论：**AI 味不是模型问题，是流程缺环节**——写稿 prompt 无禁令、机检只查制度、审校是同模型自审、humanizer 没接进流水线。

## 一、根因（四条，逐条对应补救）

| 环节 | 原状态 | 补救 |
|---|---|---|
| 写稿 prompt | 只给场景/物件/落点，无句式禁令 | 加「文风禁令」段（见下） |
| 0 元门禁 | 只查编号/机关名/格式 | 加 `scripts/ai_tell_check.py`（4 指标） |
| 审校 | AI 审 AI，同类判同类 | 审校只查**事实与连续性**，文风交给机检 + 抽样人读 |
| 流程 | humanizer 建了但没接 | 机检不过 → humanizer 改造 → 复检 |

## 二、写稿 prompt 的「文风禁令」段（复制即用）

```
# Style bans (violating any of these means the chapter is rejected)
1. No aphoristic closes. At most TWO paragraphs per chapter may end on a short
   judgment sentence. Every other paragraph ends on an action, an object, or
   plain speech — or just stops.
2. No dialogue where every line lands a punch. Real people stall, repeat
   themselves, answer the wrong question, or say nothing. Cut two-thirds of the wit.
3. No explanatory narration. Never tell the reader the meaning or cost of what
   just happened. Delete "which meant that", "it would cost her X", "she had
   been dreading".
4. At most FOUR precise figures per chapter. Blur the rest ("a few dollars",
   "half past nine").
5. Vary paragraph shape. Allow paragraphs that are only dialogue, only objects,
   only silence. Do not end every paragraph with a judgment.
```

## 二·零 · 头号病根：思考泄漏（比 closer/数字更根本，2026-12-11 A/B 实测）

**已封装成 ask.py 的 `--novel` 模式（最省事，别手拼 prompt 了）**：
```bash
python 工作区/scripts/其他/ask.py --model deepseek/deepseek-v4.1-flash-1017 --novel --file 章节prompt.txt
```
它自动做三件：① 前置「只出正文，不许规划/数词/思考」强制指令；② 事后剥掉首尾泄漏段（_strip_thought_leak）；③ temperature→0.85、不给 max-tokens 上限。实测 1017 出稿 0 泄漏、不截断、约 0.002 元/200词，质量接近 qwen4-max（0.0123元）而省 83%。出稿后配 `slop_check.py` + `rhythm_check.py` 机检闭环（实测三闸全绿）。

**两个模型（1017 和 qwen4-max）在裸 prompt 下都会把「规划/数词/自我检查」当正文喷出来**：1017 输出 "We need answer only prose… Check word count ~160? Need ~200…"，qwen4-max 输出 "Keep ~200 words… Draft:… Let me write carefully…"。这不是模型笨，是**写稿 prompt 没强制「只出正文」**。HSW 的 AI 味很可能就源于此（思考稿混进正文/按思考稿改）。

**修法（P0，0 元，已验证）**：写稿 prompt 第一段硬加：
```
CRITICAL OUTPUT RULE: Output ONLY the final story prose. Do NOT plan, do NOT
count words, do NOT think aloud, do NOT write "Draft:", "Need", "Let me", or
any meta-commentary. Your first character must be the first character of the
story. If you plan or explain, the output is rejected.
```
实测：加前 1017 喷满思考→截断；加后**第一句就是正文**，且质量不输 qwen4-max，成本只有它的 1/5（0.0024 元/200词）。

**配套机检（出稿后）**：正文首段若出现 `We need / Let me / Draft: / Check word count / Need ~` 等元话术 → 判定失败重写。

**第二个坑**：1017 走 **tokenplus** 时 ask.py **不会关 reasoning_effort**（只有千问平台才强关），给 `--max-tokens` 会把 token 烧在内部推理上、正文没写完就 `截断:已顶到上限`。**跑长正文用 `--max-tokens 24000` 或干脆不给上限**（max_tokens=None 会完整出稿）。

**⇒ 结论**：不换贵模型。1017 + 「只出正文」强制指令 + 不设上限，就能出接近 qwen4-max 的质量，成本 1/10。贵模型只在关键稿润一次。

**一键闭环工具 `scripts/novel_gen.py`**：`--prompt p.txt --out ch.md` 把「1017 生成（自动 --novel）→ slop + rhythm 双闸 → 不过自动带失败反馈重写一次」合成一条命令。实测重试循环真会触发（第1次抓到 1 处 show-don't-tell → 第2次改写通过），不是摆设。注意它靠 prompt 的“重写纠正失败项”来修，但**字数和质量不经调用者认可就投**——1017 写长章易缩水（要 1700 词常出 1300），定稿前必须人读一遍，不能只看 exit 0。

## 二·一 · 1017 的能力边界：能「新写」，不能「改旧稿的节奏」

实测结论（2026-12-11 Widow Clause ch1 改稿实验）：把一篇已写好、被编辑嫌「风格不符」的旧稿喂给 1017 做「编辑模式改写」，它只会**删几句金句**，节奏几乎不动——描写占比 66%→65%、动作 30%→31%，等于没改。而同一模型**从零写**新章时（给场景+钩子要求）能控节奏到描写 49%/动作 45%。

**机制**：编辑模式 prompt 让模型「保留原文句子」，它就会把 90% 原句照抄、只抠掉几个比喻；真正改节奏需要**重写段落**，那是强模型（qwen4-max 级）+ 更大投入的活。

**⇒ 决策规则**：
- 改**旧稿风格/节奏** → 别指望 1017 编辑模式，要么上强模型重写（0.2元/章级），要么【新写一遍】而不是改。
- 改**新写稿的 AI 味/句式** → 1017 编辑模式够用（删金句、拆长句有效）。
- **文学向书别硬压节奏**：慢节奏文学悬疑的描写占比 65% 是特性不是病，用网文 55% 阈值硬卡它=毁优点。节奏阈值要按书的题材定，不是一刀切。

## 二·二 · 机检 0 分 ≠ 编辑会过（别被机检骗）

HSW 原稿和 Widow Clause 原稿 **slop_check 都是 0.0/10 满分**，却都被编辑拒（「疑似AI」「风格不符」）。**词表机检只防得住烂稿（满屏 delve/tapestry/em-dash），防不住「技术上合格但编辑觉得像AI」的审美问题**（过度工整、格言腔、Author's note 金句、每章开头小哲理）。这类只有人读或强模型能判。**机检 exit 0 只代表「不至于满身硬伤」，不代表「能过编辑」，绝不能拿机检分当投稿信心。**

## 三、0 元机检（交付前必跑）

```bash
python 技能/novel-factory/scripts/ai_tell_check.py 稿子.docx
# exit 0 通过；exit 1 打印哪条不过
# 可调阈值：--max-closers=2 --max-nums=10
```

四个指标与人写基线（英文小说）：

| 指标 | 人写基线 | AI 常见 | 脚本阈值 |
|---|---|---|---|
| closer 密度 | 0–2 / 章 | 5–8 / 章 | >2 不过 |
| 精确数字 | 4–10 / 章 | 15–42 / 章 | >8 不过（制度细节多的稿放宽到 10） |
| 平均句长 | 12–15 词 | 16–18 词 | >16 不过 |
| 段长方差 | 250–600 | <200（整齐划一） | <250 不过 |

**注意**：脚本读 docx 需要 `python`（Hermes venv 有 python-docx），`py` 没有；无 docx 时脚本会自动降级读 zip 里的 XML。

## 四、humanizer 接法

机检不过时：

1. 把**不过的那几条指标 + 具体句例**（脚本会打印）喂给模型，不要只说「去 AI 味」
2. prompt 里同时给「必须保留的真人味」清单（制度细节/双语动作/具体物象）——否则模型会连细节一起削平
3. 一次改写一章，改完复跑机检
4. closer 改到 0 是正常的：编辑嫌 AI 味时，**宁可平一点也不要留金句**

## 五、实证数据（HSW 第 1 章）

| 版本 | 平均句长 | closer | 精确数字 | 编辑反馈 |
|---|---|---|---|---|
| 原稿 | 17.1 词 | 2 | 17 | 拒：「前三章不吸引 + 不要提交 AI 生成的作品」 |
| 改写后 | 13.8 词 | 0 | 9 | 待投 |

3 章合计原稿：closer 8、精确数字 42、平均句长 16.1 —— 三项全超。

## 六、体裁问题另行处理

机检只管句式。**「不吸引」是节奏/体裁问题**，改句式治不了：
- 平台读者要强钩子 → 第 1 章前 300 词内必须出现「不对劲」
- 慢热的文学化铺陈在网文平台是结构性劣势
- 改稿时把「悬念」从章末提前到开篇，并让每章末留一个未解的具体问题（不是情绪句）

### 六·补：节奏有量化信号，别只靠人读

「不吸引」不是纯主观。用**动作动词 / 反思动词 / 描写动词（be-have-exist）三分占比**量它（`scripts/rhythm_check.py`）：描写（was/is/had/seemed/appeared/stayed…）占比高 = 大量静态 be/have 铺陈、动作极少，是编辑说 not engaging 的量化证据（`ai_tell_check.py` 的 4 指标查不出这条，它只看句长/closer/数字/段长方差）。

- **判据**：单章「描写动词占比 > 60%」报 FAIL、动作动词占比 < 25% 报 WARN。改法是拆静态长句、把 be-have 判断句改成动作/对白/物象。HSW 重写后实测压到 描写 49% / 动作 45%（原稿偏拖）。
- **⚠ 动词表决定结果，词表窄会把好稿误判成坏稿（本 session 实际踩过）**。用一个窄动作词表测 HSW，判出「描写 79%、动作 20% 太拖」；换成完整词表（补 put/drew/wrote/reached/pressed/slid/nodded… 常用动作词）同一章实为「动作 44%、描写 55%」正常。**判据没被已验证过的样本核对过，就不能拿来下「稿子不行」的结论**——词表检测只是粗筛，最终靠人读。细则见 `scripts/rhythm_check.py` 的 ACTION/COGNITIVE/BE_HAVE 三张表，扩词优先补高频动作动词。
- **来源与移植**：该方法抄自开源 `armchairfuturist-code/novel-writer-harness`（StoryForge，自述综合 12+ 开源项目）的 `pipeline/style_engine.py`——纯 Python 零成本，10 维文风指纹（句长±标准差/对白密度/感官密度/三分动词占比/POV距离/钩子密度/6 类情绪密度），还能 `compare_profiles` 做**跨章文风漂移检测**。拉源码：`api.github.com/.../git/trees/<branch>?recursive=1` 取路径再 `raw.githubusercontent.com` 拉文件（**GitHub 必须走 7890 代理**；SSL 偶发 `UNEXPECTED_EOF`，curl 加重试 3 次并用 `--tlsv1.2` 即可）。
- **移植时的坑**：① 原脚本 `from pipeline.state_io import atomic_write_json`，单文件跑要 stub 掉这个 import 再 `extract_style()`；② 动词/情绪词典是**英文**，中文稿要么加中文词表要么只取句长/对白/段长这几维；③ 它的 `factcheck.py` 是英文正则查 eye/hair/timeline，**对中文网文和"制度编号矛盾"（如执业年限 10/4/4 打架、时间点 9:31 vs 9:15）不适用**，别硬搬——那种数字一致性要另写"数字/年限/时间点跨章比对"脚本。
- **抄项目的方法论（杀时间也省钱）**：升级写作/检测流水线时，**别停在第一个看起来相关的项目**。一次搜 3-5 个同类开源项目（关键词组合 `AI novel pipeline / humanize AI prose / show-don't-tell detector / avoid AI-detection` + 中文 `开源 小说 流水线 多智能体`），**逐个拉源看 `evaluate.py` / `slop_score` / `style_engine` 这类真实现**，只抄「纯 Python、零 API 成本、可单文件跑」的函数（nail 检测/风控），拒绝需要整套依赖/多模型路由的框架。抄完必须拿**已验证的好稿+坏稿反向跑**验证（坏稿能判不过、好稿能过）才算抄对了——只读不验，容易把“永远放行”的假闸当宝。GitHub API 拿树见上条（`git/trees/<branch>?recursive=1` 再 raw 拉）；`web_extract` 对一些仓库会回空，改用浏览器读 README。

## 七、改写操作的三个坑（实测）

1. **ask.py 跑长文改写必须 `--max-tokens 24000`**。给 8000 时日志显示 `out=8000` 看着正常，但那 8000 全被 reasoning 吃了，正文只出 2.5KB 就截断。判据是**输出文件字节数 vs 原文长度**，不是日志的 out 值；万字章节约 24000 tokens。
2. **prompt 必须带「MUST KEEP」清单**（制度细数/双语工作动作/具体物象/关键对白），否则模型分不清「AI 味」和「专业细节」，会把护城河一起削平。同时给「MUST CUT」的具体句例（从原文里挑），比抽象的「去 AI 味」有效得多。
3. **验证「没编造」要用 grep，不要靠肉眼对比**。读原文时遇长文件容易截断，会把模型保留下来的原句误判成新增情节。做法：对可疑专名/情节 `grep` 全文原文，命中即原文就有。
4. **跨章硬伤要脚本扫，不能只靠人读**：重写完全书后，用 Python 正则一次性抽出所有「年限（six years）/ 金额（$\\d+）/ 编号（01VE… / 1:26-cr-…）/ 时间点（\\d{1,2}:\\d{2}）/ 年龄」做 Counter 统计，看同一类是否冒出多个互相打架的值（原稿就栽在执业年限 10/4/4、时间点 9:31 vs 9:15）。同名同号必须全书统一；不同人同数字（如 Rafael 在押 six months vs Marisol 执业 six years）不算冲突，要分清主体。

## 八、去 AI 味重写的审稿-修复环（实测一轮走完的硬门）

- **词数门禁是双口径，审稿两轮都要同时过**：① 任务书区间（相对旧稿 ±10%）；② 书级/bible 区间（如「每章 1,800–2,200 词」）。只核 ① 会在复验时被占出来的 bible 下限 拖住一轮（实测 ch3 旧稿 1,900 → 改稿 1,775 落在 ±10% 内却低于 1,800，复验才列为必改）；**审稿任务书里就把两条都写出来**，让审的人第一轮就判。
- **机检阈值贴顶时，任何补词 / 改句都带三条紧箍**：精确数字（如 8/8）、closer（1/2）、em-dash=0 都贴顶时，补词只能用**拼写数字（two/three）+ 长句收尾 + 无新数字串**——补一句普通叙述（如加 47 词）就可能踩破线，需重跑机检确认三项数字未涨。
- **审稿报告要给「试改验证」的数字**（在副本上把 M 全改完重跑五套、写明改后各指标），写手照改即零试错；下一轮复验只做「打开文件按行号核改动 + 重跑机检 + diff 确认没改出清单以外的行」。
- **审稿人也会漏，两轮都要看同一份 bible**：第二轮复验时仍要重读 bible 的硬门槛（词数下限、Coroner/Medical Examiner、卷宗日期等），不能只看「上轮 M 是否改到位」。
- **给写手的任务书要列「必须同时保留的事实清单」**（编号/金额/日期/人名/代词）——否则去 AI 味时很容易把 `ten years ago` 改成 `twelve years back`、把 `$250,000` 掉符号、把 `8:12` 换算成 `eight minutes past eight`（三处实测都是改稿引入的新错，比原作还糟）。
- **写手改完必须回填「改动行号 + 改后原句」**；修 M 的轮次只改被点名的行，**chv3 某章零改动就写「零改动、指纹未变」**，不要顺手再润一遍。

## 九、复杂度不降 AI 感（老板口径 2026-12-24，先问「要不要写烧脑」时照这条答）

- **AI 感分两层，别混**：① **语言肌理**（决定 ~80% 体感：句长均匀、段长方差小、三连排比+抒情收束、泛称多专名少、旁白解释动机、对白占比低、精确数字/破折号成堆）② **情节顺拐**（角色永远选最优、冲突总解决、代价不兑现）。**机检量的全是 ①，把大纲拧成麻花一个数字都不动。**
- **烧脑 ≠ 降 AI 感，常是反效果**：靠加设定量/规则说明堆出来的「复杂」，把「解释」写满——解释是 AI 最大破绽（拿读者当考官、把什么都交代清）。对跳读型渠道（番茄/Inkitt）烧脑 = 掉完读率，且**机检不查设定矛盾**，后果链越长越容易自爆（先接 `novel-continuity-设定一致性.md`）。
- **能治 ② 的不是复杂而是「简单规则 × 复杂后果」**：一条读者记得住的规则（例：每七天能回信一次）＋ 3–5 层后果链 ＋ 不解释 ＋ 让角色选非最优 ＋ 代价真落地不回收。机制简单好跟、后果歪得猜不到。
- **要做就按这个顺序**：① 先修句子面（最便宜、机检能验、当前机检阈值就是它）→ ② 再做「简单规则×后果狠」（BoughtWife ink 稿即此路数）→ ③ 最后才碰真·烧脑（多线/时间诡计），限长线或悬疑类。
- 老板一句「后面记得就行」= 不要拿一章做演示对比，这条口径留着以后写稿/审稿用。
