# -*- coding: utf-8 -*-
"""升级后验证：三样是否协同（本体 / 记忆 / 技能）"""
import os, subprocess, sys, sqlite3, glob, re
sys.stdout.reconfigure(encoding='utf-8')

ok = fail = 0
def chk(name, cond, detail=""):
    global ok, fail
    mark = "✓" if cond else "✗"
    print(f"  {mark} {name}" + (f" — {detail}" if detail else ""))
    if cond: ok += 1
    else: fail += 1

D = r"$HERMES_DATA"

print("=" * 56)
print("一、本体")
print("=" * 56)
try:
    r = subprocess.run(["hermes", "--version"], capture_output=True, text=True,
                       encoding="utf-8", errors="ignore", timeout=60)
    ver = (r.stdout or "").strip().split("\n")[0]
    chk("hermes --version", "v1." in ver or "v0.24" in ver, ver[:100])
except Exception as e:
    chk("hermes --version", False, str(e))

# 网关端口：本体 v1.0.x 多路复用后，主 gateway 听 9902，12 个 profile 依序 9902-9913。
# 旧判据只查 9901（不存在），每次升级都假失败；改为扫 9902-9913 取第一个 200。
try:
    import urllib.request
    hit = None
    for port in range(9902, 9914):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=3) as resp:
                if resp.status == 200:
                    hit = port
                    break
        except Exception:
            continue
    chk("gateway 健康端口", hit is not None,
        f"9902-9913 首个 200: {hit}" if hit else "9902-9913 全不可达")
except Exception as e:
    chk("gateway 健康端口", False, str(e)[:80])

print()
print("=" * 56)
print("二、记忆")
print("=" * 56)
# 判据是「存在且非空，且不超上限」——旧的是「必须超过某字数」，SOUL 瘦身后永远过不了。
# SOUL/USER/MEMORY 上限以 config.yaml 的 memory_char_limit=6000 / user_char_limit=1750 为准。
LIMITS = {"MEMORY.md": 6000, "USER.md": 1750, "SOUL.md": 6000}
for f, lo in [("MEMORY.md", 3000), ("USER.md", 800), ("SOUL.md", 3000)]:
    p = os.path.join(D, f) if f == "SOUL.md" else os.path.join(D, "memories", f)
    if os.path.exists(p):
        n = len(open(p, encoding="utf-8", errors="ignore").read())
        cap = LIMITS.get(f, 6000)
        chk(f, 0 < n <= cap, f"{n}/{cap} 字符" + ("" if 0 < n <= cap else " 超限或为空"))
    else:
        chk(f, False, "文件不存在")

p = os.path.join(D, "memories", "MEMORY.md")
if os.path.exists(p):
    t = open(p, encoding="utf-8", errors="ignore").read()
    chk("L0 无 patch 残留", t.count("。。") == 0 and t.count("。：") == 0,
        f"共现 {t.count('。。')}/{t.count('。：')}")

db = r"$WORKSPACE\_数据\记忆库.db"
try:
    c = sqlite3.connect(db)
    n = c.execute("select count(*) from fact").fetchone()[0]
    c.close()
    chk("记忆库 fact 条数", n > 900, f"{n} 条")
except Exception as e:
    chk("记忆库 fact 条数", False, str(e)[:80])

print()
print("=" * 56)
print("三、技能")
print("=" * 56)
skills = glob.glob(r"$SKILLS\**\SKILL.md", recursive=True)
skills = [s for s in skills if "_备份" not in s and "_归档" not in s]
top = set()
for s in skills:
    rel = os.path.relpath(s, r"$SKILLS")
    top.add(rel.split(os.sep)[0])
chk("SKILL.md 总数", len(skills) >= 120, f"{len(skills)} 个")
chk("顶层入口", len(top) >= 25, f"{len(top)} 个")

pys = glob.glob(r"$SKILLS\**\*.py", recursive=True)
bad = 0
for p in pys:
    if "_备份" in p or "_归档" in p: continue
    try:
        compile(open(p, encoding="utf-8", errors="ignore").read(), p, "exec")
    except Exception:
        bad += 1
chk("技能 py 编译", bad == 0, f"{len(pys)} 个脚本，失败 {bad}")

print()
print("=" * 56)
print("四、junction（升级最容易坏的地方）")
print("=" * 56)
# 修正：junction 的 reparse 位在 $SKILLS 这一侧（名字链接），不在 data\skills 里。
# 旧判据 lstat(data\skills) 查 reparse 必然为 False，每次升级都假失败。
# 真判据：$AGENT_HOME\<名字> 是 reparse point，且 realpath 指向 data\<目录>。
import stat
for name, want in [("memories", r"$HERMES_DATA\memories"),
                   ("skills", r"$HERMES_DATA\skills")]:
    p = r"$HERMES_DATA/memories" if name == "memories" else r"$SKILLS"
    try:
        st = os.lstat(p)
        is_reparse = bool(st.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT)
        real = os.path.realpath(p)
        chk(f"{os.path.basename(p)} 是指向 {name} 的 junction",
            is_reparse and real.lower() == want.lower(),
            f"→ {real}" + ("" if is_reparse else " (非 reparse)"))
    except Exception as e:
        chk(f"{name} 仍是 junction", False, str(e)[:80])

print()
print("=" * 56)
print(f"结果：{ok} 通过 / {fail} 失败")
print("=" * 56)
sys.exit(0 if fail == 0 else 1)
