# -*- coding: utf-8 -*-
"""可调用性矩阵：按 config.yaml 现行 providers 测 TokenPlus（主平台）与保留的历史/备用平台。

平台端点与 key_env 从 config `providers` 读取（不写死）。主平台＝TokenPlus；
MoAT（`MoAT 剩余`）仅属 2026-12-14～12-26 主平台历史与剩余算力备用，非主平台。
为什么必须跨平台：一家回 400 unsupported ≠ 这个模型不能用，换平台可能调得通。

判据：HTTP 200 即算可调（content 空仅标 `empty`）；400 not supported = 该平台无此模型；
429 = 有配额限制但存在；其它 = 真故障。

用法：
  py 技能/model-pack/scripts/探测可调性.py                 # 测 config 现行平台
  py 技能/model-pack/scripts/探测可调性.py --only tp        # 只测一家（tp / moat 等）
输出：技能/model-pack/data/callable-<日期>.json（覆盖旧快照）+ 控制台分平台表
"""
import argparse
import concurrent.futures as cf
import datetime
import json
import os
import time
import urllib.error
import urllib.request

ENV = r'$HERMES_DATA/.env'
PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRICES = os.path.join(PKG, 'prices.json')
OUT = os.path.join(PKG, 'data', 'callable-%s.json')
UA = {'User-Agent': 'Hermes/1.0 (model-pack probe)'}

CFG = r'$HERMES_DATA/config.yaml'


# 平台定义：名字 → (base_url, key 的 env 名, 是否支持 /models 列清单)
# 端点与 key_env 均读 config.yaml 现行 providers（跳过 enabled:false；同平台多档段去重）
def load_platforms():
    import yaml
    provs = (yaml.safe_load(open(CFG, encoding='utf-8')) or {}).get('providers') or {}
    plats = {}
    for seg, v in provs.items():
        v = v or {}
        base = v.get('base_url') or ''
        key_env = v.get('key_env') or v.get('api_key_env') or ''
        if not base or not key_env or v.get('enabled') is False:
            continue
        low = key_env.lower()
        if 'tokenplus' in low:
            name = 'tp'
        elif 'commandcode' in low:
            name = 'moat'
        elif 'deepseek' in low:
            name = 'ds'
        elif 'qianwen' in low:
            name = 'qwen'
        else:
            name = seg
        plats.setdefault(name, (base, key_env, name != 'moat'))
    return plats


PLATFORMS = load_platforms()


def read_env():
    env = {}
    for line in open(ENV, encoding='utf-8', errors='replace'):
        line = line.strip()
        if '=' in line and not line.startswith('#'):
            k, v = line.split('=', 1)
            env[k.strip()] = v.strip().strip('"').strip("'")
    return env


ENVV = read_env()


def opener():
    return urllib.request.build_opener(urllib.request.ProxyHandler({}))


def list_models(name):
    base, keyname, can = PLATFORMS[name]
    if not can:
        # MoAT 没有 /models（discover_models: false），拿 prices.json 里标它的那批
        d = json.load(open(PRICES, encoding='utf-8'))['models']
        return [k for k, v in d.items() if (v or {}).get('platform', '').lower().startswith('commandcode')]
    req = urllib.request.Request(base + '/models', headers={'Authorization': 'Bearer ' + ENVV[keyname], **UA})
    with opener().open(req, timeout=60) as r:
        return sorted(m['id'] for m in json.loads(r.read().decode('utf-8')).get('data', []))


def probe(name, mid, toks):
    base, keyname, _ = PLATFORMS[name]
    body = json.dumps({'model': mid, 'messages': [{'role': 'user', 'content': 'ping'}],
                       'max_tokens': toks, 'temperature': 0}).encode('utf-8')
    h = {'Authorization': 'Bearer ' + ENVV[keyname], 'Content-Type': 'application/json'}
    h.update(UA)
    t0 = time.time()
    try:
        with opener().open(urllib.request.Request(base + '/chat/completions', data=body, headers=h),
                           timeout=90) as r:
            d = json.loads(r.read().decode('utf-8'))
        m = ((d.get('choices') or [{}])[0].get('message') or {})
        txt = (m.get('content') or '') + (m.get('reasoning_content') or '')
        # 200 = 可调。`empty` 只是记录：推理型模型 max_tokens=5 会把预算花在思考上，
        # content 恒空，不能据此判死（本轮先用 empty 判，结果 15 个全"失败"）。
        return {'platform': name, 'id': mid, 'state': 'ok', 'ms': int((time.time() - t0) * 1000),
                'model_returned': d.get('model'), 'usage': d.get('usage'), 'empty': not bool(txt.strip())}
    except urllib.error.HTTPError as e:
        raw = e.read().decode('utf-8', 'replace')
        try:
            msg = json.loads(raw)['error']['message']
        except Exception:
            msg = raw[:160]
        low = msg.lower()
        if 'not supported' in low or 'not found' in low or 'no such model' in low:
            state = 'unsupported'
        elif e.code == 429:
            state = 'ratelimit'
        elif e.code in (401, 403):
            state = 'auth%d' % e.code
        else:
            state = 'http%d' % e.code
        return {'platform': name, 'id': mid, 'state': state, 'ms': int((time.time() - t0) * 1000),
                'msg': msg[:140]}
    except Exception as e:
        return {'platform': name, 'id': mid, 'state': 'err', 'ms': int((time.time() - t0) * 1000),
                'msg': f'{type(e).__name__}: {e}'[:140]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--only', default='', help='tp / moat 等（由 config 现行 providers 生成），逗号分隔，空=全测')
    ap.add_argument('--workers', type=int, default=6)
    ap.add_argument('--tokens', type=int, default=5)
    a = ap.parse_args()
    names = [x.strip() for x in a.only.split(',') if x.strip()] or list(PLATFORMS)

    jobs = []
    for n in names:
        try:
            ids = list_models(n)
        except Exception as e:
            print(f'✗ {n} 列清单失败：{type(e).__name__}: {e}')
            continue
        print(f'{n}: {len(ids)} 个 id')
        jobs += [(n, m) for m in ids]

    with cf.ThreadPoolExecutor(max_workers=a.workers) as ex:
        res = list(ex.map(lambda j: probe(j[0], j[1], a.tokens), jobs))

    by = {}
    for r in res:
        by.setdefault(r['platform'], []).append(r)
    for n, rs in by.items():
        rs.sort(key=lambda r: (r['state'] != 'ok', r['id']))
        ok = [r for r in rs if r["state"] == "ok"]
        print(f"\n=== {n}：可调 {len(ok)}/{len(rs)}")
        for r in rs:
            mark = 'OK  ' if r in ok else ('EMPTY' if r.get('empty') else 'FAIL')
            print(f"  {mark} {r['id']:38s} {r['state']:12s} {r['ms']:>6d}ms "
                  f"{(r.get('model_returned') or r.get('msg') or '')[:60]}")

    # 同名模型跨平台对照：MoAT 调不通但别家通的，就是「换平台能用」
    cap = {}
    for r in res:
        if r['state'] == 'ok':
            cap.setdefault(r['id'].lower(), []).append(r['platform'])
    print('\n=== 跨平台对照（同一 id 在哪些平台可调）')
    for mid in sorted(cap):
        print(f"  {mid:38s} {','.join(sorted(set(cap[mid])))}")

    out = OUT % datetime.date.today().strftime('%Y%m%d')
    json.dump({'generated': datetime.datetime.now().isoformat(timespec='seconds'),
               'platforms': {k: v[0] for k, v in PLATFORMS.items()},
               'results': res, 'callable': {k: sorted(set(v)) for k, v in cap.items()}},
              open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('\n写入', out)


if __name__ == '__main__':
    main()
