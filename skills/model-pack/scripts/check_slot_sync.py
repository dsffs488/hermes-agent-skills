"""换档漂移检查：slot_map.json 的 old_ids 若仍出现在 consumers（无历史标记行）→ 非零退出。
改位子后必跑；月度自检也跑。"""
import json, os, re, sys
SK = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
SM = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "references", "slot_map.json"), encoding="utf-8"))
ALLOW = re.compile(r"历史|deprecated|旧|已废|快照|当时|当年|old")
bad = 0
for key, slot in SM["slots"].items():
    for old in slot.get("old_ids", []):
        for c in slot.get("consumers", []):
            entry = {"path": c} if isinstance(c, str) else c
            if entry.get("allow"):
                continue
            p = entry["path"] if re.match(r"^[A-Za-z]:", entry["path"]) else os.path.join(SK, entry["path"])
            if not os.path.exists(p):
                print(f"MISS  {key}: 消费者不存在 → {entry['path']}"); bad += 1; continue
            for i, line in enumerate(open(p, encoding="utf-8", errors="ignore"), 1):
                # 词界：`…-flash` 不得命中 `…-flash-1017`/`…-flash-1214` 这类带后缀的现行 id
                if re.search(re.escape(old) + r"(?!-[\w.])", line) and not ALLOW.search(line):
                    print(f"DRIFT {key}: 「{old}」仍在 {entry["path"]}:{i}: {line.strip()[:110]}"); bad += 1
print("OK 无漂移" if bad == 0 else f"共 {bad} 处需处理")
sys.exit(1 if bad else 0)
