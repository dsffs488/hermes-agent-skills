# -*- coding: utf-8 -*-
"""存稿章名查重（发布前必做，防番茄 -3011 重复标题）。

用法:
  py chapter_title_dedup.py <章节目录> [--published N] [--json out.json]

  <章节目录>   文件名形如 「第248章 琥珀.docx」
  --published  已发布到第 N 章；给了就区分「与已发布重名」和「未发布区内部重名」
                （两种都必须在发布前改掉），已发布区内部的历史重名只报告不要求改
  --json       把待改清单写成 JSON，供批量改名脚本消费

退出码: 0 无待改重名；1 有待改；2 参数/目录错。
"""
import argparse, collections, glob, json, os, re, sys

ap = argparse.ArgumentParser()
ap.add_argument("dir")
ap.add_argument("--published", type=int, default=0)
ap.add_argument("--json")
a = ap.parse_args()

pat = re.compile(r"第\s*(\d+)\s*章[\s_　]*(.*?)\.docx$")
rows = []
for f in glob.glob(os.path.join(a.dir, "*.docx")):
    m = pat.search(os.path.basename(f))
    if m:
        rows.append((int(m.group(1)), m.group(2).strip(), f))
if not rows:
    print("[dedup] %s 下没有符合「第N章 名称.docx」的文件" % a.dir)
    sys.exit(2)
rows.sort()
idx = collections.defaultdict(list)
for n, t, _ in rows:
    idx[t].append(n)

pub = {t: n for n, t, _ in rows if a.published and n <= a.published}
need, hist = [], []
for t, ns in idx.items():
    if len(ns) < 2:
        continue
    for n in ns:
        if not a.published or n > a.published:
            others = [x for x in ns if x != n]
            need.append({"n": n, "title": t,
                         "clash_published": pub.get(t),
                         "clash_future": others})
            break
        hist.append((t, ns))
print("扫描 %d 章，重名 %d 组" % (len(rows), sum(1 for v in idx.values() if len(v) > 1)))
for x in need:
    why = "与已发布第%s章重名" % x["clash_published"] if x["clash_published"] else "未发布区内部重名 %s" % x["clash_future"]
    print("  待改 %d 「%s」 %s" % (x["n"], x["title"], why))
for t, ns in hist:
    print("  （已发布历史重名，不回头改）%s -> %s" % (t, ns))

if a.json:
    json.dump(need, open(a.json, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("清单已写 %s" % a.json)
sys.exit(1 if need else 0)
