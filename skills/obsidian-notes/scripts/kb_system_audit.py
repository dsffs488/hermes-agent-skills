# -*- coding: utf-8 -*-
"""知识库体系审计：一次跑出"有没有形成体系"的全部硬事实。

用法:
    python kb_system_audit.py [vault 路径]
    默认 D:\\文件\\知识库\\Obsidian知识库

纯只读，不写任何文件。输出六块：规模 / 死链 / 孤儿 / 首页未链接 /
行尾混装 / updated 落后 / 疑似混装的大文件。

判读方法见 references/体系审计.md —— 脚本只给事实，"有没有体系"由人判。
"""
import os
import re
import io
import sys
import datetime

sys.stdout.reconfigure(encoding='utf-8')

VAULT = sys.argv[1] if len(sys.argv) > 1 else r'$VAULT\Obsidian知识库'
SKIP_DIRS = ('.obsidian', '.smart-env', '.git')
ARCHIVE = '_归档'
HOME_NAMES = ('🏠 首页', '首页', 'Home')

LINK = re.compile(r'\[\[([^\]\|#]+)')


WHO_IS = []  # 0=目录 1=文件
files = {}
for root, dirs, fs in os.walk(VAULT):
    if any(d in root for d in SKIP_DIRS):
        continue
    for f in fs:
        if f.endswith('.md'):
            p = os.path.join(root, f)
            rel = os.path.relpath(p, VAULT).replace(os.sep, '/')[:-3]
            files[rel] = p

if not files:
    print('vault 下没找到 md：', VAULT)
    sys.exit(2)

by_name = {}
for rel in files:
    by_name.setdefault(rel.split('/')[-1], []).append(rel)


def resolve(raw):
    raw = raw.strip().replace(chr(92), '')
    if raw in files:
        return raw
    base = raw.split('/')[-1]
    if base in by_name:
        return by_name[base][0]
    return None


out_links, in_links, dead = {}, {}, {}
for rel, p in files.items():
    text = io.open(p, encoding='utf-8').read()
    tgts = set()
    for m in LINK.finditer(text):
        r = resolve(m.group(1))
        if r:
            tgts.add(r)
        else:
            dead.setdefault(rel, []).append(m.group(1).strip())
    out_links[rel] = tgts
    for t in tgts:
        in_links.setdefault(t, set()).add(rel)

home = next((h for h in HOME_NAMES if h in files), None)
live = [r for r in files if not r.startswith(ARCHIVE)]

print('=' * 62)
print('知识库体系审计  ', VAULT)
print('=' * 62)

# 1 规模
total = sum(os.path.getsize(p) for p in files.values())
print('\n[1] 规模')
print('    md %d 个（现行 %d ／归档 %d）  合计 %.0f KB'
      % (len(files), len(live), len(files) - len(live), total / 1024))
big = sorted(((os.path.getsize(files[r]), r) for r in live), reverse=True)[:5]
for s, r in big:
    print('    %5.1f%%  %7dB  %s' % (s * 100.0 / total, s, r))
if big and big[0][0] * 100.0 / total > 20:
    print('    ⚠ 单文件占比 >20%：查它是不是"规则+快照"混装（见 [7]）')

# 2 死链
print('\n[2] 死链')
if not dead:
    print('    0 条')
else:
    for rel in sorted(dead):
        for d in dead[rel][:5]:
            print('    %s  ->  [[%s]]' % (rel, d))

# 3 孤儿
print('\n[3] 孤儿（入链 0）')
orphans = [r for r in live if not in_links.get(r)]
for r in orphans:
    print('    %s  (%dB)' % (r, os.path.getsize(files[r])))
if not orphans:
    print('    0 个')

# 4 首页覆盖
print('\n[4] 首页未链接')
if home:
    hs = out_links.get(home, set())
    miss = [r for r in live if r != home and r not in hs]
    for r in sorted(miss, key=lambda x: -os.path.getsize(files[x])):
        print('    %s  (%dB)' % (r, os.path.getsize(files[r])))
    if not miss:
        print('    全库都被首页覆盖')
else:
    print('    ⚠ 没找到首页文件：体系没有导航入口')

# 5 行尾混装
print('\n[5] 行尾')
crlf = lf = mixed = 0
for rel, p in files.items():
    b = io.open(p, 'rb').read()
    c, n = b.count(b'\r\n'), b.count(b'\n') - b.count(b'\r\n')
    if c and n:
        mixed += 1
    elif c:
        crlf += 1
    elif n:
        lf += 1
print('    纯 CRLF %d ／纯 LF %d ／单文件内混装 %d' % (crlf, lf, mixed))
if mixed:
    print('    ⚠ 混装文件里按字节替换容易只改一半，动笔前逐个探')

# 6 updated 落后
print('\n[6] updated 落后（>60 天，排除归档）')
today = datetime.date.today()
stale = []
for rel in live:
    text = io.open(files[rel], encoding='utf-8').read()
    m = re.search(r'^updated:\s*(\d{4})-(\d{2})-(\d{2})', text, re.M)
    if not m:
        continue
    try:
        d = datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        continue
    days = (today - d).days
    if days > 60:
        stale.append((days, rel, d.isoformat()))
for days, rel, ds in sorted(stale, reverse=True):
    print('    %4d 天  %s  (updated %s)' % (days, rel, ds))
if not stale:
    print('    0 个')
if home:
    t = io.open(files[home], encoding='utf-8').read()
    m = re.search(r'^updated:\s*(\S+)', t, re.M)
    if m:
        print('    → 首页 updated = %s：导航若落后于最新正文，等于没有导航' % m.group(1))

# 7 疑似"知识+记录"混装
print('\n[7] 疑似混装（大文件 × 含作战记录特征词）')
SNAP = ('快照', '本日进度', '台账', '实测', '派卡', 'SHA256', 'sha256', '帖号', '待跟踪')
flagged = 0
for rel in live:
    p = files[rel]
    if os.path.getsize(p) < 30 * 1024:
        continue
    text = io.open(p, encoding='utf-8').read()
    hits = [w for w in SNAP if w in text]
    if len(hits) >= 3:
        flagged += 1
        print('    %s  (%dB, 命中 %s)'
              % (rel, os.path.getsize(p), '/'.join(hits[:5])))
if not flagged:
    print('    0 个')

print('\n' + '=' * 62)
print('脚本只出事实。判据：主干有没有导航 · 钱相关数字跨页是否同值 ·')
print('一页里是否混装两种时间尺度 · 维护口还在不在动。')
print('=' * 62)
