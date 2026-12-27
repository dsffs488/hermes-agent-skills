# -*- coding: utf-8 -*-
"""多榜交叉质量分 v3（2026-12-20 晚）——改用 LMArena 官方 HF 镜像全表

v2 的教训：arena.ai 网页被 Cloudflare 挡死，只从 Wayback 拿到 top15 截断表，
31 个模型里 14 个零证据。改用 HuggingFace 官方镜像
`lmarena-ai/leaderboard-dataset` 的 parquet（text 431 条 / webdev 173 条，
发布 2026-12-18，比 Wayback 还新），Arena 覆盖直接从 15 条变 431 条。

榜与维度（L1 §17 硬要求：文本/视觉/代码不并分，只给分维度，不混成一个总分）：
  文本  text    = .5 LMArena overall + .3 AA Intelligence + .2 LiveBench overall
  写作  writing = LMArena creative_writing 单源（**不掺中文**：中文是另一维度，混进来会让「中文强」冒充「写作强」）
  代码  coding  = .5 LMArena coding + .3 LiveBench coding + .2 LMArena WebDev
  agent agentic = LMArena chat 缺 + LiveBench agentic 单源
  中文  chinese = LMArena chinese 单源

归一：norm = 原始分 / 该榜(该维)本次最高分 × 100（不用百分位：截断榜会把末位冤枉成 0）。
争议：同一维度内各「独立机构」的 norm 极差 > 20 → disputed，值并列不硬合成。
定档资格（L1 §17，2026-12-20 改版）：≥1 人工盲测有分 + 独立机构 ≥3 家同向 + 本机实测通过。
  本脚本只产「证据」（榜分/维度/名次/机构数），**不判定档**——定档还要可调用性与本机实测两份快照，
  判定在 评分.py 里做（读 data/callable-*.json + data/local-verify-*.json）。
"""
import json, os, sys
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))       # 技能/model-pack/scripts
PKG = os.path.dirname(HERE)                              # 技能/model-pack
# 快照目录可选：py build_evidence.py [leaderboards-YYYYMMDD]
DEFAULT_SNAP = 'leaderboards-20261220'
SNAP = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_SNAP
D = os.path.join(PKG, 'data', SNAP)   # 榜原始数据（parquet + json 快照）
BASE = D
OUT = os.path.join(PKG, 'quality-evidence.json')
PRICES = os.path.join(PKG, 'prices.json')
print('快照目录:', D)
ASOF = SNAP.split('-')[-1]
ASOF = '%s-%s-%s' % (ASOF[:4], ASOF[4:6], ASOF[6:8]) if len(ASOF) == 8 else ASOF


def num(x):
    try:
        return float(str(x).replace(',', '').replace('$', '').strip())
    except Exception:
        return None


# ---------- LMArena ----------
tx = pd.read_parquet(f'{D}/text.parquet')
wd = pd.read_parquet(f'{D}/webdev.parquet')
vs = pd.read_parquet(f'{D}/vision.parquet')   # 多模态/看图榜（1176 条，发布 2026-11-25，比 text 榜旧）
LM = {}      # key -> {name: (rating, rank, n, votes)}
for key, df, cat in [
    ('arena_text', tx, 'overall'),
    ('arena_writing', tx, 'creative_writing'),
    ('arena_chinese', tx, 'chinese'),
    ('arena_coding', tx, 'coding'),
    ('arena_hard', tx, 'hard_prompts'),
    ('arena_instruction', tx, 'instruction_following'),
    ('arena_webdev', wd, 'overall'),
    ('arena_vision', vs, 'overall'),
]:
    d = df[df['category'] == cat]
    n = len(d)
    LM[key] = {r.model_name: (float(r.rating), int(r.rank), n, int(r.vote_count)) for r in d.itertuples()}

# ---------- Artificial Analysis ----------
aa_raw = json.load(open(os.path.join(BASE, 'aa.json'), encoding='utf-8'))
# 快照里缺的新模型补行（值取 Artificial Analysis 单模型页，抓取日见快照目录名）
_AA_NEW = {'Kimi K3.2 Flash': 42.9}
_existing = {str(r[0]).strip() for r in aa_raw[2:]}
for _nm, _sc in _AA_NEW.items():
    if _nm not in _existing:
        aa_raw.append([_nm, str(_sc), '', '', '', '', ''])
        print('aa.json 补行:', _nm, _sc)
aa = {}
for r in aa_raw[2:]:
    v = num(r[1])
    if v is not None:
        aa[r[0].strip()] = v

# ---------- LiveBench ----------
lb_raw = json.load(open(os.path.join(BASE, 'livebench.json'), encoding='utf-8'))
hdr = lb_raw[0]
ci = {c: i for i, c in enumerate(hdr)}
LB = {}
for r in lb_raw[1:]:
    name = r[1].strip()
    LB[name] = {k: num(r[ci[c]]) for k, c in
                [('overall', 'OVERALL ▼'), ('agentic', 'AGENTIC'), ('coding', 'CODING'),
                 ('reasoning', 'REASONING'), ('design', 'DESIGN'), ('research', 'RESEARCH'),
                 ('data', 'DATA ANALYSIS')]}

# ---------- 归一 ----------
NORM = {}
for key, d in LM.items():
    c = max(v[0] for v in d.values())
    NORM[key] = {k: round(v[0] / c * 100, 1) for k, v in d.items()}
CEIL = {k: round(max(v[0] for v in d.values()), 1) for k, d in LM.items()}
CEIL['aa'] = max(aa.values())
CEIL['lb'] = max(v['overall'] for v in LB.values() if v['overall'])
for sub in ('coding', 'agentic', 'reasoning'):
    CEIL['lb_' + sub] = max(v[sub] for v in LB.values() if v[sub])
N_AA = {k: round(v / CEIL['aa'] * 100, 1) for k, v in aa.items()}
N_LB = {k: round(v['overall'] / CEIL['lb'] * 100, 1) for k, v in LB.items() if v['overall']}
N_LB_SUB = {sub: {k: round(v[sub] / CEIL['lb_' + sub] * 100, 1) for k, v in LB.items() if v[sub]}
            for sub in ('coding', 'agentic', 'reasoning')}

# ---------- 别名（本地 id -> 各榜原名） ----------
ALIAS_TEXT = {
    'deepseek/deepseek-v4.1-flash-1017': None,
    'deepseek/deepseek-v4.1-flash': None,
    'qwen/qwen-3.7-flash': None,
    'qwen/qwen4-max': None,
    'minimax/m4': 'MiniMax-M4',
    'minimax/minimax-m4': 'MiniMax-M4',
    'claude-haiku-5-5': 'Claude Haiku 5.5 (High)',
    'gpt-6.2-sol': 'GPT-6.2 Sol (Max)',
    'claude-opus-5-5': 'Claude Opus 5.5 (High)',
    'moonshot-ai/kimi-k3.1-pro': 'Kimi K3.1 Pro (Max)',
    'qwen/qwen-3.8-max': 'Qwen3.8-Max',
    'teleai/xing4.1-preview:free': 'Xing4.1-Preview',
    'teleai/xing4.1-preview': 'Xing4.1-Preview',
    'teleai/xing4.0-29b-a4b': None,
    'xiaomi/mimo-v2.6-pro': 'MiMo-V2.6-Pro',
    'xiaomi/mimo-v2.6-flash': 'MiMo-V2.6-Flash',
    'z-ai/glm-5.3-flash': 'GLM-5.3-Flash',
    'Qwen/Qwen4-Max': None,
    'zai-org/GLM-5.3': 'GLM-5.3 (Max)',
    'google/gemini-4-carbon': 'Gemini 4 Carbon (High)',
    'google/gemini-4-argon': 'Gemini 4 Argon (High)',
    'deepseek/deepseek-v4-pro': 'DeepSeek-V4-Pro',
    'Qwen/Qwen3.7-Plus': 'Qwen3.7-Plus',
    'google/gemini-4-neon': 'Gemini 4 Neon (xHigh)',
    'google/gemini-3.8-flash': 'Gemini 3.8 Flash (High)',
    'gpt-6.3-astra': 'GPT-6.3 Astra (Max)',
    'zai-org/GLM-5.4': None,
    'recursive/flint-v1.1:free': None,
    'reflection/beam-contributor:free': None,   # 不映射 Beam 1.0：contributor 版与正式版不是同一模型，宁可记零证据
    'moonshot-ai/kimi-k3.2-flash': 'Kimi K3.2 Flash (Max)',
    'moonshot-ai/kimi-k3': 'Kimi K3 (Max)',
    'claude-sonnet-5-5': 'Claude Sonnet 5.5 (xHigh)',
    'claude-fable-5-2': 'Claude Fable 5.2 (Max)',
    'gpt-6-astra': 'GPT-6 Astra (Max)',
    'subquadratic/subq-savant-1.4': None,
    'stealth/crux-alpha:free': None,
}
ALIAS_AA = {
    'qwen/qwen4-max': 'Qwen4 Max', 'Qwen/Qwen4-Max': 'Qwen4 Max',
    'minimax/m4': 'MiniMax-M4 Max', 'minimax/minimax-m4': 'MiniMax-M4 Max',
    'claude-haiku-5-5': 'Claude Haiku 5.5 Max',
    'gpt-6.2-sol': 'GPT-6.2 Sol Max',
    'claude-opus-5-5': 'Claude Opus 5.5 Max, Default Fallback',
    'moonshot-ai/kimi-k3.1-pro': 'Kimi K3.1 Pro',
    'moonshot-ai/kimi-k3.2-flash': 'Kimi K3.2 Flash',
    'xiaomi/mimo-v2.6-pro': 'MiMo-V2.6-Pro',
    'z-ai/glm-5.3-flash': 'GLM-5.3-Flash Max',
    'google/gemini-4-carbon': 'Gemini 4 Carbon High',
    'google/gemini-4-neon': 'Gemini 4 Neon Xhigh',
    'gpt-6.3-astra': 'GPT-6.3 Astra Max',
    'zai-org/GLM-5.4': 'GLM-5.4 Max',
}
ALIAS_LB = {
    'deepseek/deepseek-v4.1-flash-1017': 'DeepSeek V4.1 Flash 1017 open',
    'qwen/qwen4-max': 'Qwen4-Max', 'Qwen/Qwen4-Max': 'Qwen4-Max',
    'minimax/m4': 'MiniMax M4 open', 'minimax/minimax-m4': 'MiniMax M4 open',
    'claude-haiku-5-5': 'Claude Haiku 5.5',
    'gpt-6.2-sol': 'GPT-6.2 Sol',
    'claude-opus-5-5': 'Claude Opus 5.5',
    'moonshot-ai/kimi-k3.1-pro': 'Kimi K3.1 Pro open',
    'xiaomi/mimo-v2.6-pro': 'MiMo V2.6 Pro open',
    'moonshot-ai/kimi-k3.2-flash': 'Kimi K3.2 Flash open',
    'z-ai/glm-5.3-flash': 'GLM-5.3 Flash open',
    'google/gemini-4-carbon': 'Gemini 4 Carbon',
    'google/gemini-4-neon': 'Gemini 4 Neon',
    'gpt-6.3-astra': 'GPT-6.3 Astra',
    'zai-org/GLM-5.4': 'GLM-5.4',
}

W_TEXT = {'arena': 0.5, 'aa': 0.3, 'lb': 0.2}
DISPUTE_GAP = 20


def wavg(parts):
    """parts: [(value, weight, org)] -> (值, 独立机构列表)"""
    used = [(v, w, o) for v, w, o in parts if v is not None]
    if not used:
        return None, []
    ws = sum(w for _, w, _ in used)
    val = round(sum(v * w for v, w, _ in used) / ws, 1)
    orgs = sorted({o for _, _, o in used})
    return val, orgs


prices = json.load(open(PRICES, encoding='utf-8'))['models']
models = {}
for tid in prices:
    tn, an, ln = ALIAS_TEXT.get(tid), ALIAS_AA.get(tid), ALIAS_LB.get(tid)
    bx = {}
    if tn and tn in LM['arena_text']:
        r, rk, n, vt = LM['arena_text'][tn]
        bx['arena_text'] = {'raw': r, 'rank': rk, 'n': n, 'votes': vt, 'norm': NORM['arena_text'][tn]}
    for key in ('arena_writing', 'arena_chinese', 'arena_coding', 'arena_webdev',
                'arena_hard', 'arena_vision'):
        if tn and tn in LM[key]:
            r, rk, n, vt = LM[key][tn]
            bx[key] = {'raw': r, 'rank': rk, 'n': n, 'votes': vt, 'norm': NORM[key][tn]}
    if an and an in aa:
        bx['aa'] = {'raw': aa[an], 'norm': N_AA[an]}
    if ln and ln in LB:
        bx['lb'] = {'raw': LB[ln]['overall'], 'norm': N_LB[ln],
                    'coding': LB[ln]['coding'], 'agentic': LB[ln]['agentic'],
                    'reasoning': LB[ln]['reasoning']}

    def g(k):
        return bx.get(k, {}).get('norm')

    # 文本
    text, org_text = wavg([(g('arena_text'), W_TEXT['arena'], 'lmarena'),
                           (g('aa'), W_TEXT['aa'], 'aa'),
                           (g('lb'), W_TEXT['lb'], 'livebench')])
    # 写作：只用 creative_writing。中文是另一维度，混进来会让「中文强」冒充「写作强」
    writing, org_wr = wavg([(g('arena_writing'), 1.0, 'lmarena')])
    # 代码：LMArena coding + LB coding + LMArena webdev
    cb_parts = []
    if g('arena_coding') is not None:
        cb_parts.append((g('arena_coding'), 0.5, 'lmarena'))
    if bx.get('lb', {}).get('coding') is not None:
        cb_parts.append((round(LB[ln]['coding'] / CEIL['lb_coding'] * 100, 1), 0.3, 'livebench'))
    if g('arena_webdev') is not None:
        cb_parts.append((g('arena_webdev'), 0.2, 'lmarena'))
    coding, org_cb = wavg(cb_parts)
    # agent / 中文
    agentic = round(LB[ln]['agentic'] / CEIL['lb_agentic'] * 100, 1) if bx.get('lb', {}).get('agentic') else None
    chinese = g('arena_chinese')

    # 看图：LMArena vision 单源（暂无第二家可交叉，只给维度分不并入文本综合分）
    vision = g('arena_vision')
    dims = {'text': text, 'writing': writing, 'coding': coding,
            'agentic': agentic, 'chinese': chinese, 'vision': vision}
    dim_orgs = {'text': org_text, 'writing': org_wr, 'coding': org_cb,
                'vision': ['lmarena'] if vision is not None else [],
                'agentic': ['livebench'] if agentic is not None else [],
                'chinese': ['lmarena'] if chinese is not None else []}
    disputed = {}
    for k, parts in [('text', [(g('arena_text'), 'lmarena'), (g('aa'), 'aa'), (g('lb'), 'livebench')]),
                     ('coding', [(g('arena_coding'), 'lmarena'), (g('arena_webdev'), 'lmarena'),
                                 (round(LB[ln]['coding'] / CEIL['lb_coding'] * 100, 1) if bx.get('lb', {}).get('coding') else None, 'livebench')])]:
        vals = [v for v, _ in parts if v is not None]
        if len(vals) >= 2 and (max(vals) - min(vals)) > DISPUTE_GAP:
            disputed[k] = {'values': vals, 'gap': round(max(vals) - min(vals), 1)}

    models[tid] = {
        'benches': bx,
        'dim': dims,
        'dim_orgs': dim_orgs,
        'n_orgs_text': len(org_text),
        'qual': text,                      # 兼容旧口径：「质量」= 文本维
        'qual_provisional': text if len(org_text) == 1 else None,
        # 定档判定不在这里做：它还要看「平台调得到吗」（data/callable-*.json）和
        # 「本机实测过吗」（data/local-verify-*.json），那是评分层（评分.py）的事。
        # 证据层硬写 tier_eligible=False 会让读 evidence 的人误以为永远是 0 个达档。
        'disputed': disputed,
    }

report = {
    'generated': '2026-12-27',
    'method': ('per-benchmark norm = raw / benchmark_max * 100；按维度加权，不跨维度混分（L1 §17 文本/视觉/代码不并分）'),
    'weights': {'text': W_TEXT, 'writing': {'arena_writing': 1.0}, 'vision': {'arena_vision': 1.0},
                'coding': {'arena_coding': 0.5, 'lb_coding': 0.3, 'arena_webdev': 0.2}},
    'dispute_gap': DISPUTE_GAP,
    'ceilings': CEIL,
    'sources': {
        'lmarena': {'dataset': 'huggingface.co/datasets/lmarena-ai/leaderboard-dataset',
                    'files': (f"text/latest.parquet ({len(tx[tx['category']=='overall'])} overall, {ASOF}), "
                              f"webdev/latest.parquet ({len(wd[wd['category']=='overall'])} overall, {ASOF}), "
                              f"vision/latest.parquet ({len(vs[vs['category']=='overall'])} overall, {ASOF})"),
                    'as_of': ASOF, 'kind': '人类盲投（唯一在役人工盲测榜）',
                    # vision 维度为何只有一家：AA 侧 MMMU-Pro 三法（HTML/RSC/svg text）都抓过，
                    # 拿不到模型级分数——score 只挂厂商汇总行，无 table，svg text 为 0。
                    # 脚本 scripts/抓AA-MMMU.py 输出到 _tmp，**不作证据源**。别再来试一遍。
                    'vision_single_source_reason': ('AA MMMU-Pro 抓不到模型级分数（RSC score 仅厂商汇总行/无 table/svg text=0），'
                                                    '故 vision 只有 LMArena 一家 → 只排序、不定档')},
        'aa': {'url': 'artificialanalysis.ai/leaderboards/models', 'as_of': '2026-12-20',
               'n': len(aa), 'kind': '自动化评测（AA 自建题库）'},
        'lb': {'url': 'livebench.ai release 2026-12-16', 'n': len(LB),
               'kind': '自动化评测（LiveBench 2.0）'},
    },
    # 外部聚合站：只作交叉核查与「有争议」标注，不并入上方维度分（它们本身就是上面几家的加权汇总）
    'multi_site': {
        'note': ('口径（老板 2026-12-27）：质量定档只认外部多站；真人盲测权重最高，独立机构综合次之，'
                 '自动化客观基准再次，聚合站仅作交叉核查；先看站点风评（有无方法说明/误差带/独立机构标注）。'
                 '本机探针只判可调性与格式服从，不得用于质量定档。'),
        'weight_order': ['LMArena 真人盲投(文本 0.5)', 'Artificial Analysis 独立机构(0.3)', 'LiveBench 自动化(0.2)'],
        'sites_20261227': {
            'superindex.app': {'kind': '聚合站(多榜加权 SI Score)', 'Kimi K3.2 Flash': 70.0, 'MiniMax-M4': 71.3},
            'benchleader.com': {'kind': '聚合站(78 基准, 带误差带)', 'Kimi K3.2 Flash': 64.9, 'MiniMax-M4': 66.3,
                                'margin': '±5.8 → 误差带内持平', 'DeepSeek-1214': 64.6, 'DeepSeek-1017': 63.2,
                                'ds_margin': '±5.3'},
            'llmbenchmark.ai': {'kind': '聚合站', 'DeepSeek-V4.1-Flash-1214 AA Index': 40.0},
            'evalrank.syndai.ai': {'kind': '聚合站(子榜名次)', 'MiniMax-M4 webdev_react': 1767},
        },
        'crawl_note': '原始 HTML 与抽取结果见 工作区/_tmp/榜抓取-20261227/ 与 工作区/_tmp/抽榜2结果.txt',
    },
    'models': models,
}


def fam(lb_name, aa_name):
    o = {}
    if lb_name and lb_name in LB and LB[lb_name]['overall']:
        o['lb'] = {'raw': LB[lb_name]['overall'], 'norm': N_LB[lb_name]}
    if aa_name and aa_name in aa:
        o['aa'] = {'raw': aa[aa_name], 'norm': N_AA[aa_name]}
    return o


report['family'] = {
    'deepseek/deepseek-v4.1-flash': {
        'note': ('平台 alias 不带版本号。MoAT 实际路由到 1214 还是 1017 未查证 → 本表不给它合并分，'
                 '只列两个具名版的证据，路由前先按交接单待办 1 核对回包 model 字段。'),
        '1214': fam('DeepSeek V4.1 Flash 1214 open', 'DeepSeek V4.1 Flash 1214 Max'),
        '1017': fam('DeepSeek V4.1 Flash 1017 open', None),
    },
    'deepseek/deepseek-v4.1-flash-1017': {
        'note': '具名 1017：只有 LiveBench 一榜（AA/LMArena 均未收录 V4.1 版本，LMArena 只到 V4-Flash）。',
        '1017': fam('DeepSeek V4.1 Flash 1017 open', None),
    },
}

print('天花板:', {k: v for k, v in CEIL.items() if k in ('arena_text', 'arena_writing', 'arena_chinese', 'arena_coding', 'arena_webdev', 'aa', 'lb')})
print(f"{'模型':40s} {'文本':>5s} {'写作':>6s} {'代码':>6s} {'中文':>6s} {'机构':>4s}")
for tid in prices:
    m = models[tid]
    d = m['dim']
    f = lambda v: ('%5.1f' % v) if v is not None else '    —'
    print(f"{tid:40s} {f(d['text'])} {f(d['writing']):>6s} {f(d['coding']):>6s} {f(d['chinese']):>6s} {m['n_orgs_text']:>4d}"
          + ('  ⚠' if m['disputed'] else ''))
print('\n写入', OUT)
json.dump(report, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('family 已含:', list(report['family']))
