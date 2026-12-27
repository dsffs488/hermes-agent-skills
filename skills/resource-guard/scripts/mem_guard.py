# -*- coding: utf-8 -*-
"""内存/进程守卫 —— 本机 15.7GB 内存，Hermes 多 agent 各起一套 MCP + Edge 多进程，
放任不管几天就爆。本脚本只做「安全回收」，绝不动当前会话与其子孙、桌面主进程、系统进程。

用法：
    python mem_guard.py                 # 只报告（dry-run，默认）
    python mem_guard.py --apply         # 实际回收
    python mem_guard.py --json          # 机器可读

回收四类（全部为「确定已死/已废弃」，不碰活着的 agent）：
  A. hermes_kernel_* 空闲超过 --kernel-min 分钟（默认 30）——每次 execute_code 一个，不退出就累积
  B. 孤儿进程：父 PID 已不存在，且属 python/node/cmd/conhost/bash 家族（Edge 见 E）
  C. 卡死的 headless CLI：`hermes_cli.main ... --cli` 运行超过 --cli-hours（默认 3 小时）
  D. 孤儿 MCP 套：一套 MCP 的根进程父链已断，才回收；活着的 agent 的 MCP 一律不动
  E. 孤儿 Edge（默认只报不杀，--kill-edge 才动）——调试实例杀掉可能断 CDP，须人工确认

安全红线：当前进程 + 全部祖先 + 祖先的全部子孙（= 当前会话的 MCP）不杀；
Hermes 桌面主进程、explorer/dwm/csrss/svchost 等系统进程不杀。
"""
import argparse
import ctypes
import json
import os
import subprocess
import sys
import time
from collections import defaultdict

PROTECT_NAMES = {"csrss.exe", "wininit.exe", "winlogon.exe", "services.exe", "lsass.exe",
                 "explorer.exe", "dwm.exe", "smss.exe", "svchost.exe", "System",
                 "Registry", "Memory Compression", "fontdrvhost.exe", "MsMpEng.exe",
                 "Hermes.exe", "pythonw.exe"}
RECLAIM_FAMILY = {"python.exe", "node.exe", "cmd.exe", "conhost.exe", "bash.exe"}
# 长驻服务：父壳退出后它们在进程表里长得像孤儿，但杀了要人工重启（微信网关就是被这样误杀过）
# 判据=命令行特征，不按 PID/名字。
SERVICE_CMD = ("gateway run", "hermes_cli.main gateway", "hermes_cli.main serve")
EDGE_NAMES = {"msedge.exe", "msedgewebview2.exe"}
MCP_KEYS = ("crawl4ai", "word_mcp", "playwright", "browser_harness",
            "novel-rules", "engineering-rules", "mcp-server", "mcp_servers")


def mem():
    class M(ctypes.Structure):
        _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
    m = M()
    m.dwLength = ctypes.sizeof(M)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return m


PS_QUERY = r"""
$ErrorActionPreference="SilentlyContinue"
Get-CimInstance Win32_Process | ForEach-Object {
  [pscustomobject]@{
    pid=[int]$_.ProcessId; ppid=[int]$_.ParentProcessId; name=$_.Name
    mb=[math]::Round($_.WorkingSetSize/1MB); created=$_.CreationDate.ToString('o')
    cmd=$(if($_.CommandLine){$_.CommandLine}else{''})
  }
} | ConvertTo-Json -Compress -Depth 3
"""


def procs():
    out = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                          "-Command", PS_QUERY],
                         capture_output=True, text=True, encoding="utf-8", errors="replace")
    txt = (out.stdout or "").strip()
    if not txt:
        return []
    data = json.loads(txt)
    if isinstance(data, dict):
        data = [data]
    for p in data:
        p["pid"] = int(p["pid"]); p["ppid"] = int(p["ppid"])
        p["mb"] = int(p.get("mb") or 0)
        p["cmd"] = p.get("cmd") or ""
        p["name"] = p.get("name") or ""
    return data


def age_min(p):
    try:
        return (time.time() - time.mktime(time.strptime(p["created"][:19], "%Y-%m-%dT%H:%M:%S"))) / 60.0
    except Exception:
        return 0.0


def self_chain(allp):
    """当前进程 + 全部祖先 PID。"""
    by_pid = {p["pid"]: p for p in allp}
    chain, cur = set(), os.getpid()
    while cur and cur in by_pid and cur not in chain:
        chain.add(cur)
        cur = by_pid[cur]["ppid"]
    return chain


def is_mcp(p):
    return any(k in p["cmd"] for k in MCP_KEYS)


def classify(allp, kernel_min, cli_hours, kill_edge):
    by_pid = {p["pid"]: p for p in allp}
    chain = self_chain(allp)
    # 当前会话的子孙：祖先的全部后代，一律保护
    protected = set(chain)
    changed = True
    while changed:
        changed = False
        for p in allp:
            if p["pid"] not in protected and p["ppid"] in protected:
                protected.add(p["pid"]); changed = True

    hits = []

    def add(p, reason):
        if p["pid"] in protected or p["name"] in PROTECT_NAMES:
            return
        if any(s in p["cmd"] for s in SERVICE_CMD):
            return
        if any(h["pid"] == p["pid"] for h in hits):
            return
        hits.append({**p, "reason": reason, "age": round(age_min(p))})

    for p in allp:
        if p["pid"] in protected or p["name"] in PROTECT_NAMES:
            continue
        nm = p["name"].lower()
        if "hermes_kernel" in p["cmd"] and age_min(p) >= kernel_min:
            add(p, f"A:内核空闲{age_min(p):.0f}min")
        elif nm == "python.exe" and "hermes_cli.main" in p["cmd"] and "--cli" in p["cmd"] \
                and age_min(p) >= cli_hours * 60:
            add(p, f"C:headless CLI 挂{age_min(p)/60:.1f}h")
        elif nm in RECLAIM_FAMILY and p["ppid"] != 0 and p["ppid"] not in by_pid \
                and age_min(p) >= 10:
            add(p, f"B:孤儿(父{p['ppid']}已退)")
        elif nm in EDGE_NAMES and kill_edge and p["ppid"] != 0 and p["ppid"] not in by_pid \
                and age_min(p) >= 10:
            add(p, f"E:孤儿Edge(父{p['ppid']}已退)")

    # D. 孤儿 MCP 套：只回收「根进程的父链已断」的套
    mcp = [p for p in allp if is_mcp(p) and p["name"].lower() in RECLAIM_FAMILY]
    mcp_ids = {p["pid"] for p in mcp}
    roots = [p for p in mcp if p["ppid"] not in mcp_ids]
    orphan_roots = [r for r in roots if r["ppid"] not in by_pid]

    counts = defaultdict(int)
    for p in mcp:
        for k in MCP_KEYS:
            if k in p["cmd"]:
                counts[k] += 1
                break

    for r in orphan_roots:
        stack, members = [r["pid"]], []
        while stack:
            cur = stack.pop()
            members.append(cur)
            stack.extend([c["pid"] for c in mcp if c["ppid"] == cur])
        for m in members:
            p = by_pid.get(m)
            if p:
                add(p, f"D:孤儿MCP套(根{r['pid']}的父{r['ppid']}已退)")

    # 窗口树统计（不回收，只报——这是内存主因，杀窗口会丢老板的活）
    cand = [p for p in allp if p["name"].lower() == "hermes.exe" and "--type=" not in p["cmd"]]
    cand_ids = {p["pid"] for p in cand}

    def has_hermes_ancestor(p):
        cur, seen = p["ppid"], set()
        while cur and cur in by_pid and cur not in seen:
            if cur in cand_ids:
                return True
            seen.add(cur); cur = by_pid[cur]["ppid"]
        return False

    desk_roots = [p for p in cand if not has_hermes_ancestor(p)]
    windows = []
    for dr in desk_roots:
        tree, front = [dr["pid"]], [dr["pid"]]
        while front:
            nx = []
            for f in front:
                for p in allp:
                    if p["ppid"] == f and p["pid"] not in tree:
                        tree.append(p["pid"]); nx.append(p["pid"])
            front = nx
        mb = sum(by_pid[t]["mb"] for t in tree if t in by_pid)
        windows.append({"pid": dr["pid"], "procs": len(tree), "mb": mb,
                        "hours": round(age_min(dr) / 60, 1)})

    return hits, dict(counts), len(roots), len(orphan_roots), windows


def kill(pid):
    r = subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"],
                       capture_output=True, text=True, encoding="gbk", errors="replace")
    return r.returncode == 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--kernel-min", type=int, default=30)
    ap.add_argument("--cli-hours", type=float, default=3.0)
    ap.add_argument("--kill-edge", action="store_true")
    a = ap.parse_args()

    m0 = mem()
    allp = procs()
    hits, mcp_counts, n_roots, n_orphan, windows = classify(allp, a.kernel_min, a.cli_hours, a.kill_edge)

    rep = {"total_gb": round(m0.ullTotalPhys / 2**30, 1),
           "load_before": m0.dwMemoryLoad,
           "avail_before_gb": round(m0.ullAvailPhys / 2**30, 2),
           "proc_count": len(allp),
           "mcp_procs": mcp_counts, "mcp_sets_alive": n_roots, "mcp_sets_orphan": n_orphan,
           "windows": windows,
           "candidates": [{k: h[k] for k in ("pid", "name", "mb", "reason", "age")} for h in hits],
           "reclaimable_mb": sum(h["mb"] for h in hits)}

    if a.apply and hits:
        killed = [h["pid"] for h in sorted(hits, key=lambda x: -x["mb"]) if kill(h["pid"])]
        rep["killed"] = killed
        time.sleep(2)
        m1 = mem()
        rep.update(load_after=m1.dwMemoryLoad,
                   avail_after_gb=round(m1.ullAvailPhys / 2**30, 2),
                   freed_gb=round((m1.ullAvailPhys - m0.ullAvailPhys) / 2**30, 2))

    if a.json:
        print(json.dumps(rep, ensure_ascii=False, indent=2))
        return

    print(f"内存 {rep['total_gb']}GB | 占用 {rep['load_before']}% | 可用 {rep['avail_before_gb']}GB "
          f"| 进程 {rep['proc_count']}")
    for w in rep["windows"]:
        flag = " ⚠已超8h,建议重启窗口" if w["hours"] > 8 else ""
        print(f"窗口 pid={w['pid']} {w['procs']}进程 {w['mb']}MB 已跑 {w['hours']}h{flag}")
    if rep["mcp_procs"]:
        print("MCP 进程: " + ", ".join(f"{k}×{v}" for k, v in rep["mcp_procs"].items())
              + f" | 活套 {rep['mcp_sets_alive']} / 孤儿套 {rep['mcp_sets_orphan']}")
    if not hits:
        print("✓ 无可回收进程")
        return
    print(f"\n可回收 {len(hits)} 个，合计 {rep['reclaimable_mb']}MB：")
    for h in sorted(hits, key=lambda x: -x["mb"])[:25]:
        print(f"  {h['mb']:>5}MB  pid={h['pid']:<7} {h['name']:<16} {h['reason']}")
    if len(hits) > 25:
        print(f"  ...另有 {len(hits)-25} 个 0-1MB 的")
    if not a.apply:
        print("\n（dry-run；加 --apply 执行回收）")
    else:
        print(f"\n已回收 {len(rep.get('killed', []))} 个 | 释放 {rep.get('freed_gb')}GB "
              f"→ 占用 {rep.get('load_after')}% | 可用 {rep.get('avail_after_gb')}GB")


if __name__ == "__main__":
    sys.exit(main())
