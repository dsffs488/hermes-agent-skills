# -*- coding: utf-8 -*-
"""从 WPS 工作簿反向导出 DISPIMG 单元格嵌入图片。

用法:
    PYTHONPATH= python3 extract_dispimg.py <book.xlsx> <outdir>

产出:
    <outdir>/<行标签>_<序号>.<ext>   逐格命名的图片
    <outdir>/_提取清单.md             日期/位置/阶段/序号/原 media 名/像素 + 重复组

链路: sheet 的 _xlfn.DISPIMG("ID_xxx",1) -> cellimages.xml 同块 cNvPr name
      -> a:blip r:embed=rIdN -> cellimages.xml.rels -> xl/media/imageN.*
三段必须按同一 cellImage 块内配对; 跨块整文件正则抓 name/embed 会配错。
"""
import hashlib
import html
import os
import re
import shutil
import sys
import tempfile
import zipfile

ILLEGAL = '\\/:*?"<>|'


def safe(name):
    """行标签要拼进文件名，剔掉 Windows 非法字符。"""
    return "".join("-" if ch in ILLEGAL else ch for ch in name).strip()


def col_to_num(col):
    n = 0
    for ch in col:
        n = n * 26 + (ord(ch) - 64)
    return n


def main(book, outdir):
    tmp = tempfile.mkdtemp(prefix="dispimg_")
    with zipfile.ZipFile(book) as z:
        z.extractall(tmp)
    xl = os.path.join(tmp, "xl")

    ci_path = os.path.join(xl, "cellimages.xml")
    if not os.path.exists(ci_path):
        print("[!] 没有 xl/cellimages.xml —— 这个簿里没有 WPS 单元格贴图")
        return 2
    ci = open(ci_path, encoding="utf-8").read()
    rels_path = os.path.join(xl, "_rels", "cellimages.xml.rels")
    rels = dict(
        re.findall(
            r'Id="(rId\d+)"[^>]*Target="media/([^"]+)"',
            open(rels_path, encoding="utf-8").read(),
        )
    )
    id2img = {}
    for block in re.finditer(r"<etc:cellImage>.*?</etc:cellImage>", ci, re.S):
        b = block.group(0)
        name = re.search(r'name="(ID_[0-9A-Fa-f]+)"', b)
        embed = re.search(r'r:embed="(rId\d+)"', b)
        if not name or not embed:
            continue
        media = rels.get(embed.group(1))
        if media:
            id2img[name.group(1)] = media

    wb = open(os.path.join(xl, "workbook.xml"), encoding="utf-8").read()
    wb_rels = dict(
        re.findall(
            r'Id="(rId\d+)"[^>]*Target="([^"]+)"',
            open(os.path.join(xl, "_rels", "workbook.xml.rels"), encoding="utf-8").read(),
        )
    )
    sheets = re.findall(r'<sheet name="([^"]*)"[^>]*r:id="(rId\d+)"', wb)

    os.makedirs(outdir, exist_ok=True)
    recs = []
    for sname, rid in sheets:
        target = wb_rels.get(rid)
        if not target:
            continue
        sp = os.path.join(xl, target.lstrip("/").replace("xl/", "", 1))
        if not os.path.exists(sp):
            continue
        s = open(sp, encoding="utf-8").read()
        ss_path = os.path.join(xl, "sharedStrings.xml")
        sis = []
        if os.path.exists(ss_path):
            ss = open(ss_path, encoding="utf-8").read()
            sis = [
                html.unescape(re.sub(r"<[^>]+>", "", x))
                for x in re.findall(r"<si>(.*?)</si>", ss, re.S)
            ]
        for rm in re.finditer(r'<row[^>]*r="(\d+)"[^>]*>(.*?)</row>', s, re.S):
            rn = int(rm.group(1))
            cells = {}
            for cm in re.finditer(r'<c r="([A-Z]+)\d+"([^>]*)>(.*?)</c>', rm.group(2), re.S):
                col, attrs, body = cm.group(1), cm.group(2), cm.group(3)
                v = re.search(r"<v>(.*?)</v>", body)
                val = v.group(1) if v else ""
                if 't="s"' in attrs and val != "":
                    val = sis[int(val)]
                f = re.search(r"<f>(.*?)</f>", body)
                if f:
                    val = html.unescape(f.group(1))
                if val:
                    cells[col] = val
            img_cols = [c for c, v in cells.items() if "DISPIMG" in v]
            if not img_cols:
                continue
            labels = [
                safe(cells[c]).replace(".", "")
                for c in sorted((c for c in cells if c not in img_cols), key=col_to_num)
            ]
            prefix = "_".join(x for x in labels if x) or f"{sname}_r{rn}"
            idx = 0
            for c in sorted(img_cols, key=col_to_num):
                m = re.search(r"ID_([0-9A-Fa-f]+)", cells[c])
                media = id2img.get("ID_" + m.group(1)) if m else None
                if not media:
                    continue
                idx += 1
                src = os.path.join(xl, "media", media)
                if not os.path.exists(src):
                    continue
                ext = os.path.splitext(media)[1]
                dst = os.path.join(outdir, f"{prefix}_{idx:02d}{ext}")
                shutil.copy2(src, dst)
                recs.append(
                    {
                        "sheet": sname,
                        "row": rn,
                        "labels": labels,
                        "idx": idx,
                        "media": media,
                        "file": os.path.basename(dst),
                        "md5": hashlib.md5(open(src, "rb").read()).hexdigest(),
                        "size": os.path.getsize(dst),
                    }
                )

    from collections import defaultdict

    groups = defaultdict(list)
    for r in recs:
        groups[r["md5"]].append(r["file"])

    lines = [
        "# DISPIMG 提取清单",
        "",
        f"来源: `{os.path.abspath(book)}`",
        f"引用单元格: **{len(recs)}** 处 / 唯一图片: **{len(groups)}** 张",
        "",
        "| sheet | 行 | 标签 | 序号 | 原 media | 文件 | 像素 |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in recs:
        wh = ""
        try:
            from PIL import Image

            wh = "x".join(str(x) for x in Image.open(os.path.join(outdir, r["file"])).size)
        except Exception:
            pass
        lines.append(
            f"| {r['sheet']} | {r['row']} | {' / '.join(r['labels'])} | {r['idx']:02d} "
            f"| {r['media']} | `{r['file']}` | {wh} |"
        )
    dup = {k: v for k, v in groups.items() if len(v) > 1}
    if dup:
        lines += ["", "## 重复引用（同一物理图片被多个单元格引用，非损坏）", ""]
        for k, v in dup.items():
            lines.append(f"- md5 {k[:8]}: " + " / ".join(f"`{x}`" for x in v))
        lines += ["", "> 这些位置需用户确认是漏传还是有意复用。"]
    open(os.path.join(outdir, "_提取清单.md"), "w", encoding="utf-8").write("\n".join(lines))

    print(f"引用 {len(recs)} 处 / 唯一 {len(groups)} 张 -> {os.path.abspath(outdir)}")
    if dup:
        print(f"重复引用组: {len(dup)}")
        for k, v in dup.items():
            print("  " + " | ".join(v))
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(1)
    sys.exit(main(sys.argv[1], sys.argv[2]))
