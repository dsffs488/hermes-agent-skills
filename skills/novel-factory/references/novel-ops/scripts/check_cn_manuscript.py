# -*- coding: utf-8 -*-
"""中文成稿机检：汉字/节数/节长/首行书名/禁词/BOM/CRLF/英文/emoji/付费卡点位置。

用法:
  python check_cn_manuscript.py 正文.txt [--platform fanqie|qimao|none]

输出单行 JSON（禁词逐项计数、节长越界、体例告警全部内置）。
退出码: 0=通过, 1=有 fail 级告警（体例/字数/编码）, 2=读取失败。

规矩：主 agent 验收子代理成果一律跑本脚本，不采信子代理自报的字数/节数——
子代理最常漂的两处是「第X节」写成汉字序号（第一节）与节长越界，两个都在这里报。
"""
import argparse
import json
import re
import sys

CJK = re.compile(r'[\u4e00-\u9fff]')
SEC_AR = re.compile(r'^\s*第(\d+)节[\s\u3000]*(.*)$')
SEC_CN = re.compile(r'^\s*第[一二三四五六七八九十百]+节')
EMOJI = re.compile('['
                   '\U0001F300-\U0001FAFF'
                   '\U00002600-\U000027BF'
                   '\U0001F1E6-\U0001F1FF'
                   '\u2B00-\u2BFF'
                   ']')
BAN = ['仿佛', '彷佛', '似乎', '不禁', '微微', '缓缓', '空气仿佛凝固', '心中一颤',
       '五味杂陈', '眼神复杂', '意味深长', '嘴角勾起', '眼底闪过', '犹如']

PLATFORM = {
    # sec_min/sec_max 单节汉字区间；secs 节数区间(0,0)=不限；total 总汉字区间；card 付费卡点目标比例
    'fanqie': dict(sec_min=1800, sec_max=2500, secs=(0, 0), last_min=1200, total=(6000, None), card=0.0),
    'qimao':  dict(sec_min=1800, sec_max=2200, secs=(6, 8),   last_min=0,    total=(12000, 15000), card=0.35),
    'none':   dict(sec_min=0, sec_max=10 ** 9, secs=(0, 0),   last_min=0,    total=(0, None), card=0.0),
}


def cjk_count(s):
    return len(CJK.findall(s))


def analyze(path, platform):
    try:
        raw = open(path, 'rb').read()
    except OSError as e:
        print(json.dumps({'ok': False, 'error': 'read_failed: %s' % e}, ensure_ascii=False))
        sys.exit(2)
    fails, warns = [], []

    has_bom = raw.startswith(b'\xef\xbb\xbf')
    if has_bom:
        fails.append('UTF-8 BOM 存在（要求无 BOM）')
        raw = raw[3:]
    try:
        text = raw.decode('utf-8')
    except UnicodeDecodeError as e:
        print(json.dumps({'ok': False, 'error': 'not_utf8: %s' % e}, ensure_ascii=False))
        sys.exit(2)

    crlf = '\r\n' in text
    if crlf:
        fails.append('CRLF 换行（要求 LF）')
        text = text.replace('\r\n', '\n')

    lines = text.split('\n')
    cjk_total = cjk_count(text)

    # 首行书名
    first = next((ln.strip() for ln in lines if ln.strip()), '')
    if '《' in first or '》' in first:
        warns.append('首行书名带《》—多数平台要求第一行只写书名不带书名号')
    if len(first) > 25:
        warns.append('首行长度 %d>25 —番茄短故事名硬限 25 字' % len(first))

    # 节标题（只认阿拉伯数字）
    cn_sec = [i + 1 for i, ln in enumerate(lines) if SEC_CN.match(ln)]
    if cn_sec:
        fails.append('第%s行用汉字节序号（如「第一节」）—必须改阿拉伯数字「第1节」' % cn_sec[:5])

    secs = []
    cur = None
    for ln in lines:
        m = SEC_AR.match(ln)
        if m:
            cur = {'no': int(m.group(1)), 'title': m.group(2).strip(), 'lines': []}
            secs.append(cur)
        elif cur is not None:
            cur['lines'].append(ln)
    for s in secs:
        s['cjk'] = cjk_count('\n'.join(s['lines']))

    cfg = PLATFORM[platform]
    if cfg['secs'][0]:
        n = len(secs)
        if not (cfg['secs'][0] <= n <= cfg['secs'][1]):
            fails.append('节数 %d 不在 %d-%d 区间' % (n, cfg['secs'][0], cfg['secs'][1]))
    elif not secs:
        warns.append('没有识别到任何「第N节」标题')

    for s in secs:
        if s['cjk'] < cfg['sec_min'] or s['cjk'] > cfg['sec_max']:
            fails.append('第%d节 %d 汉字，越出 %d-%d' % (s['no'], s['cjk'], cfg['sec_min'], cfg['sec_max']))
    if secs and cfg['last_min'] and secs[-1]['cjk'] < cfg['last_min']:
        fails.append('末节仅 %d 汉字，不足 %d' % (secs[-1]['cjk'], cfg['last_min']))

    lo, hi = cfg['total']
    if cjk_total < lo or (hi and cjk_total > hi):
        fails.append('总汉字 %d 不在 %s-%s 区间' % (cjk_total, lo, hi or '∞'))

    nums = [s['no'] for s in secs]
    if nums and nums != list(range(1, len(nums) + 1)):
        warns.append('节序号不连续: %s' % nums)

    # 禁词
    ban_hits = {w: text.count(w) for w in BAN if text.count(w)}
    if ban_hits:
        fails.append('禁词命中 %d 处: %s' % (sum(ban_hits.values()), ban_hits))

    eng = len(re.findall(r'[A-Za-z]', text))
    if eng:
        fails.append('英文字母 %d 个（纯中文要求）' % eng)
    emo = EMOJI.findall(text)
    if emo:
        fails.append('emoji %d 个' % len(emo))

    md = [i + 1 for i, ln in enumerate(lines)
          if ln.lstrip().startswith(('#', '*', '>', '```')) or '**' in ln]
    if md:
        warns.append('疑似 markdown 标记 行%s' % md[:5])
    if re.search(r'^\s*[-=*_]{3,}\s*$', text, re.M):
        warns.append('有分隔线')

    # 段落间空行：两行连续非空且都不以节标题/引号收尾，多半是漏空行
    dense = 0
    prev = ''
    for ln in lines:
        if ln.strip() and prev.strip():
            dense += 1
        prev = ln
    if dense > len(secs) * 2:
        warns.append('连续非空行 %d 处 —检查段落间是否漏空一行' % dense)

    # 付费卡点位置（累计汉字占比到每节末）
    marks, acc = [], 0
    for s in secs:
        acc += s['cjk']
        marks.append({'sec': s['no'], 'pct_at_end': round(acc / cjk_total * 100, 1) if cjk_total else 0,
                      'cjk': s['cjk'], 'title': s['title']})
    card = None
    if cfg['card']:
        tgt = cfg['card'] * 100
        card = min(marks, key=lambda m: abs(m['pct_at_end'] - tgt)) if marks else None

    return {
        'ok': not fails,
        'path': path,
        'platform': platform,
        'title': first,
        'cjk_total': cjk_total,
        'sections': len(secs),
        'sec_cjk': [s['cjk'] for s in secs],
        'sec_names': ['第%d节 %s' % (s['no'], s['title']) for s in secs],
        'card_marks': marks,
        'card_recommend': card,
        'ban': ban_hits,
        'english': eng,
        'emoji': len(emo),
        'bom': has_bom,
        'crlf': crlf,
        'fails': fails,
        'warns': warns,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('path')
    ap.add_argument('--platform', default='none', choices=sorted(PLATFORM))
    a = ap.parse_args()
    r = analyze(a.path, a.platform)
    print(json.dumps(r, ensure_ascii=False))
    sys.exit(0 if r.get('ok') else 1)


if __name__ == '__main__':
    main()
