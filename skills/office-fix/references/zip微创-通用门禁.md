# zip 微创 · 通用门禁（五档场景的原文字句）

任何「只改簿里一小块」的写操作（改单元格 / 改公式 / 加样式 / 追加图 / 替换图）都归这一张门禁。
总口径：备份 → 只回写目标成员 → `testzip()` → 逐成员 MD5 → LO 复验 → 回读数值/像素。

## docx 改一段文字：改 `word/document.xml`，绝不用 python-docx 重存

场景：文档里一个数字/一句话要改（版本号、字数统计、口径措辞），**排版、字体、编号、页眉页脚必须原样**。python-docx 或 Word 另存会重排整份文档，格式漂移而且体积/样式全变。

做法与 xlsx 同构，但换成员名：

```python
import zipfile, shutil
src = r"...\文档.docx"; tmp = src + ".tmp"
zin = zipfile.ZipFile(src); zout = zipfile.ZipFile(tmp, 'w', zipfile.ZIP_DEFLATED)
for it in zin.infolist():
    d = zin.read(it.filename)
    if it.filename == 'word/document.xml':
        t = d.decode('utf-8')
        n = t.count('1444 字')
        t = t.replace('1444 字', '1555 字')
        assert n == 1, f"命中 {n} 处，预期 1——先看清再改"
        d = t.encode('utf-8')
    zout.writestr(it, d)
zin.close(); zout.close(); shutil.move(tmp, src)
```

三条与 xlsx 不同的坑：

- **数字可能被 run 拆开**。Word 把「1444 字」切成 `<w:t>1444</w:t></w:r><w:r><w:t xml:space="preserve"> 字</w:t>` 之类的多段，直接 `replace('1444 字', ...)` 命中 0 处。→ **先 `re.sub(r'<[^>]+>', '', xml)` 去标签看纯文本里到底是不是连着的**；是连着的（同一 `<w:t>` 内）才能整串替；跨 run 就只能按最小单位改（只替 `>1444<`），改完同上验纯文本。
- **`writestr` 勿传 `ZipInfo` 对象而不 copy**（同上方档 6）：`infolist()` 返回的是源句柄自己的对象，写回会错位它，之后 `src.read()` 抛 `BadZipFile`。本次按文件名传入 `it` 未出问题，但若需保留原压缩参数必须 `copy.copy(it)`。
- **改完必读回纯文本**，不能只看脚本 exit 0：`re.sub(r'<[^>]+>', '', z.read('word/document.xml').decode('utf-8'))` 确认新数字在、旧数字没了，并 `z.testzip() is None`。

**镜像文档要连成一条线**：这类文档（设计说明、章程、对外方案）放出去是为了省上下文，不是弃置——**运行时文件改了（如 USER.md 字数变了），归档 docx 里的这个数字必须跟着改**。判据：两边数字对不上就是漂移，以运行时为准修 docx。

> **档 1 · 含图簿改单元格：自验三步**（原 SKILL.md L140）

- **自验三步（必做）**：①`ZipFile.testzip()` 无损坏；②与备份**逐成员 MD5+长度比对**，确认仅目标成员变、图片成员字节级一致；③LibreOffice `--convert-to xlsx` 重算副本，`openpyxl data_only=True` 读回，确认公式求值对、图片数不变。

> **档 2 · 样式标记：写回门禁**（原 L171）。前置硬性第一步是备份未标记原件，见 `样式标记-填充边框下划线.md` 末条。

- 写回门禁（全过才覆盖源，缺一即返工）：①与原件逐成员 MD5 比对，只允许 styles.xml+目标 sheet XML 两个成员变；②openpyxl 双读全表值比对 mism=0；③LibreOffice headless 转 xlsx 副本验可开且渲染正常。改名/覆盖用 `shutil.move`（先 `close()` zip 句柄；`os.replace` 跨盘符抛 WinError 17）。

> **档 3 · 追加图：术后门禁**（原 L241）

- 术后门禁（全过才闭环）：`ZipFile.testzip()` + 目标 drawing 锚点数增量==预期 + 其余 drawingN 成员字节级不变 + 每张新图 blip embed→目标 media 的 md5==源照片 md5。
- **「两图放同一个格」就写两个 `oneCellAnchor`，不要用 PIL 拼成一张新 PNG**：同一个格内上半格/下半格各一个锚点，`r:embed` 继续指原 media（字节不动，省去重采样失真）。搬完把原位置的格清空（保留 `s=`），其他格一列不动；改完把锚点清单按（行、列、media）打成表，只应多出目标列那一对。
- **改单元格一律精确匹配该格，禁跨格贪婪正则**：`<c r="S9"[^>]*>.*?</c>` 的 `.*?` 会从 S9 吃到后面第一个 `</c>`，实测把邻居格（T9 的 DISPIMG 图）整格删掉且不报错。用 `<c r="S9"[^>]*?(?:/>|>.*?</c>)` 或 `xml.find('<c r="S9"')`，改完逐格回读（空 / 公式 / 值）核对。

> **档 4 · 替换图：验证链四步**（原 L272-278）

**验证链（脚本 exit 0 ≠ 完成，四步全过才算闭环）**：
1. LibreOffice 转 xlsx 再转 PDF（转 PDF 时记得 cd 进 xlsx 所在目录再转，输入输出路径错位是最常见 exit 1 原因）。
2. PyMuPDF `page.get_image_info()` 枚举大图 bbox 与原始像素宽高比：每张图完整落**单独一页**（比例≈源图比例、无第二页出现同图下半段）；跨页就调锚点宽度/行高/rowBreaks 重做，"图不跨分页线"是可交付硬指标。
3. zip 内重查 sheet→drawing→rels→media，确认引用哈希=新图、模板哈希消失。
4. 金额重算核验：不用 openpyxl（与本机 numpy 可能冲突报错），直接对各 `sheetN.xml` 正则数缓存值点位（如 `<v>181930.07</v>`）出现次数与分布，替换前后必须一致。

**注意**：LibreOffice 重存会重排 definedName 的 `localSheetId` 编号——按名字反查表索引，别硬编码 localSheetId=N。覆盖正式交付件前先 `cp` 留旧版备份（同目录 -旧版xxx备份.xlsx），覆盖后对正式文件本身再跑一遍第 3 步复核。

> **档 5 · 改公式：共享公式与共享字符串三陷阱**（实战沉淀）

前置：先 dump 目标 sheet XML 看 `<f>` 上的 `t`/`si`，**不要直接改「看起来就是那格」的 `<c>`**。

- **共享公式只有主格带真公式**：`<f t="shared" ref="E5:E11" si="0">C5-D5</f>`，同一 `ref` 内其余格是 `<f t="shared" si="0"/>` 空壳引用同一 si。改主格＝同时改整片 N 格。改法：把 `ref` 区间每格都写成独立 `<f>原式</f><v>缓存值</v>`，整片共享标记清零，再在 `xl/workbook.xml` 的 `<calcPr … />` 上加 `fullCalcOnLoad="1"` 让 Excel/WPS 开簿重算一次（缓存值仍要手算正确，重算只是兜底）。
- **共享公式区间里可能夹「断链硬值格」**：某格落在 `ref` 覆盖范围内却没有 `t="shared"` 标记、只有硬值 `<v>`（原编辑器留下的）。按共享公式推导会整片漏掉它，改完这一格仍与邻格口径相反。所以拆共享公式前必须**遍历 `ref` 区间逐格核 `<f>`**，缺公式的一并补成独立公式。
- **共享字符串索引共用**：两格都是 `t="s"` 且 `<v>` 指同一 sst 下标（表头模板复制常出现）时，改 `sharedStrings.xml` 会把两格一起改掉，第二格被悄悄串改。只改其中一格 → 写 `t="inlineStr"` + `<is><t xml:space="preserve">文字</t></is>`（格内换行用 `&#10;`），sst 一字节不动。改前先 grep sst 里那串文字：搜不到说明是内联串，更别去动 sst。
- **追加 si 后索引会越界（实测青阳/太仓）**：往 sst 末尾追加新 `<si>` 时若同时把某格指到新下标，而**别的格还指着被跳过的旧下标**，或删了 si 没重编号，`openpyxl` 读簿直接抛 `IndexError: list index out of range`——WPS/Excel 却能打开，所以只有脚本会炸。两道防：①追加后立刻扫全簿 `t="s"` 的 `<v>`，取最大值断言 `< 新 si 总数`；②`<sst>` 的 `count`/`uniqueCount` 属性同步改（只改属性不重编号是安全的，改完必须重新扫一遍）。修法＝找出越界格，贴回已有文本的下标或改成 `inlineStr`，别去删 si。

- **公式的缓存值是字符串时，格子必须带 `t="str"`**：写 `<c r="E7" s="12"><f>IF(…,…)</f><v>壹拾叁万零陆佰…</v></c>` ——v 里是中文而 `<c>` 没标 `t="str"`，就是「数值格装文本」。WPS 能容错打开、LibreOffice 也能转，**但 Excel 与 openpyxl 都炸**。铁一律：写公式时按 `v` 的类型决定 `t` —— `isinstance(v, str)` 就加 ` t="str"` 并对 v 做 XML 转义，否则不加。批量扫一遍：凡 `<c>` 内有 `<f>`+`<v>` 且 `float(v)` 抛异常、又没有 `t="str"` 的，全是隐藏雷。

**openpyxl 报 `Unable to read workbook: could not read worksheets … invalid XML` 时，先当它是假消息**：这个包装层会把所有底层异常都说成「invalid XML」，而实际原因可能是 sst 下标越界、数值格装文本、共享公式 si 断裂。看法：`except Exception as e:` 里顺着 `e.__cause__` 链一直往下打，**最后一层才是真错**（例如 `invalid literal for int() with base 10: '壹拾叁万…'`）。定位完再用 `ET.fromstring`/lxml 逐个解析 `xl/worksheets/*.xml` 验证 XML 到底好不好——全绿就说明是元素属性/类型问题，不是语法问题。

**改完的断言要写成「变化成员集合 == 允许集合」，不是「只允许目标成员变」看一眼就算**：逐成员算 MD5 与备份比，把 `diff` 列表与未变成员计数一起打印（如 `变化 = [sheet9, sheet10, workbook.xml]`、`未变 = 167/167`），集合不等于预期即退回；再对所有 `xl/media/*` 单独算一遍全等计数，证明图片一张未动。

**自己写的验证脚本也要防口径错**（本轮两项假 FAIL 都出自这里）：
- **清点资产用实际 namelist，禁硬编码编号区间**：定位图常是 `image28..image53` 这类不连续编号，写 `range(29,54)` 再去断言 26 张必挂；改成 `[n for n in z.namelist() if n.startswith('xl/media/')]` 再按名字取。
- **数格不数裸字符串**：`re.findall('DISPIMG', xml)` 会把每格的 `<f>_xlfn.DISPIMG(…)</f>` 与缓存值 `<v>=DISPIMG(…)</v>` 各算一次，串数恰好＝2×格数。数格一律用 `_xlfn.` 前缀或 `<c [^>]*>(?:(?!</c>).)*?DISPIMG` 精确匹配，且**新旧两版必须同口径对照**——同口径下两版不等才是真差异。
- **扫「表名缺引号」别用字符类排除括号**：`(?<!['\w])([\u4e00-\u9fa5][^!()\[\]]*)!` 碰到表名含全角括号（`'工程量验收清单明细表（含隐蔽验收）'!N8`）就断在括号处，把已加引号的格报成「表名无引号」一片假错。扫这个只能数「`!` 前紧邻是否引号」：先定位每个 `!`，回看前一个字符是不是 `'`，是就跳过。
- **跨表对比不要硬写行号偏移量**：拿模板每条公式把行号 `+1` 映射到自己的册，遇到「模板 8 项、本方 3 项」这类行数不同的册（空行里也有公式）会成片报差异。对比前先按 B 列项目名建立「模板行 → 本册行」映射表，映射不上的直接标「本方无此项」而不是算差异；公式只比**结构**（剔除行号后比对运算与引用列）。

> **档 6 · 整簿重建：压缩方式必须守恒**（实测踩坑）

用 `writestr(name, data)` 逐成员重建整簿时，**原本 `ZIP_STORED` 的大 JPEG 会被按 `ZIP_DEFLATED` 重压一遍**，文件 23.8MB 掉到 23.65MB。此时门禁看着全绿：`testzip()` 通过、214 个成员一个不少、`xl/media/*` 解压后字节逐张全等、内容差异只剩 `sharedStrings.xml`——**但压缩方式被改了**，「只动文字、其余原样」这句话在磁盘上就没了证据，甲方或复核方一算字节数就露。

正确写法：payload 取新内容、元数据沿用旧档，按原 `ZipInfo` 对象回写：

```python
import copy
with zipfile.ZipFile(old, 'r') as src, zipfile.ZipFile(new, 'w') as out:
    for info in src.infolist():
        data = changed.get(info.filename) or src.read(info.filename)
        out.writestr(copy.copy(info), data)   # 必须 copy：writestr 会改写传入的 ZipInfo
```

（`writestr` 收到 `ZipInfo` 时只重设 `file_size` 与 `CRC`、不动 `compress_type`；传字符串名则会用 `self.compression`。**但 `infolist()` 给的是源 ZipFile 自己的对象，`writestr` 会顺手把 `header_offset` 写进它**——源句柄的中央目录偏移随即错位，之后任何 `src.read()` 抛 `BadZipFile: File name in directory 'a' and header b'b' differ`，看着像源文件损坏、其实是自己踩的。所以一律 `copy.copy(info)`（或按 `filename/date_time` 新建 ZipInfo）；自检里循环 `z.read(n)` 与写回同一循环时尤其必踩。）

术后维护一条**压缩方式一致性断言**，与逐成员 MD5 并列，别只比 MD5：
`[(i.filename, i.compress_type) for i in old.infolist()] == [... for i in new.infolist()]`。

**体积跳变只能是「提示」，不能当退回判据。** 大簿（几十 MB、上百个成员）重写时 deflate 实现/级别与原件不同，全体成员会在解压内容全等的前提下一起变小——实测 78MB 的簿只改了 `sharedStrings.xml`、160/161 成员字节级不变、media 100/100 全等、`compress_type` 逐条一致，体积仍掉 2.66%；若按「>1% 即退回」处理，会把一次干净的改动判死，然后逼你去重写本来没坏的东西。

正确判法（三条全过就放行，体积变化只记录不阻断）：
1. 变化成员集合 == 预期集合（通常只有 `xl/sharedStrings.xml` 或某个 sheet XML）；
2. `compress_type` 逐条一致；
3. `xl/media/*` 逐张解压 MD5 全等。

体积只写进报告（`78786323 -> 76692033 (-2.66%)，压缩率差异，内容无损`）。反过来：**只有体积变了而上面三条有任何一条不过**，才说明真的换了压缩方式或漏改了成员。

这条闸一旦写成硬退回，长这样：`[ABORT] 体积跳变 …，查压缩方式`——脚本出自检但拦住产出。自己写等价脚本时宁可删掉这条断言，也不要留着它去改阈值（1%→3%→5% 是猜数字，不是修根因）。

**逐成员比对判的是「解压后」的 MD5/长度，不是 `compress_size`**：deflate 输出在不同实现/级别下不是逐字节可复现，同一个成员解压内容全等、`compress_size` 却会变（实测 58 个成员里 48 个 compress_size 变了，解压 MD5 全等）。拿 `compress_size` 当判据＝一片假 FAIL，回头去"修"本来没坏的东西。

通用脚本：`scripts/xlsx_retext_keepzip.py <book.xlsx> --pairs pairs.json [--apply] [--out 出件.xlsx]` —— 只改 `sharedStrings.xml` 里 `<t>` 内文本，逐对断言命中数（不符即整体中止不写盘），按原 `ZipInfo` 回写，自带成员集/压缩方式/media 全等/体积跳变四道自检，默认 dry-run。

**`pairs.json` 的 `old` 必须是整条 `<t>` 的内容，不是你要改的那几个字。** 脚本用 `<t(?:\s[^>]*)?>旧值</t>` 整段匹配，所以：

- 目标串独占一个单元格（`<si><t>壹拾捌万零肆佰柒拾元肆角贰分</t></si>`）→ `old` 写该串，`expect: 1`
- 目标串嵌在长文本里（`<t>小写： ￥180,170.42&#10;大写：壹拾捌万…</t>`）→ `old` 要写**带 `&#10;` 实体的整段**，不能只写后半句，否则命中数对不上、整体 ABORT
- 同一个错值出现在两个不同的 `<si>`（例如会签表一格、造价确认书一格各自存一份）→ 拆成两条 pair，各 `expect: 1`；写成一条 `expect: 2` 会因逐条匹配而永远命中 1

定位哪几个 `<si>` 命中、又被哪张 sheet 哪一格引用：按 `</si>` 切 sst 后枚举下标，再在各 `xl/worksheets/sheetN.xml` 里搜 `<c r="D7"[^>]*t="s"[^>]*><v>下标</v>` —— 比打开 WPS 翻页快，也能证明「改动不会串到别的格」。

## 属性级正则两坑 + 术后解析闸（任何 sheet XML 手术通用）

- **标签名是另一个标签的前缀时，正则必须带 `\s`**：`<sheetView[^>]*>` 会先命中 `<sheetViews>`，替换后得到 `<sheetView view="…"s>`，整簿 XML 失效——文件仍能双击打开，但 openpyxl `ParseError`、LibreOffice 只导 1 页。写 `<sheetView\s[^>]*>`；同理 `<row\s`、`<col\s`、`<c\s`。
- **取属性值要防子串撞车**：`ht="([\d.]+)"` 会命中 `customHeight="1"` 里的 `ht="1"`，把每行行高读成 1.0；必须写 `\sht="([\d.]+)"`。属性顺序也不固定（LO 转出 `<col max min width>`），一律先抓整段标签再逐属性 `re.search`，别按位置写。
- **写属性前断言值是标量**：把 per-row 字典整个塞进 `ht="{h}"` 会写出 `ht="{'8': 240}"`，渲染器回落最小行高、锚点图缩成 2×1pt，看着像「图丢了」。写前 `assert isinstance(v,(int,float,str))`。

**术后解析闸（覆盖成品前必跑）**：①`ET.fromstring` 逐个 `xl/worksheets/sheetN.xml` 解析，零异常；②导一次 PDF，断言页数与改前一致、`get_image_rects` 图数不变；③再 `cp` 到交付路径。**坏文件一旦覆盖成品，下一轮把成品当数据源的脚本会在读源时崩**——先 `cp _备份\<改前>.xlsx` 回原位再重跑，别在坏文件上继续改。
