# state-db稽核与依赖实测对照（自 SKILL.md 下沉，2026-12-19）

### 用 `state.db messages` 稽核「谁改了什么」的四条硬坑（2026-12-10 实测）

1. **`effect_disposition` 实际全是 NULL**，别写 `WHERE effect_disposition='applied'`——会一条都查不到。正确判据：排除 `blocked`/`none`，NULL 时再看结果 `content` 有没有 `"error":` / `refused` / `"success": false`。
2. **`patch` 的 tool 行 `content` 是一整串 JSON**（`{"success":true,"diff":"--- a/…\n+++ b/…"}`），里面的换行是转义 `\n`，直接对原文跑 `^\+\+\+ b/(.+)$` 一条也匹配不到；**先 `json.loads` 再匹配 `diff`**。`write_file` 取 `resolved_path`/`files_modified`；`skill_manage` 取 `results[].name`+`file_path`（null=SKILL.md）。
3. **`$SKILLS`、`$HERMES_DATA/memories` 是指向 `Hermes\data\skills|memories` 的 junction**：两侧路径要先 `os.path.realpath` 归一再比，否则同一文件算两条。`_is_biz` 只认绝对路径（相对路径按脚本 CWD 解析会误判）。
4. **worker 的写记录在各 profile 的 `state.db`（`profiles\<name>\state.db`），只有 default 在 `$HERMES_DATA/state.db`**。mtime 兜底分不出谁改的，必须反查所有 profile 库把 worker 的改动剔掉，否则会把子任务写成「主会话违规」。

### 历史对照（2026-12-09 之前的旧结论，仅供参考）

### 实测对照（2026-12-09，36 个高频包）

| 只有 `py` 有（18 个） | 两个都有（10 个） | 都没有 |
|---|---|---|
| docx、openpyxl、pptx、pypdf、pymupdf、fitz、websocket、lxml、playwright、yaml、Crypto、pypdfium2、pandas、ezdxf、cv2、zstandard、rapidocr_onnxruntime、xlrd | PIL、numpy、win32com、pythoncom、win32gui/con/ui、cryptography、qrcode、websockets、httpx、requests、pywintypes | **marker、torch**（重，用到再装） |

**已补装（2026-12-09，`py -m pip install`）**：reportlab、fpdf、pymupdf4llm、pytest、youtube_transcript_api。装完必跑 `py 工作区/scripts/索引/依赖体检.py` 复核，别只信 pip 的 success。

**两个常被误报为「缺包」的**：`cdpkit` 是本地文件 `$WORKSPACE/scripts/fanqie/cdpkit.py`（不是 PyPI 包）；`weixin` 是 Hermes 自己的 iLink Bot 插件模块（pip 装不到）。它们不会因为缺包而失效，报缺的是扫描器没过滤本地模块。

> ⚠️ **补包前的旧结论已不成立（包清单以本条为唯一真值）。** 现状：venv 已用 `uv pip` 补齐 22 个包，`python` 能跑 docx/openpyxl/pandas/pymupdf/cv2/torch/marker 等；只剩 pip 本身没有（装包用全路径 uv）。其余文件只指向本条，不再各抄一份。

历史原因：v1.0.0 升级换了新 venv（uv 建、默认无 pip，`include-system-site-packages=false`），旧依赖全没带过来；已用 `uv pip install --python <venv>/Scripts/python.exe` 补齐。
