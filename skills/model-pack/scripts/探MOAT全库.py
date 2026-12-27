# -*- coding: utf-8 -*-
"""MoAT 全库目录：/v1/models 拿在架清单 + 117 款价表映射 + 逐个实测可调性。

为什么要这个脚本：2026-12-20 曾误判「四平台都没有 Anthropic/OpenAI 系」，
实际是只查了 prices.json 里自己登记的 19 个 MoAT id，把子集当全库。
MoAT 有 /inference/v1/models（此前误记「没有」），在架 115 个，Claude/GPT 系全在。

用法：py 技能/model-pack/scripts/探MOAT全库.py [--no-probe]
输出：技能/model-pack/data/moat-catalog-<日期>.json
"""
import concurrent.futures as cf
import datetime
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request

BASE = 'https://api.commandcode.ai/inference/v1'
ENVF = r'$HERMES_DATA/.env'
UA = {'User-Agent': 'Hermes/1.0 (model-pack probe)'}
PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRICETAB = os.path.join(PKG, 'references', 'moat-prices-20261214.json')
MODELS = os.path.join(PKG, 'prices.json')


def key():
    for ln in open(ENVF, encoding='utf-8', errors='replace'):
        if ln.startswith('HERMES_PROVIDER_COMMANDCODE_API_KEY='):
            return ln.split('=', 1)[1].strip().strip('"\'')
    raise SystemExit('未找到 MoAT key')


def norm(s):
    """只留字母数字：'Claude Opus 5.5' 与 'claude-opus-5-5' 都归一成 claudeopus55。"""
    return re.sub(r'[^a-z0-9]', '', s.lower())


def list_models(k):
    r = urllib.request.Request(BASE + '/models', headers={'Authorization': 'Bearer ' + k, **UA})
    with urllib.request.urlopen(r, timeout=30) as f:
        d = json.load(f)
    return d['data'] if isinstance(d, dict) and 'data' in d else d


def _post(url, payload, k):
    body = json.dumps(payload).encode()
    hdr = {'Authorization': 'Bearer ' + k, 'Content-Type': 'application/json', **UA}
    if url.endswith('/messages'):
        hdr['anthropic-version'] = '2023-06-01'
    r = urllib.request.Request(url, data=body, headers=hdr)
    t0 = time.time()
    try:
        with urllib.request.urlopen(r, timeout=90) as f:
            f.read()
            return ('ok', f.status, int((time.time() - t0) * 1000), '')
    except urllib.error.HTTPError as e:
        raw = e.read().decode('utf-8', 'replace')[:200].replace(chr(10), ' ')
        return ('http%d' % e.code, e.code, int((time.time() - t0) * 1000), raw)
    except Exception as e:
        return ('err', 0, int((time.time() - t0) * 1000), repr(e)[:160])


def probe(k, mid, tokens=32):
    """先打 OpenAI 兼容端点；若平台回「必须走 /messages（Anthropic 形状）」，
    自动改打 Anthropic Messages 端点重试 —— Claude 系在 MoAT 就是这样接的。
    只认真正的 unsupported 判死，端点用错不算调不通。"""
    mid_model = mid   # 必须用完整 id：带 org 前缀的（deepseek/… 、moonshotai/…）切掉前缀会 400
    st, code, ms, det = _post(BASE + '/chat/completions',
                              {'model': mid_model, 'messages': [{'role': 'user', 'content': 'say OK'}],
                               'max_tokens': tokens}, k)
    if st == 'ok':
        return (st, code, ms, det + ' [chat/completions]')
    if 'must be called via' in det and '/messages' in det:
        st2, code2, ms2, det2 = _post(BASE + '/messages',
                                      {'model': mid_model, 'max_tokens': tokens,
                                       'messages': [{'role': 'user', 'content': 'say OK'}]}, k)
        if st2 == 'ok':
            return ('ok', code2, ms2, '[messages·Anthropic 形状]')
        return ('err', code2, ms2, det2)
    if code == 400 and ('not supported on this endpoint' in det or 'unsupported' in det.lower()):
        return ('unsupported', code, ms, det)
    return ('err', code, ms, det)


def main():
    k = key()
    live = list_models(k)
    prices = {norm(m['name']): m for m in json.load(open(PRICETAB, encoding='utf-8'))}
    reg = json.load(open(MODELS, encoding='utf-8'))
    _ms = reg['models']
    _it = _ms.items() if isinstance(_ms, dict) else [(m['id'], m) for m in _ms]
    reg_ids = {norm(k.split('/')[-1]) for k, v in _it
               if 'MOAT' in str((v or {}).get('platform', '')).upper()}

    rows = []
    for m in live:
        mid = m['id']
        p = prices.get(norm(mid.split('/')[-1]))
        rows.append({'id': mid, 'name': (p or {}).get('name') or m.get('name') or mid,
                     'in_prices': bool(p), 'intel': (p or {}).get('intel'),
                     'inp': (p or {}).get('inp'), 'out': (p or {}).get('out'),
                     'registered': norm(mid.split('/')[-1]) in reg_ids})
    print(f'MoAT 在架 {len(rows)} 个｜价表匹配 {sum(r["in_prices"] for r in rows)}｜'
          f'prices.json 已登记 {sum(r["registered"] for r in rows)}｜**未登记 {sum(not r["registered"] for r in rows)}**')
    miss_price = [r['id'] for r in rows if not r['in_prices']]
    if miss_price:
        print('价表没匹配上的 id（' + str(len(miss_price)) + '）：', ', '.join(miss_price[:12]))

    if '--no-probe' not in sys.argv:
        with cf.ThreadPoolExecutor(max_workers=8) as ex:
            res = list(ex.map(lambda r: probe(k, r['id']), rows))
        for r, (st, code, ms, det) in zip(rows, res):
            r.update(state=st, http=code, ms=ms, detail=det)
        ok = [r for r in rows if r['state'] == 'ok']
        print(f'实测：可调 {len(ok)}/{len(rows)}｜unsupported {sum(r["state"]=="unsupported" for r in rows)}'
              f'｜其它错 {sum(r["state"] in ("err","quota") for r in rows)}')
        bad = [r for r in rows if r['state'] != 'ok']
        if bad:
            print('非 ok：', ', '.join(f'{r["id"]}({r["state"]}/{r["http"]})' for r in bad[:10]))

    o = os.path.join(PKG, 'data', 'moat-catalog-%s.json' % datetime.date.today().strftime('%Y%m%d'))
    json.dump({'source': BASE + '/models', 'generated': datetime.datetime.now().isoformat(timespec='seconds'),
               'count': len(rows), 'models': rows},
              open(o, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('→', o)


if __name__ == '__main__':
    main()
