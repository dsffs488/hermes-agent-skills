# -*- coding: utf-8 -*-
"""清理 xlsx 中的宏残留(EVALUATE definedName)与失效外部链接,保留全部格式与数据。

用法:
    python fix_xlsx_remnants.py "输入.xlsx" "输出.xlsx"

输出文件不再包含: vbaProject.bin(本来就无)、EVALUATE 宏函数、externalReferences、
externalLinks 目录、#REF! 引用。重打包后全量校验每个 XML well-formed。

适用于: WPS 生成/编辑的 xlsx 在 Excel 中提示"未启用宏,但包含启用宏的内容"或打开空白。
"""
import zipfile, shutil, os, sys
import xml.etree.ElementTree as ET

def main():
    if len(sys.argv) < 3:
        print("用法: python fix_xlsx_remnants.py <输入.xlsx> <输出.xlsx>")
        sys.exit(1)
    src = sys.argv[1]
    out = sys.argv[2]

    work = os.path.join(os.environ.get("TEMP", "/tmp"), "xlsx_fix_work")
    MAIN = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    REL = "{http://schemas.openxmlformats.org/package/2006/relationships}"
    CT = "{http://schemas.openxmlformats.org/package/2006/content-types}"

    # 1. 解包
    if os.path.exists(work):
        shutil.rmtree(work)
    os.makedirs(work)
    with zipfile.ZipFile(src) as z:
        z.extractall(work)
    os.chdir(work)

    # 2. workbook.xml: 删 externalReferences + 问题 definedName(白名单)
    p = "xl/workbook.xml"
    tree = ET.parse(p)
    root = tree.getroot()
    for el in root.findall(MAIN + "externalReferences"):
        root.remove(el)
    dn_parent = root.find(MAIN + "definedNames")
    if dn_parent is not None:
        keep = {"_xlnm.Print_Area", "TaxTV", "TaxXL"}
        for dn in list(dn_parent.findall(MAIN + "definedName")):
            if dn.get("name") not in keep:
                dn_parent.remove(dn)
        if len(dn_parent) == 0:
            root.remove(dn_parent)
    tree.write(p, xml_declaration=True, encoding="UTF-8")

    # 3. workbook.xml.rels: 删 externalLink 关系
    p = "xl/_rels/workbook.xml.rels"
    tree = ET.parse(p)
    root = tree.getroot()
    for rel in list(root.findall(REL + "Relationship")):
        if "externalLink" in rel.get("Target", ""):
            root.remove(rel)
    tree.write(p, xml_declaration=True, encoding="UTF-8")

    # 4. [Content_Types].xml: 删 externalLink Override 与 bin Default
    p = "[Content_Types].xml"
    tree = ET.parse(p)
    root = tree.getroot()
    for ov in list(root.findall(CT + "Override")):
        if "externalLink" in ov.get("PartName", ""):
            root.remove(ov)
    for d in list(root.findall(CT + "Default")):
        if d.get("Extension") == "bin":
            root.remove(d)
    tree.write(p, xml_declaration=True, encoding="UTF-8")

    # 5. 删 externalLinks 目录
    shutil.rmtree("xl/externalLinks", ignore_errors=True)

    # 6. 重打包
    if os.path.exists(out):
        os.remove(out)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for root_d, dirs, files in os.walk("."):
            for fn in files:
                fp = os.path.join(root_d, fn)
                z.write(fp, fp.replace(os.sep, "/"))

    # 7. 校验
    with zipfile.ZipFile(out) as z:
        names = z.namelist()
        bad = []
        for n in names:
            if n.endswith((".xml", ".rels")):
                try:
                    ET.fromstring(z.read(n))
                except Exception as e:
                    bad.append((n, str(e)))
        wb = z.read("xl/workbook.xml").decode("utf-8")
        print("XML bad:", bad)
        print("vba:", any("vba" in n.lower() for n in names),
              "| EVALUATE:", "EVALUATE" in wb,
              "| extLink:", any("externalLink" in n for n in names),
              "| #REF:", "#REF!" in wb)
        print("size:", os.path.getsize(out))
    print("DONE:", out)

if __name__ == "__main__":
    main()
