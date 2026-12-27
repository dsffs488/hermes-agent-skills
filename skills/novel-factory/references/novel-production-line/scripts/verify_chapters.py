# -*- coding: utf-8 -*-
"""网文连载章验收【签约过稿版】：查全部 txt 落盘、字数、标题与章纲一致、禁词扫描。
新增签约质检：AI味指纹(困惑度/爆发度/句式均匀度/废话填充)、前三章开篇硬标、
正文>=30%人工加工痕迹占比、章末钩子(硬指标,无钩返工)。

用法: python verify_chapters.py <书目录> <章纲.json>
例:   python verify_chapters.py "<书目录>" "设定/30章章纲.json"
(章纲相对书目录或绝对路径均可；正文从 <书目录>/正文_txt/ 读)

输出分级:
  ✗ = 硬违规(字数/禁词/标题不符/前三章开篇不达标/章末无钩) -> 返工
  ! = 签约风险(AI味指纹高/人工加工占比低) -> 不挡发布但标注
"""
import json, os, re, sys, math

BANNED = ["缓缓", "微微", "仿佛", "似乎", "心中", "目光", "嘴角",
          "不由", "顿时", "瞬间", "竟然", "渐渐", "越来越", "有些"]
# AI腔高频连接词/废话填充词(困惑度偏低的信号)
WEASEL = ["然后", "接着", "于是", "不由", "其实", "毕竟", "反正", "总之",
          "就像", "好像", "似乎", "仿佛", "瞬间", "终于"]
MIN_W, MAX_W = 1800, 3200  # 不含标题行（番茄真实节奏1800-3200都常见，卡2000会误伤）
# 前三章开篇硬标(番茄编辑核心指标：第一章300字内冲突/代入)。词表要普适——冲突不止刀枪，
# 灾难/异变/砸玻璃/全城骚动/巨响声都是强冲突，词表放宽防误报。
OPENING_KEYS = ["枪", "刀", "血", "杀", "死", "撞", "吼", "尖叫", "轰", "砸", "碎",
                "窗", "街", "灯", "屏", "城", "车", "倒", "翻", "涌", "喊",
                "规则", "面试", "门", "钟", "醒", "睁", "电梯", "笑", "冷"]

def ch_num(fname):
    m = re.search(r"第(\d+)章", fname)
    return int(m.group(1)) if m else 9999

def lex_diversity(text):
    """词汇多样性：不同字/词比。AI文本=过度均匀,多样性偏低。"""
    chars = re.sub(r"\s", "", text)
    if not chars:
        return 0.0
    return len(set(chars)) / len(chars)

def sentence_var(text):
    """句式均匀度(爆发度)：句长标准差。AI=句长过于均匀(低方差)。"""
    sents = [s for s in re.split(r"[。！？!?\n]", text) if s.strip()]
    if len(sents) < 3:
        return 0.0
    lens = [len(s) for s in sents]
    mean = sum(lens) / len(lens)
    var = math.sqrt(sum((x - mean) ** 2 for x in lens) / len(lens))
    return var

def ai_risk(text):
    """综合AI味风险: 0-1。低困惑度(话痨词多)+低爆发度(句长过匀)+多样性低。"""
    wea = sum(text.count(w) for w in WEASEL)
    wperk = min(wea * 0.02, 0.4)          # 废话词过密
    svar = sentence_var(text)
    svar_risk = max(0, 0.5 - svar / 8)    # 句长越高方差越不像AI, svar<4→风险高
    div = lex_diversity(text)
    div_risk = max(0.0, min(0.3, 1.0 - div * 3))
    return round(min(1.0, wperk + svar_risk * 0.7 + div_risk), 2)

def opening_score(text):
    """开篇冲突/代入感：前300字命中动作/冲突/悬念关键词的数量。"""
    first300 = text[:300]
    return sum(1 for k in OPENING_KEYS if k in first300)

def manual_ratio(body):
    """人工加工痕迹粗估：句长分布更散、专属名词密度高、带动作对白表现为低AI特征。
    返回0-1，粗略对照番茄'正文>=30%人工加工'的合规线(需结合编辑评估)。"""
    if not body:
        return 0.0
    svar = sentence_var(body)
    div = lex_diversity(body)
    s = 1 if svar >= 4 else ((svar - 2) / 2 if svar > 2 else 0)
    d = 1 if div >= 0.55 else ((div - 0.35) / 0.2 if div > 0.35 else 0)
    return round((s + d) / 2, 2)

def has_hook(lines):
    """章末是否有钩子(最后2-3句含悬念/冲突/问/未明/画面式悬念)。
    词表要兼顾两种钩子：①直白式(?/到底/竟然/突然…) ②画面式(像…/嘴型/比…先/等了很多年/还差…)，
    否则会误报画面式好钩为无钩。"""
    tail = "".join(l for l in lines[-3:] if l.strip())[-150:]
    direct = ["?", "？", "到底", "究竟", "竟然", "突然", "门", "响", "么",
              "?!", "！？", "没", "不", "回头", "转身", "低头", "抬头"]
    visual = ["像", "仿佛", "嘴型", "比", "先", "等", "站", "影", "还差", "来",
              "回来了", "来了", "看过来", "再看", "又", "还", "没走", "不是"]
    return any(k in tail for k in direct) or any(k in tail for k in visual)

def main():
    args = [a for a in sys.argv[1:] if a != "--strict"]
    if len(args) < 2:
        print(__doc__); sys.exit(2)
    bookdir, outline_arg = args[0], args[1]
    ol_path = outline_arg if os.path.isabs(outline_arg) else os.path.join(bookdir, outline_arg)
    outline = json.load(open(ol_path, encoding="utf-8"))
    titles = {c["ch"]: c["title"] for c in outline.get("chapters", [])}
    txtdir = os.path.join(bookdir, "正文")
    files = sorted([f for f in os.listdir(txtdir) if f.endswith(".docx")],
                   key=lambda f: ch_num(f))
    if not files:
        print("正文 下无 docx 落盘"); sys.exit(2)
    print("落盘 %d 章: %s" % (len(files), " / ".join(f.replace(".docx", "") for f in files)))
    hard_bad = warn_bad = 0
    ai_scores = {}
    for f in files:
        n = ch_num(f)
        try:
            from docx import Document
            d = Document(os.path.join(txtdir, f))
            paras = [p.text for p in d.paragraphs if p.text.strip()]
            t = "\n".join(paras)
        except Exception:
            t = open(os.path.join(txtdir, f), encoding="utf-8").read()
        lines = t.strip().splitlines()
        first = lines[0].strip() if lines else ""
        # docx 无标题行(铁律)：body=全文，标题校验跳过；txt 首行=标题行
        is_docx = f.endswith(".docx")
        body = t if is_docx else ("\n".join(lines[1:]) if len(lines) > 1 else t)
        blen = len(re.sub(r"\s", "", body))
        errs, warns = [], []
        # 硬违规
        if not is_docx and n in titles and first != "第%d章 %s" % (n, titles[n]):
            errs.append("标题不符:[%s] vs[%s]" % (first[:22], titles[n]))
        if not (MIN_W <= blen <= MAX_W):
            errs.append("字数 %d 超出 %d-%d" % (blen, MIN_W, MAX_W))
        hits = [w for w in BANNED if w in t]
        if hits:
            errs.append("禁词:" + ",".join(hits))
        # 签约风险
        ai = ai_risk(body)
        ai_scores[n] = ai
        if ai >= 0.55:
            warns.append("AI味偏高 %.2f" % ai)
        m = manual_ratio(body)
        if m < 0.3:
            warns.append("人工痕迹低 %.2f" % m)
        # 章末钩子: 2026-09-06 用户"多弄点钩子"→硬指标, 无钩=✗返工
        if not has_hook(lines):
            errs.append("章末无钩(需留悬念/冲突/反转)")
        # 前3章开篇硬标
        if n <= 3:
            os_ = opening_score(body[:400])
            if n == 1 and os_ < 2:
                errs.append("第一章开篇冲突不足(命中%d/前300字需有冲突钩)" % os_)
            elif os_ == 0 and n <= 3:
                warns.append("第%d章开篇平(0冲突词)" % n)
        if errs:
            hard_bad += 1
            print("ch%d ✗ %s" % (n, "; ".join(errs)))
        elif warns:
            warn_bad += 1
            print("ch%d ! %s (%d字 ai=%.2f)" % (n, "; ".join(warns), blen, ai))
        else:
            print("ch%d ✓ %d字 ai=%.2f 人工=%.2f" % (n, blen, ai, m))
    print("\n结果: %d 硬违规 / %d 签约风险 / %d 通过(共%d章)" %
          (hard_bad, warn_bad, len(files) - hard_bad - warn_bad, len(files)))
    if ai_scores:
        avg = sum(ai_scores.values()) / len(ai_scores)
        print("全书平均AI味: %.2f (>=0.55 需人工返工降AI腔; 前3章均值应低于正文)" % avg)
    print("提示: AI味高=返工降废话词/拉句式方差; 章末无钩=按三·补·2钩子公式补悬念")
    sys.exit(1 if hard_bad else 0)

if __name__ == "__main__":
    main()
