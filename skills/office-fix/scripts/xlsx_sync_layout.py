# -*- coding: utf-8 -*-
"""同批多本 xlsx：把模板簿里一张表的「版式」同步到其余各本（数据一格不动）。

只搬结构：<cols> / <dimension> / <mergeCells> / <sheetFormatPr> / 行高 ht / 行号整体位移。
绝不搬单元格的 s= 样式索引——各簿 styles.xml 的 cellXfs 编号常不同（WPS/Excel 各存一遍就差几个），
把模板的 s="10" 塞进目标簿会指到别的 xf，字体边框全错。
zip 微创：只回写目标那一张 sheetN.xml，ZipInfo 必须 copy.copy（见 office-fix「zip微创」档 6）。

用法（本机 openpyxl/fitz 在 py -3.13 上）：
  py -3.13 xlsx_sync_layout.py --template 1号.xlsx --sheet 工程结算造价确认书 \
      --targets 2号.xlsx 3号.xlsx --outdir _tmp/synced [--shift-from 16 --shift-by -1] [--apply]
  py -3.13 xlsx_sync_layout.py --check-pos a.pdf b.pdf --page 3

  --shift-from/--shift-by  目标表比模板多出的空行：>= N 的行整体位移 by 行（本批是 16 起 -1）
  不加 --apply＝dry-run，只打印模板结构摘要与每本的变更成员
  --check-pos  比两个 PDF 同一页 text block 的 (x0,y0) 序列，差 >1pt 报出来（版面一致性判据）
"""
import argparse
import copy
import hashlib
import os
import re
import shutil
import sys
import zipfile


def sheet_member(path, want):
    with zipfile.ZipFile(path) as z:
        wbx = z.read('xl/workbook.xml').decode('utf-8')
        rels = z.read('xl/_rels/workbook.xml.rels').decode('utf-8')
        rid2t = dict(re.findall(r'Id="([^"]+)"[^>]*Target="([^"]+)"', rels))
        for name, rid in re.findall(r'<sheet name="([^"]+)"[^>]*r:id="([^"]+)"', wbx):
            if name == want:
                t = rid2t[rid].lstrip('/')
                return t if t.startswith('xl/') else 'xl/' + t
    raise SystemExit('找不到工作表：%s' % want)


def tpl_parts(template, sheet):
    with zipfile.ZipFile(template) as z:
        x = z.read(sheet_member(template, sheet)).decode('utf-8')
    cols = re.search(r'<cols>.*?</cols>', x, re.S).group(0)
    merges = re.search(r'<mergeCells.*?</mergeCells>', x, re.S).group(0)
    dim = re.search(r'<dimension ref="[^"]+"/>', x).group(0)
    fmt = re.search(r'<sheetFormatPr[^>]*/>', x).group(0)
    heights = {}
    for m in re.finditer(r'<row r="(\d+)"([^>]*)>', x):
        ht = re.search(r'ht="([\d.]+)"', m.group(2))
        ch = re.search(r'customHeight="(\d)"', m.group(2))
        if ht:
            heights[int(m.group(1))] = (ht.group(1), ch.group(1) if ch else '1')
    return cols, merges, dim, fmt, heights


def set_attr(tag, name, value):
    if re.search(r'\s%s="[^"]*"' % name, tag):
        return re.sub(r'(\s%s)="[^"]*"' % name, r'\g<1>="%s"' % value, tag)
    return tag[:-1] + ' %s="%s">' % (name, value)


def shift_and_heights(block, heights, shift_from, shift_by):
    """先位移行号（<row r=> 与单元格 r= 两处），再套模板行高。"""
    def row_fix(m):
        r = int(m.group(1))
        body = m.group(2)
        if shift_by and r >= shift_from:
            r += shift_by
        tag = '<row r="%d"%s>' % (r, body)
        if r in heights:
            ht, ch = heights[r]
            tag = set_attr(tag, 'ht', ht)
            tag = set_attr(tag, 'customHeight', ch)
        return tag

    block = re.sub(r'<row r="(\d+)"([^>]*)>', row_fix, block)

    def cell_fix(m):
        n = int(m.group(2))
        return 'r="%s%d"' % (m.group(1), n + shift_by) if shift_by and n >= shift_from else m.group(0)

    block = re.sub(r'r="([A-Z]+)(\d+)"', cell_fix, block)
    nums = [int(n) for n in re.findall(r'<row r="(\d+)"', block)]
    if len(nums) != len(set(nums)):
        raise SystemExit('位移后行号重复：%s（调 --shift-from / --shift-by）' % nums)
    return block


def process(target, dst, parts, sheet, shift_from, shift_by):
    cols, merges, dim, fmt, heights = parts
    with zipfile.ZipFile(target) as z:
        member = sheet_member(target, sheet)
        xml = z.read(member).decode('utf-8')
        m = re.search(r'<sheetData>.*?</sheetData>', xml, re.S)
        new = xml[:m.start()] + shift_and_heights(m.group(0), heights, shift_from, shift_by) + xml[m.end():]
        new = re.sub(r'<cols>.*?</cols>', cols, new, flags=re.S)
        new = re.sub(r'<mergeCells.*?</mergeCells>', merges, new, flags=re.S)  # 必须在位移之后换
        new = re.sub(r'<dimension ref="[^"]+"/>', dim, new)
        new = re.sub(r'<sheetFormatPr[^>]*/>', fmt, new)
        changed = {member: new.encode('utf-8')}
        os.makedirs(os.path.dirname(dst) or '.', exist_ok=True)
        with zipfile.ZipFile(dst, 'w') as out:
            for info in z.infolist():
                out.writestr(copy.copy(info), changed.get(info.filename) or z.read(info.filename))
    with zipfile.ZipFile(dst) as z2, zipfile.ZipFile(target) as z0:
        assert z2.testzip() is None, 'zip 损坏'
        assert [(i.filename, i.compress_type) for i in z0.infolist()] == \
               [(i.filename, i.compress_type) for i in z2.infolist()], '成员集/压缩方式变了'
        diff = [n for n in z0.namelist()
                if hashlib.md5(z0.read(n)).hexdigest() != hashlib.md5(z2.read(n)).hexdigest()]
        assert diff == [member], ('变更成员异常', diff)
    return member


def check_pos(pdf_a, pdf_b, page):
    import fitz
    da, db = fitz.open(pdf_a), fitz.open(pdf_b)
    sa = [(round(b[0], 1), round(b[1], 1)) for b in da[page - 1].get_text('blocks')]
    sb = [(round(b[0], 1), round(b[1], 1)) for b in db[page - 1].get_text('blocks')]
    if len(sa) != len(sb):
        print('块数不同：%d vs %d（文本内容不同也会这样，先确认是同一张表）' % (len(sa), len(sb)))
    worst = max([max(abs(x[0] - y[0]), abs(x[1] - y[1])) for x, y in zip(sa, sb)] or [0])
    print('%s 第%d页 最大位置差 %.2fpt %s' % (os.path.basename(pdf_b), page, worst,
                                         'ok' if worst <= 1 else '★版面不一致，查 defaultRowHeight/行高'))
    return worst


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--template')
    ap.add_argument('--sheet', default='工程结算造价确认书')
    ap.add_argument('--targets', nargs='*', default=[])
    ap.add_argument('--outdir', default='_tmp/synced')
    ap.add_argument('--shift-from', type=int, default=0)
    ap.add_argument('--shift-by', type=int, default=0)
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--check-pos', nargs=2)
    ap.add_argument('--page', type=int, default=3)
    a = ap.parse_args()

    if a.check_pos:
        check_pos(a.check_pos[0], a.check_pos[1], a.page)
        return
    if not a.template or not a.targets:
        ap.error('需要 --template 与 --targets（或用 --check-pos 比两份 PDF）')

    parts = tpl_parts(a.template, a.sheet)
    print('模板 %s｜%s：merges=%d 行高=%d 行 %s' % (
        os.path.basename(a.template), a.sheet, parts[1].count('<mergeCell '), len(parts[4]), parts[3]))
    os.makedirs(a.outdir, exist_ok=True)
    for t in a.targets:
        dst = os.path.join(a.outdir, os.path.basename(t))
        if not a.apply:
            print('  [dry-run] %s -> %s' % (os.path.basename(t), dst))
            continue
        member = process(t, dst, parts, a.sheet, a.shift_from, a.shift_by)
        print('  %s 同步 -> %s（只改 %s）' % (os.path.basename(t), dst, member))
    if a.apply:
        print('回写源文件由调用方决定：先 cp 旧件到 _tmp 备份，再 shutil.copy2 覆盖，并在回复里报备份路径。')


if __name__ == '__main__':
    main()
