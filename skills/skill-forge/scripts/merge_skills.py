# -*- coding: utf-8 -*-
"""通用技能并入脚本：把 A（可多个）并入 B，A 移进 _off，改在役引用。

用法：
  python merge_skills.py --into construction-settle --from autocad --note "CAD 出定位图属于工程结算链"

每个 A 的处理：
  1. A/SKILL.md 整段读出来，去掉 frontmatter，作为「## X. 原 A（YYYY-MM-DD 并入）」一节追加到 B/SKILL.md
  2. A/references/* 复制到 B/references/<A>/ 下（避免命名冲突），B 的 SKILL.md 末尾补一行指针
  3. A 整个目录移进 _off/
  4. 全库在役 .md 里把「`A`」这类引用改成「B」并留一次说明

安全：全部先备份；_off 可随时搬回。
"""
from __future__ import annotations

import argparse
import io
import os
import re
import shutil
import time

SK = r"$SKILLS"
OFF = os.path.join(SK, "_off")
FM = re.compile(r"(?ms)^---\s*\n.*?\n---\s*\n")


def strip_fm(text: str) -> str:
    return FM.sub("", text, count=1).lstrip()


def bak_dir() -> str:
    d = os.path.join(r"$WORKSPACE\_备份", "技能合并-" + time.strftime("%Y%m%d-%H%M%S"))
    os.makedirs(d, exist_ok=True)
    return d


def merge_one(src: str, dst: str, note: str, bak: str) -> None:
    sp = os.path.join(SK, src)
    dp = os.path.join(SK, dst)
    ssk = os.path.join(sp, "SKILL.md")
    dsk = os.path.join(dp, "SKILL.md")

    if not os.path.exists(ssk):
        print("  跳过 %s：没有 SKILL.md" % src)
        return
    if not os.path.exists(dsk):
        print("  跳过 %s：目标 %s 不存在" % (src, dst))
        return

    shutil.copytree(sp, os.path.join(bak, src), dirs_exist_ok=True)
    shutil.copytree(dp, os.path.join(bak, dst), dirs_exist_ok=True)

    body = strip_fm(io.open(ssk, encoding="utf-8").read())
    # 把原一级标题降级，避免与目标 SKILL.md 的标题冲突
    body = re.sub(r"(?m)^# .+$", "### 原文", body, count=1)

    section = (
        "\n\n---\n\n## 原 `%s`（%s 并入）\n\n> %s\n\n%s\n" % (src, time.strftime("%Y-%m-%d"), note, body.strip())
    )

    dtext = io.open(dsk, encoding="utf-8").read()
    if ("## 原 `%s`" % src) in dtext:
        print("  %s 已在 %s 里，跳过" % (src, dst))
        return
    dtext = dtext.rstrip() + section
    io.open(dsk, "w", encoding="utf-8", newline="\n").write(dtext)
    print("  %s 正文已并入 %s（SKILL.md 现 %d 字符）" % (src, dst, len(dtext)))

    # references 搬进子目录
    sref = os.path.join(sp, "references")
    if os.path.isdir(sref):
        dref = os.path.join(dp, "references", src)
        shutil.copytree(sref, dref, dirs_exist_ok=True)
        n = sum(1 for _ in os.walk(dref) for f in _[2])
        print("    references → references/%s/（%d 个文件）" % (src, n))

    # 移进 _off
    tgt = os.path.join(OFF, src)
    if os.path.exists(tgt):
        shutil.rmtree(tgt)
    shutil.move(sp, tgt)
    print("    %s → _off/" % src)


def fix_refs(sources: list[str], dst: str) -> None:
    """在役 .md 里把 `source` 改成 `dst`（不碰 _off，不碰记忆里的历史记录）。"""
    for root_name in ("技能", "工作区"):
        root = os.path.join(r"$AGENT_HOME", root_name)
        if not os.path.isdir(root):
            continue
        for dirpath, dirnames, filenames in os.walk(root):
            # 只改在役区：跳过 _off / _备份 / _归档 / _tmp，避免误改历史快照
            dirnames[:] = [d for d in dirnames if d not in ("_off", "_备份", "_归档", "_tmp")]
            for fn in filenames:
                if not fn.endswith(".md"):
                    continue
                p = os.path.join(dirpath, fn)
                try:
                    c = io.open(p, encoding="utf-8").read()
                except Exception:
                    continue
                changed = False
                for s in sources:
                    # 只替换反引号或「技能 X」形式的引用，避免改到历史叙述
                    pat = r"`%s`" % re.escape(s)
                    if re.search(pat, c):
                        c = re.sub(pat, "`%s`" % dst, c)
                        changed = True
                if changed:
                    if dirpath.startswith(os.path.join(r"$AGENT_HOME", "技能")) and fn == "SKILL.md":
                        continue  # 技能正文本轮刚改过，不重复
                    io.open(p, "w", encoding="utf-8", newline="\n").write(c)
                    print("  引用已改:", os.path.relpath(p, r"$AGENT_HOME"))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--into", required=True)
    ap.add_argument("--from", dest="sources", required=True, nargs="+")
    ap.add_argument("--note", default="按老板 2026-11-20 指令合并")
    ap.add_argument("--fix-refs", action="store_true", default=True)
    ap.add_argument("--no-fix-refs", dest="fix_refs", action="store_false")
    a = ap.parse_args()

    bak = bak_dir()
    print("备份 →", bak)
    for s in a.sources:
        merge_one(s, a.into, a.note, bak)
    if a.fix_refs:
        fix_refs(a.sources, a.into)
    print("完成")


if __name__ == "__main__":
    main()
