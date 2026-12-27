# -*- coding: utf-8 -*-
"""LMArena text 分项榜：抓 HuggingFace parquet，按中文/英文/创意/代码/数学/指令/长文/多轮打分。

用途：选模型先看「同维度谁第一」，不要只拿 AA 总分或直觉定档。
平台模型到 LMArena 名字的映射在 ALIAS，新增模型时补一行。

用法（Windows 用 `py`；Hermes 自带 python3.14 无 pandas）：
    py 技能/model-pack/scripts/fetch_dimensions.py
    py 技能/model-pack/scripts/fetch_dimensions.py --no-net
"""
import os
import sys
import urllib.request

URL = "https://huggingface.co/datasets/lmarena-ai/leaderboard-dataset/resolve/main/text/latest-00000-of-00001.parquet"
CACHE = r"$WORKSPACE/_tmp/模型价格/lmarena_text_latest.parquet"
CATS = ["overall", "chinese", "english", "creative_writing", "coding",
        "math", "instruction_following", "longer_query", "multi_turn"]
ALIAS = {
    "qwen/qwen4-max": "Qwen3.8-Max",
    "moonshot-ai/kimi-k3.1-pro": "Kimi K3.1 Pro (Max)",
    "deepseek/deepseek-v4.1-flash-1017": "DeepSeek-V4.1-Flash-20260910 (Max)",
    "minimax/m4": "MiniMax-M3",
    "qwen/qwen-3.7-flash": "Qwen3.5-Flash",
}


def fetch():
    if "--no-net" in sys.argv and os.path.exists(CACHE):
        return CACHE
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy") or "http://127.0.0.1:7890"
    hdr = {"User-Agent": "Mozilla/5.0"}
    last = None
    for op in (urllib.request.build_opener(urllib.request.ProxyHandler({})),
               urllib.request.build_opener(urllib.request.ProxyHandler({"http": proxy, "https": proxy}))):
        try:
            with op.open(urllib.request.Request(URL, headers=hdr), timeout=180) as r:
                data = r.read()
            with open(CACHE, "wb") as f:
                f.write(data)
            return CACHE
        except Exception as e:
            last = e
    raise last


def main():
    try:
        import pandas as pd
    except ImportError:
        print("缺 pandas：请用 `py` 运行本脚本（Hermes 的 python3.14 无 pandas）")
        return 1
    path = fetch()
    try:
        df = pd.read_parquet(path)
    except Exception as e:
        print("读 parquet 失败：%s（需 pyarrow；用 py 运行）" % type(e).__name__)
        return 2
    models = [m for m in ALIAS.values() if m in set(df["model_name"])]
    if not models:
        print("LMArena 榜内找不到映射模型；先更新 ALIAS")
        return 2
    sub = df[df["category"].isin(CATS)]
    sub = sub[sub["model_name"].isin(models)]
    rating = sub.pivot_table(index="model_name", columns="category", values="rating", aggfunc="first").reindex(models)
    rank = sub.pivot_table(index="model_name", columns="category", values="rank", aggfunc="first").reindex(models)
    print("# LMArena text 分项 Elo（越高越好）；下表另给分项排名")
    print(rating.round(1).to_string())
    print("\n# 排名")
    print(rank.to_string())
    print("\n注：qwen4-max 取同家族 Qwen3.8-Max；M4 取同家族 MiniMax-M3 作下限。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
