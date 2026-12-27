# -*- coding: utf-8 -*-
"""核验 正文_改.txt：数字 token 双向差集 / 禁词 / 字符合规 / 引号平衡 / 节结构。
用法： python qm_fix_check.py <源正文.txt> <正文_改.txt>
"""
import io, re, sys, collections

SRC, OUT = sys.argv[1], sys.argv[2]
CJK = re.compile(r"[\u4e00-\u9fff]")
Q = re.compile(r"[“「]([^”」]{1,400})[”」]")
SEC = re.compile(r"^第\d+节")
cjk = lambda s: len(CJK.findall(s))
sents = lambda p: [s for s in re.split(r"[。！？!?…]+", p) if cjk(s) >= 2]
isdial = lambda p: cjk(p) > 0 and cjk(Q.sub("", p)) <= 4

s = io.open(SRC, encoding="utf-8").read()
o = io.open(OUT, encoding="utf-8").read()
tok = lambda t: collections.Counter(re.findall(r"[0-9]+", t))
print("BOM:", open(OUT, "rb").read(3) == b"\xef\xbb\xbf")
print("数字差 源-改:", dict(tok(s) - tok(o)), "| 改-源:", dict(tok(o) - tok(s)))
BAD = ["仿佛", "似乎", "不禁", "微微", "缓缓", "空气仿佛凝固", "心中一颤", "五味杂陈",
       "眼神复杂", "意味深长", "嘴角勾起", "眼底闪过", "犹如", "彷佛"]
print("禁词:", {w: o.count(w) for w in BAD if o.count(w)} or "无")
print("半角引号:", o.count('"'), "| 拉丁:", sorted(set(re.findall(r"[A-Za-z]", o))) or "无",
      "| markdown行:", [l for l in o.split("\n") if re.match(r"^\s*[-*_=#>`|]", l)][:3] or "无")
print("引号平衡:", all(l.count("「") == l.count("」") for l in o.split("\n")))

paras = [l.strip() for l in o.split("\n") if l.strip()]
idx = [i for i, p in enumerate(paras) if SEC.match(p)] + [len(paras)]
print("节数:", len(idx) - 1, "| 汉字:", cjk("".join(paras)))
for a, b in zip(idx, idx[1:]):
    seg = paras[a + 1:b]
    nar = [p for p in seg if not isdial(p)]
    one = [p for p in nar if len(sents(p)) == 1]
    print(paras[a], "| 段", len(seg), "| 叙述段", len(nar), "| 单句叙述段", len(one), "| 末段:", seg[-1][-60:])
