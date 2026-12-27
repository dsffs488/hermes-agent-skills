# -*- coding: utf-8 -*-
"""模型包 v2.1 · 取价与折合复算（唯一权威取价路径，替代手抓）

用法：
    python scripts/fetch_prices.py        # 全量：portal 价 + 三源健康检查 + 折合表
    python scripts/fetch_prices.py --md   # 只打 markdown 折合表

口径（章程 v4.5 第 6 条）：
    融合价   = (3*P_in + P_out)/4                    # 3:1 blended
    缓存修正 = ((1-h)*P_in + h*P_cache)*3 + P_out)/4 # h 默认 0.5
    时段期望 = (1-s)*off + s*peak, peak = 2*off        # s 默认 0.21
    每元得分 = 榜分 / 融合价

数据源：
    [权威] 词元优选 portal API（实付 actual_amount / 基础价 sales_amount / 高峰系数）
    [交叉] OpenRouter / LiteLLM model_prices / models.dev api.json（免费，字段口径范本）
安全：key 只从 .env 读入内存，绝不打印、绝不落盘。
"""
import json, os, re, sys, time, urllib.request, urllib.error
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent        # $SKILLS\model-pack
ENV = Path(os.environ.get("DSH_HOME", r"$HERMES_DATA")) / ".env"
def _pick_scratch():
    """快照目录：优先工作区 _tmp（持久留痕），无写权限时退 %TEMP%（沙箱内的常态）。"""
    cands = [Path(r"$WORKSPACE\_tmp\模型价格"),
             Path(os.environ.get("TEMP") or os.environ.get("TMP") or ".") / "模型价格"]
    for c in cands:
        try:
            c.mkdir(parents=True, exist_ok=True)
            probe = c / ".probe"
            probe.write_text("x", encoding="utf-8")
            probe.unlink()
            return c
        except Exception:
            continue
    return Path(".")


SCRATCH = _pick_scratch()
PORTAL = "https://www.tokenplus.cn/portal/api/v1/models?page={p}&pageSize=20"
PROXY = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy") or "http://127.0.0.1:7890"
# ⚠ 代理不是常开（机场客户端关掉后 127.0.0.1:7890 连接被拒 → 全脚本挂）。
# 因此：直连优先，网络层失败再回退代理；HTTP 状态码错误不回退（那是鉴权/路径问题）。
DIRECT_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
PROXY_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({"http": PROXY, "https": PROXY}))
HDR = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}

# 榜分台账：AA Intelligence Index v5（来源 = 记忆\事实库\模型与价格\leaderboard-ledger.md，抓取 2026-10-29；无条目写 None，禁编造）
# ⚠ 旧 v4.x 分已随 v2.6 全线作废，不要再把 v4 数字塞回来；有新版分先更新本字典与 ledger。
II = {"deepseek/deepseek-v4.1-flash-1017": 32, "xiaomi/mimo-v2.6-flash": 27,
      "xiaomi/mimo-v2.6-pro": 30, "qwen/qwen-3.8-27b": 20,
      "deepseek/deepseek-v4-pro-0813": 23, "minimax/m3": 19,
      "z-ai/glm-5.3": 32, "qwen/qwen-3.8-max": 34, "moonshot-ai/kimi-k3.1-pro": 46}


def env_key(name):
    """从 .env 读 key；只返回值，不打印。"""
    if os.environ.get(name):
        return os.environ[name]
    if ENV.exists():
        for line in ENV.read_text(encoding="utf-8", errors="ignore").splitlines():
            m = re.match(rf"\s*(?:export\s+)?{name}\s*=\s*(.+?)\s*$", line)
            if m:
                return m.group(1).strip().strip('"').strip("'")
    return None


def get(url, key=None, timeout=45):
    h = dict(HDR)
    if key:
        h["Authorization"] = "Bearer " + key
    req = urllib.request.Request(url, headers=h)
    last = None
    for op in (DIRECT_OPENER, PROXY_OPENER):
        try:
            with op.open(req, timeout=timeout) as r:
                return r.status, r.read()
        except urllib.error.HTTPError:
            raise                      # 鉴权/路径类错误：不回退
        except Exception as e:         # 网络层失败（连接被拒/超时 DNS）→ 换通道
            last = e
    raise last


def get_retry(url, key=None, tries=3, timeout=120):
    """外网大文件（LiteLLM 2.8MB）易 IncompleteRead：关压缩 + 重试。"""
    for k in range(tries):
        try:
            h = dict(HDR, **{"Accept-Encoding": "identity"})
            if key:
                h["Authorization"] = "Bearer " + key
            req = urllib.request.Request(url, headers=h)
            last = None
            for op in (DIRECT_OPENER, PROXY_OPENER):
                try:
                    with op.open(req, timeout=timeout) as r:
                        return r.status, r.read()
                except urllib.error.HTTPError:
                    raise
                except Exception as e:
                    last = e
            raise last
        except Exception:
            if k == tries - 1:
                raise
            time.sleep(2)


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def fetch_portal():
    key = env_key("TOKENPLUS_API_KEY_GM") or env_key("TOKENPLUS_API_KEY")
    auth = bool(key)
    out, page = [], 1
    while True:
        try:
            st, body = get(PORTAL.format(p=page), key)
        except urllib.error.HTTPError as e:
            if auth and e.code in (401, 403):
                auth = False
                continue
            return out, f"HTTP {e.code}", auth
        d = json.loads(body).get("data", {})
        out += d.get("items", [])
        if page * d.get("page_size", 20) >= d.get("total", 0) or page > 20:
            return out, f"OK {len(out)} models", auth
        page += 1


def price_of(item):
    p = item.get("pricing") or {}
    ip, op, cp = p.get("input_price") or {}, p.get("output_price") or {}, p.get("cache_price") or {}
    peak = None
    for t in ((p.get("effective_price") or {}).get("tiers") or []):
        for it in (t.get("price_items") or []):
            pp = it.get("period_prices") or {}
            if pp and it.get("usage_key") == "completion_tokens":
                peak = next(iter(pp.values()))
    return {
        "in_actual": num(ip.get("actual_amount")), "in_base": num(ip.get("sales_amount")),
        "out_actual": num(op.get("actual_amount")), "out_base": num(op.get("sales_amount")),
        "cache": num(cp.get("actual_amount")), "peak_factor": (num(peak) / num(op.get("unit_price"))) if peak and num(op.get("unit_price")) else None,
        "discount": ((p.get("current_discount") or {}).get("name") or "—"),
    }


def cross_check():
    """三源健康检查：只验活 + 数 cache/batch 字段，不当取价源。短超时：不通就跳过。"""
    res = []
    srcs = [("OpenRouter", "https://openrouter.ai/api/v1/models"),
            ("LiteLLM", "https://raw.githubusercontent.com/BerriAI/litellm/main/model_prices_and_context_window.json"),
            ("models.dev", "https://models.dev/api.json")]
    for name, url in srcs:
        try:
            st, body = get_retry(url, tries=1, timeout=15)
            j = json.loads(body)
            if name == "OpenRouter":
                n = len(j.get("data", [])); cc = sum(1 for m in j["data"] if (m.get("pricing") or {}).get("input_cache_read"))
            elif name == "LiteLLM":
                n = len(j); cc = sum(1 for v in j.values() if isinstance(v, dict) and v.get("cache_read_input_token_cost"))
            else:
                n = sum(len(p.get("models", {})) for p in j.values())
                cc = sum(1 for p in j.values() for m in p.get("models", {}).values() if (m.get("cost") or {}).get("cache_read"))
            res.append(f"{name}: {st} OK · {n} 条 · 带缓存价 {cc}")
        except Exception as e:
            res.append(f"{name}: 未取得（{type(e).__name__}）")
    return res


def price_diff(snap):
    """与目录里最近一份旧快照比：新增 / 消失 / 变价。价格会随平台活动浮动，这是留痕。"""
    today = time.strftime("%Y%m%d")
    files = sorted(SCRATCH.glob("price_snapshot_*.json"))
    prevs = [f for f in files if today not in f.name]
    if not prevs:
        return "（无更早快照，跳过变价对比）"
    pf = prevs[-1]
    try:
        old = json.loads(pf.read_text(encoding="utf-8")).get("models", {})
    except Exception as e:
        return f"（读旧快照失败：{type(e).__name__}）"
    old_p = {k: (v.get("price") if isinstance(v, dict) else v) for k, v in old.items()}
    new = {k: v["price"] for k, v in snap.items()}
    adds = sorted(set(new) - set(old_p))
    goes = sorted(set(old_p) - set(new))
    chg = []
    for k in sorted(set(old_p) & set(new)):
        oi, oo = old_p[k].get("in_actual"), old_p[k].get("out_actual")
        ni, no = new[k].get("in_actual"), new[k].get("out_actual")
        if None in (oi, oo, ni, no):
            continue
        if abs(oi - ni) > 1e-9 or abs(oo - no) > 1e-9:
            chg.append(f"  {k}: {oi:g}/{oo:g} → {ni:g}/{no:g}")
    lines = [f"[变价对比 vs {pf.name}] 新增 {len(adds)} · 消失 {len(goes)} · 变价 {len(chg)}"]
    lines += [f"  + {s}" for s in adds] + [f"  - {s}" for s in goes] + chg
    return "\n".join(lines)


def main():
    args = sys.argv[1:]
    skip_cross = ("--md" in args) or ("--no-cross" in args)
    items, status, auth = fetch_portal()
    now = time.strftime("%Y-%m-%d %H:%M:%S")
    rows_basic, snap = [], {}
    for it in items:
        slug = it.get("model_slug")
        pr = price_of(it)
        if pr["in_actual"] is None or pr["out_actual"] is None:
            continue
        snap[slug] = {"price": pr, "ctx": it.get("context_length")}
        i, o, c = pr["in_actual"], pr["out_actual"], pr["cache"] or 0.0
        b = (3 * i + o) / 4
        rows_basic.append((slug, i, o, c, b, b * 2, b * 1.21, (3 * (0.5 * i + 0.5 * c) + o) / 4,
                           II.get(slug)))
    rows_basic.sort(key=lambda r: (-(r[7] / r[4]) if r[7] else 0))
    SCRATCH.mkdir(parents=True, exist_ok=True)
    out = SCRATCH / f"price_snapshot_{time.strftime('%Y%m%d')}.json"
    out.write_text(json.dumps({"fetched_at": now, "source": "tokenplus portal", "auth": auth, "models": snap}, ensure_ascii=False, indent=1), encoding="utf-8")

    lines = [f"<!-- 抓取 {now} · 非高峰实付 / 高峰(基础价×2) / 期望s=0.21 / 缓存h=0.5 -->",
             f"分母: 融合价=(3·输入+输出)/4（元/M token）；榜分 AA II v5（2026-10-29）；portal: {status}{'' if auth else '（未带 key）'}", "",
             "| 模型(ID) | 实付输入/输出 | 融合价 | 高峰融合 | 期望价 | 缓存修正 | 每元融合(非高峰) | 高峰口径 |",
             "|---|---|---|---|---|---|---|---|"]
    for slug, i, o, c, b, bp, be, bc, ii in rows_basic:
        sc = f"{ii/b:.2f}" if ii else "—(无榜分)"
        sp = f"{ii/bp:.2f}" if ii else "—"
        lines.append(f"| `{slug}` | {i:g} / {o:g} | {b:.3f} | {bp:.3f} | {be:.3f} | {bc:.3f} | {sc} | {sp} |")
    report = "\n".join(lines)
    try:
        print(report)
        print("\n" + price_diff(snap))
        if not skip_cross:
            print("\n[三源交叉健康] " + " | ".join(cross_check()))
    except UnicodeEncodeError:
        print(report.encode("utf-8", "replace").decode("utf-8"))
    mdf = SCRATCH / f"price_table_{time.strftime('%Y%m%d')}.md"
    mdf.write_text(report, encoding="utf-8")
    print(f"\n快照: {out}\n表格: {mdf}")


if __name__ == "__main__":
    main()
