# -*- coding: utf-8 -*-
"""模型评分与路由推荐（T4 · 2026-12-20；2026-12-20 晚接多榜交叉质量分）

判据：
  价格分 0.6  —— 用 cost_20k8k（20k in + 8k out 单次任务成本）取 log 归一化，
                 因为模型间价差达百倍，线性归一化会让便宜档全部挤在 0。
  质量分 0.3  —— **优先取 quality-evidence.json 的多榜交叉分**（LMArena .5 /
                 AA .3 / LiveBench .2，榜内最高=100 归一）；没有 evidence 才回退
                 prices.json 的 aa / vals 单榜值。
                 **一源都没有 = 质量未知，total/rank 置 None，单列成组按价排。**
                 不许拿 0.5 中性值凑总分：实测那样会让 7 个免费档并列第一 0.800，
                 得出「免费=最好」的假结论，直接违反「便宜档实际失败过才升档」。
  速度分 0.1  —— **本机无真值**，统一 0.5 中性占位。谁有实测再填，不许估。

质量分级（写进每条 qual_src，路由时按级用）：
  cross3+  ≥3 榜 | cross2 两榜 | single 单榜（弱证据，可用但别当定论）| aa_legacy 旧单榜 | none 无

为什么 log 归一化：若线性，(max-min) 被 opus 这种 100 倍贵的模型主导，
便宜档的分数全挤在 0.99 以上，等于没区分度；log 后每一档省钱都有可见收益。

用法：
    py 评分.py                # 打印排行表
    py 评分.py --json         # 输出 JSON 到 stdout（供路由矩阵引用）
    py 评分.py --write        # 写入 $HERMES_DATA/config/模型评分.json
"""
import json, math, os, sys, argparse

PRICES = r'$SKILLS\model-pack\prices.json'
EVIDENCE = r'$SKILLS\model-pack\quality-evidence.json'
OUT = r'$HERMES_DATA/config\模型评分.json'
# 可调用性矩阵（实测快照）：平台调不通的模型一律不参与排名，见 data/callable-*.json
CALLABLE = r'$SKILLS\model-pack\data\callable-20261220.json'
# 本机实测快照：真打过、且严格按格式输出 JSON 的才算「本机实测通过」（L1 §17 第三条）
LOCAL_VERIFY = r'$SKILLS\model-pack\data\local-verify-20261220.json'
_CALL = {}
_LOCAL = {}
# prices.json 的 platform 字段 → 探测矩阵里的平台键。
# 必须按平台查：同一个 id 在 MoAT 回 400 unsupported、在 TokenPlus 却是 200（`minimax/m4`、
# `kimi-k3.1-pro`、`qwen-3.8-max` 都是这样）。拿一家平台的结果去判全部，会把能用的模型判死。
PLAT_KEY = {'commandcode(MOAT)': 'moat', 'tokenplus': 'tp', '七牛(海外)': 'qiniu',
            'deepseek官方': 'ds', 'qianwen': 'qwen'}
W_PRICE, W_QUAL, W_SPEED = 0.6, 0.3, 0.1


def load():
    global _CALL, _LOCAL, _RETIRED
    d = json.load(open(PRICES, encoding='utf-8'))
    # 已停用平台（老板确认不用的）：该平台模型 = 买不到，标 nocall，不参与排名
    _RETIRED = d.get('retired_platforms') or {}
    ev = {}
    if os.path.exists(EVIDENCE):
        ev = json.load(open(EVIDENCE, encoding='utf-8'))
    if os.path.exists(CALLABLE):
        _CALL = {(r['platform'], r['id']): r['state']
                 for r in json.load(open(CALLABLE, encoding='utf-8'))['results']}
    else:
        print('⚠ 缺可调用性矩阵', CALLABLE, '——无法识别调不通的模型，本次不拦', file=sys.stderr)
    if os.path.exists(LOCAL_VERIFY):
        lv = json.load(open(LOCAL_VERIFY, encoding='utf-8'))['results']
        _LOCAL = {k: bool(v.get('ok') and any(x.get('strict_json') for x in v.get('runs', [])))
                  for k, v in lv.items()}
    return d, d['models'], d.get('derived', {}), ev


def quality(mid, m, ev):
    """返回 (qual_raw 0-100 或 None, qual_src, detail)。"""
    e = (ev.get('models') or {}).get(mid)
    if e and e.get('qual') is not None:
        n = e.get('n_orgs_text') or 0
        return e['qual'], ('cross%d' % n if n >= 2 else ('single' if n >= 1 else 'none')), e
    q = m.get('aa') or m.get('vals')
    if q:
        return q, 'aa_legacy', None
    return None, 'none', e


def score(models, derived, ev, moat_only=False):
    rows = []
    for mid, m in models.items():
        if moat_only and 'moat_in' in m:
            # 老板 2026-12-20 口径：单用 MoAT。同一模型在别的平台便宜也没用，
            # 一律按 MoAT 实价算（moat_in/moat_out 是从 117 款价表 ×7.15 映射来的）。
            cost = m['moat_in'] * 20000 / 1e6 + m['moat_out'] * 8000 / 1e6
        else:
            cost = (derived.get(mid) or {}).get('cost_20k8k')
        if cost is None:
            inp, out = m.get('in'), m.get('out')
            if inp is None or out is None:
                continue
            cost = inp * 20000 / 1e6 + out * 8000 / 1e6
        q, src, e = quality(mid, m, ev)
        # 平台已停用（老板确认不用了）→ 该平台的模型「买不到」，直接标 nocall，
        # 不参与任何排名。这与「没测过」不同：unknown 是没验，nocall 是确定拿不到。
        _retired = _RETIRED
        qual = (q / 100.0) if q else None
        rows.append({'id': mid, 'platform': m.get('platform'), 'tier': m.get('tier'),
                     'cost': cost, 'qual_raw': q, 'qual': qual, 'speed': 0.5,
                     'callable': ('nocall' if m.get('platform') in _retired else
                                  _CALL.get((PLAT_KEY.get(m.get('platform'), ''), mid),
                                            # 没测到的平台记 unknown，不判死——「没验」≠「不能用」
                                            'unknown')),
                     'channel_note': (_retired.get(m.get('platform')) or '') if m.get('platform') in _retired else '',
                     'qual_src': src,
                     'qual_sources': (e or {}).get('sources_norm'),
                     'qual_disputed': (e or {}).get('disputed', False),
                     'orgs': list(((e or {}).get('dim_orgs') or {}).get('text') or []),
                     'dim': (e or {}).get('dim'),
                     'n_orgs': (e or {}).get('n_orgs_text'),
                     'bench_rank': {k: {'rank': v.get('rank'), 'n': v.get('n'), 'raw': v.get('raw')}
                                    for k, v in ((e or {}).get('benches') or {}).items()
                                    if v.get('rank')}})
    if not rows:
        return []
    costs = [max(r['cost'], 1e-6) for r in rows]   # 免费档 cost=0 → 取下界，log 不崩
    lo, hi = math.log(min(costs)), math.log(max(costs))
    span = (hi - lo) or 1.0
    for r in rows:
        r['price'] = 1.0 if r['cost'] <= 0 else 1.0 - (math.log(r['cost']) - lo) / span
        # 平台调不到的模型不进排名（L1 §17「平台可调用性优先于榜分」）。**只有该平台的
        # 回包明确说 unsupported 才判死**；没测过（七牛无余额）= unknown，照常参与排名。
        if r['callable'] == 'nocall':
            r['total'] = None
            r['rank'] = None
            r['group'] = 'nocall'
        elif r['callable'] == 'unsupported':
            r['total'] = None
            r['rank'] = None
            r['group'] = 'dead'
        elif r['qual'] is None:
            r['total'] = None
            r['rank'] = None
            r['group'] = 'none'
        else:
            r['total'] = W_PRICE * r['price'] + W_QUAL * r['qual'] + W_SPEED * r['speed']
            r['rank'] = 0
            # 排名只在「≥2 榜交叉」组内进行：单榜高分叠加最便宜的价格分，
            # 实测会把只有一个 LiveBench 分的 deepseek-1017 顶到第一，误导路由
            r['group'] = 'cross' if r['qual_src'].startswith('cross') else 'weak'
    graded = sorted([r for r in rows if r['group'] == 'cross'], key=lambda r: -r['total'])
    for i, r in enumerate(graded, 1):
        r['rank'] = i
    for r in rows:
        if r['group'] != 'cross':
            r['rank'] = None
    weak = sorted([r for r in rows if r['group'] == 'weak'], key=lambda r: -r['total'])
    ungraded = sorted([r for r in rows if r['group'] == 'none'], key=lambda r: r['cost'])
    dead = sorted([r for r in rows if r['group'] == 'dead'], key=lambda r: r['id'])
    nocall = sorted([r for r in rows if r['group'] == 'nocall'], key=lambda r: -r['cost'])
    # L1 §17 定档（2026-12-20 改版口径）：≥1 人工盲测（只有 LMArena）+ ≥2 自动化第三方（AA / LiveBench）
    # + 本机实测通过。三条齐了才算达档；缺哪条写哪条，不给笼统 false。
    for r in rows:
        orgs = r['orgs'] or []
        r['tier_human'] = 'lmarena' in orgs
        r['tier_orgs_ok'] = len(orgs) >= 3
        r['tier_local'] = _LOCAL.get(r['id'])   # True/False/None(没测过)
        r['tier_eligible'] = bool(r['group'] not in ('dead', 'nocall') and r['tier_human']
                                  and r['tier_orgs_ok'] and r['tier_local'] is True)
        if r['tier_eligible']:
            r['tier_block'] = '—'
        elif r['group'] == 'nocall':
            r['tier_block'] = '无可用渠道（%s 已停用，四平台均无此 id）' % r['platform']
        elif r['group'] == 'dead':
            r['tier_block'] = '平台调不通（%s 缺此 id）' % r['platform']
        elif r['group'] == 'none':
            r['tier_block'] = '零证据（榜上无具名条目）'
        elif not r['tier_human']:
            r['tier_block'] = '无人工盲测榜（LMArena 缺）'
        elif not r['tier_orgs_ok']:
            r['tier_block'] = '独立机构 %d<3' % len(orgs)
        elif r['tier_local'] is False:
            r['tier_block'] = '本机实测未通过'
        else:
            r['tier_block'] = '本机未测'
    return graded + weak + ungraded + dead + nocall


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--write', action='store_true')
    ap.add_argument('--moat', action='store_true', help='按 MoAT 实价算（老板 12-20 单平台口径）')
    a = ap.parse_args()
    meta, models, derived, ev = load()
    rows = score(models, derived, ev, moat_only=a.moat)
    out = {'source': PRICES,
           'quality_source': (EVIDENCE if ev else 'prices.json aa/vals(单榜)'),
           'quality_method': (ev.get('method') if ev else None),
           'quality_ceilings': (ev.get('ceilings') if ev else None),
           'source_updated': meta.get('updated'),
           'unit': meta.get('unit'), 'cost_def': meta.get('cost_def'),
           'weights': {'price': W_PRICE, 'quality': W_QUAL, 'speed': W_SPEED},
           'speed_note': '速度无本机真值，统一 0.5 占位，不参与排序区分',
           'models': rows}
    if a.json or a.write:
        js = json.dumps(out, ensure_ascii=False, indent=1)
        if a.write:
            os.makedirs(os.path.dirname(OUT), exist_ok=True)
            open(OUT, 'w', encoding='utf-8').write(js)
            print(f'写入 {OUT}（{len(rows)} 个模型）')
        if a.json:
            print(js)
        return
    qs = os.path.basename(EVIDENCE) if ev else 'prices.json aa/vals'
    print(f"价格源 {PRICES}（更新 {meta.get('updated')}，{meta.get('unit')}）")
    print(f"质量源 {qs}｜权重 价格{W_PRICE} / 质量{W_QUAL} / 速度{W_SPEED}（速度无真值=0.5占位）")
    print(f"质量口径：{ev.get('method') if ev else '单榜 aa/vals'}")
    print()
    print(f"{'#':>3} {'模型':40s} {'单次¥':>7s} {'文本':>5s} {'写作':>5s} {'代码':>5s} {'中文':>5s} {'看图':>5s} {'机构':>4s} {'综合':>6s}")
    print('-' * 106)
    for r in rows:
        d = r['dim'] or {}
        f = lambda k: ('%5.1f' % d[k]) if d.get(k) is not None else '    —'
        rk = r['rank'] if r['rank'] is not None else ('弱' if r['group'] == 'weak' else '—')
        # 综合分只对 ≥2 机构交叉组有意义：单源模型用最强一榜归一后必然偏高（实测 mimo-v2.6-flash
        # 单源 93.9 算出的综合 0.513 会盖过排名第 1 的 glm-5.3-flash 0.489），显示数字就会误导路由
        tot = (f"{r['total']:6.3f}" if r['group'] == 'cross'
               else ('  弱证据' if r['group'] == 'weak'
                     else ('  买不到' if r['group'] == 'nocall'
                           else ('  调不通' if r['group'] == 'dead' else '    未知'))))
        flag = ' ✗' if r['group'] in ('dead', 'nocall') else (' ⚠' if r['qual_disputed'] else '')
        print(f"{str(rk):>3s} {r['id']:40s} {r['cost']:7.4f} {f('text')} {f('writing')} {f('coding')}"
              f" {f('chinese')} {f('vision')} {str(r['n_orgs'] or 0):>4s} {tot}{flag}")
    # 分维度前 5（L1：文本/视觉/代码不并分，任务按维度选）。只从平台真调得到的里选，
    # 否则会把 claude-haiku-5.5 这种榜高分但 MoAT 400 unsupported 的模型推荐出去
    print()
    for k, label in (('writing', '写作'), ('coding', '代码'), ('chinese', '中文'), ('vision', '看图')):
        # 只从「平台真调得到」的里选：dead（该平台无此 id）和 nocall（平台已停用）都要排掉，
        # 否则会把 haiku-5.5 / opus-5.5 这种榜上高分但根本买不到的模型推荐给老板
        cand = [r for r in rows if (r['dim'] or {}).get(k) is not None
                and r['group'] not in ('dead', 'nocall')]
        cand.sort(key=lambda r: -r['dim'][k])
        print(f"{label}·绝对分前 5：" + ' ｜ '.join(
            f"{r['id'].split('/')[-1]}({r['dim'][k]:.1f}, ¥{r['cost']:.3f})" for r in cand[:5]))
        # L1 §18「同门槛内取每元得分最高」——绝对分榜第一往往是最贵的，选型必须看这行
        paid = [r for r in cand if r['cost'] and r['cost'] > 0]
        paid.sort(key=lambda r: -(r['dim'][k] / r['cost']))
        print(f"{label}·每元前 5：" + ' ｜ '.join(
            f"{r['id'].split('/')[-1]}({r['dim'][k] / r['cost']:.0f}/元, {r['dim'][k]:.1f}, ¥{r['cost']:.3f})"
            for r in paid[:5]))
    ng = sum(1 for r in rows if r['group'] == 'none')
    n3 = sum(1 for r in rows if r['group'] == 'cross')
    nd = sum(1 for r in rows if r['group'] == 'dead')
    nc = sum(1 for r in rows if r['group'] == 'nocall')
    print(f"\n≥2 机构交叉 {n3}（排名只在这组内）｜单榜弱证据 {sum(1 for r in rows if r['group'] == 'weak')}"
          f"｜无证据 {ng}｜**无可用渠道 {nc}**｜**调不通 {nd}**（共 {len(rows)}）")
    if nc:
        print('无可用渠道（平台已停用，四平台均无此 id）：'
              + ', '.join(f"{r['id']}（{r['platform']}）" for r in rows if r['group'] == 'nocall'))
    if nd:
        print('调不通：' + ', '.join(r['id'] for r in rows if r['group'] == 'dead'))
    nt = sum(1 for r in rows if r['tier_eligible'])
    blocks = {}
    for r in rows:
        if not r['tier_eligible']:
            blocks[r['tier_block']] = blocks.get(r['tier_block'], 0) + 1
    print(f"L1 §17 定档门槛（≥1 人工盲测 + ≥2 自动化第三方 + 本机实测通过）：达档 {nt} 个"
          f"｜未达 {len(rows) - nt}：" + '，'.join(f"{k} {v}" for k, v in sorted(blocks.items())))
    if nt:
        print('达档模型：' + ', '.join(r['id'] for r in rows if r['tier_eligible']))
    fam = ev.get('family') or {}
    if fam:
        print()
        for tid, v in fam.items():
            parts = []
            for ver, sc in v.items():
                if ver == 'note':
                    continue
                parts.append(ver + '(' + ', '.join(f"{b}={s.get('norm')}" for b, s in sc.items()) + ')')
            print(f"⚠ 版本歧义 {tid} → " + ' / '.join(parts))


if __name__ == '__main__':
    main()
