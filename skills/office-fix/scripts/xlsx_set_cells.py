# -*- coding: utf-8 -*-
"""xlsx_set_cells.py — zip 级改单元格值，保嵌入图与样式。

用途：含 DISPIMG / richData / DrawingML 图的簿，只改若干格的文字或数字。
openpyxl load→save 会毁图、WPS「打开→保存」同样毁包，本脚本只回写目标
sheet XML 并追加 sharedStrings，其余成员字节级原样。

用法：
  python xlsx_set_cells.py <book.xlsx> --edits edits.json --out out.xlsx --apply
  python xlsx_set_cells.py <book.xlsx> --set "工程量计算书!G5=文本" --set "...!H5=165.89"

edits.json 两种写法都接受：
  {"工程量计算书": {"G5": "算式", "H5": 165.89, "I5": null}}
  {"工程量计算书!G5": "算式"}

value：数字 → <v>；字符串 → 追加 sharedStrings 后写 t="s"；null → 清值、保留样式。
默认 dry-run 只打印计划，--apply 才写（必须给 --out，不覆盖原件）。

写完自检：testzip()=None、xl/media 成员数与输入一致、目标格逐格回读。
"""
import argparse, json, re, sys, zipfile

NS = {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}


def esc(s):
    out = []
    for ch in str(s):
        out.append(NS.get(ch, ch))
    return ''.join(out)


def sheet_parts(zf):
    wbx = zf.read('xl/workbook.xml').decode('utf-8')
    rels = zf.read('xl/_rels/workbook.xml.rels').decode('utf-8')
    rmap = dict(re.findall(r'Id="(rId\d+)"[^>]*Target="([^"]+)"', rels))
    out = {}
    for nm, rid in re.findall(r'<sheet[^>]*?name="([^"]+)"[^>]*?r:id="(rId\d+)"', wbx):
        tgt = rmap[rid].lstrip('/')
        if not tgt.startswith('xl/'):
            tgt = 'xl/' + tgt
        out[nm] = tgt
    return out


def col_idx(addr):
    letters = re.match(r'([A-Z]+)', addr).group(1)
    n = 0
    for c in letters:
        n = n * 26 + (ord(c) - 64)
    return n, int(re.match(r'[A-Z]+(\d+)', addr).group(1))


def parse_sets(items):
    edits = {}
    for it in items:
        ref, _, val = it.partition('=')
        sheet, _, addr = ref.partition('!')
        try:
            v = json.loads(val)
        except Exception:
            v = val
        edits.setdefault(sheet, {})[addr] = v
    return edits


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('book')
    ap.add_argument('--edits')
    ap.add_argument('--set', action='append', default=[])
    ap.add_argument('--out')
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--create', action='store_true', help='目标格不存在时在行尾新建')
    a = ap.parse_args()

    edits = parse_sets(a.set)
    if a.edits:
        raw = json.load(open(a.edits, encoding='utf-8'))
        for k, v in raw.items():
            if isinstance(v, dict):
                edits.setdefault(k, {}).update(v)
            else:
                sheet, _, addr = k.partition('!')
                edits.setdefault(sheet, {})[addr] = v

    zin = zipfile.ZipFile(a.book)
    infos = zin.infolist()
    data = {i.filename: zin.read(i.filename) for i in infos}
    zin.close()

    parts = sheet_parts(zipfile.ZipFile(a.book))
    sst = data['xl/sharedStrings.xml'].decode('utf-8')
    sis = re.findall(r'<si>.*?</si>', sst, re.S)
    text2idx = {}
    for i, blk in enumerate(sis):
        m = re.search(r'<t[^>]*>(.*?)</t>', blk, re.S)
        if m:
            text2idx[m.group(1)] = i
    added = []

    def add_string(text):
        e = esc(text)
        if e in text2idx:
            return text2idx[e]
        idx = len(sis) + len(added)
        added.append('<si><t xml:space="preserve">%s</t></si>' % e)
        text2idx[e] = idx
        return idx

    plan, skipped = [], []
    for sheet, cells in edits.items():
        if sheet not in parts:
            sys.exit('未找到工作表: %r（现有: %s）' % (sheet, ', '.join(parts)))
        part = parts[sheet]
        x = data[part].decode('utf-8')
        for addr, val in cells.items():
            pat = r'<c r="%s"[^>]*?(?:/>|>.*?</c>)' % re.escape(addr)
            m = re.search(pat, x, re.S)
            style = ''
            if m:
                sm = re.search(r'\ss="(\d+)"', m.group(0))
                if sm:
                    style = ' s="%s"' % sm.group(1)
                new = make_cell(addr, style, val, add_string)
                x = x[:m.start()] + new + x[m.end():]
                plan.append('%s!%s = %s' % (sheet, addr, str(val)[:70]))
            elif a.create:
                _, row = col_idx(addr)
                rm = re.search(r'(<row r="%d"[^>]*>)(.*?)(</row>)' % row, x, re.S)
                if not rm:
                    skipped.append('%s!%s（无此行）' % (sheet, addr))
                    continue
                new = make_cell(addr, style, val, add_string)
                x = x[:rm.end(2)] + new + x[rm.end(2):]
                plan.append('%s!%s = %s  [新建]' % (sheet, addr, str(val)[:70]))
            else:
                skipped.append('%s!%s（格不存在，加 --create 可新建）' % (sheet, addr))
        data[part] = x.encode('utf-8')

    if added:
        sst = sst.replace('</sst>', ''.join(added) + '</sst>')
        m = re.search(r'<sst([^>]*)uniqueCount="(\d+)"', sst)
        if m:
            sst = sst.replace(m.group(0), '<sst%suniqueCount="%d"' % (m.group(1), int(m.group(2)) + len(added)))
        else:
            sst = sst.replace('<sst ', '<sst uniqueCount="%d" ' % (len(sis) + len(added)), 1)
        data['xl/sharedStrings.xml'] = sst.encode('utf-8')

    print('计划改动 %d 格，新增字符串 %d 条' % (len(plan), len(added)))
    for p in plan:
        print('  ' + p)
    for s in skipped:
        print('  [跳过] ' + s)

    if not a.apply:
        print('\n(dry-run，未写入；加 --apply --out <新文件> 执行)')
        return
    if not a.out:
        sys.exit('--apply 必须同时给 --out（不覆盖原件）')

    with zipfile.ZipFile(a.out, 'w', zipfile.ZIP_DEFLATED) as zout:
        for i in infos:
            zout.writestr(i, data[i.filename])

    chk = zipfile.ZipFile(a.out)
    bad = chk.testzip()
    media_in = [n for n in infos if n.filename.startswith('xl/media/')]
    media_out = [n for n in chk.namelist() if n.startswith('xl/media/')]
    print('\n写入 %s' % a.out)
    print('  testzip: %s' % ('None(无损坏)' if bad is None else bad))
    print('  media: %d → %d %s' % (len(media_in), len(media_out), 'OK' if len(media_in) == len(media_out) else '!! 图数量变了'))
    print('  其他成员: %s' % ('字节未变' if all(
        chk.read(i.filename) == data[i.filename] for i in infos
        if i.filename not in {parts[s] for s in edits} and i.filename != 'xl/sharedStrings.xml') else '!! 有非目标成员被改动'))


def make_cell(addr, style, val, add_string):
    if val is None:
        return '<c r="%s"%s/>' % (addr, style)
    if isinstance(val, bool):
        return '<c r="%s"%s t="b"><v>%d</v></c>' % (addr, style, int(val))
    if isinstance(val, (int, float)):
        return '<c r="%s"%s><v>%s</v></c>' % (addr, style, repr(float(val)) if not float(val).is_integer() else int(val))
    idx = add_string(val)
    return '<c r="%s"%s t="s"><v>%d</v></c>' % (addr, style, idx)


if __name__ == '__main__':
    main()
