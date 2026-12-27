# -*- coding: utf-8 -*-
"""win_fg_click.py —— 自绘窗口（Flutter / Electron canvas）的取景与点击。

底层序列是实际跑通的那一套（机场客户端断线后点主开关复活）：
  PrintWindow(PW_RENDERFULLCONTENT) 取景 → ALT 键解锁前台 → 断言 GetForegroundWindow
  → SendInput 绝对坐标点击 → 验证业务侧可观测后果。
CLI 封装是新加的外壳，ctypes 部分逐行沿用已验代码。

用法：
  python win_fg_click.py --title 无忧 --info
  python win_fg_click.py --title 无忧 --shot out.png --bbox
  python win_fg_click.py --title 无忧 --click 882,846 --port 7892

铁律：--click 在前台拿不到时**拒绝点击**（否则事件会落在当前前台窗口，实测打进了 Hermes）。
坐标：--click 收的是**屏幕物理像素**。若从 PrintWindow 图上量出坐标，图内坐标 = 窗口内坐标
（Flutter 按 1:1 逻辑像素画在左上角），屏幕坐标 = 窗口左上 + 图内坐标，不要乘 DPI 比例。
"""
import argparse
import ctypes
import subprocess
import sys
import time
from ctypes import wintypes as wt

u = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32

# DPI awareness 必须在任何几何读取之前设，否则 150% 缩放下读到逻辑尺寸（差 1.5 倍）
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        u.SetProcessDPIAware()
    except Exception:
        pass

VK_MENU = 0x12
KEYEVENTF_KEYUP = 0x0002
MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_ABSOLUTE = 0x8000
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004


# ---------- 找窗 ----------
def find_windows(substr):
    hits = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def cb(h, lp):
        if u.IsWindowVisible(h):
            n = u.GetWindowTextLengthW(h)
            if n:
                b = ctypes.create_unicode_buffer(n + 1)
                u.GetWindowTextW(h, b, n + 1)
                if substr in b.value:
                    hits.append((h, b.value))
        return True  # 继续枚举，拿全部同名候选

    u.EnumWindows(cb, 0)
    return hits


def geom(hwnd):
    r = wt.RECT()
    u.GetWindowRect(hwnd, ctypes.byref(r))
    cr = wt.RECT()
    u.GetClientRect(hwnd, ctypes.byref(cr))
    return r, cr


def child_windows(hwnd):
    out = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def cb(h, lp):
        cls = ctypes.create_unicode_buffer(256)
        u.GetClassNameW(h, cls, 256)
        out.append((h, cls.value))
        return True

    u.EnumChildWindows(hwnd, cb, 0)
    return out


# ---------- 前台 ----------
def force_foreground(hwnd):
    """返回 True = 确认已成为前台窗口。ALT 键解锁是实测唯一稳的路子。"""
    try:
        u.SwitchToThisWindow(hwnd, True)
        time.sleep(0.3)
    except Exception:
        pass
    if u.GetForegroundWindow() == hwnd:
        return True

    u.keybd_event(VK_MENU, 0, 0, 0)
    time.sleep(0.05)
    u.SetForegroundWindow(hwnd)
    time.sleep(0.05)
    u.keybd_event(VK_MENU, 0, KEYEVENTF_KEYUP, 0)
    time.sleep(0.6)
    return u.GetForegroundWindow() == hwnd


# ---------- SendInput ----------
class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wt.LONG), ("dy", wt.LONG), ("mouseData", wt.DWORD),
                ("dwFlags", wt.DWORD), ("time", wt.DWORD),
                ("dwExtraInfo", ctypes.POINTER(wt.ULONG))]


class INPUT(ctypes.Structure):
    class _U(ctypes.Union):
        _fields_ = [("mi", MOUSEINPUT)]

    _anonymous_ = ("u",)
    _fields_ = [("type", wt.DWORD), ("u", _U)]


def _send_mouse(flags, x=0, y=0):
    inp = INPUT()
    inp.type = 0  # INPUT_MOUSE
    inp.mi.dx = x
    inp.mi.dy = y
    inp.mi.mouseData = 0
    inp.mi.dwFlags = flags
    inp.mi.time = 0
    inp.mi.dwExtraInfo = None
    u.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))


def click_screen(x, y, settle=0.3):
    sw, sh = u.GetSystemMetrics(0), u.GetSystemMetrics(1)
    ax = int(x * 65535 / sw)
    ay = int(y * 65535 / sh)
    _send_mouse(MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE, ax, ay)
    time.sleep(settle)
    _send_mouse(MOUSEEVENTF_LEFTDOWN)
    time.sleep(0.12)
    _send_mouse(MOUSEEVENTF_LEFTUP)
    return sw, sh


# ---------- 取景 ----------
class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG),
                ("biPlanes", wt.WORD), ("biBitCount", wt.WORD),
                ("biCompression", wt.DWORD), ("biSizeImage", wt.DWORD),
                ("biXPelsPerMeter", wt.LONG), ("biYPelsPerMeter", wt.LONG),
                ("biClrUsed", wt.DWORD), ("biClrImportant", wt.DWORD)]


def grab(hwnd, path):
    """PrintWindow(PW_RENDERFULLCONTENT=2) → PNG。不受遮挡影响。"""
    from PIL import Image

    r, _ = geom(hwnd)
    w, h = r.right - r.left, r.bottom - r.top
    if w <= 0 or h <= 0:
        raise RuntimeError(f"窗口尺寸非法 {w}x{h}（可能已最小化）")

    hdc = u.GetWindowDC(hwnd)
    mdc = gdi32.CreateCompatibleDC(hdc)
    bmp = gdi32.CreateCompatibleBitmap(hdc, w, h)
    gdi32.SelectObject(mdc, bmp)
    ok = u.PrintWindow(hwnd, mdc, 2)

    bi = BITMAPINFOHEADER()
    bi.biSize = ctypes.sizeof(BITMAPINFOHEADER)
    bi.biWidth = w
    bi.biHeight = -h  # 负数 = top-down，避免图像上下颠倒
    bi.biPlanes = 1
    bi.biBitCount = 32
    bi.biCompression = 0  # BI_RGB
    buf = ctypes.create_string_buffer(w * h * 4)
    got = gdi32.GetDIBits(mdc, bmp, 0, h, buf, ctypes.byref(bi), 0)

    img = Image.frombuffer("RGB", (w, h), buf, "raw", "BGRX", 0, 1)
    img.save(path)

    gdi32.DeleteObject(bmp)
    gdi32.DeleteDC(mdc)
    u.ReleaseDC(hwnd, hdc)
    return ok, w, h, got, img


def bright_bbox(img, y0=None, y1=None, thr=60):
    """亮像素包围盒 + 质心。用于从取景图里找出按钮真实内容范围。"""
    w, h = img.size
    y0 = 0 if y0 is None else max(0, y0)
    y1 = h if y1 is None else min(h, y1)
    px = img.convert("L").load()
    xmin, ymin, xmax, ymax = w, h, -1, -1
    cnt = 0
    sx = sy = 0
    for y in range(y0, y1):
        for x in range(w):
            if px[x, y] > thr:
                cnt += 1
                sx += x
                sy += y
                if x < xmin:
                    xmin = x
                if x > xmax:
                    xmax = x
                if y < ymin:
                    ymin = y
                if y > ymax:
                    ymax = y
    if not cnt:
        return None
    return {"count": cnt, "bbox": (xmin, ymin, xmax, ymax),
            "centroid": (sx // cnt, sy // cnt)}


# ---------- 业务证据 ----------
def listen_count(port):
    out = subprocess.run(
        ["powershell", "-NoProfile", "-Command",
         f"(Get-NetTCPConnection -LocalPort {port} -State Listen "
         f"-ErrorAction SilentlyContinue | Measure-Object).Count"],
        capture_output=True)
    try:
        return int(out.stdout.decode("gbk", "replace").strip())
    except Exception:
        return -1


# ---------- CLI ----------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--title", required=True, help="窗口标题子串")
    ap.add_argument("--index", type=int, default=0, help="同名候选里的第几个（默认 0）")
    ap.add_argument("--info", action="store_true", help="打印几何 / 前台 / 子窗口")
    ap.add_argument("--shot", metavar="PNG", help="PrintWindow 抓图落盘")
    ap.add_argument("--bbox", action="store_true", help="配合 --shot 打印亮像素包围盒与质心")
    ap.add_argument("--region", metavar="Y0,Y1", help="--bbox 只统计该纵向区段")
    ap.add_argument("--click", metavar="X,Y", help="屏幕像素坐标点击（前台拿不到就拒点）")
    ap.add_argument("--port", type=int, help="点后等 6s 验该端口 LISTENING 数")
    ap.add_argument("--wait", type=float, default=6.0)
    args = ap.parse_args()

    hits = find_windows(args.title)
    if not hits:
        print(f"未找到标题含「{args.title}」的可见窗口")
        return 2
    if args.index >= len(hits):
        print(f"只有 {len(hits)} 个候选，--index {args.index} 越界")
        return 2
    hwnd, title = hits[args.index]
    print(f"hwnd={hwnd}  title={title}  候选数={len(hits)}")

    r, cr = geom(hwnd)
    sw, sh = u.GetSystemMetrics(0), u.GetSystemMetrics(1)
    fg = u.GetForegroundWindow()
    print(f"屏幕={sw}x{sh}  窗口=({r.left},{r.top})-({r.right},{r.bottom})"
          f"  {r.right - r.left}x{r.bottom - r.top}"
          f"  client={cr.right - cr.left}x{cr.bottom - cr.top}")
    print(f"前台={fg}  是本窗={fg == hwnd}")

    if args.info:
        print("-- 子窗口 --")
        for h, cls in child_windows(hwnd):
            print(f"   hwnd={h}  cls={cls}")

    img = None
    if args.shot:
        ok, w, h, got, img = grab(hwnd, args.shot)
        print(f"抓图 {args.shot}  {w}x{h}  PrintWindow={ok}  GetDIBits行数={got}")
        if args.bbox and img is not None:
            y0 = y1 = None
            if args.region:
                a, b = args.region.split(",")
                y0, y1 = int(a), int(b)
            info = bright_bbox(img, y0, y1)
            if info is None:
                print("亮像素包围盒：空（阈值内无像素）")
            else:
                bx = info["bbox"]
                cx, cy = info["centroid"]
                print(f"亮像素 count={info['count']}  bbox=x{bx[0]}..{bx[2]} y{bx[1]}..{bx[3]}"
                      f"  质心=({cx},{cy})")
                print(f"→ 图内坐标即窗口内坐标；屏幕点 = ({r.left + cx}, {r.top + cy})")

    if not args.click:
        return 0

    cx, cy = [int(v) for v in args.click.split(",")]
    # 前台门禁：不成就绝不点，否则事件落到别的窗口
    if not force_foreground(hwnd):
        print(f"⚠ 前台未拿到（GetForegroundWindow={u.GetForegroundWindow()}），拒绝点击")
        return 3
    print(f"前台就位 → 点击屏幕 ({cx},{cy})")
    click_screen(cx, cy)
    time.sleep(args.wait)

    if args.port:
        n = listen_count(args.port)
        print(f"端口 {args.port} LISTENING 数 = {n}")
        return 0 if n and n > 0 else 4
    return 0


if __name__ == "__main__":
    sys.exit(main())
