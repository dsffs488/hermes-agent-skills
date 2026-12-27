# 图片/扫描件 → PDF、xlsx → A4 打印 PDF，以及 fitz 手搭打印版

## 图片→PDF 快转（最常见小需求）

节奏红线：这是机械小任务，目标 1–2 次工具调用闭环出件（转正+方向复查合进同一次调用，多图一批处理），交付只报文件路径+关键数字一两行；禁止分步解说中间态——用户在这种任务上连发"快干/直接给结果"=流程太碎。

检索规范的 pdf_create/脚本流程前先看这条：如果只是「一张或几张图片转成 PDF、保持原图清晰度」（如扫描件照/截图出件），不要走 reportlab 管线，直接用主 python（python3 别名，PIL 可用）一行转换：

```python
from PIL import Image
Image.open(p).convert("RGB").save(out_pdf, "PDF", resolution=100.0)
```

- 一图一个文件用 `.jpg` 同名出 `.pdf`；多图先辨归属再定合并：vision 读各图抬头，同一文件的多页才 `save(out, "PDF", save_all=True, append_images=[...])` 合一本；**不同单位（公司名不同）的单据默认禁止合并，按单位分别出件、以单位名命名**（比价场景=一司一文件）；但用户明示"合并/做成一个PDF交件"时例外——按用户指定页序 append_images 合一本交付，不再坚持分开。
- **页序按内容定，不按文件名**：微信/扫描 App 导出的图名是哈希（`6f3d1022….jpg`），字母序=随机序，直接把 `sorted(glob(...))` 当页序=整本前后颠倒。逐图出 700px 缩略图**各送一次 vision**，每张问同一句：**「正文最上面第一行文字是什么？有无『第X页』？末尾是否有盖章签字栏？」**——三答即定位归属（标题＋第一条=首页、中间条款=中页、条款尾部＋签章栏=末页），再按 标题页→正文条款→签章页 落序。合同/单据恒为「总—分—署」结构，签署区永远在最后。
- **判页序禁把多图并排拼成一张 canvas 送 vision**：VLM 会把并排的 N 页读成「同一页的三栏排版」，连左右位置↔页号的映射一起判反（实测给出的顺序与真实页序完全颠倒）。要判顺序＝一图一问（或各自单独渲染），拼图只可用于「给人看的预览」。
- 页面尺寸按 dpi 反算：`resolution = 宽px / 8.27`（A4 宽 8.27in≈595pt）→ 页宽≈A4、比例不失真（300dpi 的 2145×3000 扫描件取 ≈259.4）。
- **清晰度判据是嵌入像素尺寸，不是文件体积**：PIL 存 PDF 会对 JPEG 重编码一次，成品体积**略小于**原图字节和（实测 1.07MB / 源图 1.20MB）属正常——拿体积判"被压缩"=误判返工。真判据＝fitz 读回嵌入像素 **== 原图像素**（未缩放即清晰度达标）+ 渲染出图肉眼可读。
- 出件后可核页数与嵌入像素（当前 `python3` 解释器上 fitz 可用）：`d=fitz.open(pdf); d.page_count; [p.get_images(full=True) for p in d]`，再逐页 `get_pixmap(dpi=60)` 渲 PNG 送 vision 复查首页/末页无裁切变形。只需核页数、或该解释器 import 失败时退回零依赖字节法：data.count(b'/Type /Page') - data.count(b'/Type /Pages')。
- 本任务是机械小件：一两条命令内直接出件交付，中间过程不逐步播报——用户连发"给我结果/快干吧"就是在催这个。
多解释器坑见 `环境坑.md` §1。

**扫描件转正→PDF 方向闭环（手机拍的横版单据）**：
- **先转正、后读内容**：对未转正的原图做 vision 读数不可靠（实测旋转件把公司名/税率/总计全读错），任何"读抬头、辨归属、核金额"必须在确认正立的缩略图上进行，直接读旋转原图=白读一轮。
- 管线：`ImageOps.exif_transpose` → PIL 试转一个角度 → **对旋转后的 PIL 图 `thumbnail((800,800))` 存 scratch PNG 送 vision 问「正立/侧躺/倒置」**（零依赖，不必渲染 PDF——fitz/pymupdf 未必装在跑 PIL 的那个解释器上）→ 不正则按公式补正：**目标角 = 已施加角 − 报告偏移角**（侧躺逆时针90=+90，倒置=180）。绝不信第一轮"原图该怎么转"的方向报告——VLM 对原图方向判断不可靠（实测报"顺时针转回正"照做得倒置180°），对它**旋转后实际姿态**的判断才可用。**每换一次旋转方向必须重新生成缩略图复查，直到报"正立"才落件**；改了方向没复查就宣称"核验通过"=违规交付。确认正立后再 `save(pdf)`。
- **竖图出横版 PDF（用户说"做成横着的"）**：横转 90° 的方向是掷硬币，转错=整页倒置180°交付、必然返工一轮（实测顺时针转被打回"反了"，逆时针 rotate(90, expand=True) 才对）。**任何改变方向的落件前必须跑上面的缩略图+vision 复查环**，不许交付时只附一句"反了说一声"。
`PYTHONPATH` 泄漏坑见 `环境坑.md` §2。

- PDF 先存 scratch 再 `shutil.copy2` 进交付目录（PIL save 直写目标=被预览占用时半坏）；`os.replace` 跨盘符（C:→D:）抛 WinError 17，别用；目标 PermissionError=用户开着预览器，短 sleep 重试。
- **落件前必重列目标目录**：用户可能中途改名/删件（实测会把长名交付件改成短名）。以用户命名的文件为准覆盖内容、删除自己的重复件，不要恢复原名。

---

## 打印版：xlsx → A4 打印 PDF（结算资料/报表整批出件）

用户说「做成 PDF、A4 打印」＝交付物要能直接进打印机：不切列、不孤行、页码可对。含图簿**禁止 openpyxl 全量重存**（丢图丢样式），一律 zip 微创改 `sheetN.xml` 的页面设置，再 `soffice --convert-to pdf`。现成脚本 `scripts/xlsx_a4_pdf.py`（页面设置+页脚+合并区+转换+逐页体检，默认 `--dry-run` 先看变更集）。

1. **先体检再动手**：`openpyxl.load_workbook(f)` 只读列出各表 `dimensions / max_row / max_column / len(_images) / page_setup.orientation / paperSize / fitToWidth / fitToHeight / print_area / page_margins`。含图簿只读不存。**每轮从当前原件重跑，别复用上一轮成品**：用户在自己电脑（WPS/Excel）里打开另存过之后，上一轮加的页脚、`fitToWidth`、合并区会被写回默认（`<headerFooter/>` 变空、`fitToWidth` 消失、`A2:F2` 退回 `A2:B2`），拿旧成品当底＝漏设置。收到「我又改了一版」先 dump 当前原件的 `pageSetup / headerFooter / mergeCell` 现状再补齐。
2. **页面设置三件套**（正则改 `sheetN.xml`）：`<pageSetup paperSize="9" orientation="portrait" fitToWidth="1" fitToHeight="0"/>` + `<sheetPr><pageSetUpPr fitToPage="1"/></sheetPr>`。`paperSize=9`＝A4；`fitToWidth="1" fitToHeight="0"`＝宽压一页、长度不限，宽表不切列的唯一可靠写法（缺 `fitToWidth` 时 LO 按 1 处理，但显式写上才稳）。
3. **页码**：`<headerFooter><oddFooter>&amp;C第 &amp;P 页 / 共 &amp;N 页</oddFooter></headerFooter>`，封面表保留空 `<headerFooter/>`；LO 导出 PDF 会真渲染 `&P/&N`。
4. **抬头/长串被硬切**：合并区太窄（如 `A2:B2` 装 27 字符英文）时文字在合并格边界截断，Excel 打出来也一样难看。修法＝把 `<mergeCell ref="A2:B2"/>` 扩到覆盖右侧空列（`A2:F2`）；**先核该行其余列是否为空**，有内容不能扩。
5. **孤行/孤页**：`fitToHeight=N` 是**上界**不是硬塞——设 2 时 LO 仍按行流分页，第 8 行照样单独掉到第 2 页。消孤行只能 `fitToHeight="1"`（整表压一页）或减行高。
6. **压缩前先量，别凭感觉**：压完立刻用 fitz 量图块宽度 `round(bbox宽/72*25.4)` mm 与压缩前对比。实测 7 行照片表压一页 20–63mm→18–57mm（仅 −10%）可接受；**主体图块掉到 15mm 以下就别压，宁可留一页**——工程照片是证据，看得清优于省纸。
7. **转换**：`cd` 进 xlsx 所在目录再 `"C:/Program Files/LibreOffice/program/soffice.exe" --headless --norestore --convert-to pdf:calc_pdf_Export --outdir <目录> *.xlsx`；输入输出路径错位是 exit 1 最常见原因。
8. **逐页体检（必做，脚本 exit 0 ≠ 可打印）**：fitz 读回逐页打「页宽高mm / 图块数 / 内容最低 y / 越界块」，判据：全部页 `210x297`；任何 `get_text('blocks')` bbox 越过 `width-8 / height-8 / 8` ＝内容被切；`内容底 < 45% 页高且图块 ≤2` ＝孤页。再把封面/表格页/照片页 `get_pixmap(dpi=100~110)` 渲 PNG 逐页送 vision 看：右列是否完整、`☑/□` 是否渲染成豆腐块（LO 一般正常，缺失才是字体问题）、照片是否压扁或压在文字上、页脚在不在。
9. **只动版式不动口径**：金额、文字、照片一个字节不碰；发现原表数据不一致（金额空白、日期冲突、方括号占位提示文字残留）单独一条提给用户，别顺手改。
10. **交付**：用户指定目录就直接放进去（他会明说"就放这个文件夹"），过程件留 `_tmp`；落件后 md5 核原件未被改动。

## 同批多本只改了一本：把版式同步到其余几本

场景：N 本同模板的表（一工程一本），用户在其中一本里调了某张表（列宽、行高、合并区、签名区位置），要求「同步到其余几本，并修好 PDF」。脚本 `scripts/xlsx_sync_layout.py`（默认 dry-run）干第 2–4 步。

1. **先判定用户改的是版式还是样式**：openpyxl 只读（不 save）逐格比 style 指纹 `(font.name, font.sz, font.bold, alignment.horizontal/vertical/wrap_text, number_format, 四边 border.style)`。指纹全等、只是列宽/行高/合并区数变了＝纯版式，可安全搬结构；指纹有差异＝用户动了字体/边框，要么连 `styles.xml` 一起搬（档 2 门禁），要么先问。`number_format` 单独不同（文本 `¥48,882.54` vs 数字带货币格式）＝显示一样，不用同步，单独提一句口径不统一。
2. **绝不搬 `s=` 样式索引**：同模板拆出来的簿，`styles.xml` 的 cellXfs 编号也可能不同（WPS/Excel 各存一遍就差几个）。把模板的 `s="10"` 塞进目标簿会指到别的 xf，字体边框全错。只搬结构：`<cols>`、`<dimension>`、`<mergeCells>`、`<sheetFormatPr>`、行高 `ht`、行号整体位移。
3. **`<sheetFormatPr defaultRowHeight>` 也得跟着搬**：源 14、目标 14.4 时无自定义行高的行累计漂 1–2pt，肉眼看不出来，但「版面一致」的断言会挂。
4. **行号整体位移**＝两步正则、顺序不能反：先对 `<sheetData>` 段做 `<row r="N">` 与单元格 `r="A19"` 两处位移，**再**替换 `<mergeCells>`——先换合并区再位移，新合并区会被一起挪掉。目标簿里没有 `<row>` 元素的行是空行，别去删不存在的行；位移后断言行号无重复。
5. **数据一格不动**：改完 openpyxl 读回逐格核各本自己的合同名称/编号/金额，再核「造价书 = 明细清单总计 = 会签表验收金额」三线一致（顺手能抓出原表金额空白这类老问题，单独报给用户）。
6. **验证「版面真的一致」**：各自转 PDF，取同一页比 `get_text('blocks')` 的 **(x0, y0) 序列**（`--check-pos`）。只比左上角：x1/y1 随文本长度变，比全 bbox 会误报 20+ 块。差 ≤1pt 才算一致。
7. **回写**：zip 微创（`copy.copy(ZipInfo)`），断言「变化成员 == 恰好那一张 sheetN.xml」、`xl/media/*` 全等；覆盖用户源文件前先把旧件拷进 `_tmp/` 并在回复里报备份路径——用户会接着在这批文件上继续改。

## 打印版：PyMuPDF 手搭中文打印版 PDF（A3 出图册/签确页，原 L293-300）

## PyMuPDF 手搭中文打印版 PDF（A3 出图册/签确页）

Excel 排不出的打印版面（图纸册+签字栏）用 fitz 直接画，产出即打印件：
- 新建文档 `doc=fitz.open()`（**没有** `fitz.new_doc`，1.27 实测）；页面尺寸 `fitz.paper_rect("a3-l")`=A3 横向；文本 `page.insert_text/insert_textbox(fontname="cjk", fontfile=r"C:\Windows\Fonts\msyh.ttc")`。
- **字体子集化=体积红线**：微软雅黑整份嵌入能把 5 页撑到 13MB；save 前必须 `doc.subset_fonts()`，配合图片预缩（宽≤1600、PNG→JPEG q70-80）落到 ~0.7MB。体积异常先枚举 `page.get_images()` 对比图片总量与文件总量，大头多半是字体。
- **图页消空带**：按源图宽高比收框（`w=页宽-2边距, h=w*ih/iw`，超高则反推），水平居中、标题 textbox 收完紧贴其下放图，别用固定高区域；横幅图（比例≥2:1）单页会上下大空带——改两图同页（标题+图、标题+图）。
- 逐页验收：`page.get_pixmap(dpi=70)` 渲染成 PNG 后 vision 逐页查乱码/压线/空带/缺栏，改版式后重渲重查。

- **xlsx → A4 打印 PDF（结算资料/报表整批出件）** → `references/图片转PDF与打印版.md` §xlsx→A4｜页面设置三件套、页脚页码、合并区加宽消截断、`fitToHeight` 孤行判据、逐页体检；脚本 `scripts/xlsx_a4_pdf.py`。同批多本只改了一本时看同文件 §跨簿版式同步 + `scripts/xlsx_sync_layout.py`（只搬 cols/mergeCells/行高，绝不搬 `s=` 样式索引）