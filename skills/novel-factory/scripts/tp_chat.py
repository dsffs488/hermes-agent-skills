"""TokenPlus / DeepSeek 官方 剩余算力直调通道（用完即弃档）。

为什么存在：2026-12-20 老板拍板单用 MoAT，但 TP 与 DS 官方账上还有余额
（TP 2.84 元 / DS 官方 0.54 元），要求「记得利用」。MoAT 走 Hermes provider
体系要改 config + 重启；本脚本读 Hermes/data/.env 直连，进程级生效，无需重启。

用法：
  py tp_chat.py --platform tp --prompt-file p.txt --out out.md
  py tp_chat.py --platform ds --prompt-file p.txt --out out.md --max-tokens 2000
  py tp_chat.py --platform tp --ping          # 只验通道 + 打印计费

记账：每次调用追加一行到 D:\\agent\\工作区\\_数据\\剩余算力用量.jsonl
（平台/模型/耗时/prompt_tokens/completion_tokens/cost/时间），便于算余额消耗。
"""
import argparse
import datetime as dt
import json
import os
import sys
import time
import urllib.error
import urllib.request

ENV_PATH = r"$HERMES_DATA\.env"
LEDGER = r"$WORKSPACE\_数据\剩余算力用量.jsonl"

PLATFORMS = {
    "tp": {
        "base": "https://api.tokenplus.cn/v1/chat/completions",
        "key": "HERMES_PROVIDER_TOKENPLUS_API_KEY",
        "default_model": "deepseek/deepseek-v4.1-flash-1214",  # 老板 2026-12-20 指定（TokenPlus 在架；L1 主力＝同级 -1017）
        "balance": None,  # 余额只能网页看，老板口报
    },
    "ds": {
        "base": "https://api.deepseek.com/chat/completions",
        "key": "HERMES_PROVIDER_DEEPSEEK_API_KEY",
        "default_model": "deepseek-chat",
        "balance": "https://api.deepseek.com/user/balance",
    },
}


def load_env():
    env = {}
    if not os.path.exists(ENV_PATH):
        sys.exit(f"[err] 找不到 {ENV_PATH}")
    for line in open(ENV_PATH, encoding="utf-8"):
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def call(platform, model, prompt, max_tokens, temperature, extra=None):
    cfg = PLATFORMS[platform]
    env = load_env()
    key = env.get(cfg["key"], "")
    if not key:
        sys.exit(f"[err] .env 里没有 {cfg['key']}")
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": max_tokens,
        "temperature": temperature,
    }
    if extra:
        payload.update(extra)
    body = json.dumps(payload).encode()
    last = None
    for attempt in range(3):
        req = urllib.request.Request(cfg["base"], data=body, method="POST")
        req.add_header("Authorization", "Bearer " + key)
        req.add_header("Content-Type", "application/json")
        t0 = time.time()
        try:
            r = urllib.request.urlopen(req, timeout=300)
            d = json.loads(r.read().decode())
            txt = (d.get("choices") or [{}])[0].get("message", {}).get("content", "")
            return txt, d.get("usage") or {}, round(time.time() - t0, 1)
        except urllib.error.HTTPError as e:
            err = e.read().decode()[:300]
            last = f"HTTP {e.code}: {err}"
            if e.code in (400, 401, 402, 403, 404):
                break  # 参数/余额/权限问题，重试无意义
        except Exception as e:  # SSL EOF、超时
            last = repr(e)[:200]
        time.sleep(3 + 2 * attempt)
    sys.exit(f"[err] {platform} 调用失败：{last}")


def balance(platform):
    cfg = PLATFORMS[platform]
    if not cfg["balance"]:
        return "（TP 无公开余额接口，看网页或老板口报）"
    env = load_env()
    req = urllib.request.Request(cfg["balance"])
    req.add_header("Authorization", "Bearer " + env.get(cfg["key"], ""))
    try:
        return json.loads(urllib.request.urlopen(req, timeout=20).read().decode())
    except Exception as e:
        return f"查询失败 {e!r}"[:120]


def ledger(rec):
    os.makedirs(os.path.dirname(LEDGER), exist_ok=True)
    with open(LEDGER, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--platform", choices=list(PLATFORMS), default="tp")
    ap.add_argument("--model", default=None)
    ap.add_argument("--prompt")
    ap.add_argument("--prompt-file")
    ap.add_argument("--out")
    ap.add_argument("--max-tokens", type=int, default=4000)
    ap.add_argument("--temperature", type=float, default=1.0)
    ap.add_argument("--extra-json", default=None, help='额外字段 JSON，例如 \'{"thinking":{"type":"disabled"}}\'')
    ap.add_argument("--ping", action="store_true")
    a = ap.parse_args()
    extra = json.loads(a.extra_json) if a.extra_json else None

    model = a.model or PLATFORMS[a.platform]["default_model"]

    if a.ping:
        txt, usage, sec = call(a.platform, model, "Reply with exactly: OK", 20, 1.0)
        print(f"[{a.platform}/{model}] {sec}s reply={txt!r} usage={usage}")
        print("余额:", balance(a.platform))
        return 0

    if not a.prompt and not a.prompt_file:
        sys.exit("[err] 需要 --prompt 或 --prompt-file")
    prompt = a.prompt or open(a.prompt_file, encoding="utf-8").read()

    txt, usage, sec = call(a.platform, model, prompt, a.max_tokens, a.temperature, extra)
    if not txt.strip():
        sys.exit("[err] 返回正文为空（推理型模型可能把 max_tokens 花在 reasoning 上，加大 --max-tokens）")

    if a.out:
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        with open(a.out, "w", encoding="utf-8", newline="\n") as f:
            f.write(txt if txt.endswith("\n") else txt + "\n")
        print(f"[ok] {a.out}  {len(txt)} chars  {sec}s")

    ledger({
        "ts": dt.datetime.now().isoformat(timespec="seconds"),
        "platform": a.platform, "model": model, "seconds": sec,
        "prompt_tokens": usage.get("prompt_tokens"),
        "completion_tokens": usage.get("completion_tokens"),
        "cost": usage.get("cost"),
        "out": a.out,
    })
    print("usage:", usage)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
