---
name: novel-chapter-editing
description: Edit/expand Chinese novel chapters with style preservation.
whenToUse: "要在保持文风前提下编辑或扩写中文小说章节时用。"
---

# Novel Chapter Editing

For editing, expanding, formatting, or creating novel chapters. Primary target: 星海贪饕 (番茄小说, 日更, 已签约).

## File locations

- Novel root: `$WORK_DIR/小说/星海贪饕-番茄/`
- Chapters are individual `.docx` files named like `第44章 饿.docx`

## Style conventions (星海贪饕)

- **Sentence rhythm**: Extremely short sentences. Frequent line breaks. Dashes as pauses.
- **Structure**: Numbered sections (一、二、三), each a self-contained vignette.
- **Patterns**: Repetition with progression, internal monologue, body horror, poetic minimalism.
- **Dialogue**: Minimal, often just a single word or phrase in quotes.
- **POV**: Third person, tight on 沈戈's internal experience.

## Formatting standards

- Title: 黑体, 16pt, bold, centered
- Body: 宋体, 11pt
- Line spacing: 1.5x
- Page margins: default (2.54cm all sides)

## Workflow for expanding/editing a chapter

1. **Read the original**: `read` on the target docx. It auto-extracts text.
2. **Read adjacent chapters**: Check ±1 chapter for transitional continuity.
3. **Preserve style**: Match sentence length, rhythm, line-break patterns. Do NOT smooth out fragmentation — it's intentional.
4. **Expand inward**: Add detail within existing scenes, not new scenes. Sensory details, internal reactions, environmental texture. Keep original structure intact.
5. **Backup first**: `cp` the original to `*_原版备份.docx` before writing.
6. **Write via python-docx**: Use `execute_code` with formatting specs above. Do NOT use word-mcp for full-chapter rewrites.
   - **If execute_code fails with SyntaxError** (common when Chinese text contains mixed `""''` quotes): write the script to a `.py` file via `write`, then run with `terminal python script.py`. Clean up the temp script after.
   - **Alternative**: build the text as a `lines = [...]` list of strings in Python, loop to add paragraphs. This avoids inline quote conflicts entirely.
7. **Report changes**: List what was added per section, concisely.

## 批量润色（几十~上百章的"补足<4500字"场景）

单章手工编辑适合少量章节；大批量补足字数用脚本批量跑，不要一章章手工改。

- 脚本：`$WORK_DIR\工具\脚本\小说\polish_tokenplan.py`（Token Plan qwen3.8-max-preview 批量润色，断点续跑）
  - 用法：`python polish_tokenplan.py --only 星海贪饕`（全量） / `--limit N`（测试）
  - 输出：`$WORK_DIR/小说/优化完成_千问/星海贪饕/`（docx+txt，原文不动；目录由脚本首次运行时创建，现未生成）
- 补 short 脚本：`fix_short.py`（读 state 里二次扩写仍<4500 的章节，第三次强化扩写）
- 三遍扩写策略（实测有效）：一遍不足 → 二次扩写；二次仍<4500 → 第三次用「严格 4800-5500 字，不得少于 4800」强化提示，短章节也能达标（如 4147→5216、4055→4558）
- 提示词核心约束：严格保留情节走向/人物/对话核心与黑暗沉郁文风，只扩写氛围/动作/心理/感官描写，成文控制 4500-5500 字，只输出正文首行标题
- 字数达标判断：`hanzi = len(re.findall(r'[\u4e00-\u9fff]', text))`

## Pitfalls

- Do NOT "fix" the short-sentence style. Fragments and dashes are deliberate.
- Do NOT change the chapter title or add new numbered sections.
- Always backup before overwriting.
- python-docx `Document()` creates a fresh docx — original formatting is lost but standardized formatting is applied.
- `execute_code` sandbox can choke on Chinese text with mixed quotation marks (`'"...'想'..."'`). Fallback: `write`→`terminal` or use a `lines[]` list to sidestep quote escaping.
- 番茄破AI腔铁律（写在设定卡style里照样要逐字查）：禁『缓缓/微微/仿佛/似乎/顿时/瞬间/竟然/嘴角/目光/不由/渐渐/越来越/心中/有些』、禁『不是X而是Y』、禁总结升华收尾。成章后用脚本逐字grep自查，**补字数/后加段落必重新自查**——新引的句子极易再带禁词（如‘排行榜不是后台生成’里的‘不是’、‘看清的瞬间’里的‘瞬间’）。自查脚本：临时py查 `re.sub(r'\s','',body)` 字数 + 对禁词list `body.count(b)`，正文取首行标题之后内容。
