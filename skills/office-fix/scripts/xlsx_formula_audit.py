# -*- coding: utf-8 -*-
"""xlsx 交付件体检 + 算式穷核（只读，绝不写目标文件）。

用法:
    python xlsx_formula_audit.py <book.xlsx> [--tol 0.01]

做三件事:
 1) 算式穷核 —— 所有「纯算术」公式（=1400*6.55 / =(65+82+53)*2*3.5）用白名单 eval 独立算一遍，
    与 workbook 缓存值（data_only=True）比对，超容差即 FAIL。
 2) 跨表引用核 —— =表名!A1 / =表名!$A$1 这类单值引用，取目标格值比对缓存值。
 3) 结构体检 —— 部件数、图片可解码、rels 断链、同目录 ~$ 锁文件。

为什么需要它: Excel/WPS 的缓存值可能陈旧（改了公式没重算），「公式看着对」≠「算出来对」；
而结算/报价件里算式错是最贵的错。给用户「核过了」之前必须有这份新鲜输出。

坑（本脚本已避开，自己写的时候别踩）:
  * zip 里存在 `xl/media/` 这类目录条目，按前缀 `xl/media` 统计图片会把目录算成坏图 → 只取
    `not n.endswith('/')` 的成员，并只认图片扩展名。
  * EMF/WMF PIL 解不了，按扩展名跳过，别记成损坏。
  * openpyxl data_only=True 只反映上次保存时的缓存；缓存为 None 时记 unverified，不判失败。
  * eval 必须白名单 + 空 builtins：单元格文本来自别人做的表，等同不可信输入。
"""
import sys, os, io, re, zipfile, posixpath
import xml.etree.ElementTree as ET

SAFE = re.compile(r'^[0-9+\-*/(). ]+$')
IMG_EXT = ('.png', '.jpg', '.jpeg', '.gif', '.bmp', '.tif', '.tiff')
SKIP_IMG = ('.emf', '.wmf')


def calc(expr):
    """白名单算术求值；含字母/函数/引用的返回 None。"""
    expr = expr.strip()
    if not SAFE.match(expr):
        return None
    try:
        return eval(expr, {'__builtins__': {}}, {})   # noqa: S307 - 白名单已限死字符集
    except Exception:
        return None


def ref_value(wbv, expr):
    """=表名!A1 取目标格的值；不是这种形态返回 None。"""
    m = re.fullmatch(r'([^!]+)!\$?([A-Z]+)\$?(\d+)', expr.strip())
    if not m:
        return None
    try:
        return wbv[m.group(1)][m.group(2) + m.group(3)].value
    except Exception:
        return None


def check_rels(z, names):
    """rels 里指向不存在部件的条目（断链）。"""
    nset = set(names)
    broken = []
    for n in names:
        if not n.endswith('.rels'):
            continue
        # _rels 文件自己所在目录的**上一级**才是被描述的部件目录
        d = posixpath.dirname(posixpath.dirname(n))
        try:
            root = ET.fromstring(z.read(n))
        except Exception:
            continue
        for rel in root:
            t = rel.get('Target') or ''
            if rel.get('TargetMode') == 'External' or t.startswith(('http://', 'https://', 'file:')):
                continue
            p = t.lstrip('/') if t.startswith('/') else posixpath.normpath(posixpath.join(d, t))
            if p not in nset:
                broken.append((n, t))
    return broken


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    path = sys.argv[1]
    tol = 0.01
    if '--tol' in sys.argv:
        tol = float(sys.argv[sys.argv.index('--tol') + 1])

    import openpyxl
    from PIL import Image

    wbf = openpyxl.load_workbook(path, data_only=False)
    wbv = openpyxl.load_workbook(path, data_only=True)

    fails, verified, unverified = [], 0, []
    for ws in wbf.worksheets:
        wsv = wbv[ws.title]
        for row in ws.iter_rows():
            for c in row:
                if not isinstance(c.value, str) or not c.value.startswith('='):
                    continue
                expr = c.value[1:].strip()
                cached = wsv[c.coordinate].value
                if not isinstance(cached, (int, float)):
                    if SAFE.match(expr) or '!' in expr:
                        unverified.append((ws.title, c.coordinate, c.value, 'no cached value'))
                    continue
                got = calc(expr)
                how = 'arith'
                if got is None and '!' in expr:
                    got = ref_value(wbv, expr)
                    how = 'xref'
                if not isinstance(got, (int, float)):
                    unverified.append((ws.title, c.coordinate, c.value, 'not evaluable'))
                    continue
                verified += 1
                if abs(float(got) - float(cached)) > tol:
                    fails.append((ws.title, c.coordinate, c.value, float(got), float(cached), how))

    z = zipfile.ZipFile(path)
    names = [n for n in z.namelist() if not n.endswith('/')]
    imgs = [n for n in names if n.lower().endswith(IMG_EXT)]
    bad_imgs = []
    for n in imgs:
        try:
            Image.open(io.BytesIO(z.read(n))).size
        except Exception as e:
            bad_imgs.append((n, str(e)[:60]))
    broken = check_rels(z, names)
    locks = [f for f in os.listdir(os.path.dirname(os.path.abspath(path)) or '.')
             if f.startswith('~$') and f.lower().endswith(('.xlsx', '.xlsm', '.xls'))]
    skipped_img = len([n for n in names if n.lower().endswith(SKIP_IMG)])

    print('== %s ==' % os.path.basename(path))
    print('大小 %d B | 部件 %d | 工作表 %d | 位图 %d（解不开 %d，EMF/WMF 跳过 %d）'
          % (os.path.getsize(path), len(names), len(wbf.sheetnames), len(imgs), len(bad_imgs), skipped_img))
    print('算式核验 %d 项，失败 %d 项，无法核验 %d 项（容差 %s）' % (verified, len(fails), len(unverified), tol))
    for f in fails:
        print('  FAIL %s!%s  %s  → 应 %.4f，缓存 %.4f (%s)' % f)
    for u in unverified[:20]:
        print('  SKIP %s!%s  %s  (%s)' % u)
    if len(unverified) > 20:
        print('  SKIP ... 另有 %d 项' % (len(unverified) - 20))
    for b in bad_imgs:
        print('  BADIMG %s  %s' % b)
    for b in broken:
        print('  BROKEN %s → %s' % b)
    print('断链 %d | 锁文件 %s' % (len(broken), locks if locks else '无'))

    ok = not fails and not bad_imgs and not broken
    print('RESULT:', 'OK' if ok else 'PROBLEM')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
