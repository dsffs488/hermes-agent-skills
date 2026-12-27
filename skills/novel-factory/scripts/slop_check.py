# EXPIRES: 2027-06-10
"""英文稿 AI 味机检 v2（0 元）——slop detector。

改进来源：NousResearch/autonovel evaluate.py::slop_score（官方项目，MIT）
+ ANTI-SLOP.md 词表。比 v1（ai_tell_check.py）多查：
  - Tier1 禁词（delve/utilize/tapestry...）逐个命中
  - Tier2 可疑词聚簇（一段 3+）
  - Tier3 废话短语（It's worth noting...）
  - em dash 密度（每千词）
  - burstiness：句长变异系数 CV（<0.3 = 机械节奏）
  - 过渡词开场比例
  - 小说专属 AI 陈词（a wave of X washed over / the weight of ...）
  - show-don't-tell 违规（he was angry / she said angrily）
  - 结构 AI tic（not just X, but Y / Those are different things.）

用法：
  python slop_check.py <file.md|txt|docx> [--json] [--max-penalty 3.0]
退出码：0 = penalty <= 阈值（通过）；1 = 超阈值（不通过）
"""
import json
import re
import sys
import argparse

TIER1_BANNED = [
    "delve", "utilize", "leverage", "facilitate", "elucidate",
    "embark", "endeavor", "encompass", "multifaceted", "tapestry",
    "paradigm", "synergy", "synergize", "holistic", "catalyze",
    "catalyst", "juxtapose", "myriad", "plethora",
]
TIER2_SUSPICIOUS = [
    "robust", "comprehensive", "seamless", "seamlessly", "cutting-edge",
    "innovative", "streamline", "empower", "foster", "enhance", "elevate",
    "optimize", "pivotal", "intricate", "profound", "resonate",
    "underscore", "harness", "cultivate", "bolster", "galvanize",
    "cornerstone", "game-changer", "scalable",
]
TIER3_FILLER = [
    r"it'?s worth noting that",
    r"it'?s important to note that",
    r"^importantly,?\s",
    r"^notably,?\s",
    r"^interestingly,?\s",
    r"let'?s dive into",
    r"let'?s explore",
    r"as we can see",
    r"^furthermore,?\s",
    r"^moreover,?\s",
    r"^additionally,?\s",
    r"in today'?s .*(fast-paced|digital|modern)",
    r"at the end of the day",
    r"it goes without saying",
    r"when it comes to",
    r"one might argue that",
    r"not just .+, but",
]
TRANSITION_OPENERS = [
    "however", "furthermore", "additionally", "moreover",
    "nevertheless", "consequently", "nonetheless", "similarly",
]
FICTION_AI_TELLS = [
    r"a sense of \w+",
    r"couldn'?t help but feel",
    r"the weight of \w+",
    r"the air was thick with",
    r"eyes widened",
    r"a wave of \w+ washed over",
    r"a pang of \w+",
    r"heart pounded in (?:his|her|their) chest",
    r"(?:raven|dark|golden|silver) (?:hair|tresses) (?:spilled|cascaded|tumbled|fell)",
    r"piercing (?:blue|green|gray|grey|dark) eyes",
    r"a knowing (?:smile|grin|look|glance)",
    r"(?:he|she|they) felt a (?:surge|rush|wave|pang|flicker) of",
    r"the silence (?:was|hung|stretched|grew) (?:heavy|thick|oppressive|deafening)",
    r"let out a breath (?:he|she|they) didn'?t (?:know|realize)",
    r"something (?:dark|ancient|primal|unnamed) stirred",
]
STRUCTURAL_AI_TICS = [
    r"(?:I'm|I am) not (?:saying|asking|suggesting) .{3,40}(?:I'm|I am) (?:saying|asking|suggesting)",
    r"(?:which|that) means either .{3,40} or ",
    r"[Tt]here'?s a (?:difference|distinction)\.",
    r"[Tt]hose are (?:different|not the same) things\.",
    r"[Nn]ot (?:just|merely|simply) .{3,40}, but ",
    r"[Nn]ot (?:from|by|because of) .{3,40}, but (?:from|by|because)",
]
TELLING_PATTERNS = [
    r"\b(?:he|she|they|I|we|[A-Z]\w+) (?:felt|was|seemed|looked|appeared) (?:angry|sad|happy|scared|nervous|excited|jealous|guilty|anxious|lonely|desperate|furious|terrified|elated|miserable|hopeful|confused|relieved|horrified|disgusted|ashamed|proud|bitter|defeated|triumphant)\b",
    r"\b(?:angrily|sadly|happily|nervously|excitedly|desperately|furiously|anxiously|guiltily|bitterly|wearily|miserably)\b",
]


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
            out = []
            for p in root.iter(ns + "p"):
                t = "".join(n.text or "" for n in p.iter(ns + "t")).strip()
                if t:
                    out.append(t)
            return "\n\n".join(out)
    return open(path, encoding="utf-8", errors="replace").read()


def slop_score(text):
    words = text.lower().split()
    word_count = len(words) or 1

    tier1_hits = []
    for w in TIER1_BANNED:
        c = sum(1 for token in words if token.strip(".,;:!?\"'()") == w)
        if c > 0:
            tier1_hits.append((w, c))

    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    tier2_hits = []
    tier2_cluster_count = 0
    for w in TIER2_SUSPICIOUS:
        c = sum(1 for token in words if token.strip(".,;:!?\"'()") == w)
        if c > 0:
            tier2_hits.append((w, c))
    for para in paragraphs:
        para_lower = para.lower()
        hits_in_para = sum(1 for w in TIER2_SUSPICIOUS if w in para_lower)
        if hits_in_para >= 3:
            tier2_cluster_count += 1

    tier3_hits = []
    for pattern in TIER3_FILLER:
        matches = re.findall(pattern, text, re.IGNORECASE | re.MULTILINE)
        if matches:
            tier3_hits.append((pattern, len(matches)))

    em_dashes = text.count("\u2014") + text.count("--")
    em_dash_density = (em_dashes / word_count) * 1000

    sentences = re.split(r"[.!?]+", text)
    sentences = [s.strip() for s in sentences if len(s.strip().split()) > 2]
    if len(sentences) > 2:
        lengths = [len(s.split()) for s in sentences]
        mean_len = sum(lengths) / len(lengths)
        variance = sum((l - mean_len) ** 2 for l in lengths) / len(lengths)
        std_len = variance ** 0.5
        sentence_length_cv = std_len / mean_len if mean_len > 0 else 0
    else:
        sentence_length_cv = 0.5

    transition_starts = 0
    for para in paragraphs:
        first_word = para.split()[0].lower().strip(".,;:!?\"'()") if para.split() else ""
        if first_word in TRANSITION_OPENERS:
            transition_starts += 1
    transition_ratio = transition_starts / len(paragraphs) if paragraphs else 0

    fiction_tells = []
    for pattern in FICTION_AI_TELLS:
        matches = re.findall(pattern, text, re.IGNORECASE)
        if matches:
            fiction_tells.append((pattern[:40], len(matches)))
    fiction_tell_count = sum(c for _, c in fiction_tells)

    telling_count = 0
    for pattern in TELLING_PATTERNS:
        telling_count += len(re.findall(pattern, text, re.IGNORECASE))

    structural_tics = []
    for pattern in STRUCTURAL_AI_TICS:
        matches = re.findall(pattern, text, re.IGNORECASE)
        if matches:
            structural_tics.append((pattern[:40], len(matches)))
    structural_tic_count = sum(c for _, c in structural_tics)

    penalty = 0.0
    penalty += min(len(tier1_hits) * 1.5, 4.0)
    penalty += min(tier2_cluster_count * 1.0, 2.0)
    penalty += min(sum(c for _, c in tier3_hits) * 0.3, 2.0)
    if em_dash_density > 15:
        penalty += min((em_dash_density - 15) * 0.3, 1.0)
    if sentence_length_cv < 0.3:
        penalty += 1.0
    if transition_ratio > 0.3:
        penalty += min(transition_ratio * 2, 1.0)
    penalty += min(fiction_tell_count * 0.3, 2.0)
    penalty += min(telling_count * 0.2, 1.5)
    penalty += min(structural_tic_count * 0.5, 2.0)
    penalty = min(penalty, 10.0)

    return {
        "word_count": word_count,
        "tier1_hits": tier1_hits,
        "tier2_hits": tier2_hits,
        "tier2_clusters": tier2_cluster_count,
        "tier3_hits": tier3_hits,
        "fiction_ai_tells": fiction_tells,
        "structural_ai_tics": structural_tics,
        "telling_violations": telling_count,
        "em_dash_density": round(em_dash_density, 2),
        "sentence_length_cv": round(sentence_length_cv, 3),
        "transition_opener_ratio": round(transition_ratio, 3),
        "slop_penalty": round(penalty, 2),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--max-penalty", type=float, default=3.0)
    args = ap.parse_args()

    text = load_text(args.file)
    r = slop_score(text)
    fails = []
    if r["tier1_hits"]:
        fails.append(f"Tier1禁词 {len(r['tier1_hits'])} 种")
    if r["tier2_clusters"]:
        fails.append(f"Tier2聚簇 {r['tier2_clusters']} 段")
    if r["tier3_hits"]:
        fails.append(f"Tier3废话 {sum(c for _, c in r['tier3_hits'])} 处")
    if r["fiction_ai_tells"]:
        fails.append(f"小说AI陈词 {sum(c for _, c in r['fiction_ai_tells'])} 处")
    if r["structural_ai_tics"]:
        fails.append(f"结构AI tic {sum(c for _, c in r['structural_ai_tics'])} 处")
    if r["telling_violations"]:
        fails.append(f"show-don't-tell {r['telling_violations']} 处")
    if r["sentence_length_cv"] < 0.3:
        fails.append(f"句长CV {r['sentence_length_cv']} <0.3 机械")
    if r["em_dash_density"] > 15:
        fails.append(f"em-dash {r['em_dash_density']}/千词")
    if r["slop_penalty"] > args.max_penalty:
        fails.append(f"总slop分 {r['slop_penalty']} > {args.max_penalty}")

    if args.json:
        r["pass"] = not fails
        r["fails"] = fails
        print(json.dumps(r, ensure_ascii=False, indent=2))
    else:
        print(f"词数 {r['word_count']} | slop分 {r['slop_penalty']}/10（限 {args.max_penalty}）")
        print(f"句长CV {r['sentence_length_cv']} | em-dash {r['em_dash_density']}/千词 | 过渡词开场 {r['transition_opener_ratio']:.0%}")
        for label, key in [("Tier1", "tier1_hits"), ("Tier2", "tier2_hits"),
                           ("Tier3", "tier3_hits"), ("小说AI陈词", "fiction_ai_tells"),
                           ("结构AI tic", "structural_ai_tics")]:
            if r[key]:
                items = r[key][:6]
                print(f"  [{label}] " + ", ".join(f"{x[0]}({x[1]})" for x in items))
        if r["telling_violations"]:
            print(f"  [show-don't-tell] {r['telling_violations']} 处")
        if fails:
            print("✗ 不通过: " + "; ".join(fails))
        else:
            print("✓ 通过")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
