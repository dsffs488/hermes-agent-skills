"""报告「到底用了哪些模型」——只读 state.db，不调任何 API，0 成本。

用途：老板问「多模型配合在哪」「现在跑什么模型」「派工有没有真发生」时，
先跑这个拿硬数字，不要靠印象或 grep 会话 dump（dump 里带工具清单，全是假命中）。

用法：python 技能/model-pack/scripts/usage_report.py [--db <state.db 路径>]
"""
import argparse
import os
import sqlite3
import sys

DEFAULT_DB = r"$HERMES_DATA\state.db"

QUERIES = [
    ("各模型实际会话数 (session_model_usage)",
     "SELECT model, COUNT(*) AS n FROM session_model_usage GROUP BY model ORDER BY n DESC"),
    ("kanban 派工执行数 (worker_executions)",
     "SELECT COUNT(*) AS n FROM worker_executions"),
    ("子代理派发轮次 (async_delegations)",
     "SELECT COUNT(*) AS n FROM async_delegations"),
    ("可续做子代理 (resumable_subagents)",
     "SELECT COUNT(*) AS n FROM resumable_subagents"),
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=DEFAULT_DB)
    args = ap.parse_args()

    if not os.path.exists(args.db):
        print(f"[err] 找不到 state.db: {args.db}", file=sys.stderr)
        return 2

    conn = sqlite3.connect(f"file:{args.db}?mode=ro", uri=True)
    try:
        for title, sql in QUERIES:
            print(f"\n== {title} ==")
            try:
                rows = conn.execute(sql).fetchall()
            except sqlite3.Error as exc:
                print(f"  [skip] {exc}")
                continue
            if not rows:
                print("  （空）")
                continue
            for row in rows:
                print("  " + "  ".join(str(c) for c in row))

        models = {r[0] for r in conn.execute(
            "SELECT DISTINCT model FROM session_model_usage")}
    finally:
        conn.close()

    print("\n== 判读 ==")
    if len(models) <= 1:
        print(f"  只有 {len(models)} 个模型出现过 → 升档通道从未真正使用。")
        print("  L2/L3 唯一实现通道是 ask.py 串行点射，见 references/routing-and-channels.md")
    else:
        print(f"  {len(models)} 个模型出现过：{', '.join(sorted(models))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
