# -*- coding: utf-8 -*-
"""四榜交叉取分（2026-11-25 立）：AA v5 + Vals AI + LMArena（人类盲投）+ OpenRouter 用量。

背景：老板令「多看几个榜单，第一排行榜可能存在刷榜的嫌疑」——单榜只作候选，**两榜同向才定档**；
第三/四榜用来识别「榜分高但没人用」或「单榜异常冒尖」。

LMArena 入口：官网 `lmarena.ai` 全站 Cloudflare 403（patchright 有头/无头都过不去，2026-11-25 实测），
改用**官方 HuggingFace 镜像** `lmarena-ai/leaderboard-dataset`（每日更新，`text/latest`、`webdev/latest`）。

用法：
    python scripts/fetch_leaderboards.py            # 抓四榜（AA/Vals/OR 走 HTML；LMArena 走 HF parquet）
    python scripts/fetch_leaderboards.py --no-net   # 只用本地缓存
"""
import html as htmlmod
import json
import os
import re
import sys
import time
import urllib.request
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
PROXY = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy") or "http://127.0.0.1:7890"
HDR = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131 Safari/537.36",
       "Accept": "text/html,application/xhtml+xml", "Accept-Encoding": "identity"}
URL = {
    "aa": "https://artificialanalysis.ai/leaderboards/models",
    "vals": "https://www.vals.ai/",
    "or": "https://openrouter.ai/rankings",
}
HF = {
    "lmarena_text": "https://huggingface.co/datasets/lmarena-ai/leaderboard-dataset/resolve/main/text/latest-00000-of-00001.parquet",
    "lmarena_webdev": "https://huggingface.co/datasets/lmarena-ai/leaderboard-dataset/resolve/main/webdev/latest-00000-of-00001.parquet",
}
CACHE = Path(os.environ.get("TEMP") or os.environ.get("TMP") or ".") / "模型价格" / "leaderboards"


def scratch():
    for c in [Path(r"$WORKSPACE\_tmp\模型价格"), CACHE]:
        try:
            c.mkdir(parents=True, exist_ok=True)
            p = c / ".probe"
            p.write_text("x", encoding="utf-8")
            p.unlink()
            return c
        except Exception:
            continue
    return Path(".")


def fetch_bytes(url, timeout=120):
    openers = [urllib.request.build_opener(urllib.request.ProxyHandler({})),
               urllib.request.build_opener(urllib.request.ProxyHandler({"http": PROXY, "https": PROXY}))]
    last = None
    for op in openers:
        try:
            r = op.open(urllib.request.Request(url, headers=HDR), timeout=timeout)
            buf = []
            while True:
                c = r.read(65536)
                if not c:
                    break
                buf.append(c)
            return b"".join(buf)
        except Exception as e:
            last = e
    raise last


def norm(s):
    s = str(s).lower().replace("/", " ").replace(".", " ").replace("_", " ").replace("-", " ")
    return re.sub(r"\s+", " ", s).strip()


def parse_aa(t):
    body = re.search(r"<tbody.*?</tbody>", t, re.S)
    if not body:
        return []
    out = []
    for r in re.findall(r"<tr[^>]*>(.*?)</tr>", body.group(0), re.S):
        href = re.search(r'href="/models/([^"/]+)"', r)
        if not href:
            continue
        texts = re.findall(r">([A-Za-z0-9][^<>]{1,60})<", r)
        divs = [re.sub("<[^>]+>", "", x).strip() for x in re.findall(r'<div class="text-center">(.*?)</div>', r, re.S)]
        out.append({"name": texts[0].strip() if texts else href.group(1), "slug": href.group(1),
                    "II": divs[0] if divs else None})
    return out


def parse_vals(t):
    t = htmlmod.unescape(t)
    pat = re.compile(r'"model":\[0,"([^"]+)"\],\s*"accuracy":\[0,"([^"]*)"\],\s*"position":\[0,(\d+)\],'
                     r'\s*"company":\[0,"([^"]*)"\],\s*"slug":\[0,"([^"]*)"\],\s*"latency":\[0,([0-9.]+)\],'
                     r'\s*"cost":\[0,([0-9.]+)\]')
    out = []
    for m in pat.finditer(t):
        try:
            acc = float(m.group(2))
        except ValueError:
            continue
        out.append({"model": m.group(1), "vals": acc, "slug": m.group(5), "cost": float(m.group(7))})
    return out


def parse_or(t):
    rank = {}
    for b in re.findall(r'<script type="application/ld\+json">(.*?)</script>', t, re.S):
        try:
            j = json.loads(b)
        except Exception:
            continue
        if j.get("@type") == "ItemList":
            for it in j.get("itemListElement", []):
                item = (it.get("item") or "").replace("https://openrouter.ai/", "")
                if item:
                    rank[item] = it.get("position")
    return rank


def parse_lmarena(path):
    """HF parquet → [{model, elo, rank, votes}]，只取 category=overall。"""
    try:
        import pandas as pd
    except ImportError:
        return [], "缺 pandas"
    try:
        df = pd.read_parquet(path)
    except Exception as e:
        return [], f"读 parquet 失败 {type(e).__name__}"
    ov = df[df["category"] == "overall"].copy()
    ov["rating"] = pd.to_numeric(ov["rating"], errors="coerce")
    ov = ov.dropna(subset=["rating"])
    pub = str(ov["leaderboard_publish_date"].dropna().max())[:10] if "leaderboard_publish_date" in ov else ""
    rows = [{"model": r["model_name"], "elo": float(r["rating"]), "rank": int(r["rank"]),
             "votes": int(r["vote_count"] or 0)} for _, r in ov.iterrows()]
    return rows, pub


# 平台 slug → (LMArena 关键词, 排除词)
LM_KEY = {
    "deepseek/deepseek-v4.1-flash-1017": (["20261017"], []),
    "moonshot-ai/kimi-k3.1-pro": (["kimi k3.1 pro"], []),
    "qwen/qwen4-max": (["qwen4 max"], []),
    "tencent/hy4": (["tencent hy4", "hy4 "], ["flash"]),
    "tencent/hy4-flash": (["hy4 flash"], []),
    "z-ai/glm-5.3": (["glm 5.3"], ["flash"]),
    "z-ai/glm-5.3-flash": (["glm 5.3 flash"], []),
    "xiaomi/mimo-v2.6-pro": (["mimo v2.6 pro"], []),
    "xiaomi/mimo-v2.6-flash": (["mimo v2.6 flash"], []),
    "minimax/m3.1-flash": (["m3.1 flash"], []),
    "minimax/m3": (["minimax m3"], ["m3."]),
    "qwen/qwen-3.8-max": (["qwen3.8 max"], []),
    "moonshot-ai/kimi-k3": (["kimi k3"], ["k3."]),
    "deepseek/deepseek-v4-pro": (["deepseek v4 pro"], ["preview", "0813"]),
    "stepfun/step-5-preview": (["step 5"], []),
}


def main():
    offline = "--no-net" in sys.argv
    CACHE.mkdir(parents=True, exist_ok=True)
    pages = {}
    for k, u in URL.items():
        f = CACHE / f"{k}.html"
        if offline and f.exists():
            pages[k] = f.read_text(encoding="utf-8", errors="ignore")
            print(f"[{k}] 缓存")
        else:
            try:
                pages[k] = fetch_bytes(u).decode("utf-8", "ignore")
                f.write_text(pages[k], encoding="utf-8")
                print(f"[{k}] OK {len(pages[k])} 字节")
            except Exception as e:
                if f.exists():
                    pages[k] = f.read_text(encoding="utf-8", errors="ignore")
                    print(f"[{k}] 失败({type(e).__name__})，用缓存")
                else:
                    print(f"[{k}] 失败且无缓存：{type(e).__name__}")
                    pages[k] = ""

    lm = {}
    for k, u in HF.items():
        f = CACHE / f"{k}.parquet"
        if offline and f.exists():
            print(f"[{k}] 缓存")
        else:
            try:
                f.write_bytes(fetch_bytes(u, timeout=180))
                print(f"[{k}] OK {f.stat().st_size} 字节")
            except Exception as e:
                print(f"[{k}] 失败({type(e).__name__})" + ("，用缓存" if f.exists() else ""))
        if f.exists():
            rows, pub = parse_lmarena(f)
            lm[k] = {"rows": rows, "publish": pub}
            print(f"[{k}] overall {len(rows)} 条 · 发布 {pub}")

    aa = parse_aa(pages["aa"]); vals = parse_vals(pages["vals"]); orank = parse_or(pages["or"])
    aa_map = {norm(m["slug"]): m for m in aa if m["II"] and str(m["II"]).replace(".", "", 1).isdigit()}
    vals_map = {}
    for v in vals:
        kk = norm(v["slug"].split("_", 1)[-1])
        if kk not in vals_map or v["vals"] > vals_map[kk]["vals"]:
            vals_map[kk] = v
    print(f"\n解析：AA {len(aa)} 条（有分 {len(aa_map)}）· Vals {len(vals)} 条 · OR {len(orank)} 条")

    sd = scratch()
    snaps = sorted(sd.glob("price_snapshot_*.json"))
    if not snaps:
        print("！没有价格快照，先跑 python scripts/fetch_prices.py")
        return
    price = json.loads(snaps[-1].read_text(encoding="utf-8"))
    print(f"价格快照：{snaps[-1].name}（{len(price.get('models', {}))} 款）")

    def look(pool, slug):
        cands = {norm(slug), norm(slug.split("/")[-1])}
        for c in cands:
            if c in pool:
                return pool[c]
        flat = {k.replace(" ", ""): v for k, v in pool.items()}
        for c in cands:
            if c.replace(" ", "") in flat:
                return flat[c.replace(" ", "")]
        return None

    def lm_lookup(slug):
        spec = LM_KEY.get(slug)
        out = {}
        if not spec:
            return out
        keys, excl = spec
        for board, d in lm.items():
            hits = []
            for r in d["rows"]:
                n = norm(r["model"])
                if any(norm(k) in n for k in keys) and not any(norm(e) in n for e in excl):
                    hits.append(r)
            if hits:
                b = max(hits, key=lambda r: r["elo"])
                out[board] = {"elo": round(b["elo"], 1), "rank": b["rank"], "votes": b["votes"],
                              "name": b["model"]}
        return out

    rows = []
    for slug, v in price.get("models", {}).items():
        pr = v.get("price", {})
        i, o = pr.get("in_actual"), pr.get("out_actual")
        if not i or not o:
            continue
        blend = (3 * i + o) / 4
        a, vl = look(aa_map, slug), look(vals_map, slug)
        ll = lm_lookup(slug)
        lt = ll.get("lmarena_text"); lw = ll.get("lmarena_webdev")
        rows.append({"slug": slug, "in": i, "out": o, "blend": round(blend, 4),
                     "aa": a["II"] if a else None, "vals": round(vl["vals"], 2) if vl else None,
                     "lma_text": lt["elo"] if lt else None, "lma_text_rank": lt["rank"] if lt else None,
                     "lma_webdev": lw["elo"] if lw else None, "lma_webdev_rank": lw["rank"] if lw else None,
                     "lma_votes": (lw or lt or {}).get("votes"),
                     "or": orank.get(slug)})
    rows.sort(key=lambda r: (-(float(r["aa"]) if r["aa"] else -1), r["blend"]))

    print(f'\n{"平台 slug":38s} {"AA":>3} {"Vals":>6} {"LMA-T":>6} {"LMA-W":>6} {"OR":>3} {"融合":>7} {"II/元":>6}')
    for r in rows:
        per = f'{float(r["aa"]) / r["blend"]:.1f}' if r["aa"] and r["blend"] > 0 else "-"
        print(f'{r["slug"]:38s} {str(r["aa"] or "-"):>3} {str(r["vals"] if r["vals"] is not None else "-"):>6} '
              f'{str(r["lma_text"] or "-"):>6} {str(r["lma_webdev"] or "-"):>6} {str(r["or"] or "-"):>3} '
              f'{r["blend"]:>7} {per:>6}')

    out = sd / f"four_board_{time.strftime('%Y%m%d')}.json"
    out.write_text(json.dumps({"fetched": time.strftime("%Y-%m-%d %H:%M:%S"),
                               "sources": {"aa": URL["aa"], "vals": URL["vals"], "openrouter": URL["or"],
                                           "lmarena": "HF lmarena-ai/leaderboard-dataset (text/webdev latest)"},
                               "rows": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n快照: {out}")


if __name__ == "__main__":
    main()
