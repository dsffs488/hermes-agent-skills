# -*- coding: utf-8 -*-
"""记忆.py v2 —— 记忆系统的唯一入口（技能内工具，不是工作区散脚本）。

设计原则（吸收 suzu-memory）：
- 原话为根：每次写入同时落 raw 原话与出处，fact 指回 raw。
- 认识会变，历史留着：改口用 supersede，旧条标 superseded 保留，不物理删。
- 检索默认只出 active，每条带号/日期/出处；条数与字符有预算。
- 账本与事实分开：未完成、验收判据、未决项去向走任务账本。

用法：
  python 记忆.py search "关键词" [--domain 工程] [--limit 8] [--chars 12000] [--history]
  python 记忆.py write "内容" --domain 工程 --source "2026-12-07 会话/报告路径" [--quote "原话"] [--replace 旧号] [--importance 5]
  python 记忆.py supersede 旧号 新号
  python 记忆.py audit
  python 记忆.py ledger add "任务" --next "下一步" --accept "验收判据"
  python 记忆.py ledger list [--all]
  python 记忆.py ledger close <卡片号> --result "结果路径+数字" --open-left "未决项去向"

环境变量（测试用，不设就是生产库）：
  MEM_DB / MEM_LEDGER / MEM_L0
"""
import argparse
import json
import os
import re
import sqlite3
import sys
import time
from contextlib import closing

DB = os.environ.get('MEM_DB', r'$WORKSPACE\_数据\记忆库.db')
LEDGER = os.environ.get('MEM_LEDGER', r'$WORKSPACE\_数据\任务账本.jsonl')
L0 = os.environ.get('MEM_L0', r'$HERMES_DATA/memories\MEMORY.md')
CONFIG = r'$HERMES_DATA\config.yaml'


def die(msg, code=2):
    print('✗ ' + msg, file=sys.stderr)
    raise SystemExit(code)


def con_open():
    if not os.path.exists(DB):
        die('记忆库不存在：' + DB)
    con = sqlite3.connect(DB)
    con.execute('PRAGMA journal_mode=WAL')
    return con


def ensure(con):
    have = {r[1] for r in con.execute('PRAGMA table_info(fact)')}
    for name, typ in (('status', "TEXT DEFAULT 'active'"), ('raw_id', 'INTEGER'),
                      ('verified_at', 'TEXT'), ('confidence', 'REAL DEFAULT 1.0')):
        if name not in have:
            con.execute('ALTER TABLE fact ADD COLUMN %s %s' % (name, typ))
    con.execute('''CREATE TABLE IF NOT EXISTS raw(
        id INTEGER PRIMARY KEY AUTOINCREMENT, ts INTEGER, speaker TEXT,
        channel TEXT, text TEXT, source TEXT, session TEXT)''')
    con.commit()


def _fmt(con, row, budget):
    num, domain, fdate, src, kw, body, imp, sup, sess = row
    head = '#%d [%s] %s · 来源:%s' % (num, domain, fdate or '?', src or '无')
    if sess:
        head += ' · 会话:%s' % sess
    if sup:
        head += ' · 已被 #%s 取代' % sup
    body = re.sub(r'\s+\n', '\n', (body or '').strip())
    if len(body) > budget:
        body = body[:budget] + '…'
    return head + '\n' + body + '\n'


def _cjk_bigrams(terms):
    """把查询串拼成无分隔的一串，切相邻 2 字滑窗（模型 价格 -> 模型/型价/价格）。"""
    raw = ''.join(terms)
    if not any('一' <= c <= '鿿' for c in raw):
        return []  # 纯英文/数字查询不走 bigram，避免噪音
    s = re.sub('[^\u4e00-\u9fff0-9A-Za-z]', '', raw)
    grams = []
    for i in range(len(s) - 1):
        g = s[i:i + 2]
        if g not in grams:
            grams.append(g)
    return grams

def _cjk_chars(terms):
    """单字兜底用的去重单字。"""
    s = re.sub('[^\u4e00-\u9fff0-9A-Za-z]', '', ''.join(terms))
    # 只留中文单字：英文字母/数字单字兜底等于全库噪音
    return [c for i, c in enumerate(s) if c not in s[:i] and '一' <= c <= '鿿']

def _stage(con, base_where, base_args, pats, need_all, limit):
    """跑一个阶段：need_all=LIKE-AND（精确），否则 LIKE-OR 并按命中 pat 数降序。"""
    if not pats:
        return []
    clause = '(f.body LIKE ? OR f.kw LIKE ?)'
    score = ' + '.join(['(CASE WHEN %s THEN 1 ELSE 0 END)' % clause] * len(pats))
    cond = (' AND ' if need_all else ' OR ').join([clause] * len(pats))
    args = [v for p in pats for v in ('%' + p + '%', '%' + p + '%')]
    args += list(base_args)
    args += [v for p in pats for v in ('%' + p + '%', '%' + p + '%')]
    sql = ('SELECT f.num,f.domain,f.fdate,f.src,f.kw,f.body,f.importance,f.superseded_by,'
           'f.source_session, (%s) AS sc FROM fact f WHERE %s AND (%s) '
           'ORDER BY sc DESC, COALESCE(f.importance,5) DESC, f.fdate DESC LIMIT ?'
           % (score, base_where, cond))
    return con.execute(sql, args + [limit]).fetchall()

def cmd_search(a):
    """三阶段召回（2026-12-08 移植 v1 记忆检索.py 的中文 bigram 兜底）。

    阶段 1 原文 LIKE-AND：精确优先，命中的排最前；
    阶段 2 bigram OR：中文无空格分词，价格/报价这类同义写法靠相邻二字滑窗捞回，按命中数降序；
    阶段 3 单字 OR：只在阶段 1+2 都空时才用，避免噪音。
    对外接口（参数、输出格式）不变。
    """
    con = con_open(); ensure(con)
    terms = [t for t in re.split(r'[\s,，]+', a.keyword) if t]
    if not terms:
        die('关键词为空')
    where = ['1=1']
    args = []
    if not a.history:
        where.append("COALESCE(f.status,'active')='active'")
        where.append('f.superseded_by IS NULL')
    if a.domain:
        where.append('f.domain=?'); args.append(a.domain)
    base_where = ' AND '.join(where)

    rows, seen = [], set()
    for pats, need_all in ((terms, True), (_cjk_bigrams(terms), False)):
        for r in _stage(con, base_where, args, pats, need_all, a.limit):
            if r[0] not in seen:
                seen.add(r[0]); rows.append(r)
        if len(rows) >= a.limit:
            break
    if not rows:
        for r in _stage(con, base_where, args, _cjk_chars(terms), False, a.limit):
            if r[0] not in seen:
                seen.add(r[0]); rows.append(r)
    rows = rows[:a.limit]
    if not rows:
        print('（无命中）'); return 0
    print('命中 %d 条（%s）' % (len(rows), '含历史' if a.history else '仅现行') + chr(10))
    left = a.chars
    for row in rows:
        block = _fmt(con, row[:9], min(1200, max(200, left)))
        if len(block) > left:
            break
        print(block); left -= len(block)
    return 0


def cmd_write(a):
    con = con_open(); ensure(con)
    if not a.source:
        die('写入必须带 --source（会话号/文件路径/URL）。没有来源的记忆不算记忆。')
    text = a.text.strip()
    if len(text) < 8:
        die('内容太短（<8 字）')
    domain = a.domain
    key = re.sub(r'\s+', '', text)[:40]
    dup = con.execute("SELECT num FROM fact WHERE domain=? AND replace(body,char(10),'') LIKE ? "
                      "AND COALESCE(status,'active')='active'",
                      (domain, '%' + key + '%')).fetchone()
    if dup and not a.replace:
        print('已存在（#%d），跳过；改口请用 --replace %d' % (dup[0], dup[0]))
        return 0
    num = (con.execute('SELECT max(num) FROM fact').fetchone()[0] or 0) + 1
    ts = int(time.time())
    fdate = time.strftime('%Y-%m-%d', time.localtime(ts))
    kw = a.kw or ','.join(re.findall(r'[\u4e00-\u9fa5]{2,6}', text)[:6])
    quote = a.quote or text
    with con:
        cur = con.execute('INSERT INTO raw(ts,speaker,channel,text,source,session) VALUES(?,?,?,?,?,?)',
                          (ts, a.speaker, a.channel, quote, a.source, a.session or None))
        raw_id = cur.lastrowid
        con.execute('INSERT INTO fact(num,domain,src,kw,fdate,body,ts,importance,access_count,'
                    'source_session,status,raw_id,verified_at,confidence) '
                    'VALUES(?,?,?,?,?,?,?,?,0,?,?,?,?,?)',
                    (num, domain, a.source, kw, fdate, text, ts, a.importance,
                     a.session or None, 'active', raw_id, fdate, 1.0))
        con.execute('INSERT INTO fact_fts(rowid,kw,body) VALUES(?,?,?)', (num, kw, text))
        if a.replace:
            con.execute("UPDATE fact SET superseded_by=?, status='superseded' WHERE num=?",
                        (num, a.replace))
    print('✓ 已入库 #%d（原话 raw #%d）' % (num, raw_id))
    if a.replace:
        print('  旧条 #%d 已标 superseded，历史保留' % a.replace)
    return 0


def cmd_supersede(a):
    con = con_open(); ensure(con)
    if not con.execute('SELECT 1 FROM fact WHERE num=?', (a.new,)).fetchone():
        die('新条 #%d 不存在' % a.new)
    con.execute("UPDATE fact SET superseded_by=?, status='superseded' WHERE num=?", (a.new, a.old))
    con.commit()
    print('✓ #%d 已由 #%d 取代（历史保留）' % (a.old, a.new))
    return 0


def cmd_expire(a):
    con = con_open(); ensure(con)
    for n in a.nums.split(','):
        con.execute("UPDATE fact SET status='expired' WHERE num=?", (int(n),))
    con.commit()
    print('✓ 已过期 %s（历史保留，检索默认不出）' % a.nums)
    return 0


def cmd_forget(a):
    """物理删除（老板 2026-12-08：「过期的东西我不喜欢留」）。
    删前先在 _数据/ 下自动留一份该条的 JSON，可回滚。"""
    import json, datetime, pathlib
    con = con_open(); ensure(con)
    nums = [int(x) for x in a.nums.replace(' ', '').split(',') if x]
    rows = []
    for n in nums:
        cur = con.execute("SELECT * FROM fact WHERE num=?", (n,))
        r = cur.fetchone()
        if not r:
            die('#%d 不存在' % n)
        cols = [d[0] for d in cur.description]
        rows.append(dict(zip(cols, r)))
    if not a.force:
        for d in rows:
            print('#%s [%s] %s' % (d.get('num'), d.get('domain'), (d.get('body') or '')[:80]))
        die('确认要物理删除以上 %d 条，加 --force 执行' % len(rows))
    dump = pathlib.Path(DB).parent / ('删除回滚-%s.json' % datetime.datetime.now().strftime('%Y%m%d-%H%M%S'))
    dump.write_text(json.dumps([{k: (str(v) if v is not None else None) for k, v in r.items()} for r in rows],
                               ensure_ascii=False, indent=1), encoding='utf-8')
    for n in nums:
        con.execute("DELETE FROM fact WHERE num=?", (n,))
    con.commit()
    print('✓ 已物理删除 %d 条；回滚底稿 %s' % (len(nums), dump))
    return 0


def cmd_audit(a):
    con = con_open(); ensure(con)
    q = lambda s: con.execute(s).fetchone()[0]
    total = q('SELECT count(*) FROM fact')
    active = q("SELECT count(*) FROM fact WHERE COALESCE(status,'active')='active' AND superseded_by IS NULL")
    sup = q('SELECT count(*) FROM fact WHERE superseded_by IS NOT NULL')
    no_raw = q('SELECT count(*) FROM fact WHERE raw_id IS NULL')
    no_date = q("SELECT count(*) FROM fact WHERE fdate IS NULL OR fdate=''")
    old_active = q("SELECT count(*) FROM fact WHERE COALESCE(status,'active')='active' "
                   "AND fdate < date('now','-90 day')")
    print('事实总数        %d' % total)
    print('现行 active     %d' % active)
    print('已被取代        %d' % sup)
    print('无原话(raw)     %d' % no_raw)
    print('无日期          %d' % no_date)
    print('>90天未复核     %d' % old_active)
    if sup == 0 and total > 100:
        print('⚠ superseded=0：从没做过改口取代，旧值会和新值同权')
    try:
        txt = open(L0, encoding='utf-8').read()
        limit = 6000
        m = re.search(r'memory_char_limit:\s*(\d+)', open(CONFIG, encoding='utf-8').read())
        if m:
            limit = int(m.group(1))
        print('L0 字符         %d / %d（%.0f%%）' % (len(txt), limit, 100.0 * len(txt) / limit))
    except Exception as e:
        print('L0 读取失败：%s' % e)
    led = _load_ledger()
    opens = [x for x in led if x.get('status') == 'open']
    print('账本未完成      %d' % len(opens))
    return 0


def _load_ledger():
    if not os.path.exists(LEDGER):
        return []
    out = []
    for line in open(LEDGER, encoding='utf-8', errors='replace'):
        line = line.strip()
        if line:
            try:
                out.append(json.loads(line))
            except Exception:
                pass
    return out


def _save_ledger(rows):
    os.makedirs(os.path.dirname(LEDGER), exist_ok=True)
    with open(LEDGER, 'w', encoding='utf-8') as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')


def cmd_ledger(a):
    rows = _load_ledger()
    if a.op == 'add':
        tid = a.id or ('t' + time.strftime('%Y%m%d%H%M%S'))
        rows.append({'id': tid, 'task': a.task, 'status': 'open', 'next': a.next or '',
                     'accept': a.accept or '', 'result': '', 'open_left': '',
                     'created': time.strftime('%Y-%m-%dT%H:%M:%S')})
        _save_ledger(rows)
        print('✓ 账本新增 %s：%s' % (tid, a.task))
    elif a.op == 'list':
        show = rows if a.all else [r for r in rows if r.get('status') == 'open']
        if not show:
            print('（无未完成项）')
        for r in show:
            print('[%s] %s · %s' % (r.get('id'), r.get('task'), r.get('status')))
            if r.get('next'):
                print('    下一步：' + r['next'])
            if r.get('accept'):
                print('    判据：' + r['accept'])
    elif a.op == 'close':
        hit = [r for r in rows if r.get('id') == a.id]
        if not hit:
            die('账本里没有 %s' % a.id)
        r = hit[0]
        if not a.result:
            die('关闭必须带 --result（产物路径+关键数字）')
        if not a.open_left:
            die('关闭必须带 --open-left（未决项去向；没有就写“无”）')
        r.update(status='done', result=a.result, open_left=a.open_left,
                 closed=time.strftime('%Y-%m-%dT%H:%M:%S'))
        _save_ledger(rows)
        print('✓ 已关闭 %s；未决项去向：%s' % (a.id, a.open_left))
    return 0


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)
    s = sub.add_parser('search')
    s.add_argument('keyword'); s.add_argument('--domain'); s.add_argument('--limit', type=int, default=10)
    s.add_argument('--chars', type=int, default=12000); s.add_argument('--history', action='store_true')
    s.set_defaults(fn=cmd_search)
    w = sub.add_parser('write')
    w.add_argument('text'); w.add_argument('--domain', default='其他'); w.add_argument('--source', required=True)
    w.add_argument('--quote'); w.add_argument('--replace', type=int); w.add_argument('--importance', type=int, default=5)
    w.add_argument('--kw'); w.add_argument('--speaker', default='老板'); w.add_argument('--channel', default=''); w.add_argument('--session', default='')
    w.set_defaults(fn=cmd_write)
    p = sub.add_parser('supersede'); p.add_argument('old', type=int); p.add_argument('new', type=int); p.set_defaults(fn=cmd_supersede)
    ex = sub.add_parser('expire'); ex.add_argument('nums'); ex.set_defaults(fn=cmd_expire)
    fg = sub.add_parser('forget'); fg.add_argument('nums'); fg.add_argument('--force', action='store_true'); fg.set_defaults(fn=cmd_forget)
    au = sub.add_parser('audit'); au.set_defaults(fn=cmd_audit)
    l = sub.add_parser('ledger')
    l.add_argument('op', choices=['add', 'list', 'close']); l.add_argument('task', nargs='?')
    l.add_argument('--id'); l.add_argument('--next'); l.add_argument('--accept')
    l.add_argument('--result'); l.add_argument('--open-left'); l.add_argument('--all', action='store_true')
    l.set_defaults(fn=cmd_ledger)
    a = ap.parse_args()
    rc = a.fn(a)
    # 2026-12-12：写/改过库就立刻把事实库 MEMORY.md 的数字对齐。
    # 以前每次写记忆都要手动改 MEMORY.md 的 fact/raw 行，不改就被门禁判 P0，
    # 反复出现（#2745 #2754 都踩过）。放在这里一次修好。
    if a.cmd in ('write', 'supersede', 'expire', 'forget'):
        try:
            _sync_fact_numbers()
        except Exception as e:
            print(f"  ⚠ 事实库数字同步失败（记得手动改 MEMORY.md）: {e}")
    return rc


def _sync_fact_numbers():
    """把 记忆/事实库/MEMORY.md 里 fact/raw/fact_fts 三行数字对齐到库实况。"""
    import re
    db = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.dirname(os.path.abspath(__file__))))), '工作区', '_数据', '记忆库.db')
    md = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.dirname(os.path.abspath(__file__))))), '记忆', '事实库', 'MEMORY.md')
    if not (os.path.exists(db) and os.path.exists(md)):
        return
    with closing(sqlite3.connect(db)) as c:
        fact = c.execute("select count(*) from fact").fetchone()[0]
        raw = c.execute("select count(*) from raw").fetchone()[0]
        act = c.execute("select count(*) from fact where superseded_by is null").fetchone()[0]
        sup = c.execute("select count(*) from fact where superseded_by is not null").fetchone()[0]
        fts = c.execute("select count(*) from fact_fts").fetchone()[0]
    s = open(md, encoding='utf-8').read()
    s = re.sub(r"\| `fact` \| \*\*[\d,]+\*\* \| 原子事实主表（active [\d,]+ \+ superseded \d+；快照里被取代的旧版仍留着 → 快照 [\d,]+） \|",
               f"| `fact` | **{fact:,}** | 原子事实主表（active {act:,} + superseded {sup}；快照里被取代的旧版仍留着 → 快照 {fact + sup:,}） |", s)
    s = re.sub(r"\| `fact_fts` \| [\d,]+ \| 全文索引，与 fact 同步 \|",
               f"| `fact_fts` | {fts:,} | 全文索引，与 fact 同步 |", s)
    s = re.sub(r"\| `raw` \| [\d,]+ \| 原始记录（导入前/被合并的原文） \|",
               f"| `raw` | {raw:,} | 原始记录（导入前/被合并的原文） |", s)
    open(md, 'w', encoding='utf-8').write(s)
    print(f"  事实库快照数字已同步：fact {fact} / raw {raw}")


if __name__ == '__main__':
    sys.exit(main())
