# -*- coding: utf-8 -*-
"""番茄短故事·投稿包生成：正文.txt -> 投稿 docx。

用法（必须用系统 Python 3.13 全路径，Hermes 自带 3.14 无 python-docx）:
  C:/Users/$USER/AppData/Local/Programs/Python/Python313/python.exe \
      mk_submit_pack.py <投稿包目录> <篇目录1> [篇目录2 ...]

每个 <篇目录> 需含 正文.txt（首行=书名，其余非空行=正文；`第N节 …`/`【…】` 行按小标题处理）。
输出 <投稿包目录>/<书名>.docx，并打印每篇纯汉字数（平台口径≈汉字×1.2）。
"""
import os
import re
import sys

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Pt

CJK = re.compile(r'[\u4e00-\u9fff]')
SEC = re.compile(r'^第[0-9一二三四五六七八九十百]+[节章]')
BAD = re.compile(r'[\\/:*?"<>|]')


def style_run(run, font, size, bold=False):
    run.font.name = font
    run.font.size = Pt(size)
    run.bold = bold
    rpr = run._element.get_or_add_rPr()
    rf = rpr.find(qn('w:rFonts'))
    if rf is None:
        rf = rpr.makeelement(qn('w:rFonts'), {})
        rpr.append(rf)
    for attr in ('w:eastAsia', 'w:ascii', 'w:hAnsi'):
        rf.set(qn(attr), font)


def build_one(src_dir, out_dir):
    src = os.path.join(src_dir, '正文.txt')
    if not os.path.exists(src):
        print('MISSING:', src)
        return None
    with open(src, encoding='utf-8') as fh:
        lines = [ln.strip() for ln in fh]
    lines = [ln for ln in lines if ln]
    if not lines:
        print('EMPTY:', src)
        return None
    title, body = lines[0], lines[1:]

    doc = Document()
    head = doc.add_paragraph()
    head.alignment = WD_ALIGN_PARAGRAPH.CENTER
    style_run(head.add_run(title), '黑体', 16, True)

    for ln in body:
        par = doc.add_paragraph()
        if SEC.match(ln) or ln.startswith('【'):
            par.alignment = WD_ALIGN_PARAGRAPH.LEFT
            style_run(par.add_run(ln), '黑体', 12, True)
            continue
        par.paragraph_format.first_line_indent = Pt(24)
        style_run(par.add_run(ln), '宋体', 12)

    name = BAD.sub('_', title)[:60]
    dst = os.path.join(out_dir, name + '.docx')
    doc.save(dst)
    return name, len(CJK.findall('\n'.join(body))), os.path.getsize(dst)


def main():
    args = sys.argv[1:]
    if len(args) < 2:
        print('usage: mk_submit_pack.py <out_dir> <story_dir> [story_dir ...]')
        return 2
    out_dir, story_dirs = args[0], args[1:]
    os.makedirs(out_dir, exist_ok=True)
    rows = [r for r in (build_one(sd, out_dir) for sd in story_dirs) if r]
    for name, cjk, size in rows:
        print('%-42s cjk=%6d platform~%6d %6.1fKB' % (name, cjk, int(cjk * 1.2), size / 1024.0))
    print('OUT: %s n=%d' % (out_dir, len(rows)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
