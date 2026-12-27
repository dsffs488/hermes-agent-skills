---
name: xlsx-repair
description: 修复异常xlsx文件:Excel打不开/打开空白/弹"包含宏"提示。WPS生成或网上模板常见。
whenToUse: "要修复 Excel 打不开、打开空白或误报含宏的异常 xlsx 时用。"
domain: productivity
triggers:
  - xlsx 文件打不开或打开后空白
  - Excel 提示"未启用宏，但包含启用宏的内容"
  - WPS 生成/编辑过的 xlsx 在 Microsoft Excel 中异常
  - 需要清理 xlsx 中的宏残留或失效外部链接
---

# XLSX 文件修复

处理打不开、打开空白、或弹"文件包含宏"提示的 .xlsx 文件。最常见来源：WPS 生成/编辑过的文件被 Microsoft Excel 打开时。**修复只清理问题 XML，不动单元格数据，格式 100% 保留。**

## 症状 → 根因

| 症状 | 根因 |
|---|---|
| Excel 提示"未启用宏，但包含启用宏的内容"，文件打不开或空白 | workbook.xml 的 `<definedName>` 里有 Excel 4.0 宏表函数残留，典型是 `EVALUATE(#REF!)`（WPS 模板常见，名称常为"自动计算"）。文件里通常**没有真正的 VBA**（无 vbaProject.bin），只是 Excel 见到宏表函数就拒载 |
| 工作表里出现 `[1]before!$A$9` 这类引用/名称 | externalReferences 指向已删除的工作表（`#REF!`），模板删表后残留的外部链接 |

## 诊断（30 秒确认根因）

```bash
unzip -l 文件.xlsx          # 有 vbaProject.bin = 真宏;没有 = 宏残留问题
unzip -p 文件.xlsx xl/workbook.xml | grep -o 'definedName[^>]*>[^<]*'  # 找 EVALUATE / #REF!
```

- 有 `vbaProject.bin` → 是真 VBA，处理方式不同（禁用宏或另存 .xlsm）
- 无 vbaProject.bin + 有 `EVALUATE` 或 `#REF!` 的 definedName → 走下方清理流程

## 修复流程

**不要用正则改 XML**——容易弄坏结构（mismatched tag），必须用 ElementTree 结构化重写：

```bash
python scripts/fix_xlsx_remnants.py "输入.xlsx" "输出.xlsx"
```

脚本做四件事（解包 → ET 重写 → 删残留 → 重打包）：
1. 删 `<externalReferences>`（失效外部链接段）
2. 删 definedNames 中除 `_xlnm.Print_Area` / `TaxTV` / `TaxXL` 外的所有名称（含 EVALUATE 宏函数与外部引用名称）
3. 删 `xl/externalLinks/` 目录，以及 workbook.xml.rels 和 [Content_Types].xml 中的 externalLink 关系声明
4. 重打包 + 全量校验每个 XML well-formed（输出 `XML bad: []` 才算干净）

## 验证（必须做）

1. XML 校验：修复脚本内置（见上）
2. Excel 真实打开测试——PowerShell COM 能读到单元格才算修好：

```bash
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify_open.ps1 "D:/输出.xlsx"
```

预期输出 `OK Opened:` + 工作簿名 + 单元格内容。判定：
- `不能取得类 Workbooks 的 Open 属性` → 文件还有结构问题，查 XML bad
- `未启用宏，但包含启用宏的内容` → 宏残留没清干净（definedName 白名单漏了）
- `OK ...` → 修好了，窗口保持显示 2 分钟供人工确认

## Pitfalls

- **正则改 XML 必翻车**：`<externalReferences>.*?</externalReferences>` 这类非贪婪正则删除后容易产生 mismatched tag，Excel 与解析器直接拒读。一律用 ElementTree。
- **bash → PowerShell 中文路径编码**：`powershell -Command "...D:\下载\..."` 内联中文会乱码导致 Open 失败。解决：脚本写文件（**UTF-8 BOM**，Python 用 `encoding='utf-8-sig'`），`-File` 执行。见 windows-terminal 技能。
- **EXCEL.EXE 直接启动可能被吞**：GUI 单实例程序从 background 启动可能静默退出（把请求转发给已有实例）。启动后必须 `tasklist` 验证进程存活；最可靠是 PowerShell COM 方式打开。
- **Excel COM 验证要点**：`GetActiveObject` 常拿不到实例（MK_E_UNAVAILABLE），用 `New-Object -ComObject Excel.Application` 新实例；`Workbooks.Open` 的报错信息直接暴露根因，别瞎猜。
- **definedName 清理用白名单不用黑名单**：黑名单容易漏（如 `TTG` vs `TTGL` 子串陷阱）。只保留 `_xlnm.Print_Area`/`TaxTV`/`TaxXL`，其余全删。
- **改完的 XML 必须全量校验**：重打包前用 ET.fromstring 逐个文件过一遍，任何一个 bad 都不要交付。

## Related

- `xlsx`（创建/读写/公式/重算，bundled 技能）——本技能只管修复，不重叠
- `windows-terminal`（git-bash/MSYS2 操作、PowerShell 编码与 COM 坑）
