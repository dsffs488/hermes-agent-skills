# -*- coding: utf-8 -*-
"""本机内存探针（纯 stdlib）——Win11 已移除 wmic，PowerShell 在内存压力下自己就崩，
所以判「内存是否吃穿」只能用 ctypes 直调 kernel32。

用法：
    python mem_probe.py            # 只读 load% / total / avail
    python mem_probe.py --top 10   # 追加各映像占用排行（tasklist 解析，免 psutil）

判读：avail < 0.3GB 或 load >= 95% = 尖峰期 —— 此时**新进程会直接起不来**：
PowerShell 抛 OutOfMemoryException、Hermes kanban worker 报
`OpenBLAS error: Memory allocation still failed after 10 retries` 后 exit 1，
dispatcher 连崩两次即 give_up。

处置（详见 win-ops「内存吃穿期」条 + gm-manager-routing v3.0 增补机制第 10/11 条）：
  1. **先复测**：这类尖峰常是并发抓取瞬时打满，1–2 分钟自己回落（实测 99%→70%）；
  2. 真尖峰期别让 dispatcher 空转 → 先 `kanban_block(kind='transient')`，回落后 `kanban_unblock`；
  3. 浏览器类重活与抓取类重活别同时放行；关休眠标签页几乎不释放内存（实测 20 个 ≈ 0.02GB）。
"""
import argparse
import collections
import ctypes
import subprocess


def mem():
    class M(ctypes.Structure):
        _fields_ = [("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
    m = M()
    m.dwLength = ctypes.sizeof(M)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return m


def top_images():
    """返回 (name -> KB 合计, name -> 进程数)；tasklist CSV 第 5 列是 'Mem Usage'。"""
    out = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True,
                         text=True, encoding="utf-8", errors="replace").stdout
    agg, cnt = collections.Counter(), collections.Counter()
    for line in out.splitlines():
        parts = [p.strip('"') for p in line.split('","')]
        if len(parts) < 5:
            continue
        kb = parts[4].replace(",", "").replace("K", "").strip()
        try:
            kb = int(kb)
        except ValueError:
            continue
        agg[parts[0].lstrip('"')] += kb
        cnt[parts[0].lstrip('"')] += 1
    return agg, cnt


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--top", type=int, default=0, help="打印占用排行前 N 个映像")
    a = ap.parse_args()

    m = mem()
    total = m.ullTotalPhys / 2 ** 30
    avail = m.ullAvailPhys / 2 ** 30
    print("MEMLOAD %d%% | total %.1f GB | avail %.2f GB" % (m.dwMemoryLoad, total, avail))
    if avail < 0.3 or m.dwMemoryLoad >= 95:
        print("! 尖峰期：新进程大概率起不来（PowerShell OutOfMemory / worker OpenBLAS alloc fail）"
              " → 先 block 卡等回落，再复测")
    if a.top:
        agg, cnt = top_images()
        for name, kb in agg.most_common(a.top):
            print("  %8.0f MB  x%-3d %s" % (kb / 1024, cnt[name], name))


if __name__ == "__main__":
    main()
