"""Generic English-serialization chapter QC (GM independent machine-check).
Usage: python chapter_qc.py <src_dir> --banned "term1,term2,..." [--bands chNN=min:max,...] [--notes <author_notes.json>] [--caps-artifact]
Rules encoded: glob chNN_*.md (never trust reported slugs); word-boundary banned scan with
context dumps (bare-substring hits are judged, not auto-failed); ALL-CAPS artifact lines
matched generically, never enumerated header words; CJK/em-en dash counters; full-volume CV.
Exit 0 always; human/GM reads the compact report.
"""
import io, os, re, sys, json, statistics, glob, argparse

ap = argparse.ArgumentParser()
ap.add_argument("src_dir")
ap.add_argument("--banned", default="")
ap.add_argument("--bands", default="")          # "ch10=2006:2554,ch11=..." optional
ap.add_argument("--notes", default="")           # author_notes.json path, checks keys ch1..N
ap.add_argument("--caps-artifact", action="store_true")
a = ap.parse_args()

banned = [b.strip().lower() for b in a.banned.split(",") if b.strip()]
bands = {}
for item in a.bands.split(","):
    if "=" in item:
        k, v = item.split("="); lo, hi = v.split(":"); bands[k] = (int(lo), int(hi))

files = sorted(glob.glob(os.path.join(a.src_dir, "ch*_en.md")))
if not files:
    files = sorted(glob.glob(os.path.join(a.src_dir, "ch*.md")))
wcs = []
for p in files:
    key = re.match(r"(ch\d+)", os.path.basename(p)).group(1)  # 10-16 fix: was (ch\d\d) -> ch130 collapsed to ch13, --bands silently missed
    t = io.open(p, encoding="utf-8").read(); low = t.lower()
    wc = len(re.findall(r"[A-Za-z']+", t)); wcs.append((key, wc))
    cjk = len(re.findall(r"[\u4e00-\u9fff]", t))
    dash = t.count("\u2014") + t.count("\u2013")
    html = len(re.findall(r"<[/a-zA-Z][^>]*>", t))
    bq = len([l for l in t.splitlines() if l.strip().startswith(">")])
    hits = []
    for b in banned:
        for m in re.finditer(r"\b" + re.escape(b) + r"\b", low):
            hits.append((b, t[max(0, m.start()-60):m.start()+65].replace("\n", " ")))
    flags = []
    if key in bands and not (bands[key][0] <= wc <= bands[key][1]):
        flags.append("OUT-OF-BAND %d not in %s" % (wc, bands[key]))
    if cjk: flags.append("CJK=%d" % cjk)
    if dash: flags.append("DASH=%d" % dash)
    if html: flags.append("HTML=%d" % html)
    if bq: flags.append("BLOCKQUOTE=%d" % bq)
    capsn = 0
    if a.caps_artifact:
        capsn = len([l for l in t.splitlines()
                     if re.match(r"^[A-Z][A-Z0-9 :,()./\-]{8,}$", l.strip())])
        if capsn == 0: flags.append("NO-CAPS-ARTIFACT")
    status = "PASS" if not flags else "CHECK: " + "; ".join(flags)
    print("%s wc=%d %s" % (key, wc, status))
    for b, ctx in hits:
        print("   HIT[%s] ...%s...  <- read context before failing" % (b, ctx))
    print("   hook: %s" % t.strip()[-120:].replace("\n", " "))

if len(wcs) >= 5:
    vals = [w for _, w in wcs]
    m, sd = statistics.mean(vals), statistics.pstdev(vals)
    print("VOL: n=%d mean=%.0f CV=%.4f (target>=0.25)" % (len(vals), m, sd / m))

if a.notes and os.path.exists(a.notes):
    an = json.load(io.open(a.notes, encoding="utf-8"))
    need = [k for k, _ in wcs]
    missing = [k for k in need if k not in an or not str(an[k]).strip()]
    dirty = [k for k in an if re.search(r"[\u4e00-\u9fff\u2014\u2013]", str(an[k]))]
    print("NOTES: have=%s missing=%s cjk/dash=%s" % (len(an), missing or "NONE", dirty or "NONE"))
