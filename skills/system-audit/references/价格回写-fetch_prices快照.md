# 价格回写-fetch_prices快照（自 SKILL.md 下沉，2026-12-19）

## 价格回写（fetch_prices 只出快照，不写 prices.json）

```python
import json
from pathlib import Path
pj = Path(r"$SKILLS\model-pack\prices.json")
snap = Path(r"$WORKSPACE\_tmp\模型价格\price_snapshot_最新日期.json")
d = json.loads(pj.read_text(encoding="utf-8"))
s = json.loads(snap.read_text(encoding="utf-8"))["models"]
for name, v in d["models"].items():
    p = s.get(name, {}).get("price")
    if not p: continue
    v.update({"in": p["in_actual"], "out": p["out_actual"], "cache": p.get("cache"),
              "base_in": p["in_base"], "base_out": p["out_base"],
              "discount": p.get("discount") or v.get("discount")})
d["updated"] = "今天日期"
pj.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
```

**改完必须重算档位倍率**（`decision-and-budget.md`）——因为平台在 1.0/4.0 与 2.0/8.0 之间反复切原价，强档相对便宜/贵会翻转，策略跟着变。
