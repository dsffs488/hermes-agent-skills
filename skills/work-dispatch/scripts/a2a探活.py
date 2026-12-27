# -*- coding: utf-8 -*-
"""a2a 探活/对话：不经插件工具，直连工位的 A2A HTTP 端点（A2A v1.0 SendMessage over JSON-RPC）。

为什么需要它：`a2a_call` 是 default 工位 plugins/platforms/a2a 提供的**工具**，
经理工位（aheng/mobai/…）的 config 没开 a2a toolset → 手里根本没有这个工具。
但 A2A 是纯 HTTP，任何工位都能用 urllib 直接说上话。

用法：
    python a2a探活.py --list                      # 读 config.yaml 的 a2a_agents
    python a2a探活.py jiaodui "只回两个字：在线"   # 点对点，打印回复
    python a2a探活.py http://127.0.0.1:9905 "hi"  # 直接给 URL（不查 config）
    python a2a探活.py --all "只回两个字：在线"     # 并发探活全部工位

退出码：0 全部成功；1 有失败（探活失败会让脚本变红，不会静默通过）。
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
import uuid
from concurrent.futures import ThreadPoolExecutor

CONFIG = r"$HERMES_DATA\config.yaml"
PROTO = "1.0"


def load_peers() -> dict:
    try:
        import yaml
        with open(CONFIG, encoding="utf-8") as fh:
            return (yaml.safe_load(fh) or {}).get("a2a_agents") or {}
    except Exception as e:
        print("[WARN] 读不到 config 的 a2a_agents（%s），只能用 URL 模式" % e)
        return {}


def _get(url: str, timeout: float) -> dict:
    req = urllib.request.Request(url, method="GET")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def _post(url: str, body: dict, timeout: float) -> dict:
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST",
                                 headers={"Content-Type": "application/json",
                                          "A2A-Version": PROTO})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def rpc_url(base: str, timeout: float) -> str:
    """优先用 agent card 里 protocolBinding=JSONRPC 的 url，否则退回 base 根。"""
    base = base.rstrip("/")
    for path in ("/.well-known/agent-card.json", "/.well-known/agent.json"):
        try:
            card = _get(base + path, timeout)
        except Exception:
            continue
        for iface in card.get("supportedInterfaces") or []:
            if isinstance(iface, dict) and iface.get("protocolBinding") == "JSONRPC" and iface.get("url"):
                return str(iface["url"])
        if card.get("url"):
            return str(card["url"])
        return base + "/"
    return base + "/"


def text_of(payload) -> str:
    if not isinstance(payload, dict):
        return str(payload)
    # v1.0 SendMessage 的结果可能是 {"task": {...}} 或 {"message": {...}}
    if isinstance(payload.get("task"), dict):
        payload = payload["task"]
    elif isinstance(payload.get("message"), dict) and not payload.get("parts"):
        payload = payload["message"]
    for art in payload.get("artifacts") or []:
        t = _parts_text(art)
        if t:
            return t
    st = (payload.get("status") or {}).get("message") or payload
    return _parts_text(st) or json.dumps(payload, ensure_ascii=False)[:400]


def _parts_text(msg) -> str:
    if not isinstance(msg, dict):
        return ""
    return "".join(p.get("text", "") for p in (msg.get("parts") or []) if isinstance(p, dict))


def call(agent: str, message: str, peers: dict, timeout: float) -> tuple[bool, str]:
    if agent.startswith(("http://", "https://")):
        base, label = agent, agent
    else:
        entry = peers.get(agent) or {}
        base = entry.get("url") or ""
        if not base:
            return False, "未知工位 %r（config.a2a_agents 里没有，也没给 URL）" % agent
        label = agent
        timeout = float(entry.get("timeout") or timeout)
    t0 = time.time()
    try:
        url = rpc_url(base, min(timeout, 20))
        body = {"jsonrpc": "2.0", "id": "probe-" + uuid.uuid4().hex[:12], "method": "SendMessage",
                "params": {"message": {"role": "user", "messageId": uuid.uuid4().hex,
                                       "contextId": "probe-" + uuid.uuid4().hex[:12],
                                       "parts": [{"kind": "text", "text": message}]}}}
        resp = _post(url, body, timeout)
    except urllib.error.HTTPError as e:
        return False, "%s HTTP %s" % (label, e.code)
    except Exception as e:
        return False, "%s 连不上：%s" % (label, e)
    dt = time.time() - t0
    if "error" in resp:
        return False, "%s 返回错误：%s" % (label, str(resp["error"])[:200])
    txt = text_of(resp.get("result") or {})
    return True, "%s %.1fs → %s" % (label, dt, (txt or "").replace("\n", " ")[:120])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("agent", nargs="?", help="工位名或 http(s) URL")
    ap.add_argument("message", nargs="?", default="只回两个字：在线")
    ap.add_argument("--all", action="store_true", help="对所有已配置工位并发探活")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--timeout", type=float, default=90)
    args = ap.parse_args()
    peers = load_peers()

    if args.list or (not args.agent and not args.all):
        print("config.a2a_agents（%d 个）：" % len(peers))
        for k, v in peers.items():
            print("  %-8s %-24s timeout=%s caps=%s" % (k, v.get("url", ""), v.get("timeout", ""),
                                                       ",".join(v.get("capabilities") or [])))
        return 0

    if args.all:
        targets = list(peers)
        with ThreadPoolExecutor(max_workers=min(8, len(targets) or 1)) as ex:
            res = list(ex.map(lambda a: call(a, args.message, peers, args.timeout), targets))
        ok = 0
        for good, line in res:
            print(("  ✓ " if good else "  ✗ ") + line)
            ok += good
        print("\n%d/%d 成功" % (ok, len(res)))
        return 0 if ok == len(res) else 1

    good, line = call(args.agent, args.message, peers, args.timeout)
    print(("✓ " if good else "✗ ") + line)
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
