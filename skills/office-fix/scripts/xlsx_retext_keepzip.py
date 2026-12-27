# -*- coding: utf-8 -*-
"""只改 xlsx 里 sharedStrings.xml 的文本；其余成员字节与压缩方式全保原样。

为什么要有这个脚本：手写 `zip.writestr(name, data)` 逐成员重建整簿，会把原本
ZIP_STORED 的大 JPEG 按 ZIP_DEFLATED 重压一遍——testzip 通过、成员数不变、
media 解压字节全等，唯独文件体积跳变（实测 23.8MB -> 23.65MB），「只动了文字」
在磁盘上没有证据。本脚本按原 ZipInfo 回写，compress_type / date_time 全保留。

用法:
    python xlsx_retext_keepzip.py 簿.xlsx --pairs pairs.json                 # dry-run
    python xlsx_retext_keepzip.py 簿.xlsx --pairs pairs.json --apply         # 原地写
    python xlsx_retext_keepzip.py 簿.xlsx --pairs pairs.json --apply --out 出件.xlsx

pairs.json:
    [{"old": "95.85*8.2", "new": "(76+10+9.85)*8.2", "expect": 1},
     {"old": "95.75*2+4.15*2", "new": "(76+10+9.85-0.1)*2+4.15*2"}]

expect 缺省 1；任何一对命中数不符即整体中止、不写盘（防静默漏改）。

退出码: 0 = 全部命中且写出成功；1 = 命中数不符/结构自检失败（未写盘）。
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import time
import zipfile

SST = 'xl/sharedStrings.xml'
T_TAG = r'<t(?:\s[^>]*)?>%s</t>'


def md5(b):
    return hashlib.md5(b).hexdigest()


def load_pairs(path):
    with open(path, encoding='utf-8') as f:
        raw = json.load(f)
    out = []
    for i, p in enumerate(raw):
        old, new = p.get('old'), p.get('new')
        if not old or new is None:
            sys.exit(f'[ABORT] pairs[{i}] 缺 old/new')
        if old == new:
            sys.exit(f'[ABORT] pairs[{i}] old 与 new 相同')
        out.append((old, new, int(p.get('expect', 1))))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('book')
    ap.add_argument('--pairs', required=True)
    ap.add_argument('--out')
    ap.add_argument('--apply', action='store_true', help='真正写盘（默认 dry-run）')
    a = ap.parse_args()

    src_path = os.path.abspath(a.book)
    out_path = os.path.abspath(a.out) if a.out else src_path
    pairs = load_pairs(a.pairs)

    with zipfile.ZipFile(src_path) as z:
        names = z.namelist()
        if SST not in names:
            sys.exit('[ABORT] 无 xl/sharedStrings.xml（该簿用 inlineStr，改文本要直接改 sheet XML）')
        sst = z.read(SST).decode('utf-8')
        before_meta = [(n, i.compress_type) for n, i in ((x.filename, x) for x in z.infolist())]
        before_md5 = {n: md5(z.read(n)) for n in names}

    new_sst = sst
    report = []
    bad = 0
    for old, new, expect in pairs:
        pat = re.compile(T_TAG % re.escape(old))
        hits = len(pat.findall(new_sst))
        ok = (hits == expect)
        report.append((old, new, hits, expect, ok))
        if not ok:
            bad += 1
        else:
            new_sst = pat.sub(lambda m, o=old, nw=new: m.group(0).replace(o, nw, 1), new_sst)

    print(f'== {os.path.basename(src_path)}  成员 {len(names)} 个')
    for old, new, hits, expect, ok in report:
        print(f'  [{"OK" if ok else "!!"}] 命中 {hits}/{expect}  {old[:60]}  ->  {new[:60]}')

    if bad:
        print(f'\n[ABORT] {bad} 对命中数不符，未写盘。先 dump 该串的实际上下文再改 pairs。')
        return 1
    if not a.apply:
        print('\n[dry-run] 全部命中；加 --apply 写盘。')
        return 0

    tmp = out_path + f'.tmp{int(time.time())}'
    with zipfile.ZipFile(src_path) as src, zipfile.ZipFile(tmp, 'w') as out:
        for info in src.infolist():
            if info.filename == SST:
                out.writestr(info, new_sst.encode('utf-8'))
            else:
                out.writestr(info, src.read(info.filename))   # 传 ZipInfo：压缩方式/时间全保留

    # 结构自检：成员数 / 压缩方式逐条一致 / 仅 sharedStrings 内容变
    with zipfile.ZipFile(tmp) as t:
        if t.testzip() is not None:
            os.remove(tmp)
            sys.exit('[ABORT] testzip 损坏，未替换原文件')
        t_names = t.namelist()
        t_meta = [(x.filename, x.compress_type) for x in t.infolist()]
        if t_names != names:
            os.remove(tmp)
            sys.exit(f'[ABORT] 成员集合变了 {len(names)} -> {len(t_names)}')
        if t_meta != before_meta:
            os.remove(tmp)
            sys.exit('[ABORT] 压缩方式/顺序被改——没有沿用原 ZipInfo')
        changed = [n for n in t_names if md5(t.read(n)) != before_md5[n]]
        media_all = sum(1 for n in t_names if n.startswith('xl/media/'))
        media_same = sum(1 for n in t_names if n.startswith('xl/media/') and md5(t.read(n)) == before_md5[n])

    if changed != [SST]:
        os.remove(tmp)
        sys.exit(f'[ABORT] 变化成员应只有 {SST}，实际 {changed}')

    size_b, size_a = os.path.getsize(src_path), os.path.getsize(tmp)
    var = abs(size_a - size_b) / max(size_b, 1)
    # 体积不是正确性判据。上面四道硬闸（testzip / 成员集合 / 压缩方式逐条一致 /
    # 变化成员仅 SST / media 字节全等）已经证明内容无损；重压缩只改压缩率。
    # 实测 78MB、100 张图的大簿单改 SST 也会 -2.66%，卡 1% 会误杀正常结果。
    # 只在 >20% 时拦——那种幅度更可能是成员被吞。
    if var > 0.20:
        os.remove(tmp)
        sys.exit(f'[ABORT] 体积异常跳变 {size_b} -> {size_a} ({var:.1%})，查是否吞了成员')
    if var > 0.01:
        print(f'  [WARN] 体积 {size_b} -> {size_a} ({var:+.2%})，属重压缩率差异，内容已由上面的硬闸证明无损')

    if out_path != src_path and os.path.exists(out_path):
        bak = out_path + '.bak'
        shutil.move(out_path, bak)
        print(f'  旧出件已改名 {os.path.basename(bak)}')
    shutil.move(tmp, out_path)

    print(f'\n== 写出 {out_path}')
    print(f'  变化成员 {changed}   未变 {len(t_names) - len(changed)}/{len(t_names)}')
    print(f'  media {media_same}/{media_all} 字节全等')
    print(f'  体积 {size_b} -> {size_a} ({var:+.2%})   压缩方式逐条一致')
    return 0


if __name__ == '__main__':
    sys.exit(main())
