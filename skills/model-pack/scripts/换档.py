# -*- coding: utf-8 -*-
"""换档：档位真值唯一在 Hermes/data/config.yaml，一条命令同步全部工位 profile。

用法：
  py 换档.py --list                          # 打印 5 档 slug / model / models
  py 换档.py <slug> <model-id> [--dry]       # 换档；--dry 只打印不落盘

行为：备份 config.yaml → 改主 config → 同步 model.default（若该段为默认段）
→ 同步 6 份 profile 同名段 → 校验 → 打印改前→改后摘要。
"""
import datetime
import os
import re
import shutil
import sys

import yaml

HERMES = r"$HERMES_DATA"
CONFIG = os.path.join(HERMES, "config.yaml")
PROFILES = os.path.join(HERMES, "profiles")
BACKUP_DIR = os.path.join(HERMES, "_备份")


def read_text(path):
    with open(path, encoding="utf-8", newline="") as f:
        return f.read()


def write_text(path, text):
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)


def load_yaml(text):
    return yaml.safe_load(text) or {}


def norm_pool(m):
    """models 字段可能是 list 或 dict → 有序 id 列表"""
    if not m:
        return []
    if isinstance(m, dict):
        return [str(k) for k in m.keys()]
    if isinstance(m, list):
        return [str(x) for x in m]
    return []


def tier_slugs(data):
    """5 档 = 主平台（model.base_url）下带 model 字段的 provider 段，顺序同 config"""
    base = (data.get("model") or {}).get("base_url") or ""
    return [s for s, p in (data.get("providers") or {}).items()
            if isinstance(p, dict) and p.get("model")
            and str(p.get("base_url") or "").rstrip("/") == str(base).rstrip("/")]


def cmd_list():
    data = load_yaml(read_text(CONFIG))
    provs = data.get("providers") or {}
    default = (data.get("model") or {}).get("default")
    provider = (data.get("model") or {}).get("provider")
    print("档位真值：%s" % CONFIG)
    print("model.default = %s   model.provider = %s\n" % (default, provider))
    print("%-12s %-40s %s" % ("slug", "model（现行首选）", "models（备选池）"))
    print("-" * 100)
    for slug in tier_slugs(data):
        p = provs[slug]
        print("%-12s %-40s %s" % (slug, p.get("model"), " | ".join(norm_pool(p.get("models")))))
    return 0


# ---------- 保格式的行级改写（不动注释、缩进、键顺序） ----------

def strip_eol(line):
    return line.rstrip("\r\n")


def eol_of(line, default="\n"):
    m = re.search(r"(\r\n|\n|\r)$", line)
    return m.group(1) if m else default


def top_block_span(lines, key):
    """顶层 key: 块的 (start, end) 行索引，end 为下一个顶层键行"""
    start = None
    for i, ln in enumerate(lines):
        if re.match(r"^%s:\s*$" % re.escape(key), strip_eol(ln)):
            start = i + 1
            break
    if start is None:
        return None
    end = len(lines)
    for i in range(start, len(lines)):
        s = strip_eol(lines[i])
        if s and not s[0].isspace() and not s.startswith("#"):
            end = i
            break
    return start, end


def segment_span(lines, prov_span, slug):
    s0, s1 = prov_span
    pat = re.compile(r"^  %s:\s*$" % re.escape(slug))
    for i in range(s0, s1):
        if pat.match(strip_eol(lines[i])):
            end = s1
            for j in range(i + 1, s1):
                s = strip_eol(lines[j])
                if s and not s.startswith(" ") and not s.startswith("#"):
                    end = j
                    break
                if re.match(r"^  [^\s#][^:]*:\s*$", s):
                    end = j
                    break
            return i, end
    return None


def patch_segment(lines, span, new_model, pool):
    """替换该 provider 段的 model 与 models 列表，保留其它行"""
    s, e = span
    seg = list(lines[s:e])
    m_idx = next((j for j, ln in enumerate(seg)
                  if re.match(r"^    models:\s*$", strip_eol(ln))), None)
    if m_idx is None:
        raise ValueError("段内缺 models: 字段")
    m_end = m_idx + 1
    item_indent = "      "
    while m_end < len(seg):
        s2 = strip_eol(seg[m_end])
        m2 = re.match(r"^(\s+)- ", s2)
        if not m2:
            break
        item_indent = m2.group(1)
        m_end += 1
    eol = eol_of(seg[m_idx], "\n")
    seg[m_idx + 1:m_end] = [item_indent + "- " + m + eol for m in pool]
    model_idx = next((j for j, ln in enumerate(seg)
                      if re.match(r"^    model:\s*", strip_eol(ln))), None)
    if model_idx is None:
        seg.insert(m_idx + 1 + len(pool), "    model: " + new_model + eol)
    else:
        seg[model_idx] = "    model: " + new_model + eol_of(seg[model_idx], eol)
    lines[s:e] = seg


def patch_default(lines, new_model):
    span = top_block_span(lines, "model")
    if span is None:
        raise ValueError("config 缺顶层 model: 块")
    s0, s1 = span
    for i in range(s0, s1):
        if re.match(r"^  default:\s*", strip_eol(lines[i])):
            lines[i] = "  default: " + new_model + eol_of(lines[i], "\n")
            return True
    return False


def apply_change(text, slug, new_model, sync_default=True, must_have=True):
    """返回 (新文本, 变更摘要列表)"""
    lines = text.splitlines(keepends=True)
    prov_span = top_block_span(lines, "providers")
    if prov_span is None:
        raise ValueError("config 缺顶层 providers: 块")
    span = segment_span(lines, prov_span, slug)
    if span is None:
        if must_have:
            raise ValueError("config 里找不到 provider 段「%s」" % slug)
        return text, []
    old = load_yaml(text)
    old_seg = (old.get("providers") or {}).get(slug) or {}
    old_model = str(old_seg.get("model") or "")
    old_pool = norm_pool(old_seg.get("models"))
    new_pool = [new_model] + [m for m in old_pool if m != new_model]
    changes = []
    if old_model != new_model or old_pool != new_pool:
        changes.append("%s.model: %s → %s" % (slug, old_model or "（无）", new_model))
        changes.append("%s.models: %s → %s" % (slug, " | ".join(old_pool), " | ".join(new_pool)))
    if sync_default:
        old_def = (old.get("model") or {}).get("default")
        if old_def != new_model:
            patch_default(lines, new_model)
            changes.append("model.default: %s → %s" % (old_def, new_model))
    patch_segment(lines, span, new_model, new_pool)
    return "".join(lines), changes


def validate(text, label):
    """校验：所有段 model 在 models 池内、段名无空格、model.default 命中某段"""
    errs = []
    data = load_yaml(text)
    provs = data.get("providers") or {}
    models_seen = {}
    for slug, seg in provs.items():
        if not isinstance(seg, dict):
            continue
        if any(ch.isspace() for ch in str(slug)):
            errs.append("%s: provider 段名含空格「%s」" % (label, slug))
        if "model" in seg:
            m = str(seg["model"])
            pool = norm_pool(seg.get("models"))
            if m not in pool:
                errs.append("%s: %s.model=%s 不在 models 池里" % (label, slug, m))
            models_seen[slug] = m
    default = (data.get("model") or {}).get("default")
    if default not in models_seen.values():
        errs.append("%s: model.default=%s 未命中任何 provider 段的 model" % (label, default))
    provider = str((data.get("model") or {}).get("provider") or "")
    seg_name = provider.split("custom:", 1)[-1] if provider.startswith("custom:") else provider
    if seg_name and models_seen.get(seg_name) != default:
        errs.append("%s: model.provider=%s 指向的段 model≠model.default(%s)"
                    % (label, provider, default))
    return errs


def main():
    args = sys.argv[1:]
    if not args or args[0] == "--list":
        return cmd_list()
    dry = "--dry" in args
    pos = [a for a in args if not a.startswith("--")]
    if len(pos) != 2:
        print("用法：py 换档.py --list | py 换档.py <slug> <model-id> [--dry]", file=sys.stderr)
        return 2
    slug, new_model = pos
    if any(ch.isspace() for ch in slug):
        print("错误：段名不得含空格「%s」" % slug, file=sys.stderr)
        return 1

    config_text = read_text(CONFIG)
    cfg = load_yaml(config_text)
    if slug not in (cfg.get("providers") or {}):
        print("错误：config 里找不到 provider 段「%s」；可用 --list 查看 5 档" % slug, file=sys.stderr)
        return 1
    default_provider = str((cfg.get("model") or {}).get("provider") or "").split("custom:", 1)[-1]
    sync_default = (slug == default_provider)

    # 先在内存里算好所有目标文本并校验，dry 与实跑共用同一套逻辑
    new_config, cfg_changes = apply_change(config_text, slug, new_model, sync_default=sync_default)
    plan = [(CONFIG, config_text, new_config, cfg_changes)]
    data = load_yaml(new_config)
    target_pool = norm_pool((data.get("providers") or {}).get(slug, {}).get("models"))
    target_model = (data.get("providers") or {}).get(slug, {}).get("model")
    default_model = (data.get("model") or {}).get("default") if sync_default else None

    profile_files = sorted(
        os.path.join(PROFILES, d, "config.yaml")
        for d in os.listdir(PROFILES)
        if os.path.isfile(os.path.join(PROFILES, d, "config.yaml"))
    ) if os.path.isdir(PROFILES) else []
    for pf in profile_files:
        ptxt = read_text(pf)
        pnew, pchanges = apply_change(ptxt, slug, target_model, sync_default=False, must_have=False)
        if sync_default:
            old_def = (load_yaml(ptxt).get("model") or {}).get("default")
            pdata = load_yaml(ptxt)
            old_seg = (pdata.get("providers") or {}).get(slug) or {}
            if old_def == str(old_seg.get("model") or ""):
                lines = pnew.splitlines(keepends=True)
                if patch_default(lines, default_model):
                    pnew = "".join(lines)
                    pchanges.append("model.default: %s → %s" % (old_def, default_model))
        if pchanges:
            plan.append((pf, ptxt, pnew, pchanges))

    errs = validate(new_config, "主 config")
    for pf, _, pnew, _ in plan[1:]:
        errs += validate(pnew, os.path.basename(os.path.dirname(pf)))
    for pf, _, pnew, _ in plan:
        seg = (load_yaml(pnew).get("providers") or {}).get(slug) or {}
        if str(seg.get("model")) != target_model or norm_pool(seg.get("models"))[:1] != [target_model]:
            errs.append("%s: 同步后 %s.model/models 未对齐" % (pf, slug))

    print("== 改前 → 改后摘要%s ==" % ("（--dry，未落盘）" if dry else ""))
    for path, _, _, changes in plan:
        print("\n%s" % path)
        for c in changes:
            print("  " + c)
    print("\n== 校验 ==")
    if errs:
        for e in errs:
            print("  [FAIL] " + e)
        return 1
    print("  [OK] 所有段 model 在 models 池内、段名无空格、model.default 命中某段、%d 份 profile 对齐"
          % (len(plan) - 1))
    if dry:
        print("\n--dry 结束，未备份也未写盘。")
        return 0

    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    os.makedirs(BACKUP_DIR, exist_ok=True)
    bak = os.path.join(BACKUP_DIR, "config.yaml.bak-" + stamp)
    shutil.copy2(CONFIG, bak)
    for path, _, pnew, _ in plan:
        write_text(path, pnew)
    print("\n已备份 → %s" % bak)
    print("已写入 %d 个文件。" % len(plan))
    return 0


if __name__ == "__main__":
    sys.exit(main())
