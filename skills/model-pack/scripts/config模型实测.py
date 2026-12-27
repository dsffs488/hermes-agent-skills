# -*- coding: utf-8 -*-
"""config.yaml 里登记的每个 (provider 段, model) 真打一次。

为什么单独一支脚本：`探测可调性.py` 测的是「平台上有什么」，这支测的是「config 里写了什么」。
两者必须都绿——平台有 46 个模型，但 config 只登记 20 个；config 里若写了个平台没有的 id
（例如 `TP 主力` 段的 `qwen/qwen-3.8-flash`），子代理/看板卡跑到那儿就是 400，而且没人在启动时报错。

顺带查 `model.provider` / `delegation.provider` 的写法与 `providers:` 键名对不对得上
（对不上时 Hermes 靠 `model.base_url + key_env` 兜底才没崩，属于隐患）。

用法：py 技能/model-pack/scripts/config模型实测.py [--tokens 5]
输出：技能/model-pack/data/config-verify-<日期>.json
"""
import argparse
import concurrent.futures as cf
import datetime
import json
import os
import re
import time
import urllib.error
import urllib.request

import yaml

CFG = r'$HERMES_DATA/config.yaml'
ENVF = r'$HERMES_DATA/.env'
PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = {'User-Agent': 'Hermes/1.0 (model-pack probe)'}
# 非 chat 模型（图像/OCR/TTS/embedding/rerank/3D/视频/ASR）不能打 /chat/completions
NONCHAT = re.compile(r'image|ocr|tts|embedding|rerank|tripo|videoretalk|asr|wan\d|-h\d|minimax-h', re.I)


def read_env():
    d = {}
    for line in open(ENVF, encoding='utf-8', errors='replace'):
        line = line.strip()
        if '=' in line and not line.startswith('#'):
            k, v = line.split('=', 1)
            d[k.strip()] = v.strip().strip('"').strip("'")
    return d


E = read_env()


def key_of(prov):
    """从 provider 段读 key 的环境变量名（key_env / api_key_env / api_key 的 ${VAR}）。"""
    prov = prov or {}
    env = prov.get('key_env') or prov.get('api_key_env')
    if env:
        return env
    m = re.fullmatch(r'\$\{(\w+)\}', str(prov.get('api_key') or '').strip())
    return m.group(1) if m else ''


def probe(base, env, mid, toks):
    body = json.dumps({'model': mid, 'messages': [{'role': 'user', 'content': 'ping'}],
                       'max_tokens': toks, 'temperature': 0}).encode('utf-8')
    h = {'Authorization': 'Bearer ' + E.get(env, ''), 'Content-Type': 'application/json'}
    h.update(UA)
    t0 = time.time()
    op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with op.open(urllib.request.Request(base.rstrip('/') + '/chat/completions', data=body, headers=h),
                     timeout=90) as r:
            d = json.loads(r.read().decode('utf-8'))
        msg = ((d.get('choices') or [{}])[0].get('message') or {})
        txt = (msg.get('content') or '') + (msg.get('reasoning_content') or '')
        # HTTP 200 就是可调。**不能拿「输出非空」当判据**：推理型模型在 max_tokens=5 时
        # 会把预算全花在思考上，content 恒为空 —— 那是判据错，不是模型坏。
        return 'ok', int((time.time() - t0) * 1000), \
            (d.get('model') or '') + ('' if txt.strip() else ' [content空·200仍算可调]')
    except urllib.error.HTTPError as e:
        raw = e.read().decode('utf-8', 'replace')
        try:
            msg = json.loads(raw)['error']['message']
        except Exception:
            msg = raw
        return ('unsupported' if re.search(r'not supported|not found|no such model', msg, re.I)
                else 'http%d' % e.code), int((time.time() - t0) * 1000), msg[:120]
    except Exception as e:
        return 'err', int((time.time() - t0) * 1000), f'{type(e).__name__}: {e}'[:120]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tokens', type=int, default=5)
    ap.add_argument('--workers', type=int, default=5)
    a = ap.parse_args()
    cfg = yaml.safe_load(open(CFG, encoding='utf-8'))
    provs = cfg.get('providers') or {}

    # 一、段名与 model.provider / delegation.provider 对不对得上
    print('=== 引用名对齐检查')
    for where, val in (('model.provider', (cfg.get('model') or {}).get('provider')),
                       ('delegation.provider', (cfg.get('delegation') or {}).get('provider'))):
        v = str(val or '')
        raw = v.split(':', 1)[1] if v.startswith('custom:') else v
        hit = [k for k in provs if k.lower().replace(' ', '-') == raw.lower().replace(' ', '-')]
        print(f"  {where} = {v!r} → {'✓ 匹配 ' + hit[0] if hit else '✗ providers 里没有对应键（靠 base_url+key_env 兜底）'}")

    # 二、逐 (段, model) 真打
    jobs = []
    for k, v in provs.items():
        v = v or {}
        base, env = v.get('base_url') or '', key_of(v)
        ms = v.get('models') or []
        if isinstance(ms, dict):
            ms = list(ms)
        for m in ms:
            if NONCHAT.search(str(m)):
                print(f'  跳过非 chat：{k} / {m}')
                continue
            jobs.append((k, base, env, m))
    print(f'\n=== 真打 {len(jobs)} 个 (段, model)')
    with cf.ThreadPoolExecutor(max_workers=a.workers) as ex:
        res = list(ex.map(lambda j: dict(zip(('state', 'ms', 'detail'),
                                             probe(j[1], j[2], j[3], a.tokens)),
                                         seg=j[0], base=j[1], env=j[2], id=j[3]),
                          jobs))
    bad = [r for r in res if r['state'] != 'ok']
    for r in res:
        mark = 'OK  ' if r['state'] == 'ok' else 'FAIL'
        print(f"  {mark} {r['seg']:12s} {r['id']:40s} {r['state']:12s} {r['ms']:>6d}ms {str(r['detail'])[:56]}")
    print(f"\n可调 {len(res) - len(bad)}/{len(res)}")
    if bad:
        print('⚠ config 里这些 id 调不通，子代理/卡跑到会 400：')
        for r in bad:
            print(f"    {r['seg']} / {r['id']} → {r['state']} {str(r['detail'])[:70]}")

    out = os.path.join(PKG, 'data', 'config-verify-%s.json' % datetime.date.today().strftime('%Y%m%d'))
    json.dump({'generated': datetime.datetime.now().isoformat(timespec='seconds'), 'results': res},
              open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('写入', out)


if __name__ == '__main__':
    main()
