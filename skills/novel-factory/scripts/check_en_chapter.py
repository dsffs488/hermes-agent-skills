# -*- coding: utf-8 -*-
"""英文章节机检器。量：词数 / 对白占比 / em-dash / 汉字 / 禁用词 / not-X-but-Y。

用法：
python check_en_chapter.py <目录或单文件> [--min-words 1700] [--max-words 1900]
                            [--min-dlg 28] [--max-dlg 36] [--banned "a,b,c"]

退出码 0 = 全绿，1 = 有章不合格，2 = 找不到文件。
只报告、不改稿。改稿回到生成阶段。
"""
import argparse
import glob
import io
import os
import re
import sys

DEFAULT_BANNED = ["delve", "tapestry", "testament", "intricate", "palpable",
                  "unwavering", "realm", "navigate the", "in the grand scheme"]

# not-X-but-Y 家族：抓真句式，放行无辜的 "but not"
NOTBUT = [
    r"\bnot\b[^.!?;:]{0,80}?\bbut\b",
    r"\bnot only\b",
    r"\bwasn'?t\b[^.!?]{0,60}?\bit was\b",
    r"\bnot because\b",
    r"\bis not\b[^.!?]{0,50}?\.\s*It is\b",
]


def normalize(text):
    """弯引号/弯撇号转直，否则对白占比会被读成 0%。"""
    return (text.replace("\u201c", '"').replace("\u201d", '"')
                .replace("\u2018", "'").replace("\u2019", "'"))


def words(text):
    return len(re.findall(r"[A-Za-z0-9'\-]+", text))


def dialogue_pct(text):
    body = re.sub(r"^Chapter .*$", "", text, flags=re.M)
    quoted = re.findall(r'"([^"]*)"', body)
    d = sum(len(q) for q in quoted)
    total = len(body.strip())
    return (100.0 * d / total) if total else 0.0


def check(path, a):
    raw = io.open(path, encoding="utf-8", errors="replace").read()
    t = normalize(raw)
    lines = t.split("\n")
    title = lines[0].strip() if lines else ""
    body = "\n".join(lines[1:])  # 标题行允许 em-dash
    em = body.count("\u2014") + body.count("\u2013")
    cjk = len(re.findall(r"[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]", t))
    low = body.lower()
    banned = [w for w in a.banned if w in low]
    notbut = []
    for pat in NOTBUT:
        for m in re.finditer(pat, body, re.I):
            notbut.append(m.group(0).strip()[:70])
    w = words(body)
    d = dialogue_pct(body)
    fails = []
    if not (a.min_words <= w <= a.max_words):
        fails.append("LEN")
    if not (a.min_dlg <= d <= a.max_dlg):
        fails.append("DLG")
    if em:
        fails.append("EMDASH")
    if cjk:
        fails.append("CJK")
    if banned:
        fails.append("BANNED")
    if notbut:
        fails.append("NOTBUT")
    return dict(path=path, title=title, words=w, dlg=d, em=em, cjk=cjk,
                banned=banned, notbut=notbut, fails=fails)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("target")
    ap.add_argument("--min-words", type=int, default=1700)
    ap.add_argument("--max-words", type=int, default=1900)
    ap.add_argument("--min-dlg", type=float, default=28.0)
    ap.add_argument("--max-dlg", type=float, default=36.0)
    ap.add_argument("--banned", default=",".join(DEFAULT_BANNED))
    a = ap.parse_args()
    a.banned = [x.strip().lower() for x in a.banned.split(",") if x.strip()]

    if os.path.isdir(a.target):
        paths = sorted(glob.glob(os.path.join(a.target, "*.md")))
    else:
        paths = [a.target]
    if not paths:
        print("no chapters in %s" % a.target)
        return 2

    print("%-34s %6s %7s %4s %4s %-12s %s" % ("FILE", "WORDS", "DLG%", "EM", "CJK", "BANNED", "VERDICT"))
    print("-" * 96)
    bad = 0
    for p in paths:
        r = check(p, a)
        if r["fails"]:
            bad += 1
        print("%-34s %6d %6.1f%% %4d %4d %-12s %s" % (
            os.path.basename(p), r["words"], r["dlg"], r["em"], r["cjk"],
            (",".join(r["banned"]) or "-"),
            ("FAIL:" + ",".join(r["fails"])) if r["fails"] else "PASS"))
        for x in r["notbut"][:6]:
            print("    not-X-but-Y > %s" % x)
    print("-" * 96)
    print("%d 章，通过 %d，不通过 %d" % (len(paths), len(paths) - bad, bad))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
