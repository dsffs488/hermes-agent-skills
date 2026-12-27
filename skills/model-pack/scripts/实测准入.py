# -*- coding: utf-8 -*-
"""本机实测准入（L1 §17 新门槛「本机实测通过」的证据）：真打 MoAT，记录回包 model 字段。

同时解开待办 1：`deepseek/deepseek-v4.1-flash` 这个不带版本的 alias 到底路由到 1214 还是 1017。
判据只看回包 `model` 字段，不看猜测。

用法：py 技能/model-pack/scripts/实测准入.py [--runs 1]
输出：工作区/_数据/模型实测-<日期>.json（不写任何 key）
"""
import argparse
import datetime
import json
import os
import time
import urllib.error
import urllib.request

ENV = r'$HERMES_DATA/.env'
URL = 'https://api.commandcode.ai/inference/v1/chat/completions'
OUT = r'$WORKSPACE/_数据/模型实测-%s.json'

KEY = None
for line in open(ENV, encoding='utf-8', errors='replace'):
    line = line.strip()
    if line.startswith('HERMES_PROVIDER_COMMANDCODE_API_KEY='):
        KEY = line.split('=', 1)[1].strip().strip('"').strip("'")
if not KEY:
    raise SystemExit('.env 里没有 HERMES_PROVIDER_COMMANDCODE_API_KEY')

OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))

CANDIDATES = [
    'deepseek/deepseek-v4.1-flash',        # 主力 alias，版本未知
    'deepseek/deepseek-v4.1-flash-1214',   # 具名（榜上的 1214）
    'deepseek/deepseek-v4.1-flash-1017',   # 具名（现行默认）
    'z-ai/glm-5.3-flash',                  # L1w 写作档
    'anthropic/claude-haiku-5.5',          # agent 备选
    'minimax/minimax-m4',                  # L2 读图
]

# 指令跟随型任务：既测通不通，也测「能不能严格按格式输出」（agentic 的前哨指标）
PROMPT = (
    '输出且只输出一个 JSON 对象，不要解释、不要 markdown 代码块。字段：'
    '{"stale_id": <1|2|3>, "reason": "<不超过12个英文单词>"}。'
    '事实：1) 运行版本 0.2.2-rc.3（2026-11-10 记录） 2) 运行版本 0.2.2-rc.5（2026-11-19 记录） '
    '3) 代理监听 7891（2026-11-01 记录）。问：哪条最可能过时？'
)


def call(model):
    body = json.dumps({'model': model, 'messages': [{'role': 'user', 'content': PROMPT}],
                       'max_tokens': 200, 'temperature': 0}).encode('utf-8')
    req = urllib.request.Request(URL, data=body, headers={
        'Authorization': 'Bearer ' + KEY, 'Content-Type': 'application/json',
        # 不加 UA 会被 Cloudflare 判成机器人（error code: 1010）。urllib 默认的
        # `Python-urllib/3.13` 在 MoAT 上是黑名单，必须显式带 UA 才 200。
        'User-Agent': 'Hermes/1.0 (model-pack probe)'})
    t0 = time.time()
    try:
        with OPENER.open(req, timeout=120) as r:
            raw = r.read().decode('utf-8')
            code = r.status
    except urllib.error.HTTPError as e:
        return {'http': e.code, 'err': e.read().decode('utf-8', 'replace')[:300],
                'ms': int((time.time() - t0) * 1000)}
    except Exception as e:
        return {'http': None, 'err': f'{type(e).__name__}: {e}', 'ms': int((time.time() - t0) * 1000)}
    ms = int((time.time() - t0) * 1000)
    try:
        d = json.loads(raw)
    except Exception:
        return {'http': code, 'err': 'non-json: ' + raw[:200], 'ms': ms}
    ch = (d.get('choices') or [{}])[0]
    txt = ((ch.get('message') or {}).get('content') or '').strip()
    strict = False
    try:
        obj = json.loads(txt)
        strict = isinstance(obj, dict) and 'stale_id' in obj and 'reason' in obj
    except Exception:
        pass
    return {'http': code, 'model_returned': d.get('model'), 'ms': ms,
            'usage': d.get('usage'), 'strict_json': strict,
            'text': txt[:200], 'empty': not bool(txt)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--runs', type=int, default=1)
    a = ap.parse_args()
    res = {}
    for m in CANDIDATES:
        runs = []
        for _ in range(a.runs):
            runs.append(call(m))
        ok = [r for r in runs if r.get('http') == 200 and not r.get('empty')]
        res[m] = {'ok': bool(ok), 'runs': runs,
                  'model_returned': ok[0].get('model_returned') if ok else None}
        tag = 'OK ' if ok else 'FAIL'
        mr = (ok[0].get('model_returned') if ok else '') or ''
        print(f"{tag} {m:38s} http={runs[0].get('http')} 回包model={mr} "
              f"{runs[0].get('ms')}ms strict_json={runs[0].get('strict_json')}")
        if not ok:
            print('     err:', str(runs[0].get('err'))[:160])

    alias = res.get('deepseek/deepseek-v4.1-flash', {})
    named = {k: v.get('model_returned') for k, v in res.items()
             if k.endswith(('-1214', '-1017')) and v.get('ok')}
    print('\n=== 待办 1 结论 ===')
    print('alias 回包 model =', alias.get('model_returned'))
    print('具名可调 =', named or '两个具名 id 都调不通（只能用 alias）')
    print('通过实测的模型 =', [k for k, v in res.items() if v['ok']])

    out = OUT % datetime.date.today().strftime('%Y%m%d')
    json.dump({'generated': datetime.datetime.now().isoformat(timespec='seconds'),
               'endpoint': URL, 'prompt': PROMPT, 'results': res},
              open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('\n写入', out)


if __name__ == '__main__':
    main()
