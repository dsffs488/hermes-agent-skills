"""跑同一个测试文件 N 轮，统计失败分布——判定「偶发失败是不是我的改动引入的」。

用法：
    py flaky_probe.py <repo_root> <test_file> [轮数] [-- PYTHONPATH值]

两边各跑一次才叫对照：
    py flaky_probe.py $AGENT_HOME/Hermes/src/hermes-agent-main tests/x.py 4
    py flaky_probe.py $AGENT_HOME/_baseline        tests/x.py 4    # 干净 worktree

判据：**同一测试名在两边都失败**才算上游偶发。仅仅两边失败数相同不算证据。

配套背景见技能 hermes-repair references/网关消息通道-微信iLink与重启通知.md 坑五。
"""
import os
import pathlib
import subprocess
import sys
from collections import Counter


def run_suite(root: pathlib.Path, test: str, runs: int, extra_env: dict) -> list[tuple[str, list[str]]]:
    rows = []
    for i in range(runs):
        try:
            r = subprocess.run(
                [sys.executable, "-m", "pytest", test, "-q", "--tb=no"],
                cwd=str(root), capture_output=True, text=True, timeout=1800, errors="replace",
                env={**os.environ, **extra_env},
            )
            out = (r.stdout or "") + (r.stderr or "")
        except subprocess.TimeoutExpired:
            rows.append((f"run{i+1}", ["<TIMEOUT>"]))
            print(f"  run{i+1}: TIMEOUT")
            continue
        failed = [
            line.split("::")[-1].split(" ")[0]
            for line in out.splitlines()
            if line.startswith("FAILED ")
        ]
        verdict = "PASS" if r.returncode == 0 else "FAIL"
        print(f"  run{i+1}: {verdict}  {failed if failed else ''}")
        rows.append((f"run{i+1}", failed))
    return rows


def main() -> int:
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    root = pathlib.Path(sys.argv[1])
    test = sys.argv[2]
    runs = int(sys.argv[3]) if len(sys.argv) > 3 and sys.argv[3].isdigit() else 4

    extra_env = {}
    if "--" in sys.argv:
        idx = sys.argv.index("--")
        if idx + 1 < len(sys.argv):
            extra_env["PYTHONPATH"] = sys.argv[idx + 1]

    if not (root / "tests").is_dir():
        print(f"!! {root} 下没有 tests/ —— worktree 路径可能被 git 拼多了一层（如 D:/d/agent/...），先 ls 确认")
        return 2

    print(f"== {root}")
    print(f"== {test}  ×{runs}")
    rows = run_suite(root, test, runs, extra_env)

    all_failed = [name for _r, names in rows for name in names]
    print()
    if all_failed:
        print("失败分布：")
        for name, n in Counter(all_failed).most_common():
            print(f"  {n}/{runs}  {name}")
        print()
        print("→ 拿这个分布去干净 worktree 再跑一遍；**同一测试名两边都失败**才是上游问题。")
    else:
        print(f"{runs}/{runs} 全过。")
        print("→ 如果别处报它失败，先怀疑测试环境（home_io_guard / PYTHONPATH），见技能 §4.6。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
