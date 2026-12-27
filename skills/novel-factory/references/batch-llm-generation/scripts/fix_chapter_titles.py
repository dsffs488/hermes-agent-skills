# -*- coding: utf-8 -*-
"""把书籍 docx 章节标题统一为「第N章 卷纲标题」（清 ##/错号/占位/汉字编号）。
2026-08-28 实测：鬼局 68/100 等老批次章标题与文件名不符，本脚本一次修齐。
用法: python fix_chapter_titles.py --book <目录> --titles <卷纲标题.json>
titles json 格式: {"1": "门", "2": "守则", ...}（从卷纲 chapters 合并 {ch: title} 生成）
校验: 跑完自动复验，输出"修正 N 章；剩余不一致 M"
"""
import os, re, sys, json
from docx import Document

CN = '零一二三四五六七八九'
def cn2num(s):
    """汉字数字转阿拉伯数字（1-99），失败返回 None"""
    table = {'零':0,'一':1,'二':2,'三':3,'四':4,'五':5,'六':6,'七':7,'八':8,'九':9}
    try:
        if len(s) == 1:
            return table.get(s)
        if len(s) == 2:
            a, b = table.get(s[0]), table.get(s[1])
            return a * 10 + b if a is not None and b is not None else None
        if len(s) == 3 and s[0] in table and s[1] == '十':
            return table[s[0]] * 10 + table.get(s[2], 0)
        if len(s) == 2 and s[0] == '十':
            return 10 + table.get(s[1], 0)
        if s == '十':
            return 10
    except Exception:
        return None
    return None

def parse_ch(text):
    """从标题字符串提取章号（阿拉伯/汉字），失败返回 None"""
    t = text.strip()
    t = re.sub(r'^#+\s*', '', t).strip()
    m = re.search(r'第\s*(\d+)\s*章', t)
    if m:
        return int(m.group(1)), t
    m = re.search(r'第\s*([一二三四五六七八九]+)\s*章', t)
    if m:
        n = cn2num(m.group(1))
        if n:
            return n, t
    return None, t

def looks_like_title(text):
    t = text.strip()
    if t.startswith('#'):
        return True
    if t.startswith('第') and len(t) < 20 and ('章' in t[:10] or 'X' in t[:6]):
        return True
    return False

def fix_book(src_dir, titles):
    fixed = 0
    for f in os.listdir(src_dir):
        m = re.match(r'第(\d+)章', f)
        if not m:
            continue
        n = int(m.group(1))
        if str(n) not in titles:
            continue
        path = os.path.join(src_dir, f)
        d = Document(path)
        paras = [p for p in d.paragraphs if p.text.strip()]
        if not paras:
            continue
        new_title = f'第{n}章 {titles[str(n)]}'.strip()
        first = paras[0]
        if first.text.strip().startswith(f'第{n}章'):
            continue  # 已正确
        title_n, _ = parse_ch(first.text)
        if title_n is not None or looks_like_title(first.text):
            for r in first.runs:
                r.text = ''
            if first.runs:
                first.runs[0].text = new_title
            else:
                first.add_run(new_title)
            first.style = d.styles['Heading 1']
        else:
            new_p = d.paragraphs[0].insert_paragraph_before(new_title)
            new_p.style = d.styles['Heading 1']
        d.save(path)
        fixed += 1
    return fixed

if __name__ == '__main__':
    args = sys.argv[1:]
    def get(flag, default=''):
        return args[args.index(flag) + 1] if flag in args else default
    book = get('--book')
    titles_path = get('--titles')
    titles = json.load(open(titles_path, encoding='utf-8'))
    fixed = fix_book(book, titles)
    bad = []
    for f in sorted(os.listdir(book), key=lambda x: int(re.search(r'第(\d+)章', x).group(1)) if re.match(r'第\d+章', x) else 999):
        m = re.match(r'第(\d+)章', f)
        if not m:
            continue
        n = int(m.group(1))
        d = Document(os.path.join(book, f))
        first = [p for p in d.paragraphs if p.text.strip()]
        if first and not first[0].text.strip().startswith(f'第{n}章'):
            bad.append((f, first[0].text.strip()[:30]))
    print(f'修正 {fixed} 章；剩余不一致 {len(bad)}')
    for f, t in bad[:10]:
        print(f'  ⚠️ {f}: {t}')