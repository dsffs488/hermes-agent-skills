# -*- coding: utf-8 -*-
"""七猫短故事「文笔门禁」v3：把编辑的「文笔有待提升/拖沓/冲突不够」量化为可机检指标。

v3 修正（2026-10-26）：v2 的引号正则只认 “” 与 "，漏掉「」⇒ 16 本用「」的书被误判
  「对话占比 0%」。实测全库 “ 4049 / 「 5381 / " 206 ⇒ 必须三套引号都认。

口径（v2 起，不改）：
  对白段 = 段内引号外汉字 <= 4（即基本只有引号内容）→ 不计入「单句段」
  叙述段 = 其余 → 参与 段均句数 / 单句段占比 / 平均句长 三项判定

用法：python qm_style_gate.py <正文.txt|目录> [...]
exit 0 全 PASS；exit 1 有 FAIL
"""
import os, re, io, sys, json

CJK = re.compile(r"[\u4e00-\u9fff]")
QUOTED = re.compile(r"[“「]([^”」]{1,400})[”」]")
ANYQ = re.compile(r"[“”「」\"]")
TH = dict(para_avg=2.5, one_sent=0.30, dial=0.20, sent_lo=17.0, sent_hi=27.0)


def cjk(s):
    return len(CJK.findall(s))


def split_sents(p):
    return [s for s in re.split(r"[。！？!?…]+", p) if cjk(s) >= 2]


def check(txt):
    raw = [l.strip() for l in txt.split("\n") if l.strip()]
    body = [p for p in raw if not re.match(r"^第\d+节", p)]
    if body and len(body[0]) < 40:
        body = body[1:]
    full = "".join(body)
    n = cjk(full)
    secs = len(re.findall(r"(?m)^第\d+节", txt))

    narr, dial_paras = [], 0
    for p in body:
        outside = QUOTED.sub("", p)
        if cjk(p) > 0 and cjk(outside) <= 4:
            dial_paras += 1
        else:
            narr.append(p)

    narr_sents = []
    para_counts = []
    for p in narr:
        s = split_sents(p)
        if s:
            narr_sents += s
            para_counts.append(len(s))

    para_avg = sum(para_counts) / max(len(para_counts), 1)
    one_ratio = sum(1 for x in para_counts if x == 1) / max(len(para_counts), 1)
    avg_sent = sum(cjk(s) for s in narr_sents) / max(len(narr_sents), 1)
    dial = sum(cjk(m) for m in QUOTED.findall(full))
    dial_ratio = dial / max(n, 1)
    head = full[:200]
    head_dial = bool(ANYQ.search(head))
    head_verb = bool(re.search(
        r"(推|拽|按|扔|摔|抢|堵|指|拍|踢|扯|抓|塞|递|挡|拦|跑|跪|喊|骂|签|收|撕|砸|问|说|叫)", head))

    fails = []
    if para_avg < TH["para_avg"]:
        fails.append("叙述段均句数%.2f<%.1f" % (para_avg, TH["para_avg"]))
    if one_ratio > TH["one_sent"]:
        fails.append("叙述单句段%.0f%%>%.0f%%" % (one_ratio * 100, TH["one_sent"] * 100))
    if dial_ratio < TH["dial"]:
        fails.append("对话占比%.0f%%<%.0f%%" % (dial_ratio * 100, TH["dial"] * 100))
    if not (TH["sent_lo"] <= avg_sent <= TH["sent_hi"]):
        fails.append("叙述句长%.1f不在%.0f-%.0f" % (avg_sent, TH["sent_lo"], TH["sent_hi"]))
    if not head_dial and not head_verb:
        fails.append("开篇200字无对话且无冲突动作")

    return dict(n=n, secs=secs, narr_paras=len(narr), dial_paras=dial_paras,
                para_avg=round(para_avg, 2), one_sent=round(one_ratio, 3),
                dial=round(dial_ratio, 3), avg_sent=round(avg_sent, 1),
                head_dial=head_dial, head_verb=head_verb,
                ok=not fails, fails=fails)


def pick(path):
    if os.path.isdir(path):
        return [os.path.join(path, d, "正文.txt") for d in sorted(os.listdir(path))
                if os.path.exists(os.path.join(path, d, "正文.txt"))]
    return [path]


def main():
    args = sys.argv[1:]
    if not args:
        print("usage: qm_style_gate.py <txt|dir> ...")
        return 2
    files = []
    for a in args:
        files += pick(a)
    res = []
    for f in files:
        try:
            t = io.open(f, encoding="utf-8").read()
        except Exception as e:
            res.append(dict(file=f, ok=False, fails=["读取失败:%s" % e]))
            continue
        r = check(t)
        r["file"] = os.path.basename(os.path.dirname(f)) or os.path.basename(f)
        res.append(r)
    bad = [r for r in res if not r.get("ok")]
    print(json.dumps(dict(total=len(res), pass_n=len(res) - len(bad), fail_n=len(bad),
                          thresholds=TH), ensure_ascii=False))
    for r in res:
        print(json.dumps(r, ensure_ascii=False))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
