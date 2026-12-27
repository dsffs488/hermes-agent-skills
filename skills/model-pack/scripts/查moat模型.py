# -*- coding: utf-8 -*-
"""查 MoAT 可用模型清单：确认 deepseek-v4.1-flash 到底有几个具名版本（alias 路由的答案在 /models 里）。key 只从 .env 读，不打印。"""
import json
import os
import urllib.request

ENV = r'$HERMES_DATA/.env'
KEY = None
for line in open(ENV, encoding='utf-8', errors='replace'):
    line = line.strip()
    if line.startswith('HERMES_PROVIDER_COMMANDCODE_API_KEY='):
        KEY = line.split('=', 1)[1].strip().strip('"').strip("'")
if not KEY:
    raise SystemExit('key 未找到')

OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))   # 直连，不走代理
req = urllib.request.Request('https://api.commandcode.ai/inference/v1/models',
                             headers={'Authorization': 'Bearer ' + KEY})
with OPENER.open(req, timeout=60) as r:
    data = json.loads(r.read().decode('utf-8'))

ids = sorted(m.get('id', '') for m in data.get('data', []))
print('总数', len(ids))
pats = ('deepseek', 'glm', 'haiku', 'minimax', 'kimi', 'qwen4', 'qwen-3', 'mimo', 'gemini-4', 'gpt-6')
print('\n=== 候选家族 ===')
for i in ids:
    if any(p in i.lower() for p in pats):
        print(' ', i)
json.dump(ids, open(r'$WORKSPACE/_数据/moat-models-20261220.json', 'w', encoding='utf-8'),
          ensure_ascii=False, indent=1)
print('\n全量已存 工作区/_数据/moat-models-20261220.json')
