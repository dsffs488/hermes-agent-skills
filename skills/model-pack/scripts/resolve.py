"""取模型包位子的现行模型 ID/平台/价格——技能脚本一律经此解析，禁止硬编码（model-pack §4 接口）。
用法:
  python resolve.py 2_text_default                 # 打印 default 模型 ID
  python resolve.py 3_image_gen --tier quality     # default|cheap|quality|trial_agentic|fallback|zero_cost
  python resolve.py 2_text_default --json          # 整个位子 JSON
"""
import json, os, sys, argparse
HERE = os.path.dirname(os.path.abspath(__file__))
SM = json.load(open(os.path.join(HERE, "..", "references", "slot_map.json"), encoding="utf-8"))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("slot", help="位子键，如 2_text_default / ② 文本默认（支持数字前缀）")
    ap.add_argument("--tier", default="default")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    key = a.slot
    slots = SM["slots"]
    if key not in slots:
        num = "".join(ch for ch in key if ch.isdigit())
        if num:
            for k in slots:
                if k.split("_", 1)[0] == num:
                    key = k; break
    if key not in slots:
        print("未知位子: %s\n可选: %s" % (a.slot, ", ".join(slots)), file=sys.stderr); sys.exit(2)
    s = slots[key]
    if a.json:
        print(json.dumps(s, ensure_ascii=False, indent=1)); return
    t = s.get(a.tier)
    if isinstance(t, list): t = t[0]
    if not t: print("位子 %s 无 tier=%s" % (key, a.tier), file=sys.stderr); sys.exit(2)
    print(t["id"])

if __name__ == "__main__":
    main()
