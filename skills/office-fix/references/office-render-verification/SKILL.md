---
name: office-render-verification
description: 验证Office文档渲染是否真显示（缩进/层级）。触发：docx改完用户反馈仍顶格/没对齐。
whenToUse: "要验证 docx 渲染缩进层级是否真生效、改完仍顶格时用。"
---

# Office 文档视觉渲染验证

## 核心问题
python-docx / openpyxl 读出的 `left_indent`/行距/表格坐标是**数据层**——它们不等于 Word/Excel 渲染出来的**视觉层**。典型：docx 里 `left_indent=Cm(1.0)` 已写入 XML，但用户打开 Word 看到仍是顶格。原因是样式定义（numbering/样式级缩进）覆盖了段落级缩进。

**验证铁律**：不能只看脚本读出的字段，必须用真实渲染器转 PDF 看坐标。

## 流程

1. 用 LibreOffice headless 把文档转 PDF：
```bash
soffice --headless --convert-to pdf --outdir <outdir> file.docx
```
   - 先确认存在：`command -v soffice || command -v libreoffice`
   - ⚠️ MSYS 下 `--outdir /c/...` 会被路径转换成 `/d/c/...`（首部多加盘符），实际吐出到 `/d/c/Users/...`——用相对/Windows 路径或用 find 找回真实位置。

2. 读 PDF 文本坐标看层级（pymupdf）：
```python
import pymupdf
doc = pymupdf.open(pdf_path)
page = doc[0]
for block in page.get_text('dict')['blocks']:
    for line in block.get('lines', []):
        for span in line['spans'][:1]:
            x0 = round(span['bbox'][0], 1)
            if <匹配目标文本>:
                print(f'x={x0}pt | {span["text"][:30]}')
```
   不同 x 值 = 有缩进层级（如一级 70.9、二级 88.9、三级 99.3）。同一等级文本 x 应一致。

3. 用坐标结果判定再改，改完重转 PDF 复验，直到 x 坐标显示明确的层级差。

## 教训（docx 多级列表缩进）
- 列表项若用 `List Bullet`/`List Number` 样式（Word 自带 numbering），段落级 `left_indent` 会被 numbering 的列表缩进规则**覆盖/叠加**，Word 里看起来顶格。
- 要可靠显示多级缩进：二级及以下列表**不用 List Bullet/List Number**，改用 `Normal` 样式 + 手动加 `• ` 符号 + `left_indent=Cm(level-1)`。绕开 numbering 后段落级缩进 100% 生效。
- 改完必须重跑文档生成脚本全量重生成 + 转 PDF 验证坐标，否则下次重生成会复原。

## 关联
- 与 bundled `docx`/`pdf` 技能的 Converting to PDF 互补：它们管"生成 PDF"，本技能管"用 PDF 验证布局是否真按预期渲染"。
