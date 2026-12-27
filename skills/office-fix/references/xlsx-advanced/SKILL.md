---
name: xlsx-advanced
description: "xlsx 交付进阶：XlsxWriter 打印设置样板、内部版带公式/外部版去公式双版本管线、XA001-010 交付前体检。触发：报价单打印设置、外部版去公式、xlsx 交付自检。"
whenToUse: "要做 xlsx 打印设置、内外版去公式或交付前 XA001-010 体检时用。"
version: 1.0.0
author: 小钱 (Qian Lixi), Hermes Agent
license: MIT
platforms: [windows]
metadata:
  hermes:
    tags: [xlsx, xlsxwriter, print, formulas, delivery]
    category: operations
---

# xlsx-advanced（xlsx 交付进阶）

> 2026-09-23 开源调研吸收（XlsxWriter / gaaiyun excel-skill 设计）。调研报告：`$WORK_DIR\工具\开源参考\学习报告\office-docs.md`。
> 与基础技能分工：读/改已有表、结构重排走 `productivity/microsoft-office`（官方）（openpyxl）；从零造"格式漂亮的表"、打印设置、双版本公式管线走本流程。

## When to Use

- 从零生成报价单/内部表且要打印（A4/重复表头/页码/居中） → 规则 1（打印设置样板）。
- 同一份表要"内部版带公式 + 外部版去公式"两个版本 → 规则 3（双版本管线）。
- xlsx 交付前自检公式/工作表/引用问题 → 规则 4（XA 体检）。
- 不适用：读/改已有表、插删行列、转 CSV → 用基础技能 `productivity/microsoft-office`（官方）。

## 包准备与分工铁律

```bash
pip install XlsxWriter    # BSD-2
```

**XlsxWriter 只写不能读改**——正因如此它面向"从零造格式漂亮的表"。分工：写新表优先 XlsxWriter（性能好、打印 API 全、constant_memory 模式百万行）；改旧表一律 openpyxl（基础技能脚本）。

## 规则 1：打印设置样板（A4 报价单/内部表）

XlsxWriter 一行一个方法最顺；openpyxl 等价写法对照：

| 需求 | XlsxWriter | openpyxl |
|---|---|---|
| A4 纸 | `ws.set_paper(9)`（9=A4，1=Letter） | `ws.page_setup.paperSize = 9` |
| 横向 | `ws.set_landscape()` | `ws.page_setup.orientation = 'landscape'` |
| 页边距（英寸） | `ws.set_margins(left=0.7, right=0.7, top=0.75, bottom=0.75)` | `ws.page_margins = PageMargins(left=0.7, ...)` |
| 打印区域 | `ws.print_area("A1:H40")` | `ws.print_area = "A1:H40"` |
| 宽度压 1 页、高度不限 | `ws.fit_to_pages(1, 0)` | `ws.page_setup.fitToWidth = 1; ws.page_setup.fitToHeight = 0` + `ws.sheet_properties.pageSetUpPr.fitToPage = True`（**缺 fitToPage 标志不生效**） |
| 每页重复表头 | `ws.repeat_rows(0, 1)` | `ws.print_title_rows = '1:2'` |
| 水平居中打印 | `ws.center_horizontally()` | `ws.print_options.horizontalCentered = True` |
| 打印不出网格线 | `ws.hide_gridlines(2)` | `ws.print_options.gridLines = False` |
| 页眉页脚页码 | `ws.set_header("&L公司名&C报价单&R第 &P 页 / 共 &N 页")`；`set_footer("&L制表人：&C日期：&D&R盖章：")` | `ws.oddHeader.center.text = ...`（&P 当前页 / &N 总页码，两库同码；XlsxWriter 另支持 `&G` 图片页脚） |
| 冻结窗格（屏幕用） | `ws.freeze_panes(2, 0)` | `ws.freeze_panes = "A3"` |

封装建议：内部版生成器统一 `apply_print_preset(ws, preset="A4_portrait_compact")`，别每处散写。

## 规则 2：Format 复用（样式表对象模式）

```python
fmt_title = wb.add_format({"bold": True, "font_size": 14, "align": "center"})
fmt_money = wb.add_format({"num_format": "#,##0.00"})
```

集中定义、处处引用；不要每格 new Font/Border。

## 规则 3：双版本公式管线定式（内部版带公式，外部版去公式）

```
同一生成脚本
  → 内部版：XlsxWriter ws.write_formula(row, col, "=SUM(B2:B9)", fmt, value=缓存值)
            （openpyxl 侧：写公式 + fullCalcOnLoad 标志，即基础技能 --recalc / spec "full_calc_on_load": true）
  → soffice 重算：--convert-to 只能写进 --outdir 且输出同名
            ⇒ 先转临时目录再搬回目标路径（直接 convert 覆盖自己有坑）
  → 外部版：recalc 件 load_workbook(data_only=True) 读值 → 重写新文件（公式清零，纯值）
```

```bash
# 重算（临时目录中转；基础技能 xlsx_recalc.py 已内置该细节，可直接用）
SOFFICE="/c/Program Files/LibreOffice/program/soffice.exe"
"$SOFFICE" --headless --calc --convert-to "xlsx:Calc MS Excel 2007 XML" --outdir "$TMPDIR" 内部版.xlsx
mv "$TMPDIR/内部版.xlsx" 目标.xlsx
```

**红线：`data_only=True` 打开再保存会把公式永久替换为值。** 这正是外部版的实现路径；但绝不能对内部版这么干。

XlsxWriter `write_formula` 的 value 参数可同时写缓存值——值可信时外部版可跳过 LibreOffice 直接给值；否则内部版只写公式 + full_calc_on_load，重算后转值。

## 规则 4：交付前 XA 体检（外部版必跑）

抄 gaaiyun excel-skill analyze.py 的 XA001-010，交付前对交付件扫描，报告随交付物留存：

| ID | 检查 |
|---|---|
| XA001 | 公式含中文逗号 ，（应英文 ,） |
| XA002 | 引用已是错误的单元格（#REF! / #N/A / #DIV/0! / #VALUE!） |
| XA003 | sheet 名含 Excel 禁止字符 `: \ / ? * [ ]` |
| XA004 | sheet 名超 31 字符 |
| XA005 | sheet 名含空格却被其他公式无引号引用 |
| XA006 | 同一单元格既是输入又是公式（易被覆盖） |
| XA007 | 公式硬编码魔数（应改具名单元格/命名区域） |
| XA008 | 合并单元格作公式输入（只有左上有值，引用易错） |
| XA009 | 整列引用（A:A）在大文件拖慢 |
| XA010 | 隐藏 sheet 被可见 sheet 公式依赖（用户不知道） |

excel-skill 不在 PyPI（是 agent 知识库项目），按上表用 openpyxl 手写扫描即可，每条 5-10 行；沉淀脚本后放本目录 scripts/。

## 坑清单（AI 生成 openpyxl 代码高频错）

- **openpyxl 公式只是字符串**，文件里无缓存值 → `data_only=True` 读到 None；重算必须走 LibreOffice/Excel（见规则 3）。
- 百分比：写 0.25 + `number_format='0.0%'`，别写 25。
- `number_format` 在 cell 上（`cell.number_format`），不在 font/fill 对象上。
- **单元格文本以半角 `=` 开头会被当公式**：清单里写「= 344,062.55 − …」这类试算说明，openpyxl 落盘后在 Excel/LibreOffice 显示 `#ERROR:501`。生成器里统一转全角 `＝`（或前置单引号），并在自验 PDF 里搜 `错误:5`/`Err:` 确认无残留。
- `PatternFill(start_color="FFFF00", end_color="FFFF00", fill_type="solid")`——**忘设 fill_type 则颜色不显示**。
- sheet 名 ≤ 31 字符、禁 `: \ / ? * [ ]`。
- 富文本单元格：openpyxl 1.x 用 `CellRichText`；XlsxWriter 用 `write_rich_string`（一段多格式更顺）。
- pandas/polars `to_excel(engine="xlsxwriter")` 原生集成，可复用规则 1 的打印设置。

## 规则 5：多 sheet 打印清单的版面收敛（一表一页）

从零生成的核查表/缺项清单（4-6 个 sheet，每 sheet 都是独立可发的表）**目标是「一表一页」**，不是「全部塞进一页」。收敛顺序固定，跳步就反复返工：

1. 每 sheet 先 `pageset(ws)`：A4 `paperSize=9` + `orientation='landscape'` + `fitToWidth=1` / `fitToHeight=0` + `sheet_properties.pageSetUpPr.fitToPage=True` + `horizontalCentered=True` + `page_margins = PageMargins(left=0.3, right=0.3, top=0.4, bottom=0.4)`。漏 `fitToPage` 标志则前两个参数全不生效。
2. 出一次 PDF 量页数：`soffice --headless --convert-to pdf --outdir <scratch>` → `fitz.open(...).page_count`，并打印每页首行文本当作 sheet→页的映射（不然只知道 13 页、不知道谁溢出了）。
3. 页数对不上就在**行高/列宽**上收：横向 A4 可用高度约 545pt，按 `表头 + 行数×行高 + 标题 + 脚注` 倒算（26 行状态表加 17pt 行高刚好一页）；列宽只许在总宽内部挪（如 `[4,21,16,14,36,13,6,29]` → `[4,20,15,13,34,14,6,29]`），**加宽单列会顶破 fitToWidth 反把整表缩小**。
4. 窄列文字被裁 → 给那个值插 `\n` 手工分行（`'T 施工前\nU 施工后'`），不要靠加宽列。
5. 页底脚注只露出半行 → **把多段说明合并进同一格用 `\n` 分隔再压行高**，不要拆成两行（两行更容被页底切），更不要因此加一页。
6. 落版断言：渲完在 PDF 全文里 `count()` 关键数字（格数、项数、时点、金额），每项应恰好 1 次；改过口径后重跑一次，防止正文改了、标题/合计/脚注还印旧数。
7. 版式终验只看图：把每页 `get_pixmap(dpi=150).save('chk_pN.png')` → `vision_analyze` 逐页问「有无裁切/重叠/公式错误值」。注意 PDF 里搜到 `#REF`/`#NAME?` 可能只是校验说明文本本身在讲这些词，先看位置再判真错。

## 验证

- 内部版：重算后基础技能 `xlsx_read.py --formulas` 公式与缓存值成对出现。
- 外部版：`--formulas` 为空（无公式）且抽查值与内部版重算结果一致；XA 体检 0 error。
- 打印设置：`soffice --headless --convert-to pdf out.xlsx` 出 PDF 目检 A4 / 重复表头 / 页码 / 居中。
