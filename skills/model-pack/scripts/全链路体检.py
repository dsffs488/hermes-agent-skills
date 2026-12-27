# -*- coding: utf-8 -*-
"""模型包·全链路一致性体检：把「表头挂错模型」这类问题机器化找出来

检查项（都是今天实际踩过的坑）：
1. provider 段里的 models 是否都真实存在于该平台（防 404 模型挂在档位上）
2. 每个 provider 的默认 model 是否在它自己的 models 列表里
3. visible-models 每条是否指向真实存在的 provider + 模型（防表头挂错）
4. 在役工位的 provider 段是否都在（防 Unknown provider；2026-12-18 裁 5 后 6 个）
5. 在役工位的 .env 是否有 TOKENPLUS key（防启动即崩；2026-12-27 主平台换回 TokenPlus）
6. config.yaml 的 agent.reasoning_overrides 覆盖情况（提示性：2026-12-27 实测 TP 的 m4/glm
   接受 reasoning_effort=medium，不再判 FAIL）
7. 是否还有指向旧平台（commandcode）的残留（`MoAT 剩余` / `Claude 形状` 两段豁免：
   2026-12-27 起 commandcode 只留剩余算力通道）

退出码 1 = 有问题
"""
import os
import sys
import json
import glob
import re
import urllib.request
import urllib.error

# yaml 不是处处都有：任务闸用 sys.executable（Hermes 自带 python3.14.9）拉起本脚本，
# 那个解释器没装 PyYAML，直接 import 会 ModuleNotFoundError，被任务闸读成
# "运行失败/无输出"（2026-12-14 实测）。所以做降级：没有 yaml 就自己解析 config.yaml
# 的最小子集（providers 段：每档的 model / models / base_url / key_env）。
try:
    import yaml as _yaml
except Exception:
    _yaml = None


def _mini_yaml_providers(text):
    """无 PyYAML 时的降级解析：只认 providers 段的两层结构，够本脚本用。"""
    out = {}
    lines = text.splitlines()
    in_prov = False
    prov_indent = None
    cur = None
    for raw in lines:
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip())
        s = raw.strip()
        if not in_prov:
            if s.startswith("providers:"):
                in_prov = True
                prov_indent = indent
            continue
        if indent <= (prov_indent or 0) and not s.startswith("-"):
            # 退出 providers 段
            if s.endswith(":") or ":" in s:
                in_prov = False
            continue
        if indent == (prov_indent or 0) + 2 and s.endswith(":") and not s.startswith("-"):
            cur = s[:-1].strip().strip("'\"")
            out[cur] = {}
            continue
        if cur is None:
            continue
        if s.startswith("model:"):
            out[cur]["model"] = s.split(":", 1)[1].strip().strip("'\"")
        elif s.startswith("base_url:"):
            out[cur]["base_url"] = s.split(":", 1)[1].strip().strip("'\"")
        elif s.startswith("key_env:"):
            out[cur]["key_env"] = s.split(":", 1)[1].strip().strip("'\"")
        elif s.startswith("models:"):
            rest = s.split(":", 1)[1].strip()
            if rest.startswith("["):
                out[cur]["models"] = [x.strip().strip("'\"") for x in rest.strip("[]").split(",") if x.strip()]
            else:
                out[cur]["models"] = []
        elif indent > (prov_indent or 0) + 4 and cur in out:
            # 列表项（`- recursive/flint-v1.1:free`）没有结尾冒号，旧正则要求 `:\s*$`
            # 才匹配 → `:free` 这类模型 id 的 models 列表永远为空 → 默认 model 被判
            # 「不在自己的 models 列表里」（2026-12-15 任务闸实测假红）。先按列表项收。
            if s.startswith("-") and isinstance(out[cur].get("models"), list):
                out[cur]["models"].append(s[1:].strip().strip("'\""))
                continue
            mm = re.match(r"^[\s\-'\"]*([A-Za-z0-9_./:\-]+)['\"]?\s*:", s)
            if mm and "models" in out[cur] and isinstance(out[cur]["models"], list):
                out[cur]["models"].append(mm.group(1))
    return out


def load_yaml(path):
    text = open(path, encoding="utf-8").read()
    if _yaml is not None:
        return _yaml.safe_load(text)
    # 降级：返回带 providers 的最小 dict（_parsed_fallback 让下游知道别的段没解析）
    return {"providers": _mini_yaml_providers(text), "_parsed_fallback": True}


HOME = r"$HERMES_DATA"
PROFILES = os.path.join(HOME, "profiles")
PREF = os.path.join(HOME, "ui-preferences.json")
CC_BASE = "https://api.commandcode.ai/inference/v1"
fails = []
warns = []


def ok(m):
    print("  [OK] " + m)


def bad(m):
    fails.append(m)
    print("  [FAIL] " + m)


def warn(m):
    warns.append(m)
    print("  [WARN] " + m)


def env_get(path, key):
    if not os.path.exists(path):
        return None
    for ln in open(path, encoding="utf-8", errors="replace"):
        ln = ln.strip()
        if ln.startswith(key + "="):
            return ln.split("=", 1)[1].strip()
    return None


# ---------- 1&2 主 config 的 provider 自洽 ----------
print("== 1. 主 config：provider 段自洽 ==")
cfg = load_yaml(os.path.join(HOME, "config.yaml"))
providers = cfg.get("providers") or {}
for name, seg in providers.items():
    models = seg.get("models")
    if isinstance(models, dict):
        models = list(models)
    default = seg.get("model")
    if default and models and default not in models:
        bad("%s 的默认 model=%s 不在自己的 models 列表里" % (name, default))
    if not default:
        # 媒体能力档（千问MaaS 等）不进聊天选择器，没有默认 chat 模型是正常的
        if "MaaS" in name or "媒体" in name:
            pass
        else:
            warn("%s 没有 model 字段（选择器可能显示异常）" % name)
if not fails:
    ok("%d 个档位自洽" % len(providers))

# ---------- 3 visible-models 指向真实性 ----------
print("== 2. 选择器可见项是否指向真实档位 ==")
pref = json.load(open(PREF, encoding="utf-8"))["values"]
vis = pref.get("hermes.desktop.visible-models")
vis = json.loads(vis) if isinstance(vis, str) else (vis or [])
for item in vis:
    if "::" not in item:
        bad("visible-models 条目格式不对：%r" % item)
        continue
    pname, model = item.split("::", 1)
    if pname not in providers:
        bad("visible-models 里的档位 %r 在 config 中不存在" % pname)
        continue
    seg = providers[pname]
    models = seg.get("models")
    if isinstance(models, dict):
        models = list(models)
    if models and model not in models:
        # 2026-12-14：UI 的 list_picker_providers 会把**同 base_url 的多个档合并成一个显示组**
        # （实测返回 slug=第一个档「L0 免费」，models 是 5 档并集），所以 visible-models 的 key
        # 只能写成合并组 slug。判据随之放宽：模型在该 base_url 下任一档里存在即算挂对。
        merged = set(models)
        bu = seg.get("base_url") or seg.get("baseUrl") or ""
        if bu:
            for _k, other in providers.items():
                if (other.get("base_url") or other.get("baseUrl") or "") == bu:
                    om = other.get("models")
                    merged.update(om if isinstance(om, list) else list(om or {}))
        if model not in merged:
            bad("visible-models 里 %s 挂的 %s 不在该档 models 里（表头挂错！）" % (pname, model))
if vis and not any(f.startswith("visible-models") for f in fails):
    ok("%d 条可见项全部指向真实档位" % len(vis))

# ---------- 3b 语义检查：档位名与模型是否匹配 ----------
print("== 2b. 档位语义（L0 免费不许挂付费模型）==")
FREE_HINT = ("free",)
PAID_MARK = ("m4", "glm", "gemini", "claude", "gpt", "qwen4", "deepseek")
for name, seg in providers.items():
    models = seg.get("models")
    if isinstance(models, dict):
        models = list(models)
    if not models:
        continue
    lname = name.lower()
    if "免费" in name or lname.startswith("l0"):
        paid = [m for m in models
                if not any(h in m.lower() for h in FREE_HINT)
                and any(p in m.lower() for p in PAID_MARK)]
        if paid:
            bad("%s 是免费档，却挂了付费模型 %s（选择器表头会挂错）" % (name, paid))
if not any("免费档，却挂了" in f for f in fails):
    ok("免费档未混入付费模型")

# ---------- 4&5 工位 ----------
print("== 3. 在役工位：provider 段 + key ==")
for pdir in sorted(glob.glob(os.path.join(PROFILES, "*"))):
    name = os.path.basename(pdir)
    if name.startswith(("_", ".")):
        continue
    cpath = os.path.join(pdir, "config.yaml")
    if not os.path.exists(cpath):
        continue
    pc = load_yaml(cpath)
    pprov = pc.get("providers") or {}
    pmod = (pc.get("model") or {}).get("provider") or ""
    slug = pmod.split(":", 1)[1] if pmod.startswith("custom:") else pmod
    # 找对应档位名
    target = None
    for k in pprov:
        if k.lower().replace(" ", "-").replace("　", "-") == slug:
            target = k
            break
    if pmod.startswith("custom:") and target is None:
        bad("%s: model.provider=%s 在它自己的 providers 段里找不到" % (name, pmod))
    envp = os.path.join(pdir, ".env")
    if not env_get(envp, "HERMES_PROVIDER_TOKENPLUS_API_KEY"):
            bad("%s: .env 缺 HERMES_PROVIDER_TOKENPLUS_API_KEY（主平台已换回 TokenPlus，启动即崩）" % name)
if not any("工位" in f or "不 在" in f or "在它自己" in f or ".env 缺" in f for f in fails):
    ok("工位 provider 段与 key 齐全")

# ---------- 6 reasoning_overrides ----------
print("== 4. reasoning_overrides 覆盖 ==")
# 只校验「配置里实际存在的、且确实不支持 medium 的」模型。
# 2026-12-14：Qwen4-Max 已随千问平台一起下线，从必查清单移除；
# 判据改为「按 config 里现存的 providers 反推」，而不是写死一份名单——
# 写死名单每删一个档位就会误报一次。
_need = set()
for _name, _seg in (providers or {}).items():
    _ms = _seg.get("models")
    if isinstance(_ms, dict):
        _ms = list(_ms)
    for _m in (_ms or []):
        _ml = _m.lower()
        # 只把「聊天/推理」模型算进来：MiniMax-H3 是视频生成、qwen-image 是画图，
        # 它们不走 chat/completions，不该要求 reasoning_overrides。
        _media = ("h3", "-image", "tts", "asr", "rerank", "embedding", "ocr",
                  "videoretalk", "tripo", "wan2")
        if any(x in _ml for x in _media):
            continue
        if any(x in _ml for x in ("glm", "gemini", "minimax", "qwen4")):
            _need.add(_m)
NEED = _need
# 降级解析只覆盖 providers 段：其余段一律没解析出来。此时**不能**拿空 dict 当
# 「配置里没写」判红（2026-12-15 实测：3.14.9 缺 PyYAML 时 reasoning_overrides 被误报漏配）。
ov = (cfg.get("agent") or {}).get("reasoning_overrides") or {}
if cfg.get("_parsed_fallback") and not ov:
    print("  [SKIP] 无 PyYAML，只解析了 providers 段，reasoning_overrides 不校验")
    ok("reasoning_overrides 跳过（降级解析）")
    missing = set()
else:
    missing = {m for m in NEED if m not in ov}
if missing:
    # 2026-12-27 实测：TokenPlus 的 minimax/m4、z-ai/glm-5.3-flash 收到 reasoning_effort=medium
    # 照样 200 返回 → 「没覆盖会 400」的旧判据作废，降为提示，不再判 FAIL。
    warn("reasoning_overrides 未覆盖：%s（TP 实测接受 reasoning_effort，仅提示）" % sorted(missing))
else:
    ok("%d 个需要覆盖的模型都在" % len(NEED))

# ---------- 7 旧平台残留 ----------
print("== 5. 旧平台残留 ==")
# 2026-12-27：主平台换回 TokenPlus（国内直连、不走代理），commandcode/MoAT 降为「剩余算力」。
# 判据随之反转：`.env` 的 OPENAI_BASE_URL 应指 tokenplus；指向 commandcode 才算残留。
envp = os.path.join(HOME, ".env")
obu = env_get(envp, "OPENAI_BASE_URL") or ""
if "commandcode" in obu:
    bad(".env 的 OPENAI_BASE_URL 仍指向 commandcode（辅助任务/看图会绕过 TokenPlus）")
else:
    ok("OPENAI_BASE_URL = %s" % (obu or "(未设)"))
raw = open(os.path.join(HOME, "config.yaml"), encoding="utf-8").read()
# `MoAT 剩余` / `Claude 形状` 两段是老板要留的剩余算力通道，指向 commandcode 属合法；
# 其余任何段还写 commandcode 都是换平台时的漏改。
_CC_OK = {"moat-剩余:", "claude-形状:"}   # 2026-12-27 段名去空格后改按 config key 豁免
_raw_lines, _in_cc, _bad_cc = raw.splitlines(), False, []
for _l in _raw_lines:
    if _l.startswith("  ") and not _l.startswith("    ") and _l.strip().endswith(":"):
        _in_cc = _l.strip() in _CC_OK
    if "commandcode" in _l and not _in_cc:
        _bad_cc.append(_l.strip())
if _bad_cc:
    bad("config.yaml 还有 commandcode 引用 %d 处：%s" % (len(_bad_cc), _bad_cc[:3]))
else:
    ok("config.yaml 无 commandcode 残留（MoAT 剩余/Claude 形状 段豁免）")

# ---------- 汇总 ----------
print()
print("-" * 56)
if fails:
    print("结论：%d 项失败 / %d 项警告" % (len(fails), len(warns)))
    for f in fails:
        print("   ✗ " + f)
    sys.exit(1)
print("结论：全过（%d 项警告）" % len(warns))
for w in warns:
    print("   ! " + w)
sys.exit(0)
