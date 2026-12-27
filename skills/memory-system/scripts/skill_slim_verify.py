# -*- coding: utf-8 -*-
"""skill_slim_verify.py —— 伞技能 / 章程瘦身的「零丢失」机检（四项判据）。

用法:
    python skill_slim_verify.py <原SKILL.md> <技能目录>

示例:
    python skill_slim_verify.py \\
      "$LOCALAPPDATA/hermes/_archive/autocad-bak-20261031/SKILL.md" \\
      "$LOCALAPPDATA/hermes/skills/ondemand/autocad"

四项判据（全绿退 0，任一红退 1）:
  1 missing==0   原文件每个「实质行」都能在新 SKILL.md ∪ references/**/*.md 中检索到
  2 frontmatter  新 SKILL.md 的 YAML 头可解析且含 name/description
  3 行尾一致     SKILL.md 不出现混合行尾（CRLF 与孤 LF 并存）
  4 体积对照     打印 before → after 与降幅百分比

实质行口径: strip 后长度 >= MIN_LEN，且不是空行/标题/分隔线/引用块/代码栅栏/表格分隔行。
比对口径: 双侧空白归一（连续空白压成单空格）后做**子串包含**判定。
  严格整行相等会把「切段时去掉首尾空白」的正常搬运误报成丢失 —— 别改回 equals。

为何必须跑这个: 瘦身的失败形态是静默丢知识 —— 脚本跑通、文件变小、看着像成功，
真到用时才发现某条红线被切走了。missing:0 是「无损」唯一可核的证明。
"""

import re
import sys
from pathlib import Path

MIN_LEN = 12
SKIP_PREFIX = ('#', '---', '===', '```', '>')
PAIR = [('(', ')'), ('（', '）'), ('[', ']'), ('【', '】')]


def norm(s: str) -> str:
    return re.sub(r'\s+', ' ', s).strip()


def is_substantive(line: str) -> bool:
    t = line.strip()
    if len(t) < MIN_LEN:
        return False
    if t.startswith(SKIP_PREFIX):
        return False
    if set(t) <= set('-|: '):          # 表格分隔行 |---|---|
        return False
    # 括号壳子行（仅一对符号包着短内容）也算实质行，不排除
    return True


def read_lines(p: Path):
    raw = p.read_bytes()
    text = raw.decode('utf-8', errors='replace')
    return raw, text.replace('\r\n', '\n').split('\n')


def collect_corpus(skill_dir: Path):
    files = []
    sk = skill_dir / 'SKILL.md'
    if sk.exists():
        files.append(sk)
    ref = skill_dir / 'references'
    if ref.is_dir():
        files.extend(sorted(ref.rglob('*.md')))
    chunks = []
    for f in files:
        _, lines = read_lines(f)
        chunks.append(norm(' '.join(lines)))
    return files, '\n'.join(chunks)


def check_frontmatter(p: Path):
    if not p.exists():
        return False, 'no SKILL.md in target dir'
    txt = p.read_bytes().decode('utf-8', errors='replace')
    if not txt.startswith('---'):
        return False, 'file does not start with ---'
    idx = txt.find('\n---', 3)
    if idx < 0:
        return False, 'frontmatter not closed'
    head = txt[3:idx]
    try:
        import yaml
        d = yaml.safe_load(head) or {}
    except Exception as e:                      # noqa: BLE001
        return False, 'yaml parse error: %s' % e
    missing = [k for k in ('name', 'description') if not d.get(k)]
    if missing:
        return False, 'missing key(s): %s' % ', '.join(missing)
    return True, 'ok (name=%s)' % d.get('name')


def check_eol(p: Path):
    if not p.exists():
        return False, 'no SKILL.md'
    raw = p.read_bytes()
    crlf = raw.count(b'\r\n')
    lone_lf = raw.count(b'\n') - crlf
    if crlf and lone_lf:
        return False, 'MIXED: CRLF=%d, lone LF=%d → 跑 hermes-ops/scripts/normalize_crlf.py' % (crlf, lone_lf)
    return True, 'CRLF=%d, lone LF=%d' % (crlf, lone_lf)


def main():
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    orig = Path(sys.argv[1])
    sdir = Path(sys.argv[2])
    if not orig.is_file():
        print('[FATAL] 原文件不存在: %s' % orig)
        return 2
    if not sdir.is_dir():
        print('[FATAL] 技能目录不存在: %s' % sdir)
        return 2

    orig_raw, orig_lines = read_lines(orig)
    files, haystack = collect_corpus(sdir)

    substantive = [(i + 1, ln) for i, ln in enumerate(orig_lines) if is_substantive(ln)]
    missing = [(n, ln) for n, ln in substantive if norm(ln) not in haystack]

    new_sk = sdir / 'SKILL.md'
    new_size = new_sk.stat().st_size if new_sk.exists() else 0
    ratio = (1 - new_size / len(orig_raw)) * 100 if orig_raw else 0.0

    print('原文件      : %s (%d B, %d 行)' % (orig, len(orig_raw), len(orig_lines)))
    print('新 SKILL.md : %s (%d B)' % (new_sk, new_size))
    print('references  : %d 份 md' % max(0, len(files) - 1))
    print('体积        : %d → %d B  (降 %.1f%%)' % (len(orig_raw), new_size, ratio))
    print('实质行      : %d' % len(substantive))
    print('')

    ok = True
    if missing:
        ok = False
        print('[FAIL] missing: %d —— 以下原文实质行在新文件中找不到:' % len(missing))
        for n, ln in missing[:25]:
            print('   L%-5d %s' % (n, ln.strip()[:120]))
        if len(missing) > 25:
            print('   ... 另有 %d 行未列出' % (len(missing) - 25))
    else:
        print('[ OK ] missing: 0 —— 零知识丢失')

    for label, fn in (('frontmatter', lambda: check_frontmatter(new_sk)),
                      ('行尾', lambda: check_eol(new_sk))):
        passed, detail = fn()
        ok = ok and passed
        print('[%s] %-11s %s' % (' OK ' if passed else 'FAIL', label, detail))

    print('')
    print('结论: %s' % ('全部通过，可交付' if ok else '有红项，禁止交付'))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
