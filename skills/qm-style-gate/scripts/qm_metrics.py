# -*- coding: utf-8 -*-
"""分节自查（与 qm_style_gate 同口径）+ 列出问题段/问题句。用法: python qm_metrics.py <txt>
写稿时逐节跑，比反复跑门禁快：直接指出哪一节对白不够、哪个叙述段是单句、哪些句子越界。
"""
import io, re, sys

CJK = re.compile(r"[\u4e00-\u9fff]")
QUOTED = re.compile(r"[“「]([^”」]{1,400})[”」]")
ANYQ = re.compile(r"[“”「」\"]")
cjk = lambda s: len(CJK.findall(s))
def split_sents(p):
    return [s for s in re.split(r"[。！？!?…]+", p) if cjk(s) >= 2]
isdial = lambda p: cjk(p) > 0 and cjk(QUOTED.sub("", p)) <= 4

t = io.open(sys.argv[1], encoding="utf-8").read()
raw = [l.strip() for l in t.split("\n") if l.strip()]
body = [p for p in raw if not re.match(r"^第\d+节", p)]
if body and len(body[0]) < 40:
    body = body[1:]
full = "".join(body)
n = cjk(full)
narr, dial_paras = [], []
for p in body:
    (dial_paras if isdial(p) else narr).append(p)
narr_sents, para_counts = [], []
for p in narr:
    s = split_sents(p)
    if s:
        narr_sents += s
        para_counts.append(len(s))
print("n=%d dial_cjk=%d dial=%.3f para_avg=%.2f one_sent=%.3f avg_sent=%.1f narr_paras=%d dial_paras=%d" %
      (n, sum(cjk(m) for m in QUOTED.findall(full)), sum(cjk(m) for m in QUOTED.findall(full)) / max(n, 1),
       sum(para_counts) / max(len(para_counts), 1),
       sum(1 for x in para_counts if x == 1) / max(len(para_counts), 1),
       sum(cjk(s) for s in narr_sents) / max(len(narr_sents), 1), len(narr), len(dial_paras)))
print("head200:", repr(full[:200]))
print("HEADDIAL", bool(ANYQ.search(full[:200])), "HEADVERB", bool(re.search(
    r"(推|拽|按|扔|摔|抢|堵|指|拍|踢|扯|抓|塞|递|挡|拦|跑|跪|喊|骂|签|收|撕|砸|问|说|叫)", full[:200])))
print("--- 单句叙述段 ---")
for i, p in enumerate(narr):
    if len(split_sents(p)) == 1:
        print("  [%d] %s" % (i, p))
lens = [cjk(s) for s in narr_sents]
print("--- 叙述句长: <17=%d 17-27=%d >27=%d" %
      (sum(1 for x in lens if x < 17), sum(1 for x in lens if 17 <= x <= 27), sum(1 for x in lens if x > 27)))
for s in narr_sents:
    if cjk(s) < 15 or cjk(s) > 29:
        print("   %2d %s" % (cjk(s), s))
print("--- 节统计 ---")
SEC = re.compile(r"^第\d+节")
idx = [i for i, p in enumerate(raw) if SEC.match(p)] + [len(raw)]
for a, b in zip(idx, idx[1:]):
    seg = raw[a + 1:b]
    dd = [p for p in seg if isdial(p)]
    nn = [p for p in seg if not isdial(p)]
    sc = [len(split_sents(p)) for p in nn]
    ss = [s for p in nn for s in split_sents(p)]
    dl = sum(cjk(m) for p in dd + nn for m in QUOTED.findall(p))
    print("%s | 汉字 %d | 对白段 %d | 叙述段 %d | 均句 %.2f | 单句 %d | 句长 %.1f | 引号内 %d (%.0f%%)" %
          (raw[a], cjk("".join(seg)), len(dd), len(nn), sum(sc) / max(len(sc), 1),
           sum(1 for x in sc if x == 1), sum(cjk(s) for s in ss) / max(len(ss), 1), dl,
           100.0 * dl / max(cjk("".join(seg)), 1)))
