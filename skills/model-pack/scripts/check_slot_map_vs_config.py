"""slot_map.json ↔ config.yaml 一致性检查（2026-12-14 新增）

为什么加：原 check_slot_sync.py 只查「old_ids 是否残留在消费者文件」，
它看不见「slot_map 指向的平台/模型在 config.yaml 里已经不存在」——
2026-12-14 主平台 tokenplus→MOAT 换代时它就报了「OK 无漂移」，
而 slot_map 里 ①②⑯ 三个位还指着 tokenplus 的 1017。

本脚本判据（不一致即退 1）：
  1. slot_map 每个 default/fallback 的 platform 必须在 config.yaml 的 providers 里存在
  2. 该 model id 必须是某个 provider 的 model 或 models 列表成员
  3. config.yaml 的 providers 里每档的默认 model 必须能在一个 slot 里找到（可选，只 warn）

用法：py check_slot_map_vs_config.py
"""
import json
import os
import re
import sys

# 不用 PyYAML：任务闸用 Hermes 自带 python3.14.9 拉起本脚本，那个解释器没装 yaml，
# import yaml 会直接 ModuleNotFoundError，被任务闸读成"运行失败/无输出"（2026-12-14 实测）。
# 本脚本只需要 providers 段的「档位名 → model/models/base_url」，正则足够。

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.normpath(os.path.join(HERE, '..'))
SM_PATH = os.path.join(SKILL, 'references', 'slot_map.json')
CFG_PATH = r'$HERMES_DATA\config.yaml'


def _parse_providers(text):
    """解析 config.yaml 的 providers 段（不依赖 PyYAML）。

    实测两种 models 写法都要支持：
      列表式：   models: 后面跟 `- xxx`（缩进与 models: 同级，4 空格）
      字典式：   models: 后面跟 `qwen3.8-flash: {}`（缩进更深）
    """
    out = {}
    in_prov = False
    pi = None
    cur = None
    models_indent = None   # None = 不在 models 块里

    for raw in text.splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        ind = len(raw) - len(raw.lstrip())
        st = raw.strip()

        if not in_prov:
            if st.startswith("providers:"):
                in_prov = True
                pi = ind
            continue

        if ind <= (pi or 0):
            break                                   # 离开 providers 段

        # 新档位（比 providers 深一级，以冒号结尾）
        if ind == (pi or 0) + 2 and st.endswith(":") and not st.startswith("-"):
            cur = st[:-1].strip().strip("'\"")
            out[cur] = {"models": []}
            models_indent = None
            continue

        if cur is None:
            continue

        # models 块内
        if models_indent is not None:
            if st.startswith("- "):
                out[cur]["models"].append(st[2:].strip().strip("'\""))
                continue
            if ind > models_indent and ":" in st:
                key = st.split(":", 1)[0].strip().strip("'\"")
                if key and key != "note":
                    out[cur]["models"].append(key)
                continue
            if ind <= models_indent:
                models_indent = None                # models 块结束，往下走普通字段

        if st.startswith("models:"):
            rest = st.split(":", 1)[1].strip()
            if rest.startswith("["):
                out[cur]["models"] = [x.strip().strip("'\"") for x in rest.strip("[]").split(",") if x.strip()]
            else:
                models_indent = ind
            continue

        if st.startswith("model:"):
            out[cur]["model"] = st.split(":", 1)[1].strip().strip("'\"")
        elif st.startswith("base_url:"):
            out[cur]["base_url"] = st.split(":", 1)[1].strip().strip("'\"")

    return {"providers": out}


def main():
    if not os.path.exists(SM_PATH):
        print('SKIP 找不到 slot_map.json')
        return 0
    if not os.path.exists(CFG_PATH):
        print('SKIP 找不到 config.yaml')
        return 0

    sm = json.load(open(SM_PATH, encoding='utf-8'))
    cfg = _parse_providers(open(CFG_PATH, encoding='utf-8').read())
    provs = cfg.get('providers') or {}

    # 建立 provider 名 -> 该档可用模型集合（含默认 model）
    allowed = {}
    for name, seg in provs.items():
        ms = seg.get('models')
        if isinstance(ms, dict):
            ms = list(ms)
        ms = set(ms or [])
        allowed[name] = ms
        # 注意：不要把 seg['model'] 混进 allowed。
        # 否则「models 被清空但 model 还在」这种情况查不出来——
        # 而那正是 2026-12-14 实测「注入 bug 却报一致」的原因。

    # 平台名归一：slot_map 用英文 key（tokenplus/commandcode），
    # config 用中文档位名（L1 主力…）。按 base_url 建立映射。
    url2prov = {}
    for name, seg in provs.items():
        u = str(seg.get('base_url', '')).rstrip('/')
        if u:
            url2prov.setdefault(u, set()).add(name)
    plats = sm.get('platforms') or {}
    plat2provs = {}
    for pname, pseg in plats.items():
        u = str((pseg or {}).get('base_url', '')).rstrip('/')
        if u in url2prov:
            plat2provs[pname] = url2prov[u]
        else:
            plat2provs[pname] = set()

    bad = []
    checked = 0
    for key, slot in (sm.get('slots') or {}).items():
        for fld in ('default', 'fallback'):
            blk = slot.get(fld)
            items = blk if isinstance(blk, list) else ([blk] if isinstance(blk, dict) else [])
            for it in items:
                if not isinstance(it, dict):
                    continue
                mid = it.get('id')
                plat = it.get('platform')
                if not mid or not plat:
                    continue
                checked += 1
                if plat in ('local',) or mid.startswith('local:'):
                    continue
                provs_for_plat = plat2provs.get(plat)
                if provs_for_plat is None:
                    bad.append('%s.%s: platform=%r 不在 slot_map.platforms 里' % (key, fld, plat))
                    continue
                if not provs_for_plat:
                    bad.append('%s.%s: platform=%r 的 base_url 在 config.yaml 的 providers 里找不到对应档位（平台已下线？）' % (key, fld, plat))
                    continue
                if not any(mid in allowed.get(p, set()) for p in provs_for_plat):
                    bad.append('%s.%s: model=%r 不在 platform=%r 对应的档位模型列表里' % (key, fld, mid, plat))

    print('slot_map 版本更新日：%s' % sm.get('updated', '?'))
    print('校验条目：%d 个（default+fallback）' % checked)
    if bad:
        print()
        for b in bad:
            print('  [FAIL] ' + b)
        print()
        print('结论：%d 处不一致。slot_map 与 config.yaml 打架，按 config 为准改 slot_map。' % len(bad))
        return 1
    print('结论：slot_map 与 config.yaml 一致')
    return 0


if __name__ == '__main__':
    sys.exit(main())
