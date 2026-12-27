# 给 Hermes 自己的 venv 装 Python 包（uv 建的 venv 没有 pip）

## 症状

- 任何 `python xxx.py` 报 `ModuleNotFoundError: No module named 'docx' / 'openpyxl' / 'pandas' / 'websocket'`
- 同一脚本换 `py`（系统 3.13）就能跑 → 典型「双 Python 只有一边有包」
- `工作区/scripts/索引/依赖体检.py` 打 `=== 只有 py(3.13) 有（跑这些必须用 py）N 个 ===`

## 根因（先判据，再动手）

Hermes 的 venv 是 **uv 构建的**，且关闭系统 site-packages：

```bash
V="<Hermes 安装目录>/data/installs/<hash>/environments/<hash>/venv"
cat "$V/pyvenv.cfg"      # 看到 uv = 0.13.x / hermes-pm-built = true / include-system-site-packages = false
ls "$V/Scripts" | grep -i pip   # 无输出 —— 没有 pip.exe
"$V/Scripts/python.exe" -c "import pip"   # ModuleNotFoundError: No module named 'pip'
```

所以 `python -m pip install …` 一定失败；也不能靠 `ensurepip` 补（venv 由 uv 托管，两套包管理会打架）。

## 修法：uv pip 直接指定 venv 解释器

uv 在 `Hermes/data/tools/uv-<ver>-win32-x64/uv.exe`（`which uv` 通常为空，别猜 PATH）。

```bash
UV="<Hermes>/data/tools/uv-0.13.5-win32-x64/uv.exe"
V="<Hermes>/data/installs/<hash>/environments/<hash>/venv"

"$UV" pip install --python "$V/Scripts/python.exe" \
  --link-mode=copy \
  --index-url https://pypi.tuna.tsinghua.edu.cn/simple \
  openpyxl python-docx python-pptx pypdf pymupdf pymupdf4llm fpdf2 pandas \
  playwright pyyaml pycryptodome reportlab websocket-client youtube-transcript-api \
  zstandard xlrd pypdfium2 ezdxf opencv-python rapidocr-onnxruntime windows-capture winocr
```

- **`--link-mode=copy`**：uv 从缓存 hardlink 到 venv 时，跨盘会打 `Failed to hardlink files` 警告并退化；显式 copy 可消除噪音（不改结果）。
- **一次装多个会整体成功/失败**：报错的包单独再试，不要把它们混在一批里反复重跑。
- 不用 `pip` 升级/卸载，装卸都用 `uv pip … --python <venv python>`。

## 包名 ≠ import 名（按 import 名装会装错）

| 代码里 | 要装的包 |
|---|---|
| `import docx` | python-docx |
| `import pptx` | python-pptx |
| `import fitz` / `import pymupdf` | pymupdf |
| `import fpdf` | fpdf2 |
| `import websocket` | websocket-client |
| `import yaml` | pyyaml |
| `import Crypto` | pycryptodome |
| `import winocr` | winocr（会拉 winrt-windows-media-ocr 等） |

## 验证（缺一不算修完）

```bash
"$V/Scripts/python.exe" -c "import openpyxl, docx, pandas, cv2; print('ok')"
py <Hermes>/工作区/scripts/索引/依赖体检.py    # 「只有 py 有」应从 N 降到 0
hermes --version                              # 版本仍正常 = 没碰坏本体
```

## 判定不装（写清理由，别反复试）

`marker`（要下 2.5GB 模型）、`torch`（几百 MB）、`weixin`（不是 PyPI 包，是 Hermes 插件模块）——现有活都用不到。`进化体检.py` 的依赖检查已把这三个列为白名单，只报真缺口。

## 装完之后

两边解释器都能跑 Office/PDF/浏览器脚本了，但**历史脚本/docs 里「必须用 py」的旧口径不必批量改写**——它仍然安全（`py` 一直是全的），只是不再是唯一出路。新写的脚本用哪个都行，优先与同目录既有脚本保持一致，避免同一流程两个解释器混跑。
