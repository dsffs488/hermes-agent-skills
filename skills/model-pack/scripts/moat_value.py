# -*- coding: utf-8 -*-
"""MOAT 性价比排行（含峰谷定价）。

数据源：references/moat-prices-20261214.json（从 MOAT 模型页实抓，USD / 1M tokens）
峰谷规则（页面原文）：DeepSeek 系标 "Off-peak shown (17h/day) · peak $X / $Y
01–04 & 06–10 UTC, Mon–Fri" → 高峰 = 非高峰 ×2，北京时间 09:00–12:00、14:00–18:00 工作日。

判据：融合价 = (3·in + out)/4（3:1 输入输出加权）；分/元 = Intelligence ÷ 融合价。
峰谷加权：E[P] = (1-s)·非峰 + s·2·非峰 = (1+s)·非峰，s = 工作时间内处于高峰的比例。

用法：
  py moat_value.py                    # 全量排行（s=0.5）
  py moat_value.py --s 0.7            # 高峰占比更高
  py moat_value.py --top 15
  py moat_value.py --query glm        # 只看名字含 glm 的
  py moat_value.py --task vision|write|judge|cheap
"""
from __future__ import annotations

import argparse
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "references", "moat-prices-20261214.json")

# Caps 里能确认多模态的模型（页面 Caps 列：Text/Vision/Reasoning）
VISION_HINT = ("glm", "deepseek", "gemini", "claude", "minimax", "muse", "gpt", "qwen", "kimi", "mimo")


def blend(inp: float, out: float) -> float:
    return (3 * inp + out) / 4


def load() -> list[dict]:
    rows = json.load(io.open(DATA, encoding="utf-8"))
    # 同名去重：付费版优先（Free 那条保留为单独条目）
    seen = {}
    for r in rows:
        key = (r["name"], bool(r["discount"] == "Free"))
        seen[key] = r
    return list(seen.values())


def weighted(r: dict, s: float) -> tuple[float, float]:
    """返回峰谷加权后的 (输入价, 输出价)。"""
    if r.get("peak_in") and r.get("peak_out"):
        k = 1 + s
        return r["inp"] * k, r["out"] * k
    return r["inp"], r["out"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--s", type=float, default=0.5, help="工作时间内高峰占比（默认 0.5）")
    ap.add_argument("--top", type=int, default=20)
    ap.add_argument("--query", default="")
    ap.add_argument("--task", choices=["vision", "write", "judge", "cheap", "strong"])
    a = ap.parse_args()

    rows = [r for r in load() if r.get("intel")]
    if a.query:
        rows = [r for r in rows if a.query.lower() in r["name"].lower()]
    if a.task == "vision":
        rows = [r for r in rows if any(k in r["name"].lower() for k in VISION_HINT)]
    elif a.task == "cheap":
        rows = [r for r in rows if weighted(r, a.s)[0] <= 0.2]
    elif a.task == "strong":
        rows = [r for r in rows if r["intel"] >= 45]
    elif a.task == "judge":
        rows = [r for r in rows if r["intel"] >= 40]

    scored = []
    for r in rows:
        wi, wo = weighted(r, a.s)
        b = blend(wi, wo)
        if b <= 0:
            continue
        scored.append((r["intel"] / b, r, wi, wo, b))
    scored.sort(key=lambda x: -x[0])

    print("MOAT 性价比排行（峰谷 s=%.2f，高峰=非峰×2；USD/1M）" % a.s)
    print("%-30s %-6s %13s %7s %8s %7s" % ("模型", "折扣", "加权 入/出", "智能", "融合价", "分/元"))
    for ratio, r, wi, wo, b in scored[: a.top]:
        print("%-30s %-6s %6.3f/%-6.3f %7.1f %8.3f %7.0f" % (
            r["name"][:30], r["discount"] or "-", wi, wo, r["intel"], b, ratio))
    return 0


if __name__ == "__main__":
    sys.exit(main())
