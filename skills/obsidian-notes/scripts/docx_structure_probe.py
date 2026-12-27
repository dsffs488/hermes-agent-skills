"""Dump a .docx body in TRUE document order (paragraphs + tables interleaved).

Why this exists: python-docx exposes d.paragraphs and d.tables as two independent
sequences, so iterating them separately loses where each table actually sits in the
document. This walks d.element.body children instead and prints tag order, which is
what you need to map a docx onto markdown (Heading 1 -> ##, TABLE -> md table,
1x1 table -> blockquote, toc styles -> drop).

Run with Python313 (has python-docx):
  C:/Users/$USER/AppData/Local/Programs/Python/Python313/python.exe \
      docx_structure_probe.py "D:/下载/某文档.docx"            # outline view
      docx_structure_probe.py "D:/下载/某文档.docx" --text     # + full table cells
      docx_structure_probe.py "D:/下载/某文档.docx" --max 200  # cap printed blocks

Legend:  [i] P(StyleName) text...   /   [i] TABLE RxC  first-cell-text
         (blank paragraphs are skipped; i is the body-child index, not a line number)
"""
import sys

import docx
from docx.table import Table
from docx.text.paragraph import Paragraph


def main(argv):
    args = [a for a in argv[1:] if not a.startswith("--")]
    if not args:
        print(__doc__)
        return 2
    path = args[0]
    show_text = "--text" in argv
    cap = 400
    for i, a in enumerate(argv):
        if a == "--max" and i + 1 < len(argv):
            cap = int(argv[i + 1])

    d = docx.Document(path)
    body = d.element.body
    printed = 0
    n_tbl = 0
    heads = []
    for idx, child in enumerate(body.iterchildren()):
        if printed >= cap:
            print(f"... capped at {cap} blocks")
            break
        tag = child.tag.split("}")[-1]
        if tag == "p":
            p = Paragraph(child, d)
            text = p.text.strip()
            if not text:
                continue
            style = p.style.name if p.style is not None else "?"
            if style.startswith("Heading"):
                heads.append((style, text))
            print(f"[{idx}] P({style}) {text[:120]}")
            printed += 1
        elif tag == "tbl":
            tb = Table(child, d)
            n_tbl += 1
            first = tb.rows[0].cells[0].text.strip().replace("\n", " / ")[:40] if tb.rows else ""
            print(f"[{idx}] TABLE {len(tb.rows)}x{len(tb.columns)}  first='{first}'")
            printed += 1
            if show_text:
                for r in tb.rows:
                    cells = [c.text.strip().replace("\n", " / ") for c in r.cells]
                    print("      | " + " | ".join(cells))

    print("\n--- summary ---")
    print(f"paragraphs+blocks printed: {printed}   tables: {n_tbl}   headings: {len(heads)}")
    for style, text in heads:
        depth = "  " * max(0, int(style.split()[-1]) - 1) if style.split()[-1].isdigit() else ""
        print(f"{depth}{style}: {text}")
    print("\nreminders: 1x1 TABLE -> '> ' blockquote; toc 1/toc 2 styles -> drop entirely;")
    print("           trailing AI-chat residue -> '## 待并入（未采纳）', do not paste inline or delete.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
