"""比对两个 Hermes state.db，列出「备份库有而现行库没有」的会话，并可选导成可读 md。

用法：
    py session_diff.py <备份库> [--current <现行库>] [--export <目录>] [--min-msgs N]

默认现行库 = $HERMES_DATA/state.db
--export 目录：每会话一个 md，+ _index.json
--min-msgs：只导/列消息数 >= N 的（默认 1，即排除真空白会话）

两个库都以 mode=ro 打开 —— 开写模式会生成 -shm/-wal 侧文件，删库后留残留。
"""
import argparse
import json
import os
import re
import sqlite3
import sys

DEFAULT_CUR = r'$HERMES_DATA\state.db'


def ro(path):
    return sqlite3.connect('file:%s?mode=ro' % path.replace('\\', '/'), uri=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('backup')
    ap.add_argument('--current', default=DEFAULT_CUR)
    ap.add_argument('--export', default='')
    ap.add_argument('--min-msgs', type=int, default=1)
    a = ap.parse_args()

    for p in (a.backup, a.current):
        if not os.path.isfile(p):
            print('缺文件: %s' % p)
            return 2

    b, c = ro(a.backup), ro(a.current)
    cur_ids = set(r[0] for r in c.execute('SELECT id FROM sessions'))
    rows = list(b.execute('SELECT id,title,started_at,message_count FROM sessions'))
    gone = [r for r in rows if r[0] not in cur_ids and (r[3] or 0) >= a.min_msgs]

    print('备份库 sessions=%d  现行库 sessions=%d  差集=%d'
          % (len(rows), len(cur_ids), len(gone)))
    gone_msgs = sum(int(r[3] or 0) for r in gone)
    print('差集消息合计=%d' % gone_msgs)
    if not gone:
        print('没有差异，这个库可以当副本删。')
        return 0

    if a.export:
        os.makedirs(a.export, exist_ok=True)
        index = []
        for sid, title, _started, mc in gone:
            msgs = list(b.execute(
                "SELECT role,content FROM messages WHERE session_id=? "
                "AND role IN ('user','assistant') ORDER BY id", (sid,)))
            if not msgs:
                continue
            safe = re.sub(r'[^\w\u4e00-\u9fa5-]+', '_', title or 'untitled')[:50]
            fn = '%s_%s.md' % (sid[:8], safe)
            with open(os.path.join(a.export, fn), 'w', encoding='utf-8') as f:
                f.write('# %s\n\n会话 %s · %s 条消息\n\n---\n\n'
                        % (title or '(无标题)', sid, mc or 0))
                for role, content in msgs:
                    if not content:
                        continue
                    body = content.strip()
                    if len(body) > 3000:
                        body = body[:3000] + '\n…（截断）'
                    f.write('### %s\n\n%s\n\n' % ('老板' if role == 'user' else '总经理', body))
            index.append({'session': sid, 'title': title, 'messages': mc, 'file': fn})
        with open(os.path.join(a.export, '_index.json'), 'w', encoding='utf-8') as f:
            json.dump(index, f, ensure_ascii=False, indent=1)
        print('导出 %d 个会话 → %s' % (len(index), a.export))
    else:
        for sid, title, _s, mc in sorted(gone, key=lambda x: -(x[3] or 0))[:20]:
            print('  %4d条  %s' % (mc or 0, (title or '(无标题)')[:60]))
        print('\n加 --export <目录> 可导成可读 md。')
    return 0


if __name__ == '__main__':
    sys.exit(main())
