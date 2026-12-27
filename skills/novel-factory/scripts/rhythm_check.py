# EXPIRES: 2027-06-10
"""英文小说节奏门禁（0 元）——抓"不吸引/太拖"。

slop_check 抓词汇 AI 味，本脚本抓**节奏**（编辑说 not engaging 的真因）：
  - 描写动词占比（be/have/seem）过高 = 静态堆砌、没有推力
  - 动作动词占比过低 = 没有事件在发生
  - 反思动词（thought/felt/knew）过多 = 心理旁白替代了行动

阈值来自 HSW 实测（真人网文动作>40%，AI慢稿描写常>70%）：
  描写占比 > 60% → FAIL（太拖）
  动作占比 < 25% → WARN（事件太少）

用法：python rhythm_check.py <file|txt|docx> [--json]
退出码：0 通过 / 1 不过
"""
import json
import re
import sys
import argparse

ACTION = {"ran","jumped","grabbed","pulled","pushed","threw","struck","hit","fell","rose",
          "walked","moved","turned","stood","sat","fled","chased","climbed","leapt","dove",
          "spun","swung","kicked","punched","slashed","cut","broke","shattered","burst",
          "exploded","sprinted","dashed","darted","lunged","lifted","set","put","drew",
          "wrote","took","gave","held","carried","opened","closed","picked","placed","slid",
          "turned","reached","pressed","pulled","dropped","laid","raised","lowered","nodded",
          "shook","flung","tossed","yanked","hauled","slammed","snapped","shoved","grabbed"}
COGNITIVE = {"thought","wondered","realized","knew","understood","believed","remembered",
             "forgot","imagined","considered","decided","chose","hoped","feared","worried",
             "suspected","doubted","trusted","regretted","anticipated","expected","meant",
             "intended","questioned","puzzled","reflected","contemplated"}
BE_HAVE = {"was","were","is","are","been","being","am","had","has","have","seemed",
           "appeared","became","remained","existed","lived","stayed","kept"}


def load_text(path):
    if path.lower().endswith(".docx"):
        try:
            from docx import Document
            d = Document(path)
            return "\n\n".join(p.text.strip() for p in d.paragraphs if p.text.strip())
        except ImportError:
            import zipfile
            from xml.etree import ElementTree as ET
            ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
            with zipfile.ZipFile(path) as z:
                root = ET.fromstring(z.read("word/document.xml"))
            return "\n\n".join("".join(n.text or "" for n in p.iter(ns + "t")) for p in root.iter(ns + "p"))
    return open(path, encoding="utf-8", errors="replace").read()


def analyze(text):
    words = re.findall(r"\b\w+\b", text.lower())
    a = sum(1 for w in words if w in ACTION)
    c = sum(1 for w in words if w in COGNITIVE)
    b = sum(1 for w in words if w in BE_HAVE)
    total = a + c + b or 1
    return {
        "word_count": len(words),
        "action_ratio": round(a / total, 3),
        "reflection_ratio": round(c / total, 3),
        "description_ratio": round(b / total, 3),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    r = analyze(load_text(args.file))
    fails, warns = [], []
    if r["description_ratio"] > 0.60:
        fails.append(f"描写占比 {r['description_ratio']:.0%} >60%（太拖）")
    if r["action_ratio"] < 0.25:
        warns.append(f"动作占比 {r['action_ratio']:.0%} <25%（事件太少）")
    if args.json:
        r["pass"] = not fails
        r["fails"] = fails
        r["warns"] = warns
        print(json.dumps(r, ensure_ascii=False, indent=2))
    else:
        print(f"词数 {r['word_count']} | 动作 {r['action_ratio']:.0%} | 反思 {r['reflection_ratio']:.0%} | 描写 {r['description_ratio']:.0%}")
        if warns:
            print("⚠ " + "; ".join(warns))
        if fails:
            print("✗ 不通过: " + "; ".join(fails))
        else:
            print("✓ 通过")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
