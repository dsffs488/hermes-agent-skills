# EXPIRES: 2027-06-10
"""一体化出稿：TokenPlus 写作档（L1w）生成 → 剥思考泄漏 → slop+rhythm 双闸 → 不过自动重试。

把「写稿 + 去AI味 + 节奏机检」焊成一条不可绕过的流水线，替代手动串三四个脚本。
默认走 ask.py 的 --novel 模式（已内置「只出正文」强制指令 + 泄漏剥离 + temp 0.85）。

用法：
  python novel_gen.py --prompt 章节prompt.txt --out out_ch1.md
  python novel_gen.py --prompt p.txt --out out.md --model z-ai/glm-5.3-flash
  python novel_gen.py --prompt p.txt --out out.md --max-retry 2 --json

退出码：0 = 出稿且过双闸；1 = 重试用尽仍不过；2 = 调用失败
"""
import argparse
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ASK = r"$WORKSPACE/scripts/其他/ask.py"
SLOP = os.path.join(HERE, "slop_check.py")
RHYTHM = os.path.join(HERE, "rhythm_check.py")
PY = sys.executable or "py"


def run_ask(prompt_file, model, extra_prompt=""):
    pf = prompt_file
    if extra_prompt:
        combined = open(prompt_file, encoding="utf-8").read() + "\n\n" + extra_prompt
        pf = os.path.join(os.path.dirname(prompt_file) or ".",
                          "_novel_gen_retry_prompt.txt")
        open(pf, "w", encoding="utf-8").write(combined)
    cmd = [PY, ASK, "--model", model, "--novel", "--raw", "--file", pf]
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", timeout=300)
    txt = p.stdout.strip()
    return txt, p.stderr.strip()


def run_check(script, path):
    p = subprocess.run([PY, script, path, "--json"], capture_output=True,
                       text=True, encoding="utf-8", timeout=120)
    try:
        return json.loads(p.stdout), p.returncode
    except Exception:
        return {"_raw": p.stdout, "_err": p.stderr}, p.returncode


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prompt", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--model", default="z-ai/glm-5.3-flash")  # 2026-12-27: 主平台 TokenPlus 的 L1w 写作档（旧 12-14 注：MOAT 写作档，已废）
    ap.add_argument("--max-retry", type=int, default=1)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    last_fail = ""
    for attempt in range(a.max_retry + 1):
        extra = ""
        if attempt > 0 and last_fail:
            extra = ("Previous draft FAILED these checks: " + last_fail +
                     ". Rewrite the whole passage fixing exactly these issues. "
                     "Still output ONLY the final prose.")
        txt, err = run_ask(a.prompt, a.model, extra)
        if not txt:
            print(f"[novel_gen] 第{attempt+1}次调用失败: {err[:300]}", file=sys.stderr)
            if attempt >= a.max_retry:
                return 2
            continue
        open(a.out, "w", encoding="utf-8").write(txt)

        slop, _ = run_check(SLOP, a.out)
        rhy, _ = run_check(RHYTHM, a.out)
        fails = list(slop.get("fails", [])) + list(rhy.get("fails", []))
        warns = list(rhy.get("warns", []))
        if not fails:
            if a.json:
                print(json.dumps({"out": a.out, "attempt": attempt + 1, "pass": True,
                                  "slop": slop.get("slop_penalty"),
                                  "action": rhy.get("action_ratio"),
                                  "warns": warns}, ensure_ascii=False))
            else:
                print(f"✓ 通过（第{attempt+1}次）→ {a.out}")
                print(f"  slop分 {slop.get('slop_penalty')}/10 | 动作占比 {rhy.get('action_ratio'):.0%}" +
                      (f" | 警告: {'; '.join(warns)}" if warns else ""))
            return 0
        last_fail = "; ".join(fails)
        print(f"[novel_gen] 第{attempt+1}次未过：{last_fail}", file=sys.stderr)

    print(f"[novel_gen] 重试用尽仍不过：{last_fail}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
