# -*- coding: utf-8 -*-
"""《深夜订单》正文验收 v2：破AI检测指纹（科学指标版）
爆发度=句长CV；困惑度近似=词汇多样性(unique chars/总字)；短句占比=碎句化检测。
用法: python check_deeporder_ai.py <正文目录>
"""
import os, re, sys, statistics

FORBID = ["缓缓","微微","仿佛","似乎","心中","目光","嘴角","不由","顿时","瞬间","竟然","渐渐","越来越","有些"]

def check_file(path):
    from docx import Document
    paras = [p.text.strip() for p in Document(path).paragraphs if p.text.strip()]
    text = "".join(paras)
    m = re.search(r"第(\d+)章", os.path.basename(path))
    n = int(m.group(1)) if m else 0
    l = len(text)
    iss = []
    # 字数范围（错落设计下允许1200-3300；真问题只标<1200或>3300）
    if l < 1200: iss.append(f"过短{l}")
    elif l > 3300: iss.append(f"过长{l}")
    fb = [w for w in FORBID if w in text]
    if fb: iss.append(f"禁词{fb}")
    if re.search(r"不是.{1,10}而是", text): iss.append("不是X而是Y")
    dash = text.count("——")
    if dash > 5: iss.append(f"破折{dash}")
    sents = [s.strip() for s in re.split(r"[。！？!?\n…]", text) if len(s.strip())>=2]
    lens = [len(s) for s in sents]
    mean = sum(lens)/len(lens) if lens else 0
    cv = (statistics.pvariance(lens)**0.5/mean) if mean and len(lens)>1 else 0
    short_ratio = sum(1 for x in lens if x<10)/len(lens) if lens else 0
    # 词汇多样性（近似困惑度）：唯一字符数/总字数
    uniq = len(set(text))/l if l else 0
    if cv < 0.48: iss.append(f"句长匀{cv:.2f}")
    if short_ratio > 0.55: iss.append(f"碎句多{short_ratio:.0%}")
    if uniq < 0.155: iss.append(f"词汇单调{uniq:.2f}")
    dialog = len(re.findall(r"[“”]", text))
    return {"ch": n, "l": l, "para": len(paras), "cv": round(cv,2), "short": round(short_ratio,2),
            "uniq": round(uniq,3), "dia": dialog, "dash": dash, "iss": iss}

if __name__ == "__main__":
    d = sys.argv[1] if len(sys.argv)>1 else r"$WORK_DIR\小说\深夜订单，收件人已不在-番茄\正文"
    files = sorted([f for f in os.listdir(d) if f.endswith(".docx")], key=lambda f:int(re.search(r"第(\d+)章", f).group(1)))
    print(f"{'章':<5}{'字数':<6}{'段':<4}{'句CV':<6}{'短句%':<7}{'词多样':<7}{'对白':<5}问题")
    bad=0
    for f in files:
        r = check_file(os.path.join(d,f))
        if r["iss"]: bad+=1
        print(f"ch{r['ch']:<3}{r['l']:<6}{r['para']:<4}{r['cv']:<6}{r['short']:<7}{r['uniq']:<7}{r['dia']:<5}{';'.join(r['iss']) if r['iss'] else 'OK'}")
    print(f"\n共{len(files)}章, {len(files)-bad}通过, {bad}需改")