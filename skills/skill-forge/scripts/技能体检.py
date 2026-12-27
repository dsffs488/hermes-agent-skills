# -*- coding: utf-8 -*-
"""技能体检（只读）：四组数字
  ① 顶层入口 SKILL.md 字节数 + 超大清单（软提示线 26214，不算错、不报问题）
  ② 只有 DESCRIPTION.md、没有 SKILL.md 的目录（区分真空壳 / 分类目录）
  ③ 重复 / 近似 description（difflib，阈值 0.72）＋ 空 description
  ④ references/scripts/templates/assets 路径死链，三分类：真缺 / 基准错位 / 跨技能写错

用法:
  python 技能体检.py                    # 默认根 D:\\agent\\技能
  python 技能体检.py <根目录> --json <out.json>

只读，不写技能目录。报告自己落 工作区\\_tmp\\。
"""
import os
import re
import io
import sys
import json
import difflib

DEFAULT_ROOT = r"$SKILLS"
THRESHOLD = 26214  # 26KB 软提示线：不是红线，只是「该考虑下沉」的提醒；不参与问题计数
SIM = 0.72


def read(p):
    return io.open(p, encoding="utf-8", errors="replace").read()


def frontmatter(text):
    m = re.match(r"^---\s*\n(.*?)\n---", text, re.S)
    kv = {}
    if not m:
        return kv
    for line in m.group(1).split("\n"):
        mm = re.match(r"^([A-Za-z_]+):\s*(.*)$", line)
        if mm:
            kv[mm.group(1).lower()] = mm.group(2).strip().strip('"').strip("'")
    return kv


def collect(root):
    """全树 os.walk 收 SKILL.md（含 references/ 下的子技能）。"""
    out = []
    for r, ds, fs in os.walk(root):
        ds[:] = [d for d in ds if d not in ("_备份", "_归档", "_候选", ".hub", "__pycache__", ".git")]
        if "SKILL.md" in fs:
            p = os.path.join(r, "SKILL.md")
            t = read(p)
            k = frontmatter(t)
            rel = os.path.relpath(r, root).replace("\\", "/")
            out.append({
                "dir": rel,
                "name": k.get("name", rel.split("/")[-1]),
                "desc": k.get("description", ""),
                "bytes": os.path.getsize(p),
                "path": p,
                "text": t,
                "root": os.path.join(root, rel.split("/")[0]),
                "depth": rel.count("/"),
            })
    return out


# ---------- ① 入口超长 ----------
def sizes(skills):
    top = [s for s in skills if s["depth"] == 0]
    top.sort(key=lambda s: -s["bytes"])
    over = [s for s in top if s["bytes"] > THRESHOLD]
    return {
        "top_count": len(top),
        "all_count": len(skills),
        "total_bytes": sum(s["bytes"] for s in top),
        "over": [{"name": s["name"], "bytes": s["bytes"]} for s in over],
        "under": [{"name": s["name"], "bytes": s["bytes"]} for s in top if s["bytes"] <= THRESHOLD],
    }


# ---------- ② 空壳目录 ----------
def shells(root):
    res = []
    for name in sorted(os.listdir(root)):
        d = os.path.join(root, name)
        if not os.path.isdir(d):
            continue
        if os.path.isfile(os.path.join(d, "SKILL.md")):
            continue
        if not os.path.isfile(os.path.join(d, "DESCRIPTION.md")):
            continue
        sub = sum(1 for r, ds, fs in os.walk(d) if "SKILL.md" in fs)
        res.append({
            "dir": name,
            "desc_bytes": os.path.getsize(os.path.join(d, "DESCRIPTION.md")),
            "sub_skills": sub,
            "verdict": "真空壳" if sub == 0 else "分类目录",
        })
    return res


# ---------- ③ 重复 description ----------
def norm(s):
    s = s.lower().replace("`", "")
    return re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "", s)


def strip_prefix(s):
    """只剥 'Use when ' 前缀词。绝不删到句号：两句都被删空后 ratio 会是 1.0，凭空造重复。"""
    return norm(re.sub(r"^\s*use when\s+", "", s.strip(), flags=re.I))


def dups(skills):
    pairs = []
    for i in range(len(skills)):
        for j in range(i + 1, len(skills)):
            a, b = skills[i]["desc"], skills[j]["desc"]
            na, nb = norm(a), norm(b)
            if len(na) < 14 or len(nb) < 14:
                continue
            r = difflib.SequenceMatcher(None, na, nb).ratio()
            cr = difflib.SequenceMatcher(None, strip_prefix(a), strip_prefix(b)).ratio()
            if max(r, cr) >= SIM:
                pairs.append({"a": skills[i]["dir"], "b": skills[j]["dir"],
                              "ratio": round(max(r, cr), 3), "da": a, "db": b})
    pairs.sort(key=lambda x: -x["ratio"])
    empty = [s["dir"] for s in skills if not s["desc"].strip()]
    return pairs, empty


# ---------- ④ 死链三分类 ----------
LINK_RE = re.compile(r"(?<![\w/.\-\\])((?:references|scripts|templates|assets)/[\w\u4e00-\u9fff\-./]*)")


def find_global(basename, roots):
    hits = []
    for d in roots:
        if not os.path.isdir(d):
            continue
        for r, ds, fs in os.walk(d):
            ds[:] = [x for x in ds if x not in ("_备份", "_归档", ".hub", "__pycache__", ".git", "_候选")]
            if basename in fs:
                hits.append(os.path.join(r, basename))
                if len(hits) >= 3:
                    return hits
    return hits


def dead_links(skills, root, search_roots=()):
    recs, ok, dir_mentions = {}, 0, 0
    for s in skills:
        base = os.path.dirname(s["path"])
        for ln, line in enumerate(s["text"].split("\n"), 1):
            for m in LINK_RE.finditer(line):
                raw = m.group(1).rstrip(".,;:)]}`*'\"")
                raw = re.sub(r"[_\-]+$", "", raw)
                # 裸目录口播（scripts/、references/）：不是文件路径，不计死链
                if raw.endswith("/") or "." not in os.path.basename(raw):
                    dir_mentions += 1
                    continue
                cands = [base, s["root"], os.path.join(s["root"], "references")]
                found = next((c for c in cands
                              if os.path.exists(os.path.join(c, raw.replace("/", os.sep)))), None)
                if found:
                    ok += 1
                    if found != base:
                        key = (s["dir"], raw)
                        recs.setdefault(key, {"skill": s["dir"], "ref": raw, "lines": [],
                                              "kind": "基准错位", "real": os.path.relpath(
                                                  os.path.join(found, raw.replace("/", os.sep)), root)})
                        recs[key]["lines"].append(ln)
                else:
                    key = (s["dir"], raw)
                    recs.setdefault(key, {"skill": s["dir"], "ref": raw, "lines": [],
                                          "kind": "真缺", "real": None})
                    recs[key]["lines"].append(ln)
    # 真缺的再去全库找同名文件：找到 = 写错路径，找不到 = 文件真没了
    for v in recs.values():
        if v["kind"] == "真缺":
            hits = find_global(os.path.basename(v["ref"]), search_roots or (root,))
            if hits:
                v["kind"] = "路径写错（文件在别处）"
                v["real"] = hits[0]
    issues = sorted(recs.values(), key=lambda x: (x["kind"] != "真缺", x["skill"]))
    return {"ok": ok, "dir_mentions": dir_mentions, "issues": issues,
            "real_missing": [i for i in issues if i["kind"] == "真缺"],
            "wrong_path": [i for i in issues if i["kind"] == "路径写错（文件在别处）"],
            "off_base": [i for i in issues if i["kind"] == "基准错位"]}


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    root = args[0] if args else DEFAULT_ROOT
    out_json = None
    if "--json" in sys.argv:
        out_json = sys.argv[sys.argv.index("--json") + 1]

    skills = collect(root)
    sz = sizes(skills)
    sh = shells(root)
    pairs, empty = dups(skills)
    dl = dead_links(skills, root, search_roots=[root, r"$WORKSPACE"])

    print(f"\n=== ① 入口 SKILL.md（字节数仅信息，不算问题）===")
    print(f"顶层 {sz['top_count']} 个 / 全树含嵌套 {sz['all_count']} 个；合计 {sz['total_bytes']} 字节")
    print(f"> {THRESHOLD} 字节（仅建议下沉，不算错）: {len(sz['over'])} 个")
    for s in sz["over"]:
        print(f"  {s['bytes']:>7}  {s['name']}")

    print("\n=== ② 只有 DESCRIPTION.md 的目录 ===")
    vac = [s for s in sh if s["verdict"] == "真空壳"]
    print(f"共 {len(sh)} 个；真空壳 {len(vac)} 个，分类目录 {len(sh) - len(vac)} 个")
    for s in sh:
        print(f"  [{s['verdict']}] {s['dir']:<26} desc={s['desc_bytes']:>4}B  子技能={s['sub_skills']}")

    print("\n=== ③ description 重复 ===")
    print(f">= {SIM} 的对数: {len(pairs)}；空 description: {len(empty)}")
    for p in pairs[:10]:
        print(f"  {p['ratio']:.3f}  {p['a']} <> {p['b']}")
    if empty:
        print("  空描述: " + ", ".join(empty))

    print("\n=== ④ 死链 ===")
    print(f"可解析 {dl['ok']} 处；问题 {len(dl['issues'])} 条"
          f"（真缺 {len(dl['real_missing'])} / 路径写错 {len(dl['wrong_path'])} / 基准错位 {len(dl['off_base'])}）"
          f"；裸目录口播 {dl['dir_mentions']} 处不计")
    for i in dl["issues"]:
        print(f"  [{i['kind']}] {i['skill']} :: {i['ref']}  L{i['lines']}  -> {i['real']}")

    if out_json:
        io.open(out_json, "w", encoding="utf-8").write(
            json.dumps({"sizes": sz, "shells": sh, "dup_pairs": pairs,
                        "empty_desc": empty, "dead": dl}, ensure_ascii=False, indent=1))
        print(f"\nJSON -> {out_json}")


if __name__ == "__main__":
    main()
