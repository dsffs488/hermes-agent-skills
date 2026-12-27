"""批量小说章节质检：只报告，不改稿。纯标准库。

用法:
  python check_chapters.py books/<book_id> --min-words 1800 --max-words 3200
  python check_chapters.py books/<book_id> --csv qc_report.csv

退出码 0 = 可出货, 1 = 存在 ERROR, 2 = 参数/目录错误。
"""
import argparse
import csv
import json
import re
import sys
from pathlib import Path

CH_RE = re.compile(r"^ch(\d{3,})(?:\..*)?\.(?:md|txt)$", re.I)
CJK_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af]")
LATIN_RE = re.compile(r"[A-Za-z0-9']+")
PLACEHOLDER_RE = re.compile(r"TODO|TBD|【待补】|\[待补\]|XXX|lorem ipsum|\{\{", re.I)

DEFAULT_BANNED = [
    "众所周知", "值得一提的是", "不由得", "仿佛整个世界",
    "在这个瞬间", "总而言之", "首先", "其次", "最后",
    "一时间", "空气仿佛凝固", "眼神中闪过一丝", "嘴角勾起一抹",
    "It is worth noting that", "In conclusion", "little did",
]


def count_words(text: str) -> int:
    """中文按汉字计, 英文按词计, 两者相加."""
    return len(CJK_RE.findall(text)) + len(LATIN_RE.findall(text))


def load_list(path: Path, fallback):
    if not path.exists():
        return list(fallback)
    lines = [x.strip() for x in path.read_text(encoding="utf-8").splitlines()]
    return [x for x in lines if x and not x.startswith("#")] or list(fallback)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("book_dir", help="书目目录, 内含 chapters/ 与 bible/")
    ap.add_argument("--min-words", type=int, default=1500)
    ap.add_argument("--max-words", type=int, default=3500)
    ap.add_argument("--csv", default=None, help="质检报告路径, 默认 <book>/qc_report.csv")
    ap.add_argument("--banned", default=None, help="自定义套话词表, 一行一个")
    args = ap.parse_args()

    book = Path(args.book_dir)
    chdir = book / "chapters"
    if not chdir.is_dir():
        print(f"ERROR: 找不到章节目录 {chdir}", file=sys.stderr)
        return 2

    banned = load_list(Path(args.banned) if args.banned else book / "banned_phrases.txt", DEFAULT_BANNED)
    meta = {}
    meta_path = book / "meta.json"
    if meta_path.exists():
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            print(f"WARN: meta.json 解析失败: {e}")
    lo = int(meta.get("min_words", args.min_words))
    hi = int(meta.get("max_words", args.max_words))

    files = {}
    rows = []

    def add(level, chapter, code, detail):
        rows.append({"level": level, "chapter": chapter, "code": code, "detail": detail})

    for p in sorted(chdir.iterdir()):
        m = CH_RE.match(p.name)
        if not m:
            if p.suffix.lower() in (".md", ".txt") and "abandoned" not in p.name:
                add("WARN", p.name, "NAME", "文件名不符合 chNNN.md 命名约定, 已跳过")
            continue
        num = int(m.group(1))
        files.setdefault(num, []).append(p)

    for num, paths in sorted(files.items()):
        if len(paths) > 1:
            add("ERROR", f"ch{num:03d}", "DUP_NUM", "编号重复: " + ", ".join(x.name for x in paths))

    if not files:
        add("ERROR", "-", "EMPTY", "chapters/ 下没有可识别的章节文件")
    else:
        nums = sorted(files)
        for a, b in zip(nums, nums[1:]):
            for missing in range(a + 1, b):
                add("ERROR", f"ch{missing:03d}", "GAP", f"缺号: ch{a:03d} 与 ch{b:03d} 之间")

    seen_paragraphs = {}
    for num, paths in sorted(files.items()):
        for p in paths:
            text = p.read_text(encoding="utf-8", errors="replace")
            tag = f"ch{num:03d}:{p.name}"
            words = count_words(text)
            if words == 0:
                add("ERROR", tag, "EMPTY", "空章节")
            elif words < lo:
                add("ERROR", tag, "TOO_SHORT", f"{words} 字, 低于下限 {lo}")
            elif words > hi:
                add("WARN", tag, "TOO_LONG", f"{words} 字, 高于上限 {hi}")

            for ph in PLACEHOLDER_RE.findall(text):
                add("ERROR", tag, "PLACEHOLDER", f"残留占位符: {ph}")
                break

            hits = [b for b in banned if b and b.lower() in text.lower()]
            if hits:
                add("WARN", tag, "CLICHE", "AI 套话命中: " + ", ".join(hits[:6]))

            for para in re.split(r"\n\s*\n", text):
                norm = re.sub(r"\s+", "", para)
                if len(norm) < 40:
                    continue
                first = seen_paragraphs.get(norm)
                if first and first != tag:
                    add("ERROR", tag, "COPY_PASTE", f"与 {first} 存在重复段落")
                    break
                seen_paragraphs.setdefault(norm, tag)

    state = book / "bible" / "state.json"
    if not state.exists():
        add("ERROR", "-", "NO_STATE", "缺少 bible/state.json, 一致性无法保证")
    elif files:
        newest = max(p.stat().st_mtime for ps in files.values() for p in ps)
        if state.stat().st_mtime < newest:
            add("ERROR", "-", "STALE_STATE", "state.json 落后于最新章节, 请先回写状态")
        else:
            try:
                s = json.loads(state.read_text(encoding="utf-8"))
                last = str(s.get("last_chapter", ""))
                if f"ch{max(files):03d}" not in last:
                    add("WARN", "-", "STATE_MISMATCH", f"last_chapter={last!r}, 最新章为 ch{max(files):03d}")
            except json.JSONDecodeError as e:
                add("ERROR", "-", "BAD_STATE", f"state.json 非法 JSON: {e}")

    out = Path(args.csv) if args.csv else book / "qc_report.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["level", "chapter", "code", "detail"])
        w.writeheader()
        w.writerows(rows)

    errors = [r for r in rows if r["level"] == "ERROR"]
    warns = [r for r in rows if r["level"] == "WARN"]
    print(f"章节数: {len(files)}  字数区间: {lo}-{hi}")
    print(f"ERROR: {len(errors)}  WARN: {len(warns)}  报告: {out}")
    for r in errors[:20]:
        print(f"  [E] {r['chapter']} {r['code']}: {r['detail']}")
    if len(errors) > 20:
        print(f"  ... 另有 {len(errors) - 20} 条 ERROR, 见报告")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
