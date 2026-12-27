# -*- coding: utf-8 -*-
"""文档数字 ↔ 证据层一致性检查（2026-12-20 建）

起因：多榜交叉重算后，报告与 selection-and-pricing 里 3 处手抄数字
（LiveBench agentic 21.4/85.7、MiniMax-M4 归一 86.3、每元 6167）与
quality-evidence.json / 配置/模型评分.json 实际值不符 —— 手抄必漂。

判据：扫描 references 下两份口径文档的分数表，凡「模型 id 出现在同表行 +
四列数字」的行，逐格比对 quality-evidence.json 的 dim[text/writing/coding/chinese]。
差 > 0.05 即 FAIL。表格之外的散句数字不在此脚本范围（那类靠报告 §一 的
「每元得分」等字段单独核，脚本会顺带校验 3 个已知关键值）。

用法：py 技能/model-pack/scripts/check_doc_numbers.py   # 退 0 = 一致
"""
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
EV = os.path.join(PKG, 'quality-evidence.json')
CFG = r'$HERMES_DATA/config\模型评分.json'
DOCS = [
    os.path.join(PKG, 'references', '质量分-多榜交叉-20261220.md'),
]
TOL = 0.05

ev = json.load(open(EV, encoding='utf-8'))
cfg = json.load(open(CFG, encoding='utf-8')) if os.path.exists(CFG) else {'models': []}
costs = {m['id']: m['cost'] for m in cfg['models']}

bad, checked = [], 0
for doc in DOCS:
    if not os.path.exists(doc):
        bad.append((doc, '文件不存在'))
        continue
    for ln, line in enumerate(open(doc, encoding='utf-8'), 1):
        if not line.startswith('|'):
            continue
        cells = [c.strip() for c in line.strip().strip('|').split('|')]
        hit = [t for t in ev['models'] if t in cells]
        if not hit:
            continue
        tid = hit[0]
        d = ev['models'][tid]['dim']
        nums = [c for c in cells if re.fullmatch(r'-?\d+(\.\d+)?', c)]
        # 表行结构：# | id | 单次¥ | 文本 | 写作 | 代码 | 中文 | 机构 ...
        try:
            got = [float(c) for c in cells if re.fullmatch(r'\d+\.\d', c)]
        except ValueError:
            continue
        exp = [d['text'], d['writing'], d['coding'], d['chinese']]
        exp = [e for e in exp if e is not None]
        got = [g for g in got if g <= 100]
        if len(got) < len(exp):
            continue
        checked += 1
        for i, e in enumerate(exp):
            if abs(e - got[i]) > TOL:
                bad.append((os.path.basename(doc), ln, tid, 'dim#%d' % i, e, got[i]))

# 关键散句数字
g = ev['models'].get('z-ai/glm-5.3-flash', {}).get('dim', {})
if g.get('writing') is not None and abs(g['writing'] - 92.4) > TOL:
    bad.append(('关键值', 0, 'z-ai/glm-5.3-flash', 'writing', 92.4, g['writing']))
lb_g = ev['models'].get('z-ai/glm-5.3-flash', {}).get('benches', {}).get('lb', {})
if lb_g and abs(lb_g['agentic'] - 20.7) > TOL:
    bad.append(('关键值', 0, 'glm lb.agentic', 'raw', 20.7, lb_g.get('agentic')))
if ev.get('ceilings', {}).get('lb_agentic') and abs(ev['ceilings']['lb_agentic'] - 82.9) > TOL:
    bad.append(('关键值', 0, 'ceiling lb_agentic', '', 82.9, ev['ceilings']['lb_agentic']))

for b in bad:
    print('FAIL', b)
print('文档表行核对 %d 行｜不一致 %d 处' % (checked, len(bad)))
sys.exit(1 if bad else 0)
