---
name: docx-advanced
description: "docx 交付进阶：docxtpl 模板填充、双模板制样式同源、docx-plus 样式校验与 lint。触发：合同/报价函/投标文件等'照原文逐字还原'类 Word 出件。"
whenToUse: "要用 docxtpl 或 docx-plus 做合同报价函等逐字还原的 Word 出件时用。"
version: 1.0.0
author: 小钱 (Qian Lixi), Hermes Agent
license: MIT
platforms: [windows]
metadata:
  hermes:
    tags: [docx, docxtpl, template, lint, delivery]
    category: operations
---

# docx-advanced（docx 交付进阶）

> 2026-09-23 开源调研吸收（docxtpl / docx-plus / pandoc reference-doc 设计 / WeasyPrint 设计）。调研报告：`$WORK_DIR\工具\开源参考\学习报告\office-docs.md`。
> 与基础技能分工：零星增删改查、修订批注走 `productivity/microsoft-office`（官方）；合同/报价函/投标文件等"照原文逐字还原 + 待填项留空"的正式出件走本流程。

## 包准备

```bash
pip install docxtpl     # LGPL-2.1：作为 pip 依赖使用（不修改其源码）不传染交付物；自带 jinja2 + python-docx
pip install docx-plus   # MIT：较新（2026 起），只用于校验/lint 环节，不进关键生成路径
```

## When to Use

- 合同/报价函/投标文件/小说交付等"照原文逐字还原 + 待填项留空"的正式 docx 出件 → 规则 1-3（docxtpl）。
- 多个出件要求样式/页眉/页边距同源，改版只改一处 → 规则 4（双模板制）。
- 出件前抓格式返工点（空格缩进/手打编号/空段）、防还原稿样式漂移 → 规则 5-6（docx-plus）。
- 不适用：零星增删改查、修订/批注、读文档 → 用基础技能 `productivity/microsoft-office`（官方）。

## 规则 1：模板填充优先于代码拼版

"照原文逐字还原"类文档**禁止用 python-docx 逐段重建**，一律 docxtpl：

1. 拿 Word 原文当"成品样例"，直接在 Word 里把待填处写成 `{{ 变量 }}`，另存为 .docx 模板。排版/编号/条款结构 100% 留在 Word 里做，Python 只管填数据。
2. 渲染：

```python
from docxtpl import DocxTemplate
tpl = DocxTemplate("合同模板.docx")
tpl.render({"甲方名称": "XX公司", "合同金额": "壹佰万元整"})
tpl.save("合同_成品.docx")
```

原理（为什么能逐字还原）：docxtpl 解包 docx 后对 document.xml（含页眉/页脚/脚注）直接做 jinja2 渲染再重打包，不走 python-docx 对象树——模板里原文一字不动，版式天然不被破坏。

与基础技能 `docx_template.py` 的关系：少量 `{{token}}` 替换用基础技能即可；需要**表格循环、条件段落、富文本、插图**时用 docxtpl。

## 规则 2：待填项清单校验（缺失显式留空）

渲染前扫出模板全部变量，对照数据找缺失项；缺失项**显式留空并汇报**，不允许报错中断或悄悄污染：

```python
needed = set(tpl.get_undeclared_template_variables())
missing = needed - context.keys()
for k in missing:
    context[k] = ""        # 显式留空
# 汇报："待填项 3 处留空：甲方地址/邮编/传真"
```

## 规则 3：docxtpl 标签速查

Word 的拼写检查/输入法会把 `{{ x }}` 拆成多个 run——docxtpl 渲染前自动修复（patch_xml），**无需手工处理**。

| 标签/对象 | 用途 | 备注 |
|---|---|---|
| `{{ x }}` | 变量插值 | |
| `{%p jinja2_tag %}` | 段落级条件/循环 | 如 `{%p if 显示条款 %}…{%p endif %}`，整段插入/删除 |
| `{%tr for item in items %}` | 表格行循环 | 标签单独占一行，渲染后该行删除；新行格式继承模板行 |
| `{%tc %}` / `{%tc2 %}` | 单元格列合并 / 单元格背景色 | |
| `{%vm %}` / `{%hm %}` | 垂直 / 水平合并单元格 | |
| `RichText("文本", color="FF0000", size="20pt", bold=True)`（快捷 `R()`）| 变量位置插入带格式文本 | |
| `ListText(RichTextParagraph(...))` | 多段富文本 | |
| `Listing(text)` | 含 `\n` 的纯文本按段落拆开 | |
| `InlineImage(tpl, "sig.png", width=Mm(30))` | 变量位置插图 | 盖章位/签名位 |
| `tpl.new_subdoc()` | 整块子文档 | 可选条款段落整体插入/删除 |

页眉/页脚同样支持 jinja2 标签（报价函页脚的"公司名/编号"可模板化）。

## 规则 4：双模板制（样式同源，抄 pandoc reference-doc 设计）

模板拆两件，职责永不混合：

- **样式模板.docx**：只含样式定义 + 页面设置（纸张/页边距）+ 页眉页脚。**永不动内容**，改版只改它。
- **内容模板.docx**：docxtpl 标签正文；新建内容模板时从样式模板复制而来（或渲染时以样式模板为基底）。

效果：所有出件样式同源；改字体/页边距/页眉只改一个文件。pandoc 本体（GPL-2.0+）不进 pip/管线、不打包交付，仅吸收此设计；偶尔 md→docx 用官网独立二进制手动跑。

## 规则 5：交付前 docx lint（docx-plus，20 条规则）

投标/合同出件后必跑，返工点在交付前抓出来；报告随交付物留存。

```bash
docx-plus lint 成品.docx   # 输出 findings，每条附可序列化修复计划；另有 plan / inspect 子命令
```

中文排版重灾区（重点看这些规则 ID）：

- `indent-by-whitespace` 空格缩进（重灾区）/ `trailing-whitespace`
- `manual-list` 手打编号列表 / `manual-heading-formatting` 手动标题格式 / `direct-numbering-override`
- `stray-empty-paragraph` 多余空段 / `double-space` / `space-before-punctuation`
- `heading-level-skip` 跳级 / `empty-heading`
- `redundant-direct-formatting` 直接格式对抗样式表 / `font-outliers` / `mixed-run-formatting`
- `list-numbering-continuity` 编号连续性

## 规则 6：样式一致性校验（防还原漂移）

"照原件还原"场景交付前，对比原件与成品关键段落的 resolved 格式，自动抓"字体掉了/字号不对"类肉眼难查的漂移：

```python
from docx_plus.styles.inspect import resolve_effective_formatting

r = resolve_effective_formatting(paragraph, include_provenance=True)
# 回答"这段为什么是 13pt 蓝色"：值定义在 run/段落/段落样式/基于样式链/表格样式/主题哪一层，逐字段给 provenance
```

只抽查关键段落（标题、正文样式、页眉页脚），不必全文。docx-plus 还能 `create_style(based_on="Heading 1", ...)` 程序化建样式、materialise Word 内置潜伏样式——按需用。

## 学思路（未进管线）

- **WeasyPrint HTML→PDF 旁路**：`@page { size: A4; margin: 25mm 20mm; @bottom-center { content: "第 " counter(page) " 页 / 共 " counter(pages) " 页"; } }` + `@page :first` 首页无页眉 + `break-before: page`。适合"结构简单但版式要求精确"的单据直出 PDF（报价函/对账单）。**暂不装**：Windows 排版依赖系统 Pango，装不上就放弃，收益不关键；现管线 soffice 转换兜底。
- **docx-plus 内容控件（FormBuilder）**：文本/日期/下拉/勾选控件 + 文档级保护，适合"固定表格+待填格"防误改。暂无场景，需要时再启用。

## 验证

- 渲染后：基础技能 `docx_read.py 成品.docx --text` 复查内容；`docx_validate.py 成品.docx` 健康检查。
- 待填项：missing 清单为空，或已显式留空并汇报给用户。
- lint：`docx-plus lint` 报告留存；`indent-by-whitespace`/`manual-list`/`stray-empty-paragraph` 必须清零（或确认是原件自带、用户认可）。
- 样式漂移：关键段落 resolved 值与原件一致。
