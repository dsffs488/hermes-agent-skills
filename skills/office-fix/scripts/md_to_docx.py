# -*- coding: utf-8 -*-
"""Markdown -> docx（中文排版，够用即可）。

用法：
  py md_to_docx.py <input.md> [output.docx]

支持：# ~ ###### 标题、段落、**粗体**、`行内代码`、有序/无序列表（含缩进）、
     | 表格 |（首行表头）、``` 代码块```、--- 分隔线、> 引用。
不支持：图片、脚注、嵌套表格、HTML。表格列数取首行，多余列丢弃、缺列补空。

坑：
  1. 中文必须显式设字体（eastAsia），否则 Word 用默认西文字体显示中文会变成等线/宋体混杂。
  2. 表格要用 'Table Grid' 样式，否则 Word 里没有边框——看着像没画表。
  3. 代码块用等宽字体 Consolas，且不解析 ** 与 `，否则命令里的星号会被吃掉。
"""
import os
import re
import sys

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor

CJK = "微软雅黑"
MONO = "Consolas"


def _set_font(run, name=CJK, size=None, bold=None, color=None):
    run.font.name = name
    run._element.rPr.rFonts.set(qn("w:eastAsia"), name)
    if size is not None:
        run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    if color is not None:
        run.font.color.rgb = RGBColor(*color)


INLINE = re.compile(r"(\*\*.+?\*\*|`[^`]+`)")


def _add_inline(par, text, base_size=10.5, base_bold=False):
    """把 **粗体** 与 `代码` 拆成 run。"""
    for seg in INLINE.split(text):
        if not seg:
            continue
        if seg.startswith("**") and seg.endswith("**") and len(seg) > 4:
            inner = seg[2:-2]
            # 粗体里套行内代码（如 **只删 `archive-v0`**）要拆开，否则反引号原样落进 Word
            for part in re.split(r"(`[^`]+`)", inner):
                if not part:
                    continue
                if part.startswith("`") and part.endswith("`") and len(part) > 2:
                    r = par.add_run(part[1:-1])
                    _set_font(r, MONO, base_size - 0.5, bold=True, color=(0xC0, 0x39, 0x2B))
                else:
                    r = par.add_run(part)
                    _set_font(r, CJK, base_size, bold=True)
        elif seg.startswith("`") and seg.endswith("`") and len(seg) > 2:
            r = par.add_run(seg[1:-1])
            _set_font(r, MONO, base_size - 0.5, bold=base_bold, color=(0xC0, 0x39, 0x2B))
        else:
            r = par.add_run(seg)
            _set_font(r, CJK, base_size, bold=base_bold)


def _flush_table(doc, rows):
    if not rows:
        return
    cells = [[c.strip() for c in r.strip().strip("|").split("|")] for r in rows]
    # 丢掉 |---|---| 分隔行
    cells = [c for c in cells if not all(re.fullmatch(r":?-{2,}:?", x or "-") for x in c)]
    if not cells:
        return
    ncol = max(len(c) for c in cells)
    t = doc.add_table(rows=len(cells), cols=ncol)
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, row in enumerate(cells):
        for j in range(ncol):
            txt = row[j] if j < len(row) else ""
            par = t.cell(i, j).paragraphs[0]
            par.paragraph_format.space_before = Pt(1)
            par.paragraph_format.space_after = Pt(1)
            _add_inline(par, txt, base_size=9, base_bold=(i == 0))
    doc.add_paragraph()


def convert(src, dst):
    lines = open(src, encoding="utf-8").read().splitlines()
    doc = Document()
    st = doc.styles["Normal"]
    st.font.name = CJK
    st.font.size = Pt(10.5)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), CJK)

    i, n = 0, len(lines)
    table_buf, code_buf, in_code = [], [], False

    while i < n:
        ln = lines[i]
        s = ln.strip()

        if s.startswith("```"):
            if in_code:
                par = doc.add_paragraph()
                par.paragraph_format.space_before = Pt(3)
                par.paragraph_format.space_after = Pt(3)
                for k, cl in enumerate(code_buf):
                    r = par.add_run(cl + ("\n" if k < len(code_buf) - 1 else ""))
                    _set_font(r, MONO, 9, color=(0x33, 0x33, 0x33))
                code_buf, in_code = [], False
            else:
                if table_buf:
                    _flush_table(doc, table_buf)
                    table_buf = []
                in_code = True
            i += 1
            continue
        if in_code:
            code_buf.append(ln)
            i += 1
            continue

        if s.startswith("|") and s.endswith("|"):
            table_buf.append(s)
            i += 1
            continue
        if table_buf:
            _flush_table(doc, table_buf)
            table_buf = []

        if not s:
            i += 1
            continue
        if re.fullmatch(r"-{3,}|\*{3,}|_{3,}", s):
            i += 1
            continue

        m = re.match(r"^(#{1,6})\s+(.*)$", s)
        if m:
            lvl = len(m.group(1))
            txt = re.sub(r"\*\*(.+?)\*\*", r"\1", m.group(2))
            txt = re.sub(r"`([^`]+)`", r"\1", txt)
            h = doc.add_heading(level=min(lvl, 4))
            h.alignment = WD_ALIGN_PARAGRAPH.LEFT
            r = h.add_run(txt)
            _set_font(r, CJK, {1: 18, 2: 15, 3: 13, 4: 11.5}.get(lvl, 11), bold=True,
                      color=(0x1F, 0x38, 0x64))
            i += 1
            continue

        if s.startswith(">"):
            par = doc.add_paragraph()
            par.paragraph_format.left_indent = Pt(18)
            _add_inline(par, s.lstrip("> ").strip(), base_size=9.5)
            i += 1
            continue

        m = re.match(r"^(\s*)([-*+]|\d+\.)\s+(.*)$", ln)
        if m:
            indent = len(m.group(1)) // 2
            numbered = bool(re.match(r"\d+\.", m.group(2)))
            style = "List Number" if numbered else "List Bullet"
            try:
                par = doc.add_paragraph(style=style)
            except KeyError:
                par = doc.add_paragraph()
            par.paragraph_format.left_indent = Pt(18 + indent * 14)
            par.paragraph_format.space_before = Pt(1)
            par.paragraph_format.space_after = Pt(1)
            _add_inline(par, m.group(3))
            i += 1
            continue

        par = doc.add_paragraph()
        par.paragraph_format.space_before = Pt(2)
        par.paragraph_format.space_after = Pt(2)
        _add_inline(par, s)
        i += 1

    if table_buf:
        _flush_table(doc, table_buf)
    if code_buf:
        par = doc.add_paragraph()
        r = par.add_run("\n".join(code_buf))
        _set_font(r, MONO, 9, color=(0x33, 0x33, 0x33))

    doc.save(dst)
    return dst


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    src = sys.argv[1]
    dst = sys.argv[2] if len(sys.argv) > 2 else os.path.splitext(src)[0] + ".docx"
    convert(src, dst)
    print("OK ->", os.path.abspath(dst), os.path.getsize(dst), "bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
