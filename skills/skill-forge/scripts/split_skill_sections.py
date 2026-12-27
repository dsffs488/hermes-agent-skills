# -*- coding: utf-8 -*-
"""按 ## 节把一个超大的 SKILL.md 拆成 references/ 下的多个主题文件，
入口 SKILL.md 只留「主题索引 + 指针」。

用法:
    python split_skill_sections.py <skill_dir> [<skill_dir> ...] [--dry]

产出:
    <skill_dir>/references/明细-NN-<节标题>.md   每节一个
    <skill_dir>/SKILL.md.newslim                  待验收的索引版（不自动部署）

配合 verify_no_loss.py 使用：验收 missing=0 后才会把它替换成 SKILL.md。

⛔ 两个必踩的坑（本脚本已处理，改脚本时别退化）：
  1. **行尾不统一**：入口 SKILL.md 多为 CRLF，但 references/ 下的
     子技能常是 LF。按 b"\\r\\n" 硬切会把整个文件切成 1 行，
     脚本只会报「节太少，跳过」而不报错，白跑一轮。必须先探测。
  2. **标题里的非法文件名字符**：节标题常带 `·`、`/`、括号、空格，
     直接当文件名会失败或被系统截断，必须清洗并截断长度。
"""
import os
import re
import sys


def split_skill(skill_dir, dry=False):
    src = os.path.join(skill_dir, "SKILL.md")
    if not os.path.isfile(src):
        print("  %-32s 无 SKILL.md" % os.path.basename(skill_dir))
        return None

    raw = open(src, "rb").read()
    # ⚠ 坑 1：自动探测行尾，不要假定 CRLF
    nl = "\r\n" if b"\r\n" in raw else "\n"
    lines = raw.decode("utf-8").split(nl)
    name = os.path.basename(skill_dir)

    idx = [(i, l) for i, l in enumerate(lines) if l.startswith("## ")]
    if len(idx) < 3:
        print("  %-32s 仅 %d 个 ## 节，不适合按节拆（改按表格/大段切）" % (name, len(idx)))
        return None

    head = lines[: idx[0][0]]          # frontmatter + 一级标题，原样保留
    ref_dir = os.path.join(skill_dir, "references")
    if not dry:
        os.makedirs(ref_dir, exist_ok=True)

    index_lines = []
    for n, (start, title) in enumerate(idx):
        end = idx[n + 1][0] if n + 1 < len(idx) else len(lines)
        seg = lines[start:end]
        plain = title.lstrip("# ").strip()
        # ⚠ 坑 2：清洗文件名
        clean = re.sub(r"[^\w\u4e00-\u9fff·.\-]+", "-", plain)[:36].strip("-")
        fname = "明细-%02d-%s.md" % (n + 1, clean)
        if not dry:
            with open(os.path.join(ref_dir, fname), "w", encoding="utf-8", newline="") as f:
                f.write(nl.join(seg))
        body = nl.join(seg[1:]).strip()
        first = re.split(r"[。\n]", body)[0][:52] if body else ""
        index_lines.append("- **%s** → `references/%s`%s" % (
            plain, fname, ("｜" + first) if first else ""))

    chunks = [
        "## 主题索引（**细则已下沉 references/，先定位再读那一份**）",
        "",
        "> 本技能原 %d B 单文件，已按主题拆分。**不要整包读**：先看下表定位，再只读对应文件。" % len(raw),
        "",
    ] + index_lines + [""]

    new_raw = (nl.join(head) + nl + nl.join(chunks)).encode("utf-8")
    if not dry:
        with open(src + ".newslim", "wb") as f:
            f.write(new_raw)
    print("  %-32s %6d → %5d B (-%.0f%%) 拆 %d 节" % (
        name, len(raw), len(new_raw), (1 - len(new_raw) / len(raw)) * 100, len(idx)))
    return len(raw), len(new_raw)


if __name__ == "__main__":
    dry = "--dry" in sys.argv
    targets = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not targets:
        print(__doc__)
        sys.exit(2)
    tot0 = tot1 = 0
    for d in targets:
        r = split_skill(d, dry)
        if r:
            tot0 += r[0]
            tot1 += r[1]
    if tot0:
        print("\n合计 %d → %d B (-%.0f%%)" % (tot0, tot1, (1 - tot1 / tot0) * 100))
    print("\n下一步: python verify_no_loss.py <同样的目录...>")
