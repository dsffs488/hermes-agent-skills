# -*- coding: utf-8 -*-
"""技能库体检（memory-organization）：一次跑完六类检查，输出可直接贴进整理报告。

用法:
    python3 library_audit.py [技能根目录]      # 默认 %LOCALAPPDATA%\\hermes\\skills

A 行尾普查   纯统计；归一化用 hermes-ops/scripts/normalize_crlf.py
B frontmatter 有无 --- 块、name/description 可读、yaml 能否 safe_load（references/ 内子技能无 frontmatter 属正常）
C 体量离群   <1500B 疑似薄壳残留；>20KB 该考虑拆 references/
D 同名      同名技能目录在多处出现（副本候选）
E 内容重复  逐字节相同的 SKILL.md（跨档自带捆绑包属正常）
F 引用重叠  各 SKILL.md 提到的文件名两两 Jaccard，列 top 对

退出码恒 0：体检只出数字，动不动手由人判。
"""
import hashlib
import itertools
import os
import re
import sys
from pathlib import Path

THIN = 1500
HUGE = 20 * 1024
FILE_RE = re.compile(
    r"[A-Za-z0-9_][A-Za-z0-9_\-.]*\.(?:py|md|sh|json|ya?ml|txt|ps1|js|ts|csv|xlsx)"
)


def find_skills(root):
    hits = []
    for dirpath, _dirs, files in os.walk(root):
        if "SKILL.md" in files:
            hits.append(Path(dirpath) / "SKILL.md")
    return sorted(hits)


def eol_of(raw):
    crlf = raw.count(b"\r\n")
    lf = raw.count(b"\n") - crlf
    if crlf and lf:
        return "mixed"
    return "crlf" if crlf else "lf"


def fm_check(text):
    """返回 'ok' 或问题标签。"""
    if not text.lstrip().startswith("---"):
        return "no-frontmatter"
    parts = text.split("---", 2)
    if len(parts) < 3:
        return "unclosed-frontmatter"
    block = parts[1]
    if not re.search(r"^\s*name:\s*\S", block, re.M):
        return "no-name"
    if not re.search(r"^\s*description:\s*\S", block, re.M):
        return "no-description"
    try:
        import yaml  # 可选依赖
        yaml.safe_load(block)
    except ImportError:
        return "ok"
    except Exception as exc:  # noqa: BLE001 - 体检要把原因带出来
        return "yaml-error: %s" % str(exc).splitlines()[0]
    return "ok"


def main():
    root = (
        Path(sys.argv[1])
        if len(sys.argv) > 1
        else Path(os.environ.get("LOCALAPPDATA", "")) / "hermes" / "skills"
    )
    if not root.exists():
        print("root not found:", root)
        return 0

    files = find_skills(root)
    eol_stat = {"crlf": 0, "lf": 0, "mixed": 0}
    mixed, thin, huge = [], [], []
    bad_fm, nested_bad_fm = [], []
    by_skillname, by_hash = {}, {}
    refs = {}

    for p in files:
        raw = p.read_bytes()
        text = raw.decode("utf-8", "replace")
        rel = p.parent.relative_to(root).as_posix()

        kind = eol_of(raw)
        eol_stat[kind] += 1
        if kind == "mixed":
            mixed.append(rel)

        size = len(raw)
        if size < THIN:
            thin.append((size, rel))
        if size > HUGE:
            huge.append((size, rel))

        verdict = fm_check(text)
        if verdict != "ok":
            (nested_bad_fm if "/references/" in "/" + rel + "/" else bad_fm).append(
                (verdict, rel)
            )

        by_skillname.setdefault(p.parent.name, []).append(rel)
        by_hash.setdefault(hashlib.md5(raw).hexdigest(), []).append(rel)

        names = set(FILE_RE.findall(text))
        if len(names) >= 3:
            refs[rel] = names

    print("root:", root)
    print("SKILL.md 总数:", len(files))

    print("\n[A] 行尾: CRLF %d / LF %d / 混合 %d" % (
        eol_stat["crlf"], eol_stat["lf"], eol_stat["mixed"]
    ))
    for rel in sorted(mixed):
        print("    混合(须归一):", rel)

    print("\n[B] frontmatter 异常 顶层 %d / references 内 %d（后者通常属正常）" % (
        len(bad_fm), len(nested_bad_fm)
    ))
    for verdict, rel in sorted(bad_fm):
        print("    顶层:", verdict, rel)
    for verdict, rel in sorted(nested_bad_fm)[:10]:
        print("    nested:", verdict, rel)

    print("\n[C] 体量离群: <1500B %d 件 / >20KB %d 件" % (len(thin), len(huge)))
    for size, rel in sorted(thin):
        print("    薄壳? %6dB %s" % (size, rel))
    for size, rel in sorted(huge, reverse=True):
        print("    过大? %6dB %s" % (size, rel))

    dup_name = {k: v for k, v in by_skillname.items() if len(v) > 1}
    print("\n[D] 同名技能目录 %d 组" % len(dup_name))
    for name in sorted(dup_name)[:20]:
        print("   ", name, "->", "; ".join(dup_name[name]))

    dup_hash = {k: v for k, v in by_hash.items() if len(v) > 1}
    print("\n[E] 逐字节相同的 SKILL.md: %d 组" % len(dup_hash))
    for _h, group in sorted(dup_hash.items(), key=lambda kv: -len(kv[1]))[:10]:
        print("    x%d %s" % (len(group), "; ".join(sorted(group))))

    pairs = []
    for a, b in itertools.combinations(sorted(refs), 2):
        inter = refs[a] & refs[b]
        if not inter:
            continue
        jaccard = len(inter) / len(refs[a] | refs[b])
        if jaccard >= 0.34:
            pairs.append((jaccard, a, b, sorted(inter)[:4]))
    pairs.sort(key=lambda t: -t[0])
    print("\n[F] 引用重叠 >=0.34 的对: %d" % len(pairs))
    print("    注:伞-子技能对、同厂商官方技能包共享 CLI 文件属有意变体,看名字先判性质再动手")
    for jaccard, a, b, sample in pairs[:15]:
        print("    %.2f  %s  <>  %s   样例:%s" % (jaccard, a, b, ",".join(sample)))

    print("\n结论待判;动手前先 read 真身、按 memory-organization「全库整理」序执行")
    return 0


if __name__ == "__main__":
    sys.exit(main())
