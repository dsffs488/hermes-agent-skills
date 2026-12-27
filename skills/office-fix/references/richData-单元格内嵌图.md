# WPS「置于单元格内」图（richData）读写与显示

> 与 DISPIMG（`xl/cellimages.xml` + `=DISPIMG`）是**两套不同机制**，别混。本机制＝Excel/WPS 2017+ rich value：媒体在 `xl/richData/media/`，图挂 `<c t="e" vm="N"><v>#VALUE!</v></c>`。探测与写入判据都在本文；DISPIMG 那套见 `DISPIMG-读写与提取.md`。

## 1. 探测（动手前先定机制）

- 特征：zip 里有 `xl/richData/rdrichvalue.xml`、`xl/richData/richValueRel.xml`、`xl/richData/_rels/richValueRel.xml.rels`、`xl/metadata.xml`、`xl/richData/media/imageN.*`；**没有** `xl/cellimages.xml`。
- 单元格 `<c r="G8" s="222" t="e" vm="1"><v>#VALUE!</v></c>`：`vm` 是 valueMetadata 索引（1-based），`#VALUE!` 是 rich value 的缓存值——**不是缺图、不是错误**，WPS/Excel 打开按图显示。缺图要看 `vm` 属性在不在，不看 `t="e"`，更不看 `#VALUE!`。
- **反查链**：cell `vm=N` → `metadata.xml` 的 valueMetadata 第 N-1 个 `<bk><rc v=…>` → futureMetadata 同序号 `<bk>` 里的 `<xlrd:rvb i="K"/>` → `rdrichvalue.xml` 第 K 个 `<xlrd:rv>` 的第一个 `<xlrd:v>` 值 M → `rId(M+1)` → `richValueRel.xml.rels` 的 Target → `xl/richData/media/imageN.*`。任一环断则 WPS 显示乱码。

## 2. 追加一张新图＝三处同步登记，漏一处必乱码

zip 级给某格挂一张新 richData 图，必须同时改：

1. `xl/richData/media/imageN.<ext>`：新增媒体字节（N 取现有最大号+1）。
2. `xl/richData/rdrichvalue.xml`：`<count>` +1，末尾追加 `<xlrd:rv s="0"><xlrd:v>M</xlrd:v><xlrd:v>5</xlrd:v></xlrd:rv>`（M＝新 rel 序号，类型 5＝图）；`richValueRel.xml` 追加 `<xlrvrel:rel r:id="rIdN"/>`，其 `.rels` 追加 `<Relationship Id="rIdN" … Target="media/imageN.<ext>"/>`。
3. **`xl/metadata.xml`（最易漏）**：`futureMetadata count` +1 且追加 `<bk><extLst><ext uri="{3e2802c4-a4d2-4d8b-9148-e3be6c30e623}"><xlrd:rvb i="K"/></ext></extLst></bk>`；`valueMetadata count` +1 且追加 `<bk><rc t="1" v="K"/></bk>`。**漏这处 → WPS 按 vm 索引越界，显示 `#VALUE!`/乱码**，其余部件全对也白搭。改完断言：两处 count 与 i/v 最大值都等于图数。
4. 目标格整格替换为 `<c r="S15" s="<原s>" t="e" vm="K+1"><v>#VALUE!</v></c>`，保留原样式号。

清出一张图＝把格换成同样式空格 `<c r="S8" s="230" t="s"/>`（去掉 `t="e" vm`），媒体/rv/rel 可留孤儿（WPS 容忍），交付前再用 GC 单独瘦身。

## 3. 脚本写的 richData 图 WPS 常不认——最终可靠路径＝WPS COM

- 实测：rdrichvalue/richValueRel/rels/**metadata** 四处全对齐、md5 与源图一致、`testzip` 通过、`vm` 反查能落到正确 media——WPS 打开新格仍显示 `#VALUE!`/乱码，而原簿自带的旧 vm 图正常。判据：**脚本追加的 richData 图 WPS 客户端可能拒绝渲染，别在补 XML 上连续烧回合**。
- **往原本空的格补第一张图**才用 WPS COM：`win32com.client.Dispatch("KET.Application")` 打开 → `ws.Shapes.AddPicture(path, False, True, left, top, -1, -1)` 按目标格 `MergeArea.Left/Top` 落位、按格宽高比缩放 → `wb.Save()`。
  - **别断言保存后一定变 DISPIMG**：实测同一台机器两种结果都出现过——有时规范化成 `xl/cellimages.xml`，有时原样留成 drawing 浮图（单元格 `<c r="R15" s="120"/>` 为空、图挂在 `xl/drawings/` 锚点上）。写前按 DISPIMG 断言、写后按 rich value 回读，就会两边都对不上；**写完一律三机制并集复查**（DISPIMG ∪ 浮图锚点 ∪ vm 属性）。
  - **坐标落位不可信**：合并格的 `MergeArea.Left/Top` 取到的左边界可能刚好落在左邻列，AddPicture 落上去后 `shp.TopLeftCell.Address` 报的是相邻列（实测目标 `$R$15`、实落 `$Q$15`）。**插完立刻回读 `TopLeftCell.Address`，不等于目标格就按列宽平移重设 `Left`**，别只看 `Shapes.Count` 变没变。
- **换已有格的图：只换 media 字节，别走 COM**（最优路径，零结构改动）。按 vm 链反查到该格的 media 路径，重写 zip 时只替换这一个成员的字节，其余成员沿用原 `ZipInfo` 原样回写；锚点、`ext cx/cy`、其它格的图全不动。
  - **media 编号每次保存都会变**：同一格在两次 WPS 保存中可能指向 `image18.jpeg` 又变成 `image19.jpeg`，**每次换图都要重新按引用链解析，禁止沿用上一次解析出的文件名**。
  - **中间图不许复用同一个输出路径**：抽出来的原图、拼好的新图、校验用的回读图要各用独立文件名。复用同一路径会让第二次拼接把上一次的产物当原图读进来，拼出「图叠图」或原图带白边——症状是新图比例怪异且旧内容重复出现。
  - 换完验：新 media 的像素尺寸 = 预期（阈值按用途定，公式类图禁缩放变形）；`testzip()` 无损坏；目标格仍是原机制（vm 或 DISPIMG）。
- **一格要放两张（同一子目两种材料的证，或两种材料的进场照）→ 先拼成一张再嵌一次**，不要往同一格插两张浮图：WPS 存盘会把两张都变成浮图、锚点重叠，回读只能看到一张，且格子清空时连坐。
  - 拼接方向按**格子长宽比**定：窄高格（宽/高 < 0.5，验收表照片格通常就是这个比例）**上下拼**，宽格左右拼。用户对照片类明确要求「上下的拼」。
  - 上下拼的做法：宽度统一取大图的宽，小图等比缩放到可读宽度（约半幅）居中放在下方，中间留 40～50 px 并画一条浅灰分隔线；两张都不裁边。
  - 拼图前先确认两张都是**原始大图**（不是上一次的拼接产物）——抽图脚本的输出路径与会话中复用过的临时文件名都会把产物当原图读入，拼出「图叠图」。
- COM 启动前置：`TMPDIR` 指向 scratch 时，`import win32com.client` 会在 gencache 顶层按被污染的 `win32com.__gen_path__` 找 `dicts.dat` 而抛 `FileNotFoundError`。修法＝**在 import client 之前** `import win32com; win32com.__gen_path__=<干净目录>`，再 `import pythoncom; import win32com.client as win32`。
- 合并格：对合并区的一部分 `ClearContents()` 抛「不能对合并单元格作部分修改」→ 取 `rng.MergeArea` 再 Clear/插图。
- **WPS COM 存的簿行高会被压成 `ht="1"`**（尤其照片锚定行），照片挤成一条线＝用户看到「施工后单元格非常小」。COM 设 `RowHeight` 可能不落到 XML，稳妥是 zip 级把 `<row r=N … ht="1">` 改成 `ht="180"`（数据行照片够用的经验值），写完**回读 XML 确认**（别用 shell 变量复用旧路径误判）。

## 4. 水印相机样式（进场/台班照打水印）

- 用户说「模仿水印相机」＝**半透明黑底水印条叠在照片画面内**，白色日期时间＋地点两行，不是照片下方独立黑条。
- 水印条宽度按每张照片缩放后的**实际**宽度算（`min(photo_w-12, 300)`），固定宽度配缩略图会在窄照片上把文字裁断；文字按条宽居中。多张拼接成一张（上3下2）再整张嵌入。
- 逐张 `vision_analyze` 核对日期完整、没被裁断、确实叠在画面内再交付。
