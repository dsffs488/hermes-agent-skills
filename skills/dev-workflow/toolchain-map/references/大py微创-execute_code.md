# 大py微创-execute_code（自 SKILL.md 下沉，2026-12-19）

### 给大 py 做多点微创：别手链 `patch`，用 execute_code + 断言

给一个几百行的 py（如 `ask.py`）加多处改动时，**连续手调 `patch` 很容易改坏**——本 session 实测：插入函数时缩进错、`patch` 时手滑删掉必需行（`parts=[...]`、`if not image:`）导致 `IndentationError`/`NameError`，反复三次才恢复。**改大 py 的正确流程**：

1. 先 `cp 原文件 原文件.bak-<时间戳>`（可回滚）。
2. 用 `execute_code` 做字符串替换，每次替换前断言锚点唯一、替换后 `ast.parse` 验语法：
   ```python
   src = open(p, encoding="utf-8").read()
   assert src.count(anchor) == 1, "anchor 不唯一"
   src = src.replace(anchor, new, 1)
   open(p, "w", encoding="utf-8").write(src); ast.parse(src)
   ```
   多处改动放**同一次 execute_code**，中间出断言失败立刻知道是哪处。
3. 改完专项复核：`for k in [关键函数名, 新参数]: print(k, src.count(k))`，确认该有几处就几处。
4. 已改坏就 `cp 备份 原文件` 重来，不要在坏文件上继续打补丁。

`patch` 工具本身对**单行、精确、唯一**的替换是安全的；风险在「连续多段、跨函数插代码」——那种活儿归 execute_code。
