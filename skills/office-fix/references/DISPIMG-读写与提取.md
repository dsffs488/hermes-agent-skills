# WPS 贴图（DISPIMG）读写与提取

读/写/清/复用/导出共用一份探测：`xl/cellimages.xml` + `xl/_rels/cellimages.xml.rels` 是否存在、sheet XML 是否含 `=_xlfn.DISPIMG(`。渲染只在 WPS（SKILL.md 红线 4）。

> **1. 写入：COM 是唯一安全路径**（原 L174-192）

## WPS 用户贴图（DISPIMG）——COM 是唯一安全写入路径

触发：用户在 WPS 里把照片/证书直接贴进单元格交付（结算套表施工照片等），此后任何改动不得破坏贴图。

- **探测**：zipfile 查 `xl/cellimages.xml` + `xl/_rels/cellimages.xml.rels`，sheet XML 含 `=_xlfn.DISPIMG("ID_…")` 公式＝WPS 单元格内嵌贴图。**openpyxl 保存会全灭 cellimages 贴图，zip 微创也碰不到 cellimages 关联区——要保持 DISPIMG 原样则一切写操作走 WPS COM**。注：drawing 锚定的普通浮动图（oneCell/twoCellAnchor）openpyxl load→save 实测可往返保留，保存后逐 sheet 比对 `len(ws._images)` 自验即可；"全灭"只针对未迁移的 cellimages。
- **迁移路线（要 MS Excel 可读时优先于 COM，实测通）**：解包 cellimages media 到本地文件→清 DISPIMG 公式格→openpyxl `XLImage + OneCellAnchor(_from=AnchorMarker(col,0,row-1,0), ext=XDRPositiveSize2D(px*9525,px*9525))` 按目标单元格缩放重插→保存后断言全簿 DISPIMG=0、各 sheet 图数符合预期。迁完 openpyxl 读写全安全且 Excel/WPS 双可见；EMUs=px×9525，列宽 px≈字符宽×7+5。
- **追加/替换 cellimage＝zip 级手术也能做（要保持原 DISPIMG 不动、同时新嵌图时的路线，实测链完整）**：①新增 `xl/media/imageN.png`（N 顺延现有最大号）；②`xl/_rels/cellimages.xml.rels` 追加 `<Relationship Id="rIdN" Target="media/imageN.png"/>`（rId 顺延，勿复用）；③`xl/cellimages.xml` 追加一个 `<etc:cellImage>` 块，内含 `<xdr:cNvPr name="ID_xxxxxxxx" .../>` 与 `<a:blip r:embed="rIdN"/>`——照抄同文件已有块的结构/命名前缀，只换 name 与 rId（照抄时勿跨标签正则配错 name↔embed）；④目标格写成 `<c r="R12" t="str"><f>_xlfn.DISPIMG(&quot;ID_xxxxxxxx&quot;,1)</f><v>=DISPIMG("ID_xxxxxxxx",1)</v></c>`——**第二参数 `,1` 与缓存 `<v>` 缺一不可**，缺则 WPS 不显图/重算即丢；格已存在（空带样式）必须**原地替换整格**，新建 `<c>` 会撞出重复格并丢样式；⑤`[Content_Types].xml` 要补**两条**：png/jpg 的 Default 声明 + `<Override PartName="/xl/cellimages.xml" ContentType="application/vnd.wps-officedocument.cellimage+xml"/>`；⑥**`xl/_rels/workbook.xml.rels` 必须注册 cellImage 关系**：`<Relationship Id="rIdN" Type="http://www.wps.cn/officeDocument/2020/cellImage" Target="cellimages.xml"/>`（rId 取现有 max+1，勿复用）——**这是最容易漏、漏了必白干的一条**：WPS 靠它找到图片库，缺了该格只显示 `=DISPIMG(...)` 公式文本，观感与「完全没改」一模一样，而所有结构检查（cellimages 在、ID 对得上、zip 完整、openpyxl 可开）全绿。新建 cellimages 时**先解包同目录的参照件**（用户说「照其他文件做」的那份）把这条关系连同 Content_Types Override 一起照抄，比凭记忆补更快；⑦改前备份，只回写目标成员，其余成员字节级不变，落 `.tmp` 再字节直写覆盖（WPS 锁住时 rename 会 PermissionError，直写不受挡）。
- **现成实现：`scripts/insert_dispimg_photo.py <book> --sheet <名> --cell T18 --image x.jpg [--apply]`**（缺件照片逐张补齐用，dry-run 默认）。它把上面①–④做成一条命令，并加了四条护栏：①前置断言 `xl/cellimages.xml`／`xl/_rels/cellimages.xml.rels`／`workbook.xml.rels` 的 cellImage 关系三者齐备，缺一条直接拒跑并给出该走 oneCellAnchor/COM 的提示，省掉「链全绿但 WPS 空白」的回合；②目标格若是文字/公式格外拒绝覆盖，空带样式格**原地整格替换保留 `s=`**；③显示尺寸按目标行 `ht` 换算 EMU（`ht×12700×0.92`）并保宽高比，不超格高——不看行高硬给 350 万 EMU 会渗到下一行；④`--apply` 后才写，写完逐成员字节比对＋`testzip`＋「新条目集合=={新 media}」＋公式回读。**自检时源 zip 必须最后再 close**（先 close 后逐成员比对必抛 `ValueError: I/O operation on closed file`，而这个异常会被终端折叠成「exit 0, 1 lines output」看不出所以然）。图片字节策略：EXIF 方向=1 时原图字节直嵌不重编码（交付件是证据照，不经二次压缩），仅方向≠1（手机竖拍常见）才转正后 q92 重存。同格重复跑会留下孤儿 cellImage（WPS 容忍），交付前用 `scripts/xlsx_media_gc.py` 之类单独瘦身，别在补图过程中同步删。
- **原簿 DISPIMG=0 的老簿：新增 cellImage 条目在 WPS 里恒不显示，链全绿也白——别再攻这条**：实测 ①–⑦ 全按上文做完（`cellImages 4`、`DISPIMG 8`、`workbook.xml.rels` 的 cellImage 关系已注册、`[Content_Types].xml` 两条 Override 齐、结构自检全过），WPS 打开目标格仍是空白；再改 `cNvPr id`（861→102）、把图缩到 900px、换 media 分量重试，依旧空白，而同一簿里**原有的**旧 DISPIMG 正常显示。判据：动手前先数原簿 `DISPIMG` 条目数——`>0` 才走 cellimage 手术（维护既有条目、只换 media 字节）；`=0` 就直接让新图走 oneCellAnchor 浮动图（上节），不要在"补链"上连续烧回合。渲染验收只有 WPS 实机：LibreOffice 转 PDF 不渲 cellimage，且 vision 看整窗截图会把**邻列**的图误判成本格有图（"R8 也有图"这类假阳性）——按 drawing XML 的 col/row 数锚点落位才是准的。
- **DISPIMG 的渲染只在 WPS**：LibreOffice 转 PDF **不渲染** cellimage（对应格在 PDF 里是空的），所以 PDF+vision 不能当 R 列图的渲染验收。唯一机检=**链完整性**：sheet 公式 ID → cellimages `<cNvPr name>` → rels rId → media 文件名 → 字节 sha1 与源图逐一相等，再加 openpyxl 可开 + `ZipFile.testzip()` 通过。"图确实显示"这一步**机器可验**，别只等用户肉眼确认：`win32com.client.Dispatch("KET.Application")`（ProgID 依次试 `KET.Application`/`ET.Application`）打开 → 定位目标 sheet 与格子 → `win32gui.PrintWindow(hwnd, hdc, 2)` 抓窗口位图（**抓窗口本体**，`ImageGrab` 抓桌面会被前台窗口遮挡、抓到的是一堆无关界面）→ vision 判读格内是否真是那张图。现成脚本 `scripts/wps_verify_dispimg.py <book.xlsx> <sheet名关键字> <单元格>`。**`Range("G8").Text`/`.Formula` 返回 `=DISPIMG(...)` 不代表没显示**——DISPIMG 格的文本属性恒为公式串（WPS 版和 Excel 版都如此），判断显不显示只能看渲染像素。
- **照参照件的形态做，别加装饰**：用户说「照其他文件的做法」「直接嵌入单元格」时，先解包参照件确认三件事——图是浮动 anchor 还是 DISPIMG、图上有没有印文字说明、格内是不是空的；逐项对齐即可。自己想的标题带、整体压暗蒙版、彩色角标一律先不加，用户会判成「做了额外的工作」。参照件把位置说明印在图上的，就印进图里、格内留空（DISPIMG 会盖掉格内文字，气势上「补了图」实则丢了原文案）。
- **验完把 WPS 留在用户屏幕的目标格上，回复里给绝对路径 + 修改时间 + 字节数**：原件与多轮整改件并存时，用户很容易打开旧那个，然后判「你什么都没改」。靠 COM 打开并 `Range(...).Select()` 定位到改过的那格（顺手 `ShowWindow(SW_MAXIMIZE)`），他抬眼就能对上号；同时把路径/时间/体积列出来供他区分版本。**并提醒他关文件时不要点保存**——WPS 保存会重写整个包体，手工补的 XML 可能被洗掉。
- **列宽先算后嵌**：可显示宽 px≈字符宽×7+5，列宽 px < 图宽就扩列（别缩图糊图）。
- **写入样板**：`win32com.client.DispatchEx("ket.Application")`（独立实例，不触碰用户已开窗口），`DisplayAlerts=False`；贴图进格 `ws.Pictures().Insert(path)` 后设 Left/Top/Width/Height；清文字 `ws.Range("R15").Value=None`；`wb.Save(); wb.Close(); app.Quit()`。
- **跨工作簿复制 sheet 不可靠**：WPS 的 `Sheets("x").Copy(After=目标工作簿...)` 跨簿会被静默吞掉（脚本 exit 0 但页没过去，报错过也可能被吞）。**可用路径＝zip 级手术**：从源包整体摘该 sheet（sheet part + 其 drawing + 两侧 rels + media + workbook.xml 注册 r:id + sharedStrings 合并索引）注入目标包生成 rebuilt.xlsx，再开 COM `SaveAs(路径, FileFormat=51)` 正规化落盘。zip 手术脚本变量名/rels 拼写错了先 head 自查再重跑。
- **目标被用户 WPS 锁**（同目录出现 `~$文件名` 锁文件、`r+b` 打不开）：不强杀用户进程。先短轮询等释放；仍锁 → `GetActiveObject("ket.Application")` 接管活跃实例，遍历 `app.Workbooks` 匹配目标名，`Saved==False` 先 `Save()` 再 `Close(SaveChanges=False)` 释放，然后独立实例 SaveAs 覆盖。
- **PDF 导出+扫描验证**：`DispatchEx("et.Application")` 打开 → `wb.ExportAsFixedFormat(0, out绝对路径)` → pymupdf 数页 + 全文 `txt.count(词)` 风险词扫描。**风险词命中先溯源再动手**：该词若在标准模板 sharedStrings.xml 同位置存在，就是模板自带的通用说明文字（如示例合同名），保留并向用户说明误报，不是残留要删。
- **openpyxl read_only 探针坑**：read_only 模式下空格是 EmptyCell，无 `column_letter`/`column` 属性会 AttributeError——列名从 `cell.coordinate` 正则取。更要紧的是**read_only 在 WPS 生成的大书（几十 MB、多 sheet）上行列坐标不可信**：`ws.cell(r,18)` 能稳定读出空值、行号整体偏移，看着像「这一列本来就是空的」。凡是要按行号/列号下结论（清点某列是否有图、判断合并区），用非只读 `load_workbook(path)` 或直读 `xl/worksheets/sheetN.xml`；read_only 只用来快速数有几张 sheet。取 sheet 前先确认名字——同一套表常并存 `结算审核明细表` 与 `…验收清单明细表` 这类近似名，数据列只在其中一张，拿错表会得出全空的假结论。
- **openpyxl `im._data()` 会关闭 ref——保存中断损坏元凶**：`_data()` 内部对 JPEG/PNG fp `close()`，等于关掉 `im.ref` 那个 BytesIO；同一 load 会话里用 `_data()` 检视过任何图，之后 `wb.save()` 读到该图必抛 `[Errno 22] seek/read operation on closed file`，写到一半崩=文件损坏（结算套表事故真凶）。对策：①检视图字节一律 `im.ref.getvalue()`（ref 是 str 才 `open()`），永不调 `_data()`；②新插 XLImage 用 `XLImage(io.BytesIO(字节))` 自带新鲜 ref；③save 前兜底把全部 `ws._images` 重包 `_im.ref=io.BytesIO(_im.ref.getvalue())`；④一律存 `.tmp`+`os.replace`，崩也碰不到正式件。

> **2. 反向提取：把嵌入图片全导出来**（原 L193-203）

## 反向提取：把 WPS xlsx 里的 DISPIMG 嵌入图片全导出来

触发：用户指着某目录/文件说"把这里的图片全部弄出来/放出来"。**目录里往往一张图都没有，只有一个 xlsx——别急着回"没有图片"**，先 `unzip -l` 看有没有 `xl/cellimages.xml`（WPS 单元格贴图）或 `xl/media/`。

- 链路三段，必须**在同一 `<etc:cellImage>` 块内配对**：sheet XML 的 `_xlfn.DISPIMG("ID_xxx",1)` → `xl/cellimages.xml` 同块 `<xdr:cNvPr name="ID_xxx">` → 同块 `<a:blip r:embed="rIdN">` → `xl/_rels/cellimages.xml.rels` 的 `rIdN → media/imageN.jpeg` → `xl/media/`。整文件正则分别抓 name 和 embed 会跨块配错。
- 直接跑 `scripts/extract_dispimg.py <book.xlsx> <outdir>`（zipfile + PIL，零第三方依赖），一次出图 + `_提取清单.md`（标签/序号/原 media 名/像素）。
- **cellImage 块数 ≠ 媒体文件数**：同一张照片被两个格子引用时只有一个物理 media 文件。按 md5 去重后报"引用 N 处 / 唯一 M 张"并列出重复组——这类表是报审/结算资料，重复格常是漏传，**必须点名让用户确认**，别默默导两遍当没事。
- 文件名带行标签（日期/位置/阶段）+ 序号交付，别拿 `image1.jpeg` 原名糊过去——原名对用户零信息。
- 交付预览用按标签分组的拼图 PNG（`MEDIA:` 贴出）+ 清单文件。**竖图必须在格子内居中 paste**（`x0+(CW-w)//2, y0+(CH-h)//2`）：贴左上角时右侧大片留白会被视觉模型判成"图片破碎/加载失败"，白返工一轮。
- 拼图标签上的日期用切片拼：`26.8.14` 去掉点得 `26814`，取 `f"26.{d[2]}.{d[3:]}"`；写成 `d[2:4]` 会印出 `26.81.4`（视觉模型会当场指出，别等用户发现）。

> **3. 清空/删除图格**（原 L204-215，只清格子不动 media 与 cellimages）

## 清空/删除 DISPIMG 图格（只清格子，不动 media 与 cellimages）

触发：审核方指出某些照片「货不对板」，但没有合格替换图，要求删掉而不是留着错的。

- **删一张 DISPIMG 图 = 把整格替换成空格并保留样式**：`<c r="T17" s="188" t="str"><f>_xlfn.DISPIMG(&quot;ID_xxx&quot;,1)</f><v>=DISPIMG(&quot;ID_xxx&quot;,1)</v></c>` → `<c r="T17" s="188"/>`。正则 `<c r="T17"([^>]*?)>(.*?)</c>` 命中后回填原 `s="\d+"`——**样式丢了行高/边框/底纹会塌一片**，这批格子往往还要接着补新图。
- **清空后的自闭合空格会让「这格有没有图」判定假阳性**：删完的格是 `<c r="R26" s="183"/>`（自闭合），而 `<c r="R26"[^>]*>.*?</c>` 里 `[^>]*>` 吃掉了自闭合的 `/>`，紧接的 `.*?</c>` 会一路找到**下一个**有内容单元的 `</c>` 才闭合——整段跨越邻格，抓回邻格（多半是紧邻的合格证列）的 `ID_...`，于是刚清空的格在清点表里仍显示有图。抓格用 `<c r="X"(\s[^>]*?)?(/>|>(.*?)</c>)` 并判第二组是 `/`（自闭合＝无内容）还是 `>`；更稳的是两段式：先用 openpyxl 读该格值里有无 `DISPIMG` 定有无，再用精确正则只从该格取 ID。
- **批量清点多列（几十行 × 多列状态表）先一次性建 cells dict，别逐格套正则**：`re.finditer(r'<c r="([A-Z]+\d+)"([^>]*?)(?:/>|>(.*?)</c>)', sheet, re.S)` 扫一遍全表存 `{ref: (attrs, body)}`，自闭合格的 body 为 `None`；逐格取值函数只查这个 dict。若按 `'<c r="T17"([^>]*?)>(.*?)</c>'` 逐格匹配，遇自闭合空格时 attrs 吃掉 `/`、body 一路吃到**下一个**有内容格的 `</c>`，于是空格被判成有图/有字——**少报缺项**（实测 T/U 两列缺件从 14 项误报成 11 项，而任何单格抽查都正常，只有总数对不上才暴露）。这条与上一条方向相反（那条是多报、这条是少报），同一机制：跨格吞标签。
- **清点整列图状态先证链、再报数**：对每个有图格走完 `ID → xl/cellimages.xml 同块 r:embed → xl/_rels/cellimages.xml.rels → xl/media/xxx`，逐环 `assert 成员 in namelist`；结论写成「N 格有图 / 断链 0」，不要只数 `DISPIMG` 出现次数——WPS 重存会留下指向已删 media 的孤儿 cellImage，计数照旧而图已丢。
- **不要同步删 media / cellimages.xml / cellimages.xml.rels**：孤儿 `<etc:cellImage>` 与裸 media 文件 WPS 与 Excel 都容忍，照常打开；反过来按「三处同步删」去动 cellimages，极易配错 `name`↔`r:embed` 把别的格的图一起删掉或让簿子报修复。删格只改 sheet XML 一个成员最安全；确要瘦身就等交付验收后再单做一轮媒体清理。
- 空 `<c r="T17" s="188"/>` 与「从来没有过」在 DISPIMG 体系里等价，看到的就是空照片格。回复里必须写明「该格已清空、待补」，否则用户会以为漏插了。
- **批量删/改图格的门禁＝改前备份 + 逐格 diff 计数**：先备份 `_旧版本/改前备份-<日期>.xlsx`；改后把新旧两版解成 `(列行) → IMG/空/文字` 字典逐格比，断言「变化格集合 == 预期清单」且「有图格减少数 == 预期删除数」。只报「删了 N 张」不做集合比对＝没核——多格齐删时误伤邻行最不容易被发现。

> **4. 同一张证复用给第二个单元格**（原 L216-224，零新增 media）

## 同一张证复用给第二个单元格（零新增 media，不重存图字节）

触发：一张合格证/照片要同时挂在两个子目行（同厂家同规格的证可跨行复用），或同一张参考图要在多处显示。

- **做法＝把源格那张的 DISPIMG ID 原样写给目标格**：读源格整段 `<c r="S10" …>…DISPIMG(&quot;ID_xxx&quot;,1)…</c>`，抽出 `ID_` 值，目标格整段替换为同结构、同 ID、保留目标格原 `s=` 样式号（目标格不存在时插在源格之后，样式号抄源格）。cellimages / rels / media **一个字不用动**，WPS 同一 ID 多格引用正常显示。
- **不要为复用去重新抽图另存**：再嵌一遍会多出一个 `imageN.jpeg`（实测重复件 150KB 起）并让 WPS 有机会重压缩整包；复用 ID 的文件体积、media 数、cellImage 块数三项前后**完全不变**——这就是复用成功的判据（体积与 media 数有任何变化＝走错了路）。
- 校验三元组：`testzip()` 通过 + 源格 ID 不变 + `DISPIMG` 计数恰好 +1（目标格）而 `xl/media/` 文件数不变。
- 复用前的合法性判断归业务域（同厂家、证上规格与目标规格是否讲得通），不确定就问用户；用户拍板"一家生产的"即按其口径复用，不再自行退回。
