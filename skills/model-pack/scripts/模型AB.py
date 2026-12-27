# LONGTERM: 模型 A/B 实测工具，选型时反复用
# -*- coding: utf-8 -*-
"""A/B 实测：同一任务打几个候选模型，记录延迟、token、回答长度、是否报错。

用法: python 模型AB.py [--models id1,id2] [--runs 2]
"""
from __future__ import annotations

import argparse
import json
import os
import time
import urllib.request

# 模型 API 直连（代理挂时模型仍可用）
import urllib.request as _ur
_DIRECT_OPENER = _ur.build_opener(_ur.ProxyHandler({}))

# 端点与 key 一律从现行 config.yaml 读，不写死平台（TokenPlus 2026-12-20 起 phase_out，写死必死）
CONFIG = r"$HERMES_DATA\config.yaml"
ENV_FILE = r"$HERMES_DATA\.env"
DEFAULT_URL = "https://api.commandcode.ai/inference/v1/chat/completions"
URL = DEFAULT_URL


def _env(name: str) -> str:
    """环境变量优先，其次 Hermes 的 .env（网关进程外手动跑脚本时环境变量常常没有）。"""
    v = os.environ.get(name)
    if v:
        return v
    try:
        with open(ENV_FILE, encoding="utf-8") as fh:
            for line in fh:
                s = line.strip()
                if s.startswith(name + "="):
                    return s.split("=", 1)[1].strip().strip('"').strip("'")
    except OSError:
        pass
    return ""


def resolve() -> tuple[str, str]:
    """(chat/completions URL, key)：取 config.yaml 里「L1 主力」，缺了退「L1w 写作」。"""
    try:
        import yaml
        provs = (yaml.safe_load(open(CONFIG, encoding="utf-8")) or {}).get("providers") or {}
        for slot in ("L1 主力", "L1w 写作", "L2 强判读"):
            p = provs.get(slot) or {}
            if not isinstance(p, dict):
                continue
            base = (p.get("base_url") or "").rstrip("/")
            key = _env(p.get("key_env") or "")
            if base and key:
                return base + "/chat/completions", key
    except Exception:                                       # noqa: BLE001
        pass
    return DEFAULT_URL, _env("TOKENPLUS_API_KEY")

CANDIDATES = [
    "deepseek/deepseek-v4.1-flash-1017",   # 现行默认
    "deepseek/deepseek-v4-pro",
    "z-ai/glm-5.3",
    "z-ai/glm-5.3-flashx",
    "qwen/qwen4-max",
    "qwen/qwen-3.8-max",
    "moonshot-ai/kimi-k3.1-pro",
    "bytedance/seed-2.1-pro",
]

PROMPT = (
    "You are auditing a memory file. Given these three facts, answer in ONE short sentence "
    "which one is most likely stale and why:\n"
    "1) 'DSH runtime is 0.2.2-rc.3' (recorded 2026-11-10)\n"
    "2) 'DSH runtime is 0.2.2-rc.5' (recorded 2026-11-19)\n"
    "3) 'The proxy listens on 7891' (recorded 2026-11-01)\n"
)


def call(model: str, key: str) -> dict:
    body = json.dumps({
        "model": model,
        "messages": [{"role": "user", "content": PROMPT}],
        "max_tokens": 200,
        "temperature": 0,
    }).encode()
    req = urllib.request.Request(URL, data=body, headers={
        "Authorization": "Bearer " + key,
        "Content-Type": "application/json",
        # 必须带 UA：不带时 Cloudflare 直接 403 Forbidden（实测 urllib 默认 UA 被拦，加 UA 即 200）
        "User-Agent": "HermesAgent/1.0.8",
    })
    t0 = time.time()
    try:
        d = json.loads(_DIRECT_OPENER.open(req, timeout=180).read())
    except Exception as e:                                  # noqa: BLE001
        return {"model": model, "ok": False, "err": str(e)[:120], "sec": round(time.time() - t0, 1)}
    dt = time.time() - t0
    msg = (d.get("choices") or [{}])[0].get("message", {}).get("content", "")
    u = d.get("usage") or {}
    return {
        "model": model, "ok": True, "sec": round(dt, 1),
        "in": u.get("prompt_tokens"), "out": u.get("completion_tokens"),
        "len": len(msg or ""), "head": (msg or "").replace("\n", " ")[:70],
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default="")
    ap.add_argument("--runs", type=int, default=1)
    a = ap.parse_args()

    global URL
    URL, key = resolve()
    if not key:
        print("取不到 key：config.yaml 的 L1 主力 缺 key_env，且 .env 里没有对应变量")
        return 2
    print(f"端点 {URL}")
    models = [m for m in a.models.split(",") if m] or CANDIDATES

    rows = []
    for m in models:
        for _ in range(a.runs):
            r = call(m, key)
            rows.append(r)
            if r["ok"]:
                print(f"  {m:36s} {r['sec']:>6.1f}s  入{r['in']:>5} 出{r['out']:>4}  {r['head']}")
            else:
                print(f"  {m:36s} 失败 {r['err']}")
    ok = [r for r in rows if r["ok"]]
    print(f"\n成功 {len(ok)}/{len(rows)}；最快 {min((r['sec'] for r in ok), default=0)}s")

    out = r"$WORKSPACE\_tmp\模型AB-结果.json"
    json.dump(rows, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("明细:", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
