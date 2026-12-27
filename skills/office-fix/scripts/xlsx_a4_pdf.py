# -*- coding: utf-8 -*-
"""xlsx → A4 打印 PDF：页面设置 zip 微创 + LibreOffice 转换 + 逐页体检。

为什么不用 openpyxl 重存：含图簿 load→save 会丢嵌入图/样式/公式缓存。
本脚本只正则改 sheetN.xml 的 <pageSetup>/<sheetPr>/<headerFooter>/<mergeCell>，
其余成员原样回写（zipfile 的 ZipInfo 必须 copy.copy，见 office-fix「zip微创」档6）。

用法（本机 openpyxl/fitz 在 py -3.13 上）：
  py -3.13 xlsx_a4_pdf.py a.xlsx b.xlsx --outdir _tmp/print [--pdf] [--dry-run]
        [--footer "第 &P 页 / 共 &N 页"] [--no-footer 封面]
        [--fit 施工照片=1] [--widen 工程验收会签表=A2:B2>A2:F2]

  --footer     页脚居中文字，&P=本页号 &N=总页数；默认「第 &P 页 / 共 &N 页」
  --no-footer  这些工作表不加页脚（通常是 封面）
  --fit        SHEET=N → 该表 fitToHeight=N；N=1 才真能消孤行（N=2 只是上界）
  --widen      SHEET=旧ref>新ref → 合并区加宽，修被合并格边界硬切的抬头/长串
  --pdf        改完顺手调 LibreOffice 转 PDF 并逐页体检
"""
import argparse
import copy
import hashlib
import os
import re
import subprocess
import sys
import zipfile

LO = r"C:\Program Files\LibreOffice\program\soffice.exe"
A4 = "9"


def sheet_members(z):
    """表名 → xl/worksheets/sheetN.xml"""
    wbx = z.read('xl/workbook.xml').decode('utf-8')
    rels = z.read('xl/_rels/workbook.xml.rels').decode('utf-8')
    rid2t = dict(re.findall(r'Id="([^"]+)"[^>]*Target="([^"]+)"', rels))
    m = {}
    for name, rid in re.findall(r'<sheet name="([^"]+)"[^>]*r:id="([^"]+)"', wbx):
        t = rid2t[rid].lstrip('/')
        m[name] = t if t.startswith('xl/') else 'xl/' + t
    return m


def esc(s):
    return s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def ensure_fit_to_page(xml):
    if 'fitToPage="1"' in xml:
        return xml
    m = re.search(r'<pageSetUpPr[^>]*/>', xml)
    if m:
        t = m.group(0)
        new = (t[:-2] + ' fitToPage="1"/>') if 'fitToPage' not in t else re.sub(r'fitToPage="[^"]*"', 'fitToPage="1"', t)
        return xml.replace(t, new, 1)
    m = re.search(r'<sheetPr[^>]*/>', xml)
    if m:
        t = m.group(0)
        return xml.replace(t, t[:-2] + '><pageSetUpPr fitToPage="1"/></sheetPr>', 1)
    if '</sheetPr>' in xml:
        return xml.replace('</sheetPr>', '<pageSetUpPr fitToPage="1"/></sheetPr>', 1)
    m = re.search(r'<worksheet[^>]*>', xml)
    if m:
        return xml.replace(m.group(0), m.group(0) + '<sheetPr><pageSetUpPr fitToPage="1"/></sheetPr>', 1)
    return xml


def fix_pagesetup(xml, fit_height=None):
    def fix(m):
        tag = m.group(0)
        want = [('paperSize', A4), ('orientation', 'portrait'), ('fitToWidth', '1')]
        if fit_height is not None:
            want.append(('fitToHeight', str(fit_height)))
        for k, v in want:
            if re.search(r'\b%s="[^"]*"' % k, tag):
                tag = re.sub(r'\b%s="[^"]*"' % k, '%s="%s"' % (k, v), tag)
            else:
                tag = tag[:-2] + ' %s="%s"/>' % (k, v)
        return tag
    if re.search(r'<pageSetup[^>]*/>', xml):
        return re.sub(r'<pageSetup[^>]*/>', fix, xml)
    add = '<pageSetup paperSize="%s" orientation="portrait" fitToWidth="1" fitToHeight="%s"/>' % (
        A4, 0 if fit_height is None else fit_height)
    if '<pageMargins' in xml:
        return re.sub(r'(<pageMargins[^>]*/>)', lambda m: m.group(1) + add, xml, count=1)
    return xml.replace('</worksheet>', add + '</worksheet>')


def set_footer(xml, text):
    payload = '<headerFooter><oddFooter>&amp;C%s</oddFooter></headerFooter>' % esc(text)
    if '<headerFooter/>' in xml:
        return xml.replace('<headerFooter/>', payload, 1)
    if '<headerFooter' in xml:
        return re.sub(r'<headerFooter[^>]*/>|<headerFooter[^>]*>.*?</headerFooter>', payload, xml, count=1, flags=re.S)
    return xml.replace('</worksheet>', payload + '</worksheet>')


def process(src, dst, footer, no_footer, fits, widens, dry=False):
    with zipfile.ZipFile(src) as z:
        smap = sheet_members(z)
        changed = {}
        for sheet, member in smap.items():
            xml = z.read(member).decode('utf-8')
            orig = xml
            xml = ensure_fit_to_page(xml)
            xml = fix_pagesetup(xml, fits.get(sheet))
            w = widens.get(sheet)
            if w:
                old_ref, new_ref = w
                xml = xml.replace('<mergeCell ref="%s"/>' % old_ref, '<mergeCell ref="%s"/>' % new_ref)
            if footer and sheet not in no_footer:
                xml = set_footer(xml, footer)
            if xml != orig:
                changed[member] = xml.encode('utf-8')
        print('%-52s 变更 %d 张表: %s' % (os.path.basename(src), len(changed), sorted(changed)))
        if dry:
            return []
        with zipfile.ZipFile(dst, 'w') as out:
            for info in z.infolist():
                data = changed.get(info.filename) or z.read(info.filename)
                out.writestr(copy.copy(info), data)  # 必须 copy：writestr 会改写传入的 ZipInfo
        with zipfile.ZipFile(dst) as z2:
            assert z2.testzip() is None, 'zip 损坏'
            a = [(i.filename, i.compress_type) for i in z.infolist()]
            b = [(i.filename, i.compress_type) for i in z2.infolist()]
            assert a == b, '成员集/压缩方式变了'
            diff = [n for n in z.namelist()
                    if hashlib.md5(z.read(n)).hexdigest() != hashlib.md5(z2.read(n)).hexdigest()]
            assert set(diff) == set(changed), ('意外变更成员', diff)
            assert not [n for n in diff if n.startswith('xl/media/')], '图片被改'
        return sorted(changed)


def to_pdf(folder, outdir):
    os.makedirs(outdir, exist_ok=True)
    files = [f for f in os.listdir(folder) if f.lower().endswith('.xlsx') and not f.startswith('~$')]
    subprocess.run([LO, '--headless', '--norestore', '--convert-to', 'pdf:calc_pdf_Export',
                    '--outdir', outdir] + files, cwd=folder, capture_output=True)
    return [os.path.join(outdir, os.path.splitext(f)[0] + '.pdf') for f in files]


def report(pdf):
    try:
        import fitz
    except ImportError:
        data = open(pdf, 'rb').read()
        print('  [无 fitz] 页数≈%d' % (data.count(b'/Type /Page') - data.count(b'/Type /Pages')))
        return
    d = fitz.open(pdf)
    print('  %s  页数=%d' % (os.path.basename(pdf), d.page_count))
    for i, p in enumerate(d):
        blocks = p.get_text('blocks')
        imgs = [im for im in p.get_image_info() if im['bbox'][2] - im['bbox'][0] > 20]
        bottom = max([b[3] for b in blocks] + [im['bbox'][3] for im in imgs] + [0])
        over = [b for b in blocks if b[2] > p.rect.width - 8 or b[3] > p.rect.height - 8 or b[0] < 8]
        flag = []
        if abs(p.rect.width - 595) > 2 or abs(p.rect.height - 842) > 2:
            flag.append('非A4 %.0fx%.0fmm' % (p.rect.width / 72 * 25.4, p.rect.height / 72 * 25.4))
        if over:
            flag.append('越界%d块' % len(over))
        if bottom < p.rect.height * 0.45 and len(imgs) <= 2:
            flag.append('疑似孤页')
        print('    p%-2d 图块=%-2d 内容底=%.0f/%.0f %s' % (i + 1, len(imgs), bottom, p.rect.height, ' '.join(flag) or 'ok'))
    d.close()


def parse_kv(items, two=False):
    out = {}
    for it in items or []:
        sheet, val = it.split('=', 1)
        out[sheet] = tuple(val.split('>')) if two else int(val)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('files', nargs='+')
    ap.add_argument('--outdir', required=True)
    ap.add_argument('--footer', default='第 &P 页 / 共 &N 页')
    ap.add_argument('--no-footer', nargs='*', default=['封面'])
    ap.add_argument('--fit', nargs='*', default=[])
    ap.add_argument('--widen', nargs='*', default=[])
    ap.add_argument('--pdf', action='store_true')
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    os.makedirs(a.outdir, exist_ok=True)
    fits, widens = parse_kv(a.fit), parse_kv(a.widen, two=True)
    outs = []
    for f in a.files:
        dst = os.path.join(a.outdir, os.path.basename(f))
        process(f, dst, a.footer, set(a.no_footer), fits, widens, dry=a.dry_run)
        outs.append(dst)
    if a.pdf and not a.dry_run:
        pdfs = to_pdf(a.outdir, os.path.join(a.outdir, 'pdf'))
        for p in pdfs:
            if os.path.exists(p):
                report(p)


if __name__ == '__main__':
    main()
