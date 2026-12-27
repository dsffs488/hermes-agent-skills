# -*- coding: utf-8 -*-
"""校验小说章节字数 CV(变异系数)。

用途：打散 AI 指纹整改后，确认章节字数长短错落（CV>=0.2），
而非全部卡在同一长度（CV<0.1 是 AI 流水线 Burstiness 铁证）。

用法: python check_chapter_cv.py <书目录>\正文 [--range 1-15] [--csv]
"""
import os, sys, re, statistics, csv
from docx import Document

BASE = sys.argv[1] if len(sys.argv) > 1 else "."
RANGE = None
if "--range" in sys.argv:
    RANGE = sys.argv[sys.argv.index("--range") + 1]
CSV_OUT = "--csv" in sys.argv

def ch_n(f):
    m = re.search(r"第(\d+)章", f)
    return int(m.group(1)) if m else None

def words(f):
    paras = [p.text.strip() for p in Document(os.path.join(BASE, f)).paragraphs if p.text.strip()]
    return sum(len(p) for p in paras)

lo, hi = None, None
if RANGE:
    lo, hi = map(int, RANGE.split("-"))

files = [f for f in os.listdir(BASE) if f.endswith(".docx") and ch_n(f)]
files.sort(key=ch_n)
rows = []
for f in files:
    n = ch_n(f)
    if lo is not None and not (lo <= n <= hi):
        continue
    w = words(f)
    rows.append((n, w, f))
if not rows:
    print("no chapters in range"); sys.exit(1)

vals = [w for _, w, _ in rows]
m = statistics.mean(vals)
cv = statistics.stdev(vals) / m if len(vals) > 1 else 0
print("chapters=%d  range=%d~%d  CV=%.3f (目标>=0.20)" % (len(vals), min(vals), max(vals), cv))
for n, w, f in rows:
    print("  ch%-3d %5d字" % (n, w))
if CSV_OUT:

    with open(os.path.join(BASE, "chapters_cv.csv"), "w", newline="", encoding="utf-8") as fh:
        cw = csv.writer(fh)
        cw.writerow(["ch", "words"])
        cw.writerows([(n, w) for n, w, _ in rows])
