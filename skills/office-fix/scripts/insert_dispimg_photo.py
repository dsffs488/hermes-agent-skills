# -*- coding: utf-8 -*-
"""往 WPS DISPIMG 簿的指定单元格插一张新照片（zip 微创，绝不 load→save 整簿）。

适用：原簿**已有** xl/cellimages.xml 且 workbook.xml.rels 已注册 cellImage 关系（即 DISPIMG>0）。
原簿 DISPIMG==0 时不要用本脚本——新增 cellImage 在 WPS 里恒不显示，改走 oneCellAnchor 浮动图
或 WPS COM（判据见 references/DISPIMG-读写与提取.md §1）。

用法：
  python insert_dispimg_photo.py <book.xlsx> --sheet <名称或sheetN.xml> --cell T18 \
         --image photo.jpg [--apply]
  省略 --apply 为 dry-run，只打印计划。

保证：
  · 除 cellimages.xml / cellimages.xml.rels / 目标 sheet / 新增 media 外，其余 zip 成员逐字节不变（脚本自检）
  · 空带样式格原地整格替换（保留 s=），格内是文字/公式则拒绝覆盖
  · 显示尺寸按该行 ht 换算 EMU、保留宽高比、不超格高
  · EXIF 方向=1 → 原图字节直嵌不重编码；方向≠1 → 转正后 JPEG q92 重存（手机竖拍必需）
  · 写完自检：testzip + 条目集差=={新 media} + 未改成员字节一致 + 公式回读
"""
import sys, os, re, io, uuid, zipfile, argparse

REL_IMG = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/image"
BOX_W = 3_400_000          # 显示宽度上限 EMU（≈268pt）
BOX_H_FALLBACK = 3_500_000  # 读不到行高时的兜底高度（300pt 行高 = 3,810,000）


def resolve_sheet(z, sheet):
    if re.fullmatch(r"sheet\d+\.xml", sheet):
        return "xl/worksheets/" + sheet, None
    wb = z.read("xl/workbook.xml").decode("utf-8")
    rels = z.read("xl/_rels/workbook.xml.rels").decode("utf-8")
    rid2t = dict(re.findall(r'Id="([^"]+)"[^>]*Target="([^"]+)"', rels))
    for name, rid in re.findall(r'<sheet[^>]*name="([^"]*)"[^>]*r:id="([^"]+)"', wb):
        if sheet in name:
            t = rid2t[rid].lstrip("/").replace("xl/", "", 1) if rid2t[rid].startswith("xl/") else rid2t[rid].lstrip("/")
            return (t if t.startswith("xl/") else "xl/" + t), name
    raise SystemExit("!! 找不到名字含 %r 的 sheet" % sheet)


def row_height_emu(sx, row):
    m = re.search(r'<row r="%d"[^>]*\bht="([\d.]+)"' % row, sx)
    return int(float(m.group(1)) * 12700 * 0.92) if m else BOX_H_FALLBACK


def prep_image(path):
    """返回 (字节, (w,h))；方向正常时用原始字节，不重编码。"""
    from PIL import Image, ImageOps
    raw = open(path, "rb").read()
    im = Image.open(path)
    try:
        orient = im.getexif().get(274, 1) or 1
    except Exception:
        orient = 1
    if im.format in ("JPEG", "JPG") and orient == 1:
        return raw, im.size
    im = ImageOps.exif_transpose(im)
    if im.mode not in ("RGB", "L"):
        im = im.convert("RGB")
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=92, optimize=True)
    return buf.getvalue(), im.size


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("book")
    ap.add_argument("--sheet", required=True)
    ap.add_argument("--cell", required=True, help="如 T18")
    ap.add_argument("--image", required=True)
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    if not re.fullmatch(r"[A-Z]+\d+", a.cell.upper()):
        raise SystemExit("!! --cell 要写成 T18 这种形式")
    col, row = re.fullmatch(r"([A-Z]+)(\d+)", a.cell.upper()).groups()
    row = int(row)

    z = zipfile.ZipFile(a.book)
    names = z.namelist()
    infos = {i.filename: i for i in z.infolist()}
    # ---- 前置判据：DISPIMG 链必须已存在，否则本路线在 WPS 里恒不显示 ----
    for need in ("xl/cellimages.xml", "xl/_rels/cellimages.xml.rels", "[Content_Types].xml"):
        if need not in names:
            raise SystemExit("!! 缺 %s —— 原簿没有 DISPIMG 图片库，本路线不适用（改走 oneCellAnchor 或 WPS COM）" % need)
    wbrels = z.read("xl/_rels/workbook.xml.rels").decode("utf-8")
    if "cellImage" not in wbrels:
        raise SystemExit("!! workbook.xml.rels 未注册 cellImage 关系 —— 先按 references/DISPIMG-读写与提取.md §1 补这条，否则 WPS 只显示公式文本")

    part, sname = resolve_sheet(z, a.sheet)
    sx_src = z.read(part).decode("utf-8")
    ci = z.read("xl/cellimages.xml").decode("utf-8")
    cirl = z.read("xl/_rels/cellimages.xml.rels").decode("utf-8")

    # ---- 目标格现状（自闭合 vs 成对，禁跨格吞标签）----
    m = re.search(r'<c r="%s%d"((?:\s[^>]*?)?)(/>|>(.*?)</c>)' % (col, row), sx_src, re.S)
    if not m:
        print("!! %s%d 不存在（%s）；先确认行列号" % (col, row, part)); return 2
    attrs, tail, inner = m.group(1), m.group(2), m.group(3)
    if tail == "/>" or not (inner or "").strip():
        print("现状: 空格子（s=%s）→ 原地挂图" % (re.search(r's="(\d+)"', attrs) or ["", "?"])[1])
    elif "DISPIMG" in inner:
        print("现状: 已有图 %s → 将被替换（旧 cellImage 成孤儿，WPS 容忍）" % re.search(r"ID_([0-9A-F]{32})", inner).group(0))
    else:
        print("!! %s%d 内是文字/公式，不覆盖：%s" % (col, row, (inner or "")[:100]));
        print("   确需用照片顶掉文字，请人工确认后再改（或 --cell 换目标格）"); return 3

    # ---- 新 ID / media / rel / 尺寸 ----
    data, (pw, ph) = prep_image(a.image)
    cx, cy = _fit(pw, ph, BOX_W, row_height_emu(sx_src, row))
    new_id = "ID_" + uuid.uuid4().hex.upper()
    mnums = [int(x) for x in re.findall(r"xl/media/image(\d+)\.", " ".join(names))]
    idx = (max(mnums) + 1) if mnums else 1
    new_media = "xl/media/image%d.jpeg" % idx
    new_rid = "rId%d" % (max(int(x) for x in re.findall(r'Id="rId(\d+)"', cirl)) + 1)
    cn = [int(x) for x in re.findall(r'<xdr:cNvPr id="(\d+)"', ci)]
    new_cn = (max(cn) + 1) if cn else 1

    block = ('<etc:cellImage><xdr:pic><xdr:nvPicPr><xdr:cNvPr id="%d" name="%s" descr="%s"/>'
             '<xdr:cNvPicPr><a:picLocks noChangeAspect="1"/></xdr:cNvPicPr></xdr:nvPicPr>'
             '<xdr:blipFill><a:blip r:embed="%s"/><a:stretch><a:fillRect/></a:stretch></xdr:blipFill>'
             '<xdr:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="%d" cy="%d"/></a:xfrm>'
             '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></xdr:spPr></xdr:pic></etc:cellImage>'
             % (new_cn, new_id, new_id, new_rid, cx, cy))
    ci2 = ci.replace("</etc:cellImages>", block + "</etc:cellImages>")
    cirl2 = cirl.replace("</Relationships>",
                         '<Relationship Id="%s" Type="%s" Target="media/image%d.jpeg"/></Relationships>'
                         % (new_rid, REL_IMG, idx))
    attrs2 = re.sub(r'\s*t="[^"]*"', "", attrs)
    cell = ('<c r="%s%d"%s t="str"><f>_xlfn.DISPIMG(&quot;%s&quot;,1)</f>'
            '<v>=DISPIMG(&quot;%s&quot;,1)</v></c>' % (col, row, attrs2, new_id, new_id))
    sx2 = sx_src[:m.start()] + cell + sx_src[m.end():]

    print("目标: %s  格 %s%d  图 %dx%d → %dx%d EMU  media=%s  %.0fKB"
          % (sname or part, col, row, pw, ph, cx, cy, new_media, len(data) / 1024))
    if not a.apply:
        print("[dry-run] 未写入；加 --apply 生效"); return 0

    tmp = a.book + ".part"
    zin = zipfile.ZipFile(a.book)
    targets = {"xl/cellimages.xml": ci2, "xl/_rels/cellimages.xml.rels": cirl2, part: sx2}
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zo:
        for i in zin.infolist():
            if i.filename in targets:
                continue
            ni = zipfile.ZipInfo(i.filename, date_time=i.date_time)
            ni.compress_type, ni.external_attr = i.compress_type, i.external_attr
            ni.internal_attr, ni.create_system = i.internal_attr, i.create_system
            zo.writestr(ni, zin.read(i.filename))
        for nm, txt in targets.items():
            ni = zipfile.ZipInfo(nm, date_time=infos[nm].date_time)
            ni.compress_type = infos[nm].compress_type
            zo.writestr(ni, txt.encode("utf-8"))
        ni = zipfile.ZipInfo(new_media, date_time=infos["xl/cellimages.xml"].date_time)
        ni.compress_type = zipfile.ZIP_STORED   # 照片保持未压缩，WPS 存回不至于二次损
        zo.writestr(ni, data)

    # ---- 自检（zin 必须还开着，否则字节比对读不到源）----
    nz = zipfile.ZipFile(tmp)
    bad = []
    if nz.testzip() is not None:
        bad.append("zip 损坏")
    if set(nz.namelist()) - set(names) != {new_media}:
        bad.append("新增条目异常 %s" % (set(nz.namelist()) - set(names)))
    if set(names) - set(nz.namelist()):
        bad.append("条目丢失 %s" % (set(names) - set(nz.namelist())))
    for n in names:
        if n in targets:
            continue
        if nz.read(n) != zin.read(n):
            bad.append("成员被意外改动 %s" % n)
    if nz.read("xl/cellimages.xml").decode("utf-8").count("<etc:cellImage>") != ci.count("<etc:cellImage>") + 1:
        bad.append("cellImage 块数不对")
    if new_media not in nz.namelist():
        bad.append("新 media 未落盘")
    if new_id not in nz.read(part).decode("utf-8"):
        bad.append("格公式未更新")
    zin.close(); nz.close(); z.close()
    if bad:
        os.remove(tmp); print("!! 放弃写入:", "; ".join(bad[:5])); return 4
    os.replace(tmp, a.book)
    print("已写入 %s  %.1fMB" % (a.book, os.path.getsize(a.book) / 1048576))
    return 0


def _fit(w, h, box_w, box_h):
    r = min(box_w / w, box_h / h)
    return int(w * r), int(h * r)


if __name__ == "__main__":
    sys.exit(main())
