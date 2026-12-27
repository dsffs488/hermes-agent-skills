# -*- coding: utf-8 -*-
"""抓 AA MMMU-Pro（视觉推理）榜：AA 唯一公开成榜的「读图能力」打分。

为什么不用 Intelligence Index：它不单独给视觉能力分。AA 的视觉能力散在
MMMU-Pro / VIALS-AA / MKA 三个 standalone eval 里，其中 MMMU-Pro 覆盖模型最多、
是唯一有稳定分数表的，所以拿它当 vision 的第二源（第一源是 LMArena vision 人工盲测）。

用法：py 技能/model-pack/scripts/抓AA-MMMU.py [--dump]
输出：_tmp/aa-mmmu-<日期>.json（**不进 data/，不作证据源**）

⚠ 结论（2026-12-20 实测三条路都不通，别重复踩）：
  1. RSC payload 里 `"score"` 只挂在**厂商级汇总行**（name="Anthropic"/"Google"…），模型级条目没有内联分数；
  2. 页面上没有 `<table>`，图表是纯 div/react 渲染，`svg text` 为 0；
  3. 唯一可用的模型级文本是 FAQ 里的一句话（前 3 名：GPT-6.2 Astra 89 / Gemini 4 Carbon 89 / GPT-6.3 Astra 88）。
→ 所以 AA **拿不到 31 个模型的 MMMU-Pro 分数**，vision 维度继续单源（LMArena），只排序不定档。
"""
import datetime
import json
import os
import re
import subprocess
import sys

URL = 'https://artificialanalysis.ai/evaluations/mmmu-pro'
RAW = r'$AGENT_HOME/_tmp/aa-mmmu.html'
PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EFFORT = re.compile(r'-(max|high|medium|low|xhigh|minimal|default-fallback)$')


def fetch():
    if os.path.exists(RAW) and os.path.getsize(RAW) > 200_000:
        return
    subprocess.run(['curl', '-s', '-m', '60', '-x', 'http://127.0.0.1:7890', '-A', 'Mozilla/5.0',
                    URL, '-o', RAW], check=True)


def main():
    fetch()
    s = open(RAW, encoding='utf-8', errors='replace').read()
    s = s.replace('\\"', '"').replace('\\\\', '\\')
    out, dumped = {}, 0
    for blk in s.split('{"id":"')[1:]:
        head = re.match(r'([0-9a-f-]+)","slug":"([^"]+)","name":"([^"]+)"', blk)
        if not head:
            continue
        slug, name = head.group(2), head.group(3)
        m_sc = re.search(r'"score":([0-9.]+)', blk)
        if not m_sc:
            continue
        dumped += 1
        sc = round(float(m_sc.group(1)) * 100, 1)
        base = EFFORT.sub('', slug)           # gpt-6-3-astra-max → gpt-6-3-astra
        base = re.sub(r'-(max|high|medium|low)$', '', base)
        prev = out.get(base)
        if prev is None or sc > prev['score']:
            out[base] = {'score': sc, 'variant': slug, 'name': name}
    if '--dump' in sys.argv:
        for k in sorted(out):
            print(f"  {k:34s} {out[k]['score']:5.1f}  ({out[k]['name']})")
    print(f'AA MMMU-Pro 带分数的条目 {dumped} 个 → 归并 {len(out)} 个')
    top = sorted(out.items(), key=lambda kv: -kv[1]['score'])[:6]
    print('前 6：', '｜'.join(f'{k} {v["score"]:.1f}' for k, v in top))
    o = os.path.join(r'$AGENT_HOME/_tmp', 'aa-mmmu-%s.json' % datetime.date.today().strftime('%Y%m%d'))
    json.dump({'source': URL, 'metric': 'MMMU-Pro score(%)',
               'note': 'AA standalone eval；同模型多 effort 取最高分',
               'generated': datetime.datetime.now().isoformat(timespec='seconds'),
               'ceiling': max(v['score'] for v in out.values()) if out else None,
               'models': out},
              open(o, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('天花板', max(v['score'] for v in out.values()) if out else None, '→ 写入', o)


if __name__ == '__main__':
    main()
