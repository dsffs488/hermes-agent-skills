---
name: windows-encoding
description: Use when PowerShell/Python 写文件后对方读不了、中文乱码、JSON 报 not valid JSON、.ps1 报"字符串缺少终止符"、或要处理带 BOM 的配置/数据文件。Windows 的 BOM 与编码分界。
whenToUse: "要处理 Windows 中文乱码、BOM、JSON 报错或 ps1 字符串报错时用。"
version: 1.0.0
category: windows
tags: [windows, encoding, bom, utf8, powershell, json]
---

# Windows 编码与 BOM

## 一句话

**给机器解析的数据文件 → 必须无 BOM；给 PS 5.1 读的中文脚本 → 必须带 BOM。这两个正好相反。**

## 一、必须**无** BOM：JSON / YAML 数据文件

受影响文件：任何被 `JSON.parse` / `json.load` / yaml 解析器读的数据文件——本机典型是 `$HERMES_DATA/config.yaml`、`$HERMES_DATA/gateway_state.json`、`记忆库.db` 的导出 json、技能库的 frontmatter。

**为什么会炸**：Node 的 `JSON.parse` 不容忍 BOM，直接抛
`StorageError: unit 'workspace': file is not valid JSON`；
Python 的 `json.load(open(p, encoding='utf-8'))` 同样会 `Unexpected UTF-8 BOM`。

**正确写法**：

```powershell
# PowerShell（唯一正确写法）
[System.IO.File]::WriteAllText($p, $t, (New-Object System.Text.UTF8Encoding($false)))
```

```python
# Python
json.dump(data, open(p, 'w', encoding='utf-8', newline='\n'), ensure_ascii=False)
# 或
io.open(p, 'w', encoding='utf-8', newline='\n').write(text)
```

**错误写法（PS 5.1 的 `-Encoding UTF8` 默认加 BOM）**：

```powershell
Set-Content -Path $p -Value $t -Encoding UTF8      # ❌ 带 BOM
Out-File -FilePath $p -Encoding utf8               # ❌ 带 BOM
$t | ConvertTo-Json | Set-Content $p -Encoding UTF8  # ❌ 带 BOM
```

**写完必自检两项**：

```powershell
$b = [System.IO.File]::ReadAllBytes($p)
"首3字节: {0:X2} {1:X2} {2:X2}  (EF BB BF = 有BOM，坏了)" -f $b[0],$b[1],$b[2]
```

```python
import json; json.load(open(p, encoding='utf-8')); print('JSON OK')
```

## 二、必须**带** BOM：含中文的 `.ps1` 脚本

PowerShell 5.1 **没有 BOM 时会按系统 ANSI 代码页解码 `.ps1`**，中文字符串直接乱码，接着报：

```
字符串缺少终止符: "。
表达式或语句中包含意外的标记")"。
```

**这个坑最阴的地方**：`write`/`edit` 工具写出来的文件是**无 BOM** 的。所以用编辑工具改过 `.ps1` 之后，必须补 BOM 才能跑：

```powershell
$bytes = [System.IO.File]::ReadAllBytes($p)
if(-not ($bytes.Length -ge 3 -and $bytes[0] -eq 0xEF -and $bytes[1] -eq 0xBB -and $bytes[2] -eq 0xBF)){
    $text = [System.Text.Encoding]::UTF8.GetString($bytes)
    [System.IO.File]::WriteAllText($p, $text, (New-Object System.Text.UTF8Encoding($true)))  # $true = 带 BOM
}
```

**验证**：`[System.Management.Automation.Language.Parser]::ParseFile($p,[ref]$null,[ref]$err)`，`$err` 为空才算语法通过（BOM 缺失会在这一步暴露）。

## 三、系统 ACP（ANSI 代码页）= 判断“哪些老脚本会平白炸掉”

```powershell
(Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Nls\CodePage').ACP   # 936=简体中文GBK，65001=开了「UTF-8 区域支持」
```

**本机现为 65001**（开 UTF-8 区域支持后不再回到 936，除非手动关+重启）。这 alters 两条规则：

- **.ps1 无 BOM 不再乱码**（无 BOM 回退到 ACP=UTF-8），但**以前按 GBK 存的 .ps1/.bat/.vbs 会全量乱码**。
- **`.vbs`（wscript）默认按 ACP 解码**：UTF-8 无 BOM 和 GBK 都不行。含中文路径（如 `$SKILLS\...`）的 vbs 在 ACP=65001 下必然弹「找不到面板脚本」/`文件未找到`。修法：**转 UTF-16LE + BOM**（wscript 原生支持 Unicode 脚本）：
  ```python
  import codecs; src = open(p,'rb').read(); txt = src.decode('gbk')
  open(p,'wb').write(codecs.BOM_UTF16_LE + txt.encode('utf-16-le'))
  ```
  不能用「改存 UTF-8」：wscript 读 UTF-8 无 BOM 仍然是 ACP 解码。也不要为了一个 vbs 去改系统区域。
- **弹窗读不到文字时先看 ACP**：`MessageBox` / vbs 自己拼的中文路径乱码→文件存在但 `FileExists` 返 False，症状很像权限/路径写错。

## 四、判断表格

| 写什么 | BOM | 判断依据 |
|---|---|---|
| JSON / YAML 数据（storage、package.json、cordis.*） | **不带** | 给 `JSON.parse` / `json.load` / yaml 读 |
| 含中文的 `.ps1` / `.bat` | **带**（ps1） | 给 PowerShell 5.1 解析器读 |
| 纯 ASCII 的 `.ps1` | 无所谓 | 无中文就没有解码歧义 |
| markdown / txt / 代码 | 不带 | 习惯问题，不带更通用 |
| `.csv`（Excel 打开） | **带**（utf-8-sig 也可以） | Excel 认 BOM 才不乱码 |

## 五、常见症状对照

| 症状 | 真正原因 |
|---|---|
| `file is not valid JSON` / `Unexpected token` | 数据文件带了 BOM |
| `Unexpected UTF-8 BOM` (Python) | 同上 |
| `.ps1` 报"字符串缺少终止符" | 脚本**缺** BOM，中文被按 ANSI 解码 |
| Excel 打开 csv 中文乱码 | csv 缺 BOM |
| 程序读到文件头有 `ï»¿` | BOM 被当成内容了 |

## 六、⛔ 红线

1. 写 JSON/YAML/数据配置类文件一律走 `WriteAllText(..., UTF8Encoding($false))`——无 BOM UTF-8 是数据文件铁律
2. 改完 `.ps1` 必补 BOM 再跑
3. **报结果时带上首 3 字节和 JSON 自检结论**，不给"应该没问题"
