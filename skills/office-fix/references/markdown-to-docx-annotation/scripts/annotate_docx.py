# -*- coding: utf-8 -*-
"""在 HowToLiveBetter.docx 中插入助手标注：总评 + 针对异议条目的段后标注。
纯 stdlib（zipfile+re），不依赖 python-docx。
输入: annotations.json  {"overall": [...段落数组...], "items": [{"anchor","comment","quote"}...]}
输出: 修改后的 docx
"""
import zipfile, re, json, shutil, os, sys

_DEFAULT_DIR = os.path.join(os.environ.get("TEMP") or "/tmp", "docx_annot")

def _resolve_args():
    """路径一律从命令行取；不传则落到 %%TEMP%%\\docx_annot 下，不写死任何用户目录。"""
    import argparse
    ap = argparse.ArgumentParser(description="在 docx 中插入标注段落（纯 stdlib）")
    ap.add_argument("--src", default=os.path.join(_DEFAULT_DIR, "HowToLiveBetter.docx"),
                    help="被标注的 docx")
    ap.add_argument("--ann", default=os.path.join(_DEFAULT_DIR, "annotations.json"),
                    help="标注 JSON")
    ap.add_argument("--out", default=os.path.join(_DEFAULT_DIR, "annotated.docx"),
                    help="输出 docx")
    return ap.parse_args()

_ARGS = None

def _paths():
    global _ARGS
    if _ARGS is None:
        _ARGS = _resolve_args()
    return _ARGS.src, _ARGS.ann, _ARGS.out


R = 'w:rPr><w:rStyle w:val="RedText"/><w:b/></w:pPr'  # placeholder unreachable

def esc(t):
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

def marker_para(text):
    return (
        '<w:p><w:pPr><w:shd w:val="clear" w:fill="FFF3CD"/>'
        '<w:pBdr><w:left w:val="single" w:sz="18" w:color="C00000"/></w:pBdr>'
        '<w:ind w:left="240"/><w:spacing w:before="120" w:after="120"/></w:pPr>'
        '<w:r><w:rPr><w:b/><w:color w:val="C00000"/></w:rPr><w:t xml:space="preserve">【助手标注·有不同意见】</w:t></w:r>'
        '<w:r><w:rPr><w:color w:val="000000"/></w:rPr><w:t xml:space="preserve">' + esc(text) + '</w:t></w:r>'
        '</w:p>'
    )

def heading_para(text):
    return (
        '<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr>'
        '<w:r><w:t xml:space="preserve">' + esc(text) + '</w:t></w:r></w:p>'
    )

def body_para(text):
    return ('<w:p><w:r><w:t xml:space="preserve">' + esc(text) + '</w:t></w:r></w:p>')

def quote_para(text):
    return ('<w:p><w:pPr><w:ind w:left="480"/><w:pBdr><w:left w:val="single" w:sz="12" w:color="999999"/></w:pBdr></w:pPr>'
            '<w:r><w:rPr><w:i/><w:color w:val="666666"/></w:rPr><w:t xml:space="preserve">原文：' + esc(text) + '</w:t></w:r></w:p>')

def main():
    src_path, ann_path, _out_path = _paths()
    data = json.load(open(ann_path, encoding="utf-8"))
    z = zipfile.ZipFile(src_path)
    xml = z.read("word/document.xml").decode("utf-8")
    others = {n: z.read(n) for n in z.namelist() if n != "word/document.xml"}
    z.close()

    # ---- 按段落切分，保留原文语序 ----
    parts = re.split(r"(</w:p>)", xml)
    paras = []  # (index_in_parts, text_content)
    para_re = re.compile(r"<w:t[^>]*>([^<]*)</w:t>")
    for i in range(0, len(parts) - 1, 2):
        text = "".join(para_re.findall(parts[i]))
        paras.append((i, text))

    overall = data["overall"]
    # 总评插到目录(TOC)之前：找第一个含“目录”或 TOC 字段的段落之前不行——找正文第一个 H1 前太复杂，
    # 改为插到【前置导读最后一行“本项目为公有领域”段落之后】
    anchor_pos = None
    for i, t in paras:
        if "公有领域" in t or "Unlicense" in t:
            anchor_pos = i
            break
    if anchor_pos is None:
        anchor_pos = sorted(idx for idx, t in paras if t.strip())[1]  # 兜底：第2个非空段落
    insert_at = anchor_pos + 1  # 在 </w:p> part 之后
    ov_xml = [heading_para("审读总评（助手批注版）")]
    for p in overall:
        ov_xml.append(body_para(p))
    ov_xml.append(body_para("以下 34 章为原书完整内容；凡有【助手标注·有不同意见】高亮段的地方，即本人对该条建议的详细异议，文末附录另有汇总清单。"))
    parts[insert_at:insert_at] = ["".join(ov_xml)]

    # ---- 条目标注：找含 anchor 短语的段落，在其段后插标注 ----
    items = data["items"]
    hit, miss = 0, []
    for item in items:
        a = item["anchor"]
        placed = False
        for i, t in paras:
            if a in t:
                box = [quote_para(item.get("quote", a))] if item.get("quote") else []
                box.append(marker_para(item["comment"]))
                parts[i + 1:i + 1] = ["".join(box)]
                hit += 1
                placed = True
                break
        if not placed:
            miss.append(a)

    # ---- 文末附录汇总（插在 sectPr 之前，保证仍在 body 内） ----
    app = [heading_para("附录：助手异议清单（汇总）")]
    intro = f"以下 {len(items)} 条为本人审读全书 34 章后持不同意见或认为需谨慎采纳的建议，按原文出现顺序排列。正文中的黄色高亮标注与之一一对应。"
    app.append(body_para(intro))
    for n, item in enumerate(items, 1):
        app.append(body_para(f"{n}. {item.get('where','')}｜{item.get('entry','')}"))
        if item.get("quote"):
            app.append(quote_para(item["quote"]))
        app.append(body_para("我的意见：" + item["comment"]))
        app.append(body_para("（原文该条标注了证据等级与来源，未完全否定其出处，仅就适用性与结论保留意见。）") if item.get("soft") else "")
    parts.append("".join(app))
    # 把 sectPr 挪到附录之后（保持 body 结构有效）
    si = next(i for i, p in enumerate(parts) if "<w:sectPr" in p)
    sect = parts.pop(si)
    parts.append(sect)

    new_xml = "".join(parts)
    dst = _paths()[2]
    out = zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED)
    for n, b in others.items():
        out.writestr(n, b)
    out.writestr("word/document.xml", new_xml.encode("utf-8"))
    out.close()
    print(f"标注 {hit}/{len(items)} 条；未命中 {miss if miss else '无'}")
    print("输出:", dst, os.path.getsize(dst), "bytes")

if __name__ == "__main__":
    main()
