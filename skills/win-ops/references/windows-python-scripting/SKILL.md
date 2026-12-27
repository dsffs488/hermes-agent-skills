---
name: windows-python-scripting
description: Windows git-bash 写 Python 脚本的坑：glob、路径、MCP 沙箱、断点续跑。
whenToUse: "要在 git-bash 下写 Windows Python 脚本、处理 glob 路径沙箱和续跑时用。"
version: 1.0.0
author: hermes-curator
license: MIT
category: windows
tags: [python, windows, scripting, git-bash, mcp, playwright]
related_skills: [windows-terminal, edge-browser-automation]
---

> ⛔ 历史参考：`D:\Hermes` 已于 11-14 删除，勿照跑。

# Windows Python 脚本开发坑与模式

## When to Use
在 Windows 上写/调 Python 批量脚本时：glob 匹配不到文件、混合目录崩溃、MCP run_code 无法落盘、需要恢复浏览器登录态、或要写可中断续跑的长任务批处理。

在 Windows（Hermes terminal 走 git-bash/MSYS）上写 Python 批处理脚本时的实测经验。涉及目录遍历、文件过滤、浏览器自动化辅助、长任务批处理。

## 坑 1：glob/fnmatch 的 `+` 不是通配符（2026-08-27 实测翻车）
- `glob.glob("第[0-9]+章*.docx")` **匹配不到任何文件**——Python 的 glob 走 fnmatch 语法，通配符只有 `* ? []`，`+` 是字面量
- 正确：宽松 glob + 正则过滤
  ```python
  valid = [f for f in glob.glob(os.path.join(d, "第*章*.docx"))
           if re.match(r'第\d+章', os.path.basename(f))]
  files = sorted(valid, key=lambda f: int(re.search(r'第(\d+)章', os.path.basename(f)).group(1)))
  ```
- 排序前先过滤的另一个原因：目录里混入非目标文件（如 大纲.docx、创作方案.docx）会让 `re.search(...).group()` 直接崩溃

## 坑 2：MSYS 路径前缀
- git-bash 的 `/c/...`、`/d/...` 路径 Windows Python 不认（OSError）；脚本内用 `C:/...` 或 `D:/...` 原生盘符路径
- 命令行参数传给 Python 时同理：`python script.py "C:/路径"`、不要 `/c/路径`

## 坑 2b：heredoc 内反斜杠被 bash 转义（python3 - <<'EOF' 里写 `\` 会 exit 1）
`python3 - <<'EOF'` heredoc 的脚本体内若直接写字面反斜杠路径（`os.path.join(dp, '\\' 或 re 正则含 '\\'），bash 会对单引号 heredoc 内的内容做特定处理，导致 Python 收到被吞/被加转义后的串，脚本 exit 1 且只有 1 行残错输出，极难归因（本知识库多档扫描都翻在这个坑上）。
- 可靠绕法：脚本内**避免写字面反斜杠**，用 `chr(92)`（即 `\\`）替代——文件路径分割、正则转义、`os.walk` 拼接一律 `os.path.join(dp, f).replace(chr(92),'/')` 归一化，就不再经过 bash 转义层
- 判断：脚本明明逻辑对却 exit 1、单行神秘输出 → 先怀疑 heredoc 转义，把含 `\` 的字面量换 `chr(92)` 重跑，通常一次通过
- 也可以不写 heredoc，改用 write 落一份 .py 再 `python 脚本.py`（write 不经过 bash 转义，字符原样）
- ⚠️ heredoc 经 Hermes terminal 工具的另一种翻法：整个调用**挂死到 timeout**（不返回 exit 1，python3 卡在 stdin 管道等待），脚本体再干净也可能发生。判定：terminal 报 Command timed out 且命令含 `<<` → 直接放弃 stdin 通道，把脚本体原样 write 成 scratch 下 .py 再执行，不重试 heredoc。

## 坑 2c：JS 表达式经 heredoc 传给 Playwright evaluate 会 SyntaxError
把「Python 三引号 → heredoc → `page.evaluate(js)`」三层套在一起时，JS 里只要出现**拼接式的引号**（如 `'input[name="' + name + '"]'`）或跨层转义，就会报 `Page.evaluate: SyntaxError: Unexpected token ')'`——报错指向页面/JS，其实死于字符串转义层，重试同写法只会重复同一条报错。
- 正解一（首选）：**放弃手搓 JS，改用 Playwright 原生 API**——`pg.fill('input[name="first_name"]', "Zijie")`、`pg.locator(...).click()`、`pg.set_input_files(...)`。选择器写死在字面量里，没有拼接就没有转义问题。
- 正解二：复杂 JS（正则、嵌套引号、`(() => {...})()` 多行）先 `write` 成 `scratch/x.js`，再 Python `open(...).read()` 传给 evaluate；或整段脚本 write 成 .py 再跑（见坑 2b）。
- 同理，`evaluate` 返回值里带 `new Date()`、正则字面量时也会撞层，能算的放在 Python 侧算。

## 坑 3：中文路径与编码
- 脚本开头 `sys.stdout.reconfigure(encoding="utf-8")` 保证中文 print 不炸——⚠️**仅限 terminal 里跑的 .py 脚本**；execute_code 内核里禁调：其 stdout 是 StringIO，无 reconfigure 属性，直接 AttributeError 整段失败，且内核自处理编码，中文 print 本就不需要它（调与不调 print 中文都正常）
- 文件读写一律 `encoding="utf-8"`
- **git-bash 里跑 PowerShell 命令含 `$_` 时会炸**（bash 先插值吃掉 `$_`，报 `无法将 /c/Users... 识别为 cmdlet`）→ 整个命令用**单引号**包住：`powershell -Command 'Get-CimInstance ... | ForEach-Object { "$($_.Name) ..." }'`，让 bash 不碰里面的 `$_`
- ⚠️ **bash 外层单引号 + PowerShell 内层单引号冲突**：内层若也用单引号（`-match 'ollama'`、`Where-Object {$_.Name -eq 'agent'}`），bash 会提前收尾，后面变裸参数 → ParseError 报“预期‘)’”/“无法识别”，极难归因。内层字符串改用**双引号**（外层仍单引号），如 `powershell -Command 'Get-Process | ? {$_.Name -match "ollama"}'`；多层引号打架就写 .ps1。-match 是正则匹配（可能误命中较长路径），过滤进程名用 `-like "*ollama*"` 更准
- 中文系统（GBK 输出）乱码：管道 `iconv -f GBK -t UTF-8` 或 `sed 's/[^A-Za-z0-9 .:_-]//g'` 剥非 ASCII
- **OpenCV 读中文路径图片直接返回 None**（`cv2.imread` 底层走 fopen 不支持中文/非 ASCII 盘符路径），不报错很坑。绕法：`np.fromfile` 读 bytes 再 `cv2.imdecode`。同法适用于 `cv2.imwrite` 写中文路径（`cv2.imwrite` 同样失败），或写临时 ASCII 路径（如 `$LOCALAPPDATA/Temp`）再复制
  ```python
  import numpy as np, cv2
  img = cv2.imdecode(np.fromfile('D:\\文件\\中文图.jpg（示例文件已在 2026-11 清理中移除，仅示格式）', dtype=np.uint8), cv2.IMREAD_COLOR)
  cv2.imencode('.png', img)[1].tofile('D:\\文件\\输出.png')  # 写也绕开中文路径
  ```

## 坑 4：MCP run_code_unsafe 沙箱（浏览器自动化辅助）
- Node VM 沙箱：`require` 不可用、动态 `import()` 报 `ERR_VM_DYNAMIC_IMPORT_CALLBACK_MISSING`、无 fs——**code 内不能写文件落盘**
- 落盘通道：code 里 `return JSON.stringify(...)`（如 `page.context().cookies()`），主会话侧用 write 保存（注意返回体进 context 的量）
- 参考：edge-browser-automation 技能有完整通道说明

## 坑 7：反复 patch Python 脚本会把缩进改坏（IndentationError）
对同一 .py 连续多次 patch（加逻辑/改参数）时，patch 工具的行号会随文件变化偏移，old_string 可能匹配到带额外缩进的上下文，写入后 `IndentationError: unexpected indent`。本次 md2docx.py 两轮改嵌套列表缩进被 patch 搞坏两次。
- 预防：**每轮 patch 前 read 看当前实际行缩进**（别用记忆里的旧状态）；old_string 用整段（含行首空格）而非片段
- 修复：`read` 定位坏行的实际缩进 → patch 用文件里真实存在的坏版本作 old_string、干净版本作 new_string，一次替换到位；改完 lint 通过（status: ok）才算完成
- ⚠️ patch 反复失败时**改用 execute_code 按精确锚点替换**：多层缩进的 Python 大块（如 while/for 内的列表解析段）patch 的模糊匹配会一次次把缩进搞乱（同一处试到第 2-3 次仍在报 IndentationError）。可靠做法：execute_code 里用两个**唯一锚点子串**（起始行的完整 `list_match = re.match(...)`、结束后的下一段首行）`src.index()` 定位块边界，`src[:start] + 干净块 + src[end:]` 整体拼接写回，再用 `py_compile.compile(doraise=True)` 验证——一次成，不循环 patch
- 验证：改完跑 `python -c "import ast; ast.parse(open('脚本',encoding='utf-8').read())"` 或直接跑脚本看是否报缩进错误

## 坑 9：hermes_tools 的文件读写包装不是裸文件通道
- `read()` 返回 `{"content": "行号|文本"}`——每行带 `N|` 前缀：对它直接 `json.loads()` 必报 `Expecting value: line 1 column 1`。程序化读 JSON/配置文件（改 cases、读 slot_map 之类）一律用 `open(path, encoding="utf-8")` 直读，别经 read。
- `write()` 对既有文件若本回合没有完整 read 过会被拒绝（read-before-write 门），`skill_manage` 还可能被 write_approval 挂起暂存。程序化改写已存在的 JSON/脚本 = terminal/heredoc python 直写 `open('w')`；单点替换 = patch 工具。
- **CRLF 文件**（Obsidian 库导出、Windows 手写 md 常见）：patch/read 用 `\n` 锚点找不到匹配。改法：python `open(newline='')` 读入，断言 `\r\n` 锚唯一，替换后以 `newline=''` 写回；或锚点本身写成含 `\r\n` 的串。

## 坑 8：python-docx 列表——项目符号 + 缩进（2026-09-09 更新）
核心机制：`List Bullet` 样式自带 `<w:numPr><w:numId>` numbering，Word 渲染时列表符号规则覆盖段落级 `left_indent`（XML 里 `w:ind left` 写了也顶格）。
- **当前标准（用户要求去所有项目符号）**：md 里 `- `/`*` 列表一律转 `Normal` 段落 + **无符号 + 纯 left_indent 分级**（0空格=0cm，2空格=0.5cm，4空格=1.0cm）。不再用 List Bullet，也不再手动加 `• `。数字列表 `1.`/`1、` 才保留 List Number（数字有顺序意义，不算项目符号）
- 判定嵌套：md 里缩进 ≥2 空格的 `-` 即二级（不只认 4 空格，2 空格也是嵌套，漏了会平级）
- 改列表样式必须同步改 md（缩进空格）+ 重跑生成脚本，否则下次重生成复原
- ⚠️ 去符号后必须验证：全量重跑 md2docx + 全库扫描 docx，确认无 `List Bullet`样式/`•`/`▸` 字符残留（扫描排除 备份/ 目录——历史快照不是目标）。另行 docx 渲染检查 left_indent 确实分级
- ⚠️ 结构迁移后检查残余旧路径 docx：无对应 md 的废弃 docx 会是"带符号的旧文件"，用户在 Obsidian/Word 打开的是它 → 对比 md 路径逐文件找 `*.docx 但无 .md 对应`，删除（有备份保护）
- 排查法：`grep -P '^ {2,}[-*]' 全库 *.md` 找所有嵌套列表，逐个确认 docx 渲染

## 坑 6：批量文本替换用 `str.replace` 时别带正则转义
对全库 md 做路径/链接批量替换（如把 `旧目录/文件` 改成 `新目录/文件`）时用 `str.replace(old, new)` 遍历文件——**传入的 old 是普通字符串，不是正则**。若写成 `\(\)`（带反斜杠转义括号），replace 会拿字面量 `\(` 去匹配，**0 个文件被改且不报错**，静默失败。
- 正：`txt.replace('意识(<个人库>)/理论-想什么/经济学', '<分区>/理论/经济学（宏观微观）')`
- 误：`txt.replace(r'意识\(<个人库>\)/理论-想什么/经济学', ...)` — 匹配不到，脚本报"改了 0 个文件"
- 改成后必须验证：`print(f'修改了 {n} 个文件')`，n==0 就是写法错了，不是没找到
- 多文件合并/重命名后**必须 grep 目标确认无残留重复标题/引言段**（本次量价并进交易知识后残留重复 `# 量价分析` 标题段，需手动删）
- 登录 cookie 常含 HttpOnly（document.cookie 拿不到）→ 用 `page.context().cookies()` 拿全量
- 导出 JSON（含 name/value/domain/path/expires/httpOnly/secure/sameSite）→ 新 playwright 实例 `context.add_cookies(json.load(...))` 恢复登录态，免调试端口/CDP 连接
- 用途：fanqie_api.py 的 cookie 直连模式（番茄作家后台批量操作免开 9222）

## 坑 10：Hermes 终端注入的 PYTHONPATH 会顶掉系统 Python 的同名 C 扩展（2026-10-21 实战）

- 症状：从 Hermes `terminal` 调**系统 Python313** 跑 playwright 脚本，报 `ModuleNotFoundError: No module named 'greenlet._greenlet'`（`greenlet/__init__.py` 第 26 行 `from ._greenlet import _C_API`）；同一 python 单独 `import greenlet` 却正常。
- 根因：Hermes 运行时把**自己 venv 的 site-packages 经 `PYTHONPATH` 注入子进程**，该 venv 是 **cp314**（二进制名 `_greenlet.cp314-win_amd64.pyd`）。系统 Python313 加载注入目录里的 pure-Python `greenlet/`，却找不到匹配 cp313 的 `.pyd` ⇒ 包「存在」但 C 扩展失踪。**同版本不同 ABI 的坑，报错文本完全指向错的地方。**
- 一条命令分真假：`env -u PYTHONPATH -u PYTHONHOME <py> -c "import greenlet,os;print(greenlet.__version__, os.path.dirname(greenlet.__file__))"` —— 剥掉变量后路径变回系统 site-packages 即确诊。
- 处置：① 手工调用一律加 `env -u PYTHONPATH -u PYTHONHOME`；② **脚本内 spawn 子进程必须自己剥**：`env = os.environ.copy(); env.pop("PYTHONPATH", None); env.pop("PYTHONHOME", None)` 再 `subprocess.run(..., env=env)` —— 否则从 Hermes/cron 触发必炸、手动在 cmd 里跑却好的，极难查。已落地范例：`D:\Hermes\scripts\domestic_fq_daily_tick.py` 的 `_clean_env()`（`D:\Hermes` 已于 2026-11-14 删除，此处为历史记录，已失效，脚本现存位置未定）。
- 附：从 Hermes 前台跑超过 ~7 分钟的任务会被 tool 超时杀掉（现象 = 脚本日志停在中间、没有收尾行）。长任务一律 `terminal(background=True, notify=True)`。

## 可靠模式：断点续跑批处理（长任务标配）
本会话多个生成/扩写脚本共用，效果好：
- **已存在跳过**：`if os.path.exists(outp): continue`（幂等，中断重跑不重复劳动）
- **state 文件**：进度存 JSON（covered/created 列表），每 N 项或每项落盘，重启加载
- **失败不中断**：单条失败打印 ⚠ 后 continue，收尾统计 success/fail，说明可重跑续跑
- **后台运行**：`terminal(background=True, notify_on_complete=True)` + 脚本内 flush=True 实时日志