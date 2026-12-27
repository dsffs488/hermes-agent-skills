# -*- coding: utf-8 -*-
"""WPS 表格 DISPIMG 嵌入图「真渲染」验证：COM 打开 → 定位单元格 → PrintWindow 抓窗口 → 出 PNG 供 vision 判读

用法（用系统 Python313，前置 PYTHONPATH=）：
    C:/Users/$USER/AppData/Local/Programs/Python/Python313/python.exe wps_verify_dispimg.py <book.xlsx> [sheet名关键字] [单元格] [输出png]

为什么需要它：DISPIMG 只在 WPS 里渲染，LibreOffice 转 PDF 该格空白；而 Range().Text/.Formula 对
DISPIMG 格恒返回公式串，不代表没显示。结构检查（cellimages 在、ID 对、zip 完整、openpyxl 可开）全绿
也可能 WPS 根本不渲染——多半是漏了 xl/_rels/workbook.xml.rels 的 cellImage 关系。只有像素才作数。

注意：ImageGrab 抓桌面会被前台窗口遮挡，必须用 PrintWindow 抓窗口本体。
"""
import os
import sys
import time

import win32com.client as w
import win32con
import win32gui
import win32ui
from ctypes import windll

BOOK = sys.argv[1] if len(sys.argv) > 1 else sys.exit("need xlsx path")
SHEET_KW = sys.argv[2] if len(sys.argv) > 2 else ""
CELL = sys.argv[3] if len(sys.argv) > 3 else "A1"
OUT = sys.argv[4] if len(sys.argv) > 4 else os.path.join(os.environ.get("TEMP", "."), "wps_dispimg_check.png")

app = None
for pid in ("KET.Application", "ET.Application", "Ket.Application"):
    try:
        app = w.Dispatch(pid)
        print("dispatched", pid)
        break
    except Exception as e:
        print("fail", pid, type(e).__name__)
if app is None:
    sys.exit("WPS 表格 COM 不可用（没装 WPS / 未注册 ProgID）")

app.Visible = True
for attr, val in (("DisplayAlerts", False), ("AskToUpdateLinks", False)):
    try:
        setattr(app, attr, val)
    except Exception:
        pass

wb = app.Workbooks.Open(os.path.abspath(BOOK))
print("opened", wb.Name, "sheets", wb.Sheets.Count)

target = None
for i in range(1, wb.Sheets.Count + 1):
    nm = wb.Sheets(i).Name
    if not SHEET_KW or SHEET_KW in nm:
        target = wb.Sheets(i)
        print("sheet", i, nm)
        break
if target is None:
    sys.exit("sheet 未找到: %r" % SHEET_KW)

target.Activate()
target.Range(CELL).Select()
cell = target.Range(CELL)
try:
    app.ActiveWindow.ScrollRow = max(1, cell.Row - 3)
    app.ActiveWindow.ScrollColumn = max(1, cell.Column - 2)
except Exception as e:
    print("scroll err", e)

print("formula:", repr(cell.Formula)[:200])
print("text   :", repr(cell.Text)[:200], "<- DISPIMG 格恒为公式串，不作为判据")
try:
    print("shapes :", target.Shapes.Count)
    for k in range(1, min(target.Shapes.Count, 6) + 1):
        s = target.Shapes(k)
        print("  %s @ %s,%s" % (s.Name, round(s.Left), round(s.Top)))
except Exception as e:
    print("shapes err", e)

time.sleep(4)


def find_win():
    res = []

    def cb(h, _):
        if win32gui.IsWindowVisible(h):
            t = win32gui.GetWindowText(h)
            c = win32gui.GetClassName(h)
            r = win32gui.GetWindowRect(h)
            if ("WPS" in t or c.startswith("Ket") or "表格" in t) and r[2] - r[0] > 400 and r[3] - r[1] > 300:
                res.append((h, t, c, r))
        return True

    win32gui.EnumWindows(cb, None)
    return res


hwnd = None
for _ in range(20):
    cands = find_win()
    if cands:
        cands.sort(key=lambda x: (x[3][2] - x[3][0]) * (x[3][3] - x[3][1]), reverse=True)
        hwnd, tt, cc, rr = cands[0]
        print("win", hex(hwnd), tt, cc, rr)
        break
    time.sleep(1)
if hwnd is None:
    sys.exit("没找到 WPS 窗口")

try:
    win32gui.ShowWindow(hwnd, win32con.SW_MAXIMIZE)
    win32gui.SetForegroundWindow(hwnd)   # 可能被系统拒绝，不影响 PrintWindow
    time.sleep(2)
except Exception as e:
    print("focus warn", e)

l, t, r, b = win32gui.GetWindowRect(hwnd)
wd, ht = r - l, b - t
hdc = win32gui.GetWindowDC(hwnd)
srcdc = win32ui.CreateDCFromHandle(hdc)
memdc = srcdc.CreateCompatibleDC()
bmp = win32ui.CreateBitmap()
bmp.CreateCompatibleBitmap(srcdc, wd, ht)
memdc.SelectObject(bmp)
ok = windll.user32.PrintWindow(hwnd, memdc.GetSafeHdc(), 2)
bmp.SaveBitmapFile(memdc, OUT)
print("PrintWindow", ok, wd, ht, "->", OUT, os.path.getsize(OUT))
win32gui.DeleteObject(bmp.GetHandle())
memdc.DeleteDC()
srcdc.DeleteDC()
win32gui.ReleaseDC(hwnd, hdc)

# 顺手压成 jpg 便于 MEDIA 发送 / vision 读
try:
    from PIL import Image

    im = Image.open(OUT).convert("RGB")
    if im.size[0] > 1500:
        im = im.resize((1500, int(im.size[1] * 1500 / im.size[0])), Image.LANCZOS)
    jp = os.path.splitext(OUT)[0] + ".jpg"
    im.save(jp, "JPEG", quality=88)
    print("jpg", jp)
except Exception as e:
    print("jpg conv skipped", e)

print("WARN: 别在 WPS 里点保存——保存会重压媒体、可能洗掉手工补的 XML")
