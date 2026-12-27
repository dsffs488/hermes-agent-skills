# -*- coding: utf-8 -*-
"""知识库双树一致性扫描：vault(Obsidian知识库) ↔ 镜像根(D:\\文件\\知识库)。

查三类（md2docx 只镜像 md，其余文件是手工副本，会静默漂移）：
  1) 每个 vault md 在镜像根的 .docx 是否存在；docx 比 md 旧 ⇒ md2docx 没跑
  2) vault 内非 md 文件在镜像根的同名副本 md5 是否一致（xlsx/txt 等）
  3) vault 内残留锁文件 ~lock.*# / .~lock.*#（LibreOffice 异常退出遗留）

用法：python kb_dual_tree_check.py [vault] [镜像根]
退出码：0=全绿；1=有缺失/漂移（可当门用）
"""
import sys, hashlib
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

VAULT = Path(sys.argv[1] if len(sys.argv) > 1 else r"$VAULT\Obsidian知识库")
MIRROR = Path(sys.argv[2] if len(sys.argv) > 2 else r"$VAULT")
SKIP_DIRS = {".obsidian", ".smart-env", "备份", ".docx-backup"}
# md2docx.py 故意不转的 md（保持两边口径一致，否则每次都误报「缺 docx」）
SKIP_MD_NAMES = {"🏠 化吾为王.md", "🏗️ 体系缺陷审计.md"}


def md5(p, chunk=1 << 16):
    h = hashlib.md5()
    with open(p, "rb") as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


# md2docx.py main() 里明确不镜像的文件/路径——检查口径必须与之一致，否则永远假报「缺 docx」
SKIP_MD_NAMES = {"🏠 化吾为王.md", "🏗️ 体系缺陷审计.md"}


def skipped(p):
    return any(part in SKIP_DIRS for part in p.parts)


missing_docx, stale_docx, drifted, ok, locks = [], [], [], 0, []

for p in sorted(VAULT.rglob("*")):
    if not p.is_file() or skipped(p):
        continue
    rel = p.relative_to(VAULT)
    if rel.name in SKIP_MD_NAMES or "inbox" in str(rel):
        continue
    if rel.name.startswith("~") or ".~lock" in rel.name:
        locks.append((rel, p))
        continue
    if p.suffix.lower() == ".md":
        if rel.name in SKIP_MD_NAMES or "inbox" in rel.parts:
            continue
        docx = MIRROR / rel.with_suffix(".docx")
        if not docx.exists():
            missing_docx.append(rel)
        elif docx.stat().st_mtime + 1 < p.stat().st_mtime:
            stale_docx.append((rel, (p.stat().st_mtime - docx.stat().st_mtime) / 86400))
        else:
            ok += 1
    else:
        twin = MIRROR / rel
        if not twin.exists():
            drifted.append((rel, "镜像根缺该副本"))
        elif md5(p) != md5(twin):
            drifted.append((rel, "两份 md5 不同（会静默漂移）"))
        else:
            ok += 1

print(f"vault={VAULT}")
print(f"镜像根={MIRROR}\n")
print(f"一致/已同步 {ok} 项")
print(f"md 缺 docx  {len(missing_docx)}")
print(f"docx 旧于 md {len(stale_docx)}")
print(f"非 md 副本漂移 {len(drifted)}")
print(f"残留锁 {len(locks)}\n")
for rel in missing_docx:
    print(f"  [缺docx] {rel}")
for rel, d in sorted(stale_docx, key=lambda x: -x[1]):
    print(f"  [docx落后 {d:.1f}d] {rel}")
for rel, why in drifted:
    print(f"  [漂移] {rel} — {why}")
for rel, p in locks:
    try:
        with open(p, "rb") as f:
            f.read(8)
        print(f"  [残留锁·可删] {rel}")
    except Exception as e:
        print(f"  [锁·可能真占用] {rel} ({e})")

sys.exit(1 if (missing_docx or stale_docx or drifted) else 0)
