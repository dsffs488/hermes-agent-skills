# EXPIRES: 2027-06-10
"""AI 味机检（0 元）——英文小说稿过门用。

判据来自 humanizer 技能的 tell 表，压成 4 个可量化指标：
  1. closer 密度：段落末尾「短句 + 判断词」= 格言收尾，AI 最爱
  2. 数字密度：精确数字堆砌（$349.00 / 9:34 / 二十九年）
  3. 平均句长：AI 偏长（17+ 词），人写 12-15
  4. 段落形状：段长方差过小 = 同一模板批量生成

用法：
  python ai_tell_check.py <file.md|file.txt|file.docx> [--max-closers 2] [--max-nums 8]
  退出码 0 = 通过；1 = 超阈值（打印哪条不过）
"""
import re
import sys


def load_text(path):
    if path.lower().endswith(".docx"):
        try:
            from docx import Document
            d = Document(path)
            return "\n\n".join(p.text.strip() for p in d.paragraphs if p.text.strip())
        except ImportError:
            # 无 python-docx 时直接读 zip 里的 XML
            import zipfile
            from xml.etree import ElementTree as ET
            ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
            with zipfile.ZipFile(path) as z:
                root = ET.fromstring(z.read("word/document.xml"))
            out = []
            for p in root.iter(ns + "p"):
                t = "".join(n.text or "" for n in p.iter(ns + "t")).strip()
                if t:
                    out.append(t)
            return "\n\n".join(out)
    return open(path, encoding="utf-8", errors="replace").read()


CLOSER_WORDS = re.compile(
    r"\b(only|never|always|same|enough|nobody|everything|nothing|truth|"
    r"nobody|everyone|most people|the way a|that is what)\b", re.I)
NUM_PAT = re.compile(
    r"\$[\d,]+(?:\.\d\d)?|\b\d{1,2}:\d{2}\b|\b[A-Z]?\d[\d\-,:]{3,}\b")


def check(text, max_closers=2, max_nums=8, verbose=True):
    paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    # 去掉章节标题行
    paras = [p for p in paras if not re.match(r"(?i)^chapter\s+\d+", p)]
    sents = [s for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]
    words_per_sent = [len(s.split()) for s in sents]
    avg_len = sum(words_per_sent) / max(1, len(words_per_sent))

    nums = NUM_PAT.findall(text)

    closers = []
    for p in paras:
        ss = [s for s in re.split(r"(?<=[.!?])\s+", p) if s.strip()]
        if len(ss) >= 2 and len(ss[-1].split()) <= 13 and CLOSER_WORDS.search(ss[-1]):
            closers.append(ss[-1][:90])

    lens = [len(p.split()) for p in paras]
    mean = sum(lens) / max(1, len(lens))
    var = sum((x - mean) ** 2 for x in lens) / max(1, len(lens))
    dial = sum(1 for p in paras if p[:1] in "“\"")

    fails = []
    if len(closers) > max_closers:
        fails.append(f"closer {len(closers)} > {max_closers}")
    if len(nums) > max_nums:
        fails.append(f"精确数字 {len(nums)} > {max_nums}")
    if avg_len > 16:
        fails.append(f"平均句长 {avg_len:.1f} 词 > 16")
    if var < 250 and len(paras) > 20:
        fails.append(f"段长方差 {var:.0f} < 250（段落形状雷同）")

    if verbose:
        print(f"段 {len(paras)} | 句 {len(sents)} | 平均句长 {avg_len:.1f} 词")
        print(f"closer {len(closers)}（限 {max_closers}）| 精确数字 {len(nums)}（限 {max_nums}）| "
              f"对白段 {dial} ({dial * 100 // max(1, len(paras))}%) | 段长方差 {var:.0f}")
        if closers:
            print("  closer 句例:")
            for c in closers[:4]:
                print("   -", c)
        if fails:
            print("✗ 不通过:", "; ".join(fails))
        else:
            print("✓ 通过")
    return fails


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        print(__doc__)
        sys.exit(2)
    mc, mn = 2, 8
    for a in sys.argv[1:]:
        if a.startswith("--max-closers="):
            mc = int(a.split("=")[1])
        elif a.startswith("--max-nums="):
            mn = int(a.split("=")[1])
    fails = check(load_text(args[0]), mc, mn)
    sys.exit(1 if fails else 0)
