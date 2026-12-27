# ask落盘解析（自 SKILL.md 下沉，2026-12-19）

### ask.py 落盘解析：两个会静默吃正文的坑

**① `[用模]` 统计行位置不稳**。`py ask.py ... > out.md 2>&1` 时，`[用模] ...` 那行**有时在首行、有时在最后一行**（stdout/stderr 缓冲顺序不固定）。提取正文必须按行过滤：

```python
lines = [l for l in raw.split("\n") if not l.strip().startswith("[用模]")]
text = "\n".join(lines).strip()
```

**按首行切（`split("\n", 1)[1]`）会静默吃掉正文第一段**——本地看不出来，传到平台上才发现章节第一段没了，返工要把已发布的章重新覆盖一遍。落盘后回读一次头 100 字再用。

**② reasoning 泄漏成了正文**。长正文任务（整章改写、长文生成）时模型会把思考过程当 content 输出（实测吐过 97KB 的 "We need answer: deliver revised chapter..."）。三道防护：

1. `--system "You output ONLY the revised prose, no preamble, no plan, no commentary"`
2. `--max-tokens` 给足（改 2000 词的章给 20000）——给少了 reasoning 先吃光额度，正文被截断成半个开头
3. 落盘前门控：词数不在源稿 **±40%** 区间、或开头 200 字含 `We need` / `Let's` / `I'll` 就丢弃重跑，**不要存**

> 单章跑比批量跑可靠：批量循环里一章卡住会拖死整批（实测 6 章批次卡在第 2 章 25 分钟），单章脚本失败可单独重跑。
