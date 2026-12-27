# 解释器（跑脚本前先认哪个 python）（原 SKILL.md 整节下沉，2026-12-08，一字未改）

> ⚠ **现行解释器口径见 SKILL.md 顶部「跑脚本用 `py` 还是 `python`」**：36 个高频包对照表在 `references/state-db稽核与依赖实测对照.md`，已因补包作废，勿再引用；本节是历史存档。
> 两个名字指向同一个解释器：`py`（Windows 启动器）≡ `C:/Users/$USER/AppData/Local/Programs/Python/Python313/python.exe`。

## 解释器（跑脚本前先认哪个 python）

- **两解释器现都有 `openpyxl` / `python-docx`**（venv 已补齐 22 包，清单真值见 `references/state-db稽核与依赖实测对照.md`）；业务脚本仍统一用 `py`(3.13.13)，避免口径分裂。
- 写脚本前先用 `"<py313>" -c "import openpyxl"` 探一次，不要往 venv 里 `pip install`（venv 会被重建，装了也会没）。
- 平台路径传原生程序时用 `C:/...` 正斜杠形式；MSYS 的 `/d/下载/...` 只能给 bash 内建命令，给 python.exe 会 FileNotFoundError。

### PowerShell 脚本的中文编码（写完必须验语法再交付）

Windows PowerShell 5.1 读**无 BOM 的 UTF-8** 会当 ANSI 解，中文字符串被撕成乱码后报「字符串缺少终止符」这类**假语法错**（行号还指在一行看着没问题的英文语句上）。写 `.ps1` 一律 `encoding='utf-8-sig'`（带 BOM）+ `newline='\r\n'`。

写完先验，不要让老板双击才发现报错：

```
powershell -NoProfile -Command "$e=$null;$t=$null;[void][System.Management.Automation.Language.Parser]::ParseFile('<绝对路径>',[ref]$t,[ref]$e); if($e.Count){$e|%{ $_.Extent.StartLineNumber.ToString()+': '+$_.Message }} else {'SYNTAX OK'}"
```

配 `.bat` 双击入口时，开头加 `chcp 65001 >nul`（cmd 默认 GBK），再调 `powershell -ExecutionPolicy Bypass -File "%~dp0xxx.ps1"`——`%~dp0` 取 bat 自身目录，否则中文路径下双击会找不到脚本。

