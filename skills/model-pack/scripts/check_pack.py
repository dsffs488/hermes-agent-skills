# -*- coding: utf-8 -*-
"""模型包一键自检 v7.0（改档 / 更新价格 / 排故障后跑一遍）

用法：
  python check_pack.py            # 快速：五档 provider 段 + UI 可见 + 一致性
  python check_pack.py --ratios   # 按 prices.json 现算各档相对 L1 倍率
  python check_pack.py --full     # 再逐档发一次真请求（会花钱）

退码：0 全过 / 1 有失败

现行五档 L0轻量/L1主力/L1w写作/L2强判读/L3定生死，档位真值运行时读 config.yaml providers，
脚本不抄模型 id（改档只改 config 一处 + 跑 换档.py）。
"""
import json
import os
import re
import sys
import urllib.error
import time
import urllib.request

HOME = os.environ.get("HERMES_HOME") or r"$HERMES_DATA"
CFG = os.path.join(HOME, "config.yaml")

# 五档真值由 config.yaml 现读，禁止静态副本
LEVELS = []
SLUGS = []

fails = []


def ok(msg):
    print("  [OK] " + msg)


def warn(msg):
    print("  [WARN] " + msg)


def bad(msg):
    print("  [FAIL] " + msg)
    fails.append(msg)


# ---------- 解析 config.yaml ----------
# 2026-12-12 修：原来是正则手写解析，只认 `models:` 的列表写法（`- name`），
# 认不出 dict 写法（`name: {}`）——L1 日常主力用 dict 挂 46 个模型，
# 于是被判「models = []」进而「没 key、跳过实跑」，全是假失败。
# 改：优先 PyYAML（yaml 是本机必装），失败才退回正则。

def _norm_models(m):
    """list / dict / None → 有序模型名 list"""
    if not m:
        return []
    if isinstance(m, dict):
        return [str(k) for k in m.keys()]
    if isinstance(m, list):
        return [str(x) for x in m]
    return []


def parse_providers(path):
    try:
        import yaml  # noqa
        data = yaml.safe_load(open(path, encoding="utf-8")) or {}
        out = {}
        for name, p in (data.get("providers") or {}).items():
            if not isinstance(p, dict):
                continue
            out[name] = {
                "models": _norm_models(p.get("models")),
                "model": str(p.get("model") or ""),
                "base_url": str(p.get("base_url") or ""),
                "api_key": str(p.get("api_key") or ""),
            }
        return out
    except Exception as e:
        # 2026-12-15 实测：用 Hermes 自带 python3.14 跑本脚本时没有 PyYAML →
        # 必须让正则兜底真能工作（下面的 "- item" 已是任意缩进，别写死 6 空格）。
        print("  [WARN] PyYAML 不可用（%s: %s），改用正则解析 config" % (type(e).__name__, e))
    # ---- 退回旧正则解析（只作保险） ----
    txt = open(path, encoding="utf-8").read()
    out, cur, inside = {}, None, False
    for ln in txt.splitlines():
        if re.match(r"^providers:\s*$", ln):
            inside = True
            continue
        if not inside:
            continue
        if ln and not ln.startswith(" "):
            break
        m = re.match(r"^  ([^\s:][^:]*):\s*$", ln)
        if m:
            cur = m.group(1).strip()
            out[cur] = {"models": [], "base_url": "", "api_key": ""}
            continue
        if cur is None:
            continue
        m = re.match(r"^    ([A-Za-z_]+):\s*(.*)$", ln)
        if m:
            k, v = m.group(1), m.group(2).strip().strip('"').strip("'")
            if k in ("base_url", "api_key"):
                out[cur][k] = v
            elif k == "models" and v.startswith("["):
                try:
                    out[cur]["models"] = json.loads(v.replace("'", '"'))
                except Exception:
                    out[cur]["models"] = re.findall(r"[\"']([^\"']+)[\"']", v)
            continue
        m = re.match(r"^\s*- (.*)$", ln)
        if m:
            out[cur]["models"].append(m.group(1).strip().strip('"').strip("'"))
    return out


def load_levels():
    """从 config.yaml 现读五档 (slug, model, base_url)，真值唯一在 config"""
    global LEVELS, SLUGS
    try:
        import yaml
        data = yaml.safe_load(open(CFG, encoding="utf-8")) or {}
        base = str((data.get("model") or {}).get("base_url") or "").rstrip("/")
        LEVELS = [(s, str(p.get("model") or ""), str(p.get("base_url") or ""))
                  for s, p in (data.get("providers") or {}).items()
                  if isinstance(p, dict) and p.get("model")
                  and str(p.get("base_url") or "").rstrip("/") == base]
    except Exception as e:
        print("  [FAIL] 读 config.yaml 失败：%s: %s" % (type(e).__name__, e))
        LEVELS = []
    SLUGS = [x[0] for x in LEVELS]
    return LEVELS


def load_env():
    p = os.path.join(HOME, ".env")
    d = {}
    if os.path.exists(p):
        for ln in open(p, encoding="utf-8"):
            ln = ln.strip()
            if not ln or ln.startswith("#") or "=" not in ln:
                continue
            k, v = ln.split("=", 1)
            d[k.strip()] = v.strip().strip('"').strip("'")
    return d


def resolve_key(raw, env):
    """config 里是 ${VAR}，从 .env / 环境变量取真值"""
    if not raw:
        return ""
    m = re.match(r"^\$\{([A-Za-z0-9_]+)\}$", raw)
    if m:
        return env.get(m.group(1)) or os.environ.get(m.group(1)) or ""
    return raw


def pref_values():
    p = os.path.join(HOME, "ui-preferences.json")
    if not os.path.exists(p):
        return None
    d = json.load(open(p, encoding="utf-8"))
    return d.get("values") or {}


def pref_list(values, key):
    v = values.get(key)
    if isinstance(v, str):
        try:
            v = json.loads(v)
        except Exception:
            return None
    return v


def print_ratios():
    """按最新 prices.json 现算每档相对 L1 的融合价比值。
    价格随折扣变动，倍率一律现算，不写死数字进文档。
    """
    load_levels()
    prices_path = os.path.normpath(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "prices.json"))
    if not os.path.exists(prices_path):
        print("找不到 prices.json：%s" % prices_path)
        return 1
    data = json.load(open(prices_path, encoding="utf-8"))
    models = data.get("models") or {}
    updated = data.get("updated", "?")

    def blended(mid):
        p = models.get(mid)
        if not p or "in" not in p or "out" not in p:
            return None
        return (3 * float(p["in"]) + float(p["out"])) / 4

    # 基准 = config 五档中的 L1 主力（第 2 档）
    base = blended(LEVELS[1][1]) if len(LEVELS) > 1 else None
    if not base:
        print("L1 基准价缺失（prices.json 里没有 %s），无法算倍率" % (LEVELS[1][1] if len(LEVELS) > 1 else "?"))
        return 1

    print("\n档位倍率（prices.json updated=%s · 融合价=(3*in+out)/4 · 基准=L1）" % updated)
    print("-" * 78)
    print("%-12s %-40s %10s %8s" % ("档位", "模型", "融合价", "相对L1"))
    print("-" * 78)
    missing = []
    for slug, mid, _ in LEVELS:
        v = blended(mid)
        if v is None:
            missing.append((slug, mid))
            print("%-12s %-40s %10s %8s" % (slug[:12], mid[:40], "-", "N/A"))
        else:
            print("%-12s %-40s %10.4f %7.2fx" % (slug[:12], mid[:40], v, v / base))
    if missing:
        print("\n⚠ 以下档位的模型不在 prices.json 里，倍率无法计算：")
        for slug, mid in missing:
            print("   %s → %s" % (slug, mid))
    print("\n注：倍率随价格波动，报给老板前必须带 updated=%s 这个日期。" % updated)
    return 0


def main():
    if "--ratios" in sys.argv:
        return print_ratios()
    full = "--full" in sys.argv
    cfg = CFG
    env = load_env()

    if not os.path.exists(cfg):
        bad("找不到 config.yaml")
        return 1
    load_levels()
    print("\n== 1. %d 档 provider 段 ==============" % len(LEVELS))
    provs = parse_providers(cfg)
    keys = {}
    for slug, model, base in LEVELS:
        seg = provs.get(slug)
        if not seg:
            bad("缺 provider 段「%s」——用 hermes config set 'providers.%s.models' '[\"%s\"]'" % (slug, slug, model))
            continue
        # 判据（2026-12-12 修）：L1 是「模型池」——`models:` 用 dict 挂全部可选模型，
        # 默认模型由 provider 段外层的 `model:` 单独指定，所以只看「默认那个在不在池里」，
        # 不能要求恰好 1 个（旧判据导致 L1 永远 FAIL）。L0 允许多挂同价免费模型。
        # 其余档（L2/L3/L3b）仍要求恰好 1 个——升档要贵得明确。
        # 2026-12-14 修：每个档位都可以挂多个候选模型（池），
        # 只要默认那个在池里就算挂载正确。原来只对 L1 生效，
        # 导致 L2/L3 挂 2 个备选就误报 FAIL。
        # 2026-12-14 修（审查 M5）：原写法 `is_pool = isinstance(seg.get("models"), list)`
        # 恒为真，等于把「贵档必须恰好 1 个模型」这条旧规矩静默取消了，而且没人知道。
        # 现在的明文规矩（写在这里就是规矩，不再靠注释）：
        #   · 任意档都允许挂候选池，但默认那个必须在池里（这是硬条件）
        #   · 贵档（L2 及以上）挂池时**必须报出池内价格倍率**，让"贵"是明确的
        #   · L0 免费档可以挂多个同价模型，不报倍率
        models_list = seg.get("models") or []
        default_in_pool = model in models_list
        ok_models = default_in_pool
        if ok_models and not slug.startswith("l0") and len(models_list) > 1:
            # 贵档挂池：把池内非默认模型的价格标出来（有价才报，无价说明价格表缺条目）
            try:
                import json as _json
                _pj = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "prices.json")
                _prices = _json.load(open(_pj, encoding="utf-8")).get("models", {})
                _base = _prices.get(model, {})
                _bi, _bo = _base.get("in"), _base.get("out")
                lines = []
                for m2 in models_list:
                    if m2 == model:
                        continue
                    p2 = _prices.get(m2)
                    if not p2:
                        lines.append("%s(无价目)" % m2)
                        continue
                    if _bi and _bo and p2.get("in") and p2.get("out"):
                        fx = max(p2["in"] / _bi, p2["out"] / _bo)
                        lines.append("%s(%.2f×)" % (m2, fx))
                    else:
                        lines.append(m2)
                if lines:
                    ok("%-8s 池内备选价格倍率：%s" % (slug, "、".join(lines)))
            except Exception:
                pass
        if ok_models:
            extra = "" if seg["models"] == [model] else "（池中 %d 个，默认命中）" % len(seg["models"])
            ok("%-8s 挂载正确：%s%s" % (slug, model, extra))
        else:
            bad("%-8s models = %r（期望含 %r）" % (slug, seg["models"], model))
        if seg["base_url"].rstrip("/") == base.rstrip("/"):
            ok("%-8s base_url 正确（%s）" % (slug, base))
        else:
            bad("%-8s base_url = %r（期望 %r）" % (slug, seg["base_url"], base))
        k = resolve_key(seg["api_key"], env)
        if k:
            ok("%-8s api_key 可解析（%d 字符）" % (slug, len(k)))
            keys[slug] = k
        else:
            bad("%-8s api_key 解析不到（config 写的是 %r，.env 里没有对应变量）" % (slug, seg["api_key"]))

    print("\n== 2. 选择器可见（visible-models / 现机制 providers） ====")
    values = pref_values()
    if values is None:
        warn("读不到 ui-preferences.json——跳过可见性检查（不判失败：2026-12-14 起选择器由 providers 段决定）")
    else:
        want = ["%s::%s" % (s, m) for s, m, _ in LEVELS]
        got = pref_list(values, "hermes.desktop.visible-models")
        if got is None:
            # 2026-12-14 改口径：model-picker.tsx 不按可见集过滤，真正的开关是
            # providers.<键>.models + enabled（源码 config_providers.py:633）。
            # visible-models 已从 ui-preferences 撤掉，缺失不再算失败，改为核对 providers。
            ok("visible-models 未设置（现机制：providers.models 决定选择器，符合 2026-12-14 口径）")
            holes = [s for s, m, _ in LEVELS if m not in (provs.get(s, {}).get("models") or [])]
            if holes:
                bad("这些档在 providers.models 里挂不到默认模型：%r" % holes)
            else:
                ok("providers.models 五档全部挂上默认模型")
        elif got == want:
            ok("visible-models 正好 %d 条、顺序 %s" % (len(want), "→".join(s2 for s2, _, _ in LEVELS)))
        else:
            bad("visible-models = %r\n         期望 = %r" % (got, want))
        known = pref_list(values, "hermes.desktop.known-models")
        if known is not None:
            miss = [w for w in want if w not in known]
            if miss:
                bad("known-models 缺 %r（选择器可能不显示这几条）" % miss)
            else:
                ok("known-models 含全部 %d 档" % len(want))

    print("\n== 3. SKILL.md 引用完整性 ==========")
    skill = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "SKILL.md")
    if os.path.exists(skill):
        stxt = open(skill, encoding="utf-8").read()
        refs = set(re.findall(r"(?<![\\/\w])references/([A-Za-z0-9_\-.]+\.[A-Za-z]+)", stxt))
        base_dir = os.path.dirname(skill)
        missing = [r for r in refs if not os.path.exists(os.path.join(base_dir, "references", r))]
        if missing:
            bad("SKILL.md 引用了不存在的文件：%s" % missing)
        else:
            ok("SKILL.md 引用的 %d 个文件都在，体积 %d 字符" % (len(refs), len(stxt)))
        if len(stxt) > 15000:
            warn("SKILL.md 超 15K（当前 %d 字符）" % len(stxt))
        for old in ("8787", "model_pack_router", "providers.pack"):
            hits = [ln.strip() for ln in stxt.splitlines()
                    if old in ln and "废弃" not in ln and "不再" not in ln and "已删" not in ln]
            if hits:
                bad("SKILL.md 把已废弃方案当现行写了（%s）：%s" % (old, hits[0][:80]))
    else:
        bad("找不到 SKILL.md")

    print("\n== 4. 侧边栏模型包面板 ==============")
    plug = os.path.join(HOME, "desktop-plugins", "model-pack", "plugin.js")
    if os.path.exists(plug):
        ptxt = open(plug, encoding="utf-8").read()
        models = re.findall(r"model:\s*'([^']+)'", ptxt)
        provs_in = re.findall(r"provider:\s*'([^']+)'", ptxt)
        if models == [m for _, m, _ in LEVELS] and provs_in == SLUGS:
            ok("plugin.js 全部档位模型与 provider 均对齐")
        else:
            bad("plugin.js models=%r providers=%r\n         期望 models=%r providers=%r"
                % (models, provs_in, [m for _, m, _ in LEVELS], SLUGS))
        if re.search(r"const PROVIDER\s*=\s*'pack'", ptxt) or "--provider pack" in ptxt:
            bad("plugin.js 还写着已删除的 provider 'pack'（点面板切档会失败）")
    else:
        warn("未装 model-pack 桌面插件，跳过")

    print("\n== 5. 废弃残留（只提示不判失败） ====")
    leftovers = []
    envp = os.path.join(HOME, ".env")
    if os.path.exists(envp) and "HERMES_PROVIDER_PACK_" in open(envp, encoding="utf-8").read():
        leftovers.append(".env 里还有 HERMES_PROVIDER_PACK_* 残留 key")
    if values:
        mp = pref_list(values, "hermes.desktop.model-presets") or {}
        pack_pre = [k for k in mp if str(k).startswith("pack::")]
        if pack_pre:
            leftovers.append("model-presets 里还有 %d 条 pack:: 旧前缀" % len(pack_pre))
    if not provs.get("pack"):
        ok("config 已无 pack 段（v6.0 起废弃）")
    for x in leftovers:
        warn(x)
    if not leftovers:
        ok("无残留")

    if full:
        print("\n== 6. 逐档实跑 ======================")
        for slug, model, base in LEVELS:
            key = keys.get(slug)
            if not key:
                bad("%-8s 跳过（没 key）" % slug)
                continue
            payload = {"model": model,
                       "messages": [{"role": "user", "content": "回复：1"}]}
            # 不预设 max_tokens：GPT-5/6 与 o 系只吃 max_completion_tokens（2026-12-04 坑），
            # 而 opus/gpt 会先长篇思考，2048 被思考吃光就返回空正文、误报"模型挂"（2026-12-05 坑）。
            # 这里什么都不传，让平台按各自上限走；正文空时再看 finish_reason 判真伪。
            if not str(model).lower().startswith(("openai/gpt-5", "openai/gpt-6", "gpt-5", "gpt-6",
                                                 "openai/o1", "openai/o3", "openai/o4")):
                payload["temperature"] = 0.3
            body = json.dumps(payload).encode()
            req = urllib.request.Request(base.rstrip("/") + "/chat/completions", data=body,
                                         headers={"Content-Type": "application/json",
                                                  # 2026-12-14：Command Code 走 Cloudflare，
                                                  # urllib 默认 UA 被判 bot 直接 403 error 1010，
                                                  # 必须带正常 UA 才放行。
                                                  "User-Agent": "hermes-check-pack/1.0",
                                                  "Accept": "application/json",
                                                  "Authorization": "Bearer " + key},
                                         method="POST")
            try:
                # 2026-12-14：境外平台经代理会有偶发 SSL EOF / 连接重置（代理抖动，不是模型挂）。
                # 重试 2 次再判失败，否则每次都要人肉分辨"真失败"还是"网络抖了一下"。
                d = None
                last = None
                for _try in range(3):
                    try:
                        with urllib.request.urlopen(req, timeout=180) as r:
                            d = json.load(r)
                        break
                    except urllib.error.HTTPError:
                        raise
                    except Exception as _e:
                        last = _e
                        if _try < 2:
                            time.sleep(2)
                if d is None:
                    raise last
                ch = (d.get("choices") or [{}])[0]
                msg = ch.get("message") or {}
                c = (msg.get("content") or "").strip()
                think = (msg.get("reasoning_content") or "").strip()
                fin = ch.get("finish_reason") or ""
                if c:
                    ok("%-8s -> %r" % (slug, c[:16]))
                elif fin == "length":
                    bad("%-8s 正文空×finish=length：上限被思考吃光，不是模型挂（摘掉上限重试）" % slug)
                elif think:
                    ok("%-8s 模型在（有思考链，正文空）" % slug)
                else:
                    bad("%-8s 返回空正文（finish=%s）" % (slug, fin or "?"))
            except urllib.error.HTTPError as e:
                if e.code == 429:
                    warn("%-8s 429 限流（免费档常态，不是故障）" % slug)
                else:
                    detail = ""
                    try:
                        detail = e.read().decode("utf-8", "ignore")[:120]
                    except Exception:
                        pass
                    bad("%-8s HTTP %s %s" % (slug, e.code, detail))
            except Exception as e:
                bad("%-8s 调用失败：%s" % (slug, str(e)[:100]))

    print("\n" + "-" * 40)
    if fails:
        print("结论：%d 项失败，逐条修上面 [FAIL] 的" % len(fails))
        return 1
    print("结论：全过。" + ("" if full else "（加 --full 可逐档实跑）"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
