# -*- coding: utf-8 -*-
"""novel-distiller —— 把好稿蒸馏成可复用技法卡与本地文笔样本库。

纯标准库（docx 用 zipfile 直读 word/document.xml，不装 python-docx）。

产出三样：
  1. style-profile.json  机器可读的风格指纹（句长分布 / 对话占比 / 标点密度 / 高频词 / 钩子类型）
  2. 技法卡片.md          人可读、可直接塞进写作 prompt 的硬规则
  3. samples.md          代表性段落，按「对话 / 动作 / 钩子」分类取样

用法：
  python distill.py <语料目录> --out <输出目录> [--top-n 20] [--max-chapters 200]
  python distill.py <语料目录> --dry-run          # 只统计不写文件
"""
import argparse
import io
import json
import os
import re
import statistics
import sys
import zipfile
from collections import Counter
from datetime import datetime

CJK = re.compile(r"[\u4e00-\u9fff]")
DIALOG = re.compile(r"[“「『\"]([^”」』\"]{2,200})[”」』\"]")
SENT_SPLIT = re.compile(r"[。！？…]+")
PARA_SPLIT = re.compile(r"\n\s*\n")

# 感官词（粗表，够用；要精调直接改这里）
SENSES = {
    "视觉": "看 望 盯 扫 瞥 亮 暗 颜色 光 影 血 白 黑 红".split(),
    "听觉": "听 响 声 静 炸 嗡 咔 噼 吼 喊 呼吸".split(),
    "触觉": "冷 热 疼 痛 麻 硬 软 湿 干 黏 抖".split(),
    "嗅觉": "味 臭 腥 香 呛 焦".split(),
}
# 章末钩子信号词
HOOK_SIGNALS = {
    "疑问": ["？", "?", "吗", "什么", "谁", "为什么", "怎么"],
    "反转": ["却", "突然", "没想到", "竟然", "反而", "结果", "但是"],
    "悬置": ["…", "...", "——", "还没", "尚未", "没等"],
    "动作中断": ["一脚", "一把", "猛地", "刚要", "正要", "话没说完"],
}
# 高频词停用表（避免满屏都是"我们""就是"）
STOP = set("""的 了 是 在 我 你 他 她 它 们 这 那 就 都 也 和 与 不 没 有 人 一个 上 下 里 中
说 着 过 来 去 到 得 地 很 太 更 最 又 还 只 把 被 给 让 从 向 对 为 以 于 而 但 却 就 如果 因为 所以
自己 什么 怎么 这样 那样 一下 一起 已经 还是 不是 就是 可以 没有 知道 时候 现在 然后""".split())


# ---------------- 读文本 ----------------
def read_docx(path):
    """从 docx 里抽纯文本，段落用空行分隔。不需要 python-docx。"""
    try:
        with zipfile.ZipFile(path) as z:
            xml = z.read("word/document.xml").decode("utf-8", "ignore")
    except Exception as e:
        print("  [!] docx 读取失败 %s: %s" % (os.path.basename(path), e))
        return ""
    xml = re.sub(r"<w:p[ >]", "\n<w:p ", xml)
    xml = re.sub(r"<w:br[^>]*/>", "\n", xml)
    xml = re.sub(r"<[^>]+>", "", xml)
    text = (xml.replace("&amp;", "&").replace("&lt;", "<")
               .replace("&gt;", ">").replace("&quot;", '"').replace("&apos;", "'"))
    paras = [p.strip() for p in text.split("\n")]
    return "\n\n".join(p for p in paras if p)


CHAP_NAME = re.compile(r"(第\s*\d+\s*章|ch\s*\d{2,}|\b\d{3}\b)")


def collect(root, max_chapters, allow_all=False):
    files = []
    for dirpath, _dirs, names in os.walk(root):
        for n in names:
            if n.lower().endswith((".txt", ".md", ".docx")):
                if n.startswith("~$"):
                    continue
                # 只要看着像章节的文件，避免把报告/设定混进风格统计
                if not allow_all and not CHAP_NAME.search(os.path.splitext(n)[0]):
                    continue
                files.append(os.path.join(dirpath, n))
    # 按文件名里的章号排序，没有章号的排后面
    def key(p):
        m = re.search(r"(\d+)", os.path.basename(p))
        return (0, int(m.group(1))) if m else (1, 0)
    files.sort(key=key)
    return files[:max_chapters]


def load_text(p):
    if p.lower().endswith(".docx"):
        return read_docx(p)
    for enc in ("utf-8-sig", "utf-8", "gbk"):
        try:
            return io.open(p, encoding=enc).read()
        except UnicodeDecodeError:
            continue
    print("  [!] 编码无法识别，跳过:", os.path.basename(p))
    return ""


# ---------------- 指标 ----------------
def chapter_metrics(name, text):
    body = re.sub(r"(?m)^\s*第\s*\d+\s*章[^\n]*\n", "", text, count=1)
    cjk = len(CJK.findall(body))
    if cjk < 50:
        return None
    paras = [p.strip() for p in PARA_SPLIT.split(body) if p.strip()]
    sents = [s.strip() for s in SENT_SPLIT.split(body) if s.strip()]
    sent_lens = [len(CJK.findall(s)) for s in sents]
    sent_lens = [x for x in sent_lens if x > 0]
    dlg_chars = sum(len(CJK.findall(m)) for m in DIALOG.findall(body))
    counts = Counter()
    for m in re.finditer(r"[\u4e00-\u9fff]{2,6}", body):
        w = m.group(0)
        if w in STOP or len(w) < 2:
            continue
        counts[w] += 1
    sense_hits = {k: sum(body.count(w) for w in v) for k, v in SENSES.items()}
    tail = "\n".join(paras[-2:]) if paras else ""
    last = paras[-1] if paras else ""
    hook = "陈述"
    # 顺序有讲究：疑问 > 悬置 > 反转 > 动作中断 > 陈述
    if ("？" in last) or ("?" in last):
        hook = "疑问"
    elif last.rstrip().endswith(("…", "...", "——", "—")):
        hook = "悬置"
    elif any(s in tail for s in HOOK_SIGNALS["反转"]):
        hook = "反转"
    elif (last and not last.rstrip().endswith(("。", "！", "!", "」", "”"))) or \
         any(s in tail for s in HOOK_SIGNALS["动作中断"]):
        hook = "动作中断"
    return {
        "file": os.path.basename(name),
        "cjk": cjk,
        "paras": len(paras),
        "para_avg": round(cjk / max(1, len(paras)), 1),
        "sents": len(sents),
        "sent_median": statistics.median(sent_lens) if sent_lens else 0,
        "sent_p90": sorted(sent_lens)[int(len(sent_lens) * 0.9)] if sent_lens else 0,
        "dialog_ratio": round(dlg_chars / cjk, 3),
        "words": counts.most_common(30),
        "sense": sense_hits,
        "hook": hook,
        "tail": tail[:120],
        "paras_list": paras,
    }


def aggregate(metrics):
    ms = [m for m in metrics if m]
    if not ms:
        return None
    n = len(ms)
    agg = {
        "chapters": n,
        "cjk_total": sum(m["cjk"] for m in ms),
        "cjk_median": statistics.median(m["cjk"] for m in ms),
        "para_avg_median": statistics.median(m["para_avg"] for m in ms),
        "sent_median": statistics.median(m["sent_median"] for m in ms),
        "sent_p90_median": statistics.median(m["sent_p90"] for m in ms),
        "dialog_ratio_median": round(statistics.median(m["dialog_ratio"] for m in ms), 3),
        "hook_dist": dict(Counter(m["hook"] for m in ms)),
        "sense_total": {k: sum(m["sense"][k] for m in ms) for k in SENSES},
        "top_words": Counter(),
    }
    for m in ms:
        agg["top_words"].update(dict(m["words"]))
    agg["top_words"] = agg["top_words"].most_common(40)
    agg["sense_per_1000"] = {k: round(v / agg["cjk_total"] * 1000, 2)
                             for k, v in agg["sense_total"].items()}
    return agg


# ---------------- 取样 ----------------
def pick_samples(ms, top_n):
    """按「对话密集 / 动作密集 / 钩子强」三类各取样"""
    def dialog_score(m):
        return m["dialog_ratio"]

    def action_score(m):
        return m["sense"]["触觉"] + m["sense"]["听觉"]

    def hook_score(m):
        return 1 if m["hook"] in ("反转", "疑问", "悬置", "动作中断") else 0

    out = {}
    for label, fn in (("对话", dialog_score), ("动作", action_score), ("钩子", hook_score)):
        ranked = sorted(ms, key=fn, reverse=True)[:max(2, top_n // 3)]
        picked = []
        for m in ranked:
            paras = [p for p in m["paras_list"] if 40 <= len(CJK.findall(p)) <= 200]
            if paras:
                # 取该章中位长度附近的一段
                paras.sort(key=lambda p: abs(len(CJK.findall(p)) - 90))
                picked.append({"from": m["file"], "text": paras[0]})
        out[label] = picked
    return out


# ---------------- 输出 ----------------
def write_profile(path, agg, samples):
    data = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "chapters": agg["chapters"],
        "cjk_total": agg["cjk_total"],
        "cjk_median_per_chapter": agg["cjk_median"],
        "paragraph_avg_chars": agg["para_avg_median"],
        "sentence_median_chars": agg["sent_median"],
        "sentence_p90_chars": agg["sent_p90_median"],
        "dialog_ratio_median": agg["dialog_ratio_median"],
        "hook_distribution": agg["hook_dist"],
        "sense_per_1000_chars": agg["sense_per_1000"],
        "top_words": agg["top_words"][:30],
        "samples_count": {k: len(v) for k, v in samples.items()},
    }
    with io.open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    return data


def write_cards(path, d, agg):
    hooks = "、".join("%s %d 章" % (k, v) for k, v in
                     sorted(agg["hook_dist"].items(), key=lambda kv: -kv[1]))
    lines = [
        "# 技法卡片（由 novel-distiller 自动生成）",
        "",
        "> 生成时间：%s　语料：%d 章 / %d 汉字" % (d["generated_at"], d["chapters"], d["cjk_total"]),
        "> 用途：写新章前把本卡贴进 prompt，作为硬约束。**这是从你自己稿子里量出来的，不是通用建议。**",
        "",
        "## 一、必须命中的硬指标",
        "",
        "| 指标 | 你的实际值 | 写作时怎么用 |",
        "|---|---|---|",
        "| 单章汉字数（中位） | %d | 目标区间 ±15%%：%d–%d |" % (
            d["cjk_median_per_chapter"],
            int(d["cjk_median_per_chapter"] * 0.85), int(d["cjk_median_per_chapter"] * 1.15)),
        "| 平均段长 | %.0f 字 | 超过 1.6 倍就拆段 |" % d["paragraph_avg_chars"],
        "| 句长中位 | %.0f 字 | 长句连续 3 句以上要断 |" % d["sentence_median_chars"],
        "| 句长 P90 | %.0f 字 | 这是你的上限，别常态写超 |" % d["sentence_p90_chars"],
        "| 对话占比 | %.0f%% | 低于 %d%% 说明这章在讲设定，不是讲故事 |" % (
            d["dialog_ratio_median"] * 100, int(d["dialog_ratio_median"] * 70)),
        "",
        "## 二、感官密度（每 1000 字出现次数）",
        "",
        "| 感官 | 次数 | 判断 |",
        "|---|---|---|",
    ]
    for k, v in d["sense_per_1000_chars"].items():
        lines.append("| %s | %.2f | %s |" % (k, v, "偏低，补一处" if v < 0.5 else "正常"))
    lines += [
        "",
        "## 三、你的高频词（写的时候别反复用）",
        "",
        "、".join("%s(%d)" % (w, c) for w, c in agg["top_words"][:20]),
        "",
        "> **上面这些词是「你自己用滥的」**，比通用 AI 套话表更准。生成时把前 10 个列进禁用词。",
        "",
        "## 四、章末钩子分布",
        "",
        hooks or "（未识别）",
        "",
        "钩子类型不均衡时，说明你在重复同一种收尾。建议强制轮换：疑问 → 反转 → 悬置 → 动作中断。",
        "",
        "## 五、自检清单（交付前逐条打勾）",
        "",
        "- [ ] 字数在 %d–%d 之间" % (int(d["cjk_median_per_chapter"] * 0.85), int(d["cjk_median_per_chapter"] * 1.15)),
        "- [ ] 对话占比 ≥ %d%%" % int(d["dialog_ratio_median"] * 70),
        "- [ ] 前三段之内出现具体动作或对话（不是背景介绍）",
        "- [ ] 章末钩子不是「陈述」型",
        "- [ ] 高频词前 10 个没有反复出现",
        "- [ ] 至少两处感官描写（不只视觉）",
        "",
    ]
    with io.open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines))


def write_samples(path, samples):
    lines = ["# 本地文笔样本库", "",
             "> 用途：批量生成时贴 2–3 段做 few-shot，比抽象规则更能锁住语气。",
             "> 这些段落来自你自己的稿子，不是范文。", ""]
    for label, items in samples.items():
        lines += ["## %s类（%d 段）" % (label, len(items)), ""]
        for it in items:
            lines += ["**取自 %s**" % it["from"], "", it["text"].replace("\n", " "), ""]
    with io.open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines))


def main():
    ap = argparse.ArgumentParser(description="小说风格蒸馏器")
    ap.add_argument("corpus", help="语料目录（递归找 txt/md/docx）")
    ap.add_argument("--out", default=None, help="输出目录，默认 <corpus>/_蒸馏")
    ap.add_argument("--top-n", type=int, default=18, help="样本条数")
    ap.add_argument("--max-chapters", type=int, default=200)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--all", action="store_true", help="连非章节名文件一起统计")
    a = ap.parse_args()

    if not os.path.isdir(a.corpus):
        print("[x] 目录不存在:", a.corpus)
        return 2

    files = collect(a.corpus, a.max_chapters, a.all)
    print("发现语料 %d 个文件" % len(files))
    metrics = []
    for p in files:
        t = load_text(p)
        m = chapter_metrics(os.path.basename(p), t)
        if m:
            metrics.append(m)
            print("  %-22s %5d 汉字  对话 %4.1f%%  钩子=%s"
                  % (m["file"][:22], m["cjk"], m["dialog_ratio"] * 100, m["hook"]))
    agg = aggregate(metrics)
    if not agg:
        print("[x] 没有可用语料（单章 <50 汉字的不计入）")
        return 2

    samples = pick_samples(metrics, a.top_n)
    out = a.out or os.path.join(a.corpus, "_蒸馏")
    print("\n汇总：%d 章 / %d 汉字 / 句长中位 %.0f / 对话占比 %.1f%%"
          % (agg["chapters"], agg["cjk_total"], agg["sent_median"],
             agg["dialog_ratio_median"] * 100))

    if a.dry_run:
        print("[dry-run] 不写文件。预计输出到:", out)
        return 0

    os.makedirs(out, exist_ok=True)
    d = write_profile(os.path.join(out, "style-profile.json"), agg, samples)
    write_cards(os.path.join(out, "技法卡片.md"), d, agg)
    write_samples(os.path.join(out, "samples.md"), samples)
    print("[ok] 已写出 3 个文件到:", out)
    for f in ("style-profile.json", "技法卡片.md", "samples.md"):
        print("   %-22s %d 字节" % (f, os.path.getsize(os.path.join(out, f))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
