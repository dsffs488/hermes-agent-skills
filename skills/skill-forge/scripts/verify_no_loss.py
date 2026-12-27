# -*- coding: utf-8 -*-
"""技能拆分/瘦身的第四道验收：`missing: 0` 机检；通过则部署，不通过则不动。

用法:
    python verify_no_loss.py <skill_dir> [<skill_dir> ...]

判定：原文每一个「实质行」（len≥12、非标题/分隔线/代码栅栏）
     必须能在 新SKILL.md ∪ 该技能 references/** 里检索到。
     这是「无损」的唯一可证明标准。

为什么要这一道：拆分的失败模式不是报错，是**默默丢行**。
少了 3 行脚本照跑、索引照建、检索也能命中别的文件——
只有逐行反查才能证明没丢。

显示 missing>0 时怎么处理：
  - 若 missing 全是「被拆行/改表述过的条」→ 说明这两版字面不同、内容等价。
    不要改回去，改用：把**备份里的原文**放进 references（如 `红线全文.md`），
    入口 SKILL.md 留摘要。这样 missing 自然变 0，且原文一字不丢。
  - 若 missing 是真内容 → 把缺的那段补进对应 references 文件后再验收。
"""
import os
import sys

# --strict：把 references 里以下划线开头的文件（如 `_原入口全文-*.md` 备份）排除出比对池。
# 不加这个开关，只要把原文整包 cp 进 references，missing 永远 0，机检就失去意义。
STRICT = "--strict" in sys.argv
CHECK = "--check" in sys.argv   # 只核对已部署的 SKILL.md，不部署、不碰 .newslim


def collect(skill_dir):
    src = os.path.join(skill_dir, "SKILL.md")
    ns = src + ".newslim"
    if CHECK:
        ns = src
    elif not os.path.isfile(ns):
        return None
    new = open(ns, "rb").read().decode("utf-8", "ignore")
    pool = [new]
    ref = os.path.join(skill_dir, "references")
    if os.path.isdir(ref):
        for dp, dn, fn in os.walk(ref):
            for f in fn:
                if f.endswith(".md"):
                    if STRICT and f.startswith("_"):
                        continue
                    try:
                        pool.append(open(os.path.join(dp, f), encoding="utf-8", errors="ignore").read())
                    except Exception:
                        pass
    return src, ns, pool


def norm(s):
    return s.replace("**", "").replace("`", "")


for skill_dir in [a for a in sys.argv[1:] if not a.startswith("--")]:
    got = collect(skill_dir)
    name = os.path.basename(skill_dir)
    if not got:
        print("%-32s 无 .newslim，跳过" % name)
        continue
    src, ns, pool = got
    # --check：原文取自 references/_原入口全文-*.md（已部署的情况下 SKILL.md 已是新版）
    old_path = src
    if CHECK:
        ref = os.path.join(skill_dir, "references")
        cands = []
        if os.path.isdir(ref):
            cands = sorted(f for f in os.listdir(ref) if f.startswith("_原入口全文"))
        # 优先用标准名；否则取最新的（同一目录里可能还有「合并进来的兄弟技能」的备份）
        if "_原入口全文-20261207.md" in cands:
            old_path = os.path.join(ref, "_原入口全文-20261207.md")
        elif cands:
            cands.sort(key=lambda f: os.path.getmtime(os.path.join(ref, f)))
            old_path = os.path.join(ref, cands[-1])
    old = open(old_path, "rb").read().decode("utf-8", "ignore")
    corpus = norm("\n".join(pool))

    missing = []
    for ln in old.splitlines():
        s = ln.strip()
        if len(s) < 12 or s.startswith("#") or s.startswith("---") or s.startswith("```"):
            continue
        if norm(s)[:120] not in corpus:
            missing.append(s[:70])

    print("\n=== %s（references %d 个）===" % (name, len(pool) - 1))
    print("  missing: %d" % len(missing))
    for m in missing[:5]:
        print("    ✗", m)
    if missing:
        print("  ⚠ 未部署（保留 .newslim 供检查）")
    elif CHECK:
        print("  ✓ 零丢失（--check 只核对，不部署）%d B" % os.path.getsize(src))
    else:
        os.replace(ns, src)
        print("  ✓ 零丢失，已部署 %d B" % os.path.getsize(src))
