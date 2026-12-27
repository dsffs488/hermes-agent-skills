# -*- coding: utf-8 -*-
"""比两个 xlsx 的图片锚点与文字层，证明「只加不删」。

用法:
    python3 compare_xlsx_anchors.py <旧版.xlsx> <新版.xlsx> [sheet名关键字]

输出:
  - 每格 (列,行,锚点类型) 的图片数差异；任何一格变小即打印 LOST（=返工信号）
  - 文字层差异（<c r><t> 提取后比对）
  - 缺图（blip embed 找不到 media）计数
只依赖标准库。锚点同时识别 oneCellAnchor 与 twoCellAnchor：
WPS 里拖入/粘贴的图落盘是 twoCellAnchor，只认 oneCellAnchor 会误报「无丢失」。
"""
import sys, zipfile, re, posixpath, collections

ANCHOR_RE = r'<xdr:(oneCellAnchor|twoCellAnchor)\b.*?</xdr:\1>'


def norm(base, target):
    t = target.lstrip('/')
    return t if t.startswith('xl/') else posixpath.normpath(posixpath.join(base, t))


def sheets(z):
    """返回 [(sheet名, sheet part 路径)]"""
    wbx = z.read('xl/workbook.xml').decode('utf8')
    rels = z.read('xl/_rels/workbook.xml.rels').decode('utf8')
    rid2t = {}
    for tag in re.findall(r'<Relationship[^>]*>', rels):
        i = re.search(r'Id="([^"]+)"', tag)
        t = re.search(r'Target="([^"]+)"', tag)
        if i and t:
            rid2t[i.group(1)] = t.group(1)
    out = []
    for name, rid in re.findall(r'<sheet[^>]*name="([^"]+)"[^>]*r:id="(rId\d+)"', wbx):
        if rid in rid2t:
            out.append((name, norm('xl', rid2t[rid])))
    return out


def load(path, kw=None):
    z = zipfile.ZipFile(path)
    names = set(z.namelist())
    res = {}
    for name, part in sheets(z):
        if kw and kw not in name:
            continue
        sdir = posixpath.dirname(part)
        srels = posixpath.join(sdir, '_rels', posixpath.basename(part) + '.rels')
        anchors = collections.Counter()
        missing = 0
        raws = collections.defaultdict(list)
        if srels in names:
            srx = z.read(srels).decode('utf8')
            for dtarget in re.findall(r'Target="([^"]+)"', srx):
                dt = norm(sdir, dtarget)
                if not dt.endswith('.xml') or dt not in names:
                    continue
                dre = posixpath.join(posixpath.dirname(dt), '_rels', posixpath.basename(dt) + '.rels')
                rid2t = {}
                if dre in names:
                    for tag in re.findall(r'<Relationship[^>]*>', z.read(dre).decode('utf8')):
                        i = re.search(r'Id="([^"]+)"', tag)
                        t = re.search(r'Target="([^"]+)"', tag)
                        if i and t:
                            rid2t[i.group(1)] = norm(posixpath.dirname(dt), t.group(1))
                xml = z.read(dt).decode('utf8')
                for m in re.finditer(ANCHOR_RE, xml, re.S):
                    a, kind = m.group(0), m.group(1)
                    c = int(re.search(r'<xdr:from><xdr:col>(\d+)</xdr:col>', a).group(1))
                    r = int(re.search(r'<xdr:row>(\d+)</xdr:row>', a).group(1)) + 1
                    rid = re.search(r'r:embed="(rId\d+)"', a).group(1)
                    anchors[(c, r, kind)] += 1
                    raws[(c, r)].append(a)
                    if rid2t.get(rid) not in names:
                        missing += 1
        txt = {}
        if part in names:
            sx = z.read(part).decode('utf8')
            for m in re.finditer(r'<c r="([A-Z]+\d+)"[^>]*>(.*?)</c>', sx, re.S):
                t = re.search(r'<t[^>]*>(.*?)</t>', m.group(2), re.S)
                if t and t.group(1).strip():
                    txt[m.group(1)] = t.group(1).strip()
        res[name] = {'anchors': anchors, 'txt': txt, 'missing': missing, 'raws': raws}
    return res


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    old, new = sys.argv[1], sys.argv[2]
    kw = sys.argv[3] if len(sys.argv) > 3 else None
    A, B = load(old, kw), load(new, kw)
    CN = {i: chr(65 + i) for i in range(26)}
    bad = 0
    for sh in sorted(set(A) | set(B)):
        a, b = A.get(sh), B.get(sh)
        if not a or not b:
            print('[%s] 只在一侧存在' % sh)
            bad += 1
            continue
        cells = collections.Counter()
        for (c, r, _k), n in a['anchors'].items():
            cells[(c, r)] += n
        nb = collections.Counter()
        for (c, r, _k), n in b['anchors'].items():
            cells[(c, r)] += 0
            nb[(c, r)] += n
        lost = []
        for (c, r) in sorted(set(cells) | set(nb)):
            if nb[(c, r)] < cells[(c, r)]:
                lost.append((c, r, cells[(c, r)], nb[(c, r)]))
            elif nb[(c, r)] != cells[(c, r)]:
                print('  [%s] r%d%s  %d -> %d' % (sh, r, CN.get(c, c), cells[(c, r)], nb[(c, r)]))
        print('[%s] 锚点 %d -> %d  缺图 %d -> %d' % (sh, sum(cells.values()), sum(nb.values()), a['missing'], b['missing']))
        if lost:
            bad += 1
            for c, r, x, y in lost:
                print('  LOST r%d%s  %d -> %d' % (r, CN.get(c, c), x, y))
        dt = [k for k in set(a['txt']) | set(b['txt']) if a['txt'].get(k) != b['txt'].get(k)]
        print('  文字差异 %d 条' % len(dt))
        for k in sorted(dt)[:20]:
            print('    %s: %r -> %r' % (k, a['txt'].get(k), b['txt'].get(k)))
        if dt:
            bad += 1
        # 用户手插图逐字节守恒（twoCellAnchor 一律应在新版原样存在）
        keep = 0
        for (c, r), raws in a['raws'].items():
            for raw in raws:
                if '<xdr:twoCellAnchor' in raw:
                    if raw in b['raws'].get((c, r), []):
                        keep += 1
                    else:
                        bad += 1
                        print('  LOST 手插锚点未原样保留: r%d%s' % (r, CN.get(c, c)))
        if keep:
            print('  手插 twoCellAnchor 原样保留 %d 个' % keep)
    print('\n判定:', 'PASS（只加不删）' if bad == 0 else 'FAIL（见 LOST/差异）')
    return 0 if bad == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
