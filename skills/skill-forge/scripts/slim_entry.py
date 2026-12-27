# -*- coding: utf-8 -*-
"""入口瘦身一步到位：frontmatter 原样保留 + 新正文（作者写）+ 被砍内容按行原样下沉 references。

用法:
    python slim_entry.py <skill_dir> --body <新正文.md> \
        --sink "references/主题A.md:30-47" --sink "references/主题B.md:60-95" [--dry]

为什么不用手抄：
    拆分的失败模式是**默默丢行**。手抄 8KB 正文必然漏行/改字；
    本脚本按行切片原样写出，配 verify_no_loss.py --strict 才能得到真 missing: 0。

规则:
    - frontmatter（首行 --- 到第二个 ---）字节级保留，不经我手。
    - 行号 1 起、闭区间，可多个区间用逗号：`30-47,60-62`。
    - 入口新正文只用 file 里的内容；**原文被砍的行必须全部出现在某个 --sink 里**，
      否则脚本拒绝写（防漏）。这条自检是本脚本的价值所在。
    - 产出 SKILL.md.newslim，不自动部署；部署交给 verify_no_loss.py。
"""
import io
import os
import re
import sys


def parse_sink(s):
    f, _, rng = s.rpartition(":")
    if not f:
        raise SystemExit("--sink 格式: references/xxx.md:1-9,20-30")
    rngs = []
    for piece in rng.split(","):
        a, _, b = piece.partition("-")
        rngs.append((int(a), int(b or a)))
    return f, rngs


def main(argv):
    if "--body" not in argv or "--sink" not in argv:
        print(__doc__)
        return 2
    dry = "--dry" in argv
    skip_sink = "--no-sink" in argv   # refs 已写好，只重生成入口（改正文措辞时用）
    skill_dir = [a for a in argv[1:] if not a.startswith("--") and not os.path.isfile(a)][0]
    body_path = argv[argv.index("--body") + 1]
    sinks = [parse_sink(argv[i + 1]) for i, a in enumerate(argv) if a == "--sink"]

    src = os.path.join(skill_dir, "SKILL.md")
    raw = open(src, "rb").read()
    nl = "\r\n" if b"\r\n" in raw else "\n"
    lines = raw.decode("utf-8-sig").split(nl)
    n0 = len(raw)

    # frontmatter 定位
    end = 0
    for i in range(1, min(len(lines), 60)):
        if lines[i].strip() == "---":
            end = i
            break
    if lines[0].strip() != "---" or not end:
        print("  ✗ frontmatter 不是首行或是坏的，停手")
        return 3
    head = lines[: end + 1]

    # 收集被砍行（先算，后写：自检不过就一个字节都不落盘）
    taken = {}
    pending = []
    for f, rngs in sinks:
        out = []
        for a, b in rngs:
            for i in range(a - 1, b):
                if not (0 <= i < len(lines)):
                    print("  ✗ 行号越界 %d-%d" % (a, b))
                    return 3
                taken[i] = True
                out.append(lines[i])
        while out and not out[-1].strip():
            out.pop()
        pending.append((f, nl.join(out) + nl, rngs))

    new_body = open(body_path, encoding="utf-8").read().replace("\r\n", "\n").replace("\n", nl)

    # @@COPY a-b：把原文那些行原样内联进新正文（保住的整段不必手抄，杜绝改字）
    # 注意：`\s*$` 会把后面的空行一起吃掉（多行模式下 \s 含换行）；
    # 行尾的 `\r` 必须吃掉再补回 nl，否则 CRLF 正文里会混进裸 `\n`。
    def expand(m):
        a, b = int(m.group(1)), int(m.group(2))
        return nl.join(lines[a - 1:b]) + nl

    new_body = re.sub(r"(?m)^@@COPY (\d+)-(\d+)[ \t\r]*\n?", expand, new_body)
    new_raw = (nl.join(head) + nl + nl + new_body).encode("utf-8")

    # 自检：原文里每一行实质内容，要么在新正文里，要么被 --sink 收走
    nb = (nl.join(head) + nl + new_body).replace("**", "").replace("`", "")
    lost = []
    for i, ln in enumerate(lines):
        s = ln.strip()
        if i in taken or len(s) < 12 or s.startswith("#") or s.startswith("---") or s.startswith("```"):
            continue
        if s.replace("**", "").replace("`", "")[:120] not in nb:
            lost.append(s[:70])
    if lost:
        print("  ✗ 有 %d 行既没保留也没下沉，拒绝写：%s" % (len(lost), lost[:3]))
        return 4

    if not dry:
        for f, body, rngs in pending:
            if skip_sink:
                print("  = 跳过写入（--no-sink）%s  %d B" % (f, len(body.encode("utf-8"))))
                continue
            p = os.path.join(skill_dir, f)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            mode = "a" if os.path.exists(p) else "w"
            with io.open(p, mode, encoding="utf-8", newline="") as fh:
                if mode == "a":
                    fh.write(nl + nl)
                fh.write(body)
            print("  ↓ %-52s %5d B  %s" % (f, len(body.encode("utf-8")), ",".join("%d-%d" % r for r in rngs)))
        with io.open(src + ".newslim", "wb") as fh:
            fh.write(new_raw)
    print("  = %s  %6d → %5d B  (-%.0f%%)" % (
        os.path.basename(skill_dir.rstrip("/\\")), n0, len(new_raw),
        (1 - len(new_raw) / n0) * 100))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
