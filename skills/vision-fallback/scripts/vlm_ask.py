# -*- coding: utf-8 -*-
"""直调千问云多模态模型读图（vision_analyze 的兜底通道）。

用法：
  python vlm_ask.py <图片路径> [更多图片...]
  VM=qwen3.5-omni-flash PROMPT="只描述图中红色框圈住了什么" python vlm_ask.py a.png
  python vlm_ask.py --list        # 先列本账号可用的视觉模型，别猜 ID

要点：
- key 只从环境变量 API_KEY 读（QIANWEN_API_KEY / Hermes .env 旧路径已废止）。
- 模型经 VM 环境变量指定（现行型号查 model-pack）。
- 多图逐张问、一次一张结论；禁止把多页拼成一张 canvas 问顺序（VLM 会把并排页读成同页多栏、还能把页序判反）。
- prompt 里必须带「只说你真实看到的，看不清就明确说看不清，不要编」，否则图上小字必幻觉。
- 输出重定向到文件再读，别 | head -N（会丢掉后面几张图的结论）。
"""
import os
import sys
import json
import base64
import subprocess

BASE = os.environ.get('VL_BASE', 'https://maas.qianwenaiapi.com/compatible-mode/v1')
MODEL = os.environ.get('VM')  # 现行视觉型号查 model-pack，经 VM 传入
PROMPT = os.environ.get(
    'PROMPT',
    '请描述这张图。只说你真实看到的，看不清就明确说看不清，不要编造。')


def find_key():
    if os.environ.get('API_KEY'):
        return os.environ['API_KEY']
    roots = [os.path.join(os.environ.get('HERMES_HOME', r'$HERMES_DATA'), '.env'),
             r'$HERMES_DATA\.env',
             os.path.expandvars(r'%HERMES_HOME%\.env'),
             os.path.expanduser(r'~\.hermes\.env')]
    for path in roots:
        if not os.path.isfile(path):
            continue
        for line in open(path, encoding='utf-8', errors='replace'):
            if 'QIANWEN_API_KEY' in line:
                val = line.split('=', 1)[-1].strip().strip('"').strip("'")
                if val.startswith('sk-'):
                    return val
    sys.exit('找不到 QIANWEN_API_KEY（设 API_KEY 环境变量或检查 .env 路径）')


def list_models(key):
    r = subprocess.run(['curl', '-s', '--max-time', '40',
                        '-H', 'Authorization: Bearer ' + key, BASE + '/models'],
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
    try:
        ids = sorted(d['id'] for d in json.loads(r.stdout)['data'])
    except Exception:
        sys.exit('模型列表拉取失败：' + r.stdout[:400])
    hit = [i for i in ids if any(k in i.lower() for k in ('vl', 'omni', 'vision', 'ocr'))]
    print('全部 %d 个模型，视觉/多模态候选：' % len(ids))
    for i in hit:
        print('   ', i)
    if not hit:
        print('   （无——检查 key 或 base_url）')


def ask(path, key, scratch):
    if not MODEL:
        sys.exit('请设 VM（现行视觉型号查 model-pack）')
    raw = open(path, 'rb').read()
    ext = os.path.splitext(path)[1].lower().lstrip('.') or 'jpeg'
    if ext == 'jpg':
        ext = 'jpeg'
    payload = {
        'model': MODEL,
        'messages': [{'role': 'user', 'content': [
            {'type': 'image_url',
             'image_url': {'url': 'data:image/%s;base64,%s' % (ext, base64.b64encode(raw).decode())}},
            {'type': 'text', 'text': PROMPT},
        ]}],
        'max_tokens': int(os.environ.get('MAXTOK', 1500)),
        'temperature': 0.1,
    }
    body = os.path.join(scratch, '_vlm_req_%d.json' % os.getpid())
    open(body, 'w', encoding='utf-8').write(json.dumps(payload))
    r = subprocess.run(['curl', '-s', '--max-time', os.environ.get('TMO', '180'),
                        '-H', 'Authorization: Bearer ' + key,
                        '-H', 'Content-Type: application/json',
                        '--data-binary', '@' + body, BASE + '/chat/completions'],
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
    try:
        os.remove(body)
    except OSError:
        pass
    try:
        j = json.loads(r.stdout)
    except Exception:
        return 'RAW(非JSON): ' + r.stdout[:600]
    if 'error' in j:
        code = str((j['error'] or {}).get('code', ''))
        hint = '  → 该模型未开通，跑 --list 换候选' if 'Unpurchased' in code else ''
        return 'ERROR: ' + json.dumps(j['error'], ensure_ascii=False)[:400] + hint
    return j['choices'][0]['message']['content']


def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        return
    key = find_key()
    if args[0] == '--list':
        list_models(key)
        return
    scratch = os.environ.get('TMPDIR') or os.environ.get('TEMP') or os.getcwd()
    for i, path in enumerate(args):
        if not os.path.isfile(path):
            print('缺失文件：', path)
            continue
        print('=' * 70)
        print('[%d/%d] %s  (%s, %.0fKB)' % (
            i + 1, len(args), os.path.basename(path), MODEL,
            os.path.getsize(path) / 1024))
        print(ask(path, key, scratch))


if __name__ == '__main__':
    main()
