# -*- coding: utf-8 -*-
"""抓 TokenPlus 现价，回写技能根目录 prices.json（主平台价真值）。

用法：
  py 技能/model-pack/scripts/抓TP价目.py            # 只看，不写
  py 技能/model-pack/scripts/抓TP价目.py --write    # 现抓现写 prices.json

要点（铁律 7）：
- 真源＝portal https://www.tokenplus.cn/portal/api/v1/models（免鉴权，pageSize 上限 20，逐页翻 total）
- 取 pricing.*.actual_amount（实付价，元/百万 token）；sales_amount 存 base_in/base_out 备查
- **portal 每档价目是三层：`input_price` / `cache_price` / `output_price`**（各自的 `price_field` 字段标明；`cache_price` 对应 `usage_key=prompt_cache_hit_tokens`）。**只读 input/output 就会误判「这个模型没有 cache 定价」**——2026-12-27 就是这样把 `moonshot-ai/kimi-k3.2-flash` 错判成「禁入长会话」，实抓 `cache_price=0.04`。判「有没有 cache 价」**只能 grep 原始 portal JSON 里的 `cache_price`**，不许凭页面肉眼或 clients 字段。
- 国内平台直连不走代理：ProxyHandler({}) + UA（否则 Cloudflare 403）
- 写入时保留同 id 已有的 aa/vals 质量字段与 tier 标注，只换价
"""
import json
import os
import sys
import urllib.request

PORTAL = "https://www.tokenplus.cn/portal/api/v1/models?page={}&pageSize=20"
SK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRICES = os.path.join(SK, "prices.json")

CONFIG = os.path.normpath(os.path.join(SK, "..", "..", "Hermes", "data", "config.yaml"))


def load_tiers():
    """档位标注与 L1 主力真值读 config.yaml providers，脚本不抄模型 id"""
    import yaml
    data = yaml.safe_load(open(CONFIG, encoding="utf-8")) or {}
    tiers, l1 = {}, (data.get("model") or {}).get("default")
    for p in (data.get("providers") or {}).values():
        if not isinstance(p, dict) or not p.get("model"):
            continue
        name = str(p.get("name") or "")
        pool = p.get("models") or []
        if isinstance(pool, dict):
            pool = list(pool.keys())
        for mid in pool:
            tiers[str(mid)] = name + ("" if mid == p["model"] else "(备选)")
    return tiers, l1


TIERS, L1 = load_tiers()

_op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
_op.addheaders = [("User-Agent", "Mozilla/5.0")]


def fetch_all():
    """portal 返回 {"status":"ok","data":{"items":[...],"has_more":bool,"page":int,"page_size":int,"total":int}}"""
    items, page = [], 1
    while True:
        with _op.open(PORTAL.format(page), timeout=60) as r:
            d = json.loads(r.read().decode())
        d = d.get("data") or d
        batch = d.get("items") or []
        if not batch:
            break
        items += batch
        if not d.get("has_more") or len(items) >= (d.get("total") or 0):
            break
        page += 1
    return items


def num(x):
    try:
        return round(float(x), 6)
    except Exception:
        return None


def main():
    import datetime
    today = datetime.date.today().isoformat()
    items = fetch_all()
    old = json.load(open(PRICES, encoding="utf-8")) if os.path.exists(PRICES) else {"models": {}, "notes": []}
    models = {}
    for it in items:
        if it.get("model_type") != "llm":
            continue
        p = it.get("pricing") or {}
        ip, op_, cp = p.get("input_price") or {}, p.get("output_price") or {}, p.get("cache_price") or {}
        slug = it["model_slug"]
        o = old["models"].get(slug) or {}
        models[slug] = {
            "platform": "tokenplus",
            "in": num(ip.get("actual_amount")), "out": num(op_.get("actual_amount")), "cache": num(cp.get("actual_amount")),
            "base_in": num(ip.get("sales_amount")), "base_out": num(op_.get("sales_amount")),
            "discount": (p.get("current_discount") or {}).get("name") or "—",
            "has_time_periods": bool(p.get("has_time_periods")),
            "ctx": it.get("context_length"), "max_out": it.get("max_output_tokens"),
            "in_mod": it.get("input_modalities"),
            "tier": TIERS.get(slug, o.get("tier", "")),
            "aa": o.get("aa"), "vals": o.get("vals"),
        }
    l1 = models.get(L1)
    if not l1:
        sys.exit("未在 portal 全表里找到 L1 主力 " + L1 + " —— 先查平台是否下架，别照写")
    l1cost = l1["in"] * 20000 / 1e6 + l1["out"] * 8000 / 1e6
    derived = {m: {"cost_20k8k": round(v["in"] * 20000 / 1e6 + v["out"] * 8000 / 1e6, 6),
                   "x_vs_L1": round((v["in"] * 20000 / 1e6 + v["out"] * 8000 / 1e6) / l1cost, 2)}
               for m, v in models.items()}
    out = dict(old)
    out.update({"schema": old.get("schema", 3), "updated": today,
                "unit": "元/百万 token（TokenPlus 实付价 actual_amount；平台内人民币计价，无汇率）",
                "sources": "TokenPlus portal https://www.tokenplus.cn/portal/api/v1/models（{} 实抓，免鉴权，pageSize=20 翻页全量 {} 条，其中 llm {} 条）".format(today, len(items), len(models)),
                "models": models, "derived": derived})
    print("抓到 llm {} 条 · 总条目 {} · L1 单次成本 {:.5f} 元".format(len(models), len(items), l1cost))
    for k in TIERS:
        if k in models:
            print("  {:<38} in={} out={} cache={} x_vs_L1={}".format(k, models[k]["in"], models[k]["out"], models[k]["cache"], derived[k]["x_vs_L1"]))
    if "--write" in sys.argv:
        json.dump(out, open(PRICES, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("已写入", PRICES, "updated=", today)
    else:
        print("（未写盘；加 --write 才回写 prices.json）")


if __name__ == "__main__":
    main()
