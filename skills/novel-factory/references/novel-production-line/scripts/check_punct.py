# -*- coding: utf-8 -*-
"""《深夜订单》标点/格式规范检查——番茄"格式混乱类"红线自查。
查：半角标点混入、引号不统一、破折号/省略号格式、连续标点、段尾无标点等。
用法: python check_punct.py <正文目录>
"""
import os, re, sys

def check(path):
    from docx import Document
    paras = [p.text.strip() for p in Document(path).paragraphs if p.text.strip()]
    text = "".join(paras)
    n = int(re.search(r"第(\d+)章", os.path.basename(path)).group(1))
    iss = []
    # 1. 半角逗号/句号/问号/叹号（中文文本里混入半角）
    half = {}
    for ch, name in [(",","半角逗号"),(".","半角句号"),("!","半角叹号"),("?","半角问号"),(";","半角分号"),(":","半角冒号")]:
        # 排除数字/英文中的（如 78.5, 3.14）
        cnt = 0
        for m in re.finditer(re.escape(ch), text):
            i = m.start()
            prev = text[i-1] if i>0 else ""
            nxt = text[i+1] if i+1<len(text) else ""
            # 前后是中文则算混入
            if re.match(r"[\u4e00-\u9fff]", prev) or re.match(r"[\u4e00-\u9fff]", nxt):
                cnt += 1
        if cnt: half[name] = cnt
    if half: iss.append(f"半角标点{half}")
    # 2. 引号不统一
    straight = text.count('"')
    if straight: iss.append(f"直引号x{straight}")
    # 4. 省略号格式（... 或 。。。 应为 ……）
    if "..." in text: iss.append(f"三点省略x{text.count('...')}")
    if "。。。" in text: iss.append("句号省略")
    # 5. 连续标点
    if re.search(r"[。！？]{2,}", text): iss.append("连续句号/叹号")
    if re.search(r"！{2,}|？{2,}", text): iss.append("连续叹问")
    # 6. 破折号
    dash = text.count("——")
    if dash > 5: iss.append(f"破折号多x{dash}")
    # 7. 段尾无标点（非法结尾：冒号/引号/分隔符等引导式结尾算合法）
    noend = 0
    legit_end = "。！？…）：、“”‘’「」『』‖.!?"
    for p in paras:
        if p and p[-1] not in legit_end:
            noend += 1
    if noend > 3: iss.append(f"段尾无标点x{noend}")
    # 8. 数字/英文与中文空格混乱
    if re.search(r"[\u4e00-\u9fff] [\u4e00-\u9fff]", text): 
        # 中文之间多余空格
        pass
    # 9. 全角空格/特殊符号
    if "\u3000" in text: iss.append("全角空格")
    return {"ch": n, "len": len(text), "iss": iss}

if __name__ == "__main__":
    d = sys.argv[1]
    files = sorted([f for f in os.listdir(d) if f.endswith(".docx")], key=lambda f:int(re.search(r"第(\d+)章",f).group(1)))
    bad = 0
    for f in files:
        r = check(os.path.join(d,f))
        if r["iss"]:
            bad += 1
            print(f"ch{r['ch']:<3}{r['len']:<6}{'; '.join(r['iss'])}")
    print(f"\n共{len(files)}章, {bad}章有标点/格式问题")