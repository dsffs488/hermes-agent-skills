---
name: office-fix
description: "Office 文件疑难修复：docx/xlsx 的 zip 级微创（改 XML 别重排版）、WPS DISPIMG 内嵌图提取、损坏文件修复、渲染后逐页验收。触发：Office 打不开/图显示不出来/排版被改坏/要嵌图。"
whenToUse: "docx/xlsx 损坏、要改 XML 微创、提 WPS DISPIMG 内嵌图时。"
version: 2.0.0
license: MIT
platforms: [windows]
metadata:
  hermes:
    tags: [office-fix]
last_updated: 2026-11-14
category: 系统运维
---

> 本技能只管 Office 文件疑难修复（zip 级微创/DISPIMG/损坏修复）；常规 docx/pptx/xlsx 读写编辑见 `productivity/microsoft-office`。

# office-fix

> **OCR/视觉识别的模型选型与单价一律查 `model-pack` 技能**（单一真相源，本文件不写具体型号与价格；扫描件切图识别同样适用）。

合并伞技能。子技能全文在 references/<名>/SKILL.md，用 read 读取。细则按主题沉到 `references/<主题>.md`，一律按需取、**不要整包读**——本文件只放「路由 + 红线 + 环境」，细则只写「怎么做」。

## 主题索引（**细则已下沉 references/，先定位再读那一份**）


> 原 19567 B 单文件的拆分记录 → `references/入口拆分说明.md`


- **1. 子技能索引** → `references/明细-01-1.-子技能索引.md`｜| 子技能 | 触发 |

- **2. 先判类型，再选路线（xlsx 改动的唯一入口）** → `references/明细-02-2.-先判类型-再选路线-xlsx-改动的唯一入口.md`｜| 文件形态 / 要做什么 | 路线 | 细则 |

- **3. ⛔ 跨切面红线（每条只在这里写一次，细则文件不重复全文）** → `references/明细-03-3.-跨切面红线-每条只在这里写一次-细则文件不重复全文.md`｜1. **含图簿禁 openpyxl 全量重存（`load→save`）**（丢嵌入图、丢样式、清空公式
- **4. 环境要点** → `references/明细-04-4.-环境要点.md`｜- LO 路径 `C:\Program Files\LibreOffice\program\soffic
- **5. references 说明** → `references/明细-05-5.-references-说明.md`｜- `references/<子技能>/` 保持原结构（含 `scripts/`、`tests/`）不动


- **整册套模板重建（自建排版 vs 模板行结构不同时）** → `references/套模板重建整册.md`｜sharedStrings 索引偏移、样式表整套换、DISPIMG 转浮动图、`fullCalcOnLoad`、LO 打开即重算、zip 装配两死坑——细则全在该文件。

- **改单元格值（数字/公式/合计/文字，含图簿一律走这条）** → `scripts/xlsx_set_cells.py <book> --set "页签!格=值" --out 新文件 --apply`｜openpyxl `load→save` 必须彻底不用：`openpyxl.save` 只写它认识的部件，`xl/cellimages.xml`、`xl/richData/*`、`xl/media/*` 全被丢弃，实测 25MB 含图簿一次另存后体积 11MB、DISPIMG 全部消失（文件仍能打开，所以极易漏检）。**破坏信号＝体积骤降 >20% / `xl/cellimages.xml` 不在 / media 成员数变少**；命中任一就立刻从 `_备份` 原件恢复重做，不要在 openpyxl 产物上「补图」。（只改 sharedStrings 纯文字时同族脚本 `scripts/xlsx_retext_keepzip.py`）
- **改 docx 里一段文字（版本号/字数/口径措辞，排版必须原样）** → `references/zip微创-通用门禁.md` 首节「docx 改一段文字」｜改 `word/document.xml` 后按原 zip 写回，**绝不用 python-docx 或 Word 另存**（会重排整份文档、格式漂移）。坑：数字常被 run 拆开（`replace` 命中 0 处）、改完必读回纯文本验、镜像文档的数字要与运行时文件同步（靠检查器盯着，不靠记性）。

- **改单元格文字（只动 sharedStrings，其余成员字节不变）** → `scripts/xlsx_retext_keepzip.py` + `references/zip微创-通用门禁.md`｜含图簿改个别文字就用它，别用 openpyxl 重存。自检：testzip / 成员集合 / 压缩方式逐条一致 / 变化成员仅 `xl/sharedStrings.xml` / media 字节全等。**体积不是正确性判据**：78MB 含 100 张图的大簿单改一行字也会 −2.7%（重压缩率差异），卡 1% 会误杀正常结果，脚本只在 >20% 才拦。pairs 的 `old` 必须是 `<t>` 标签的**完整文本**——长串里夹 `&#10;` 时只写片段会命中 1/2 并整体中止，要先 dump 该 si 原文再写 pairs

- **比两个 xlsx 的图片锚点与文字层（证明「只加不删」）** → `scripts/compare_xlsx_anchors.py`｜改完图簿拿它自证：锚点新旧都在、文字层一致，再交件。
- **Markdown → docx（把报告/交割单/方案落成 Word 成品）** → `scripts/md_to_docx.py <in.md> [out.docx]`｜支持标题/段落/粗体/行内代码/有序无序列表/表格（首行表头）/代码块/引用/分隔线；不支持图片与嵌套表格。四个坑已内置：中文必须显式设 `w:eastAsia` 字体（否则中英文混排成两种字体）、表格必须 `Table Grid` 样式（否则 Word 里没边框，看着像没画表）、代码块不解析 `**` 与反引号（否则命令里的星号被吃掉）、**粗体里套行内代码（`**只删 \`archive-v0\`**`）必须拆成两个 run**（否则反引号原样落进 Word；递归 `re.split(r"(`[^`]+`)", inner)` 解决）。**验收不能只看文件大小**：把 `word/document.xml` 抽出来数——`txt.count('\`')` 必须等于 md 里真正要显示的反引号数（正常 0）、`x.count('<w:tbl>')` 要等于 md 里的表数、`read_file` 读回 docx 看表格有没有塌成一堆单格段落。
- **xlsx → A4 打印 PDF（结算资料/报表整批出件）** → `references/图片转PDF与打印版.md`｜页面设置三件套、页脚页码、合并区加宽消截断、`fitToHeight` 孤行判据、逐页体检、跨簿版式同步的脚本与口径都在该文件（脚本 `scripts/xlsx_a4_pdf.py` / `scripts/xlsx_sync_layout.py`）。

- **PDF / 扫描件取字（原 `ocr-and-documents`，2026-11-20 并入）** → `references/pdf-ocr-text-extraction.md`｜远程 URL 先试 `web_extract`；本地 pymupdf（轻，~25MB）与 marker-pdf（重，~3-5GB）怎么选；切分/合并/搜索；坑与笔记。逐条路由见该文件。
