# -*- coding: utf-8 -*-
"""为短故事批量生成 微头条 子文件夹：微头条文案.txt（3条钩子式）+ 片段1/2/3.jpg（手机截图样式）。
输出：短故事/<作品目录>/微头条/（片段图取正文开头钩子/转折点/金句结尾三段）。
2026-09-01 实测：5 篇一次跑完；浅灰白底+状态栏+正文自动换行，无文字贴边/裁切。

用法：把 PLAN 里的作品目录名与三段文本+文案改成当前批次，然后 python gen_weitt5.py
文案风格：①钩子开场（悬念句）②转折/冲突展开 ③金句/结尾 + #题材 标签。
"""
import os, sys
from PIL import Image, ImageDraw, ImageFont

sys.stdout.reconfigure(encoding="utf-8")
BASE = r"$WORK_DIR\小说\短故事"
FONT = "C:/Windows/Fonts/simhei.ttf"

# 作品目录名 -> (片段1文本, 片段2文本, 片段3文本, [3条文案])
PLAN = {
    # "12-重生打脸（超短）-番茄": ("段1", "段2", "段3", ["文案1", "文案2", "文案3"]),
}


def text_w(d, s, f):
    bb = d.textbbox((0, 0), s, font=f)
    return bb[2] - bb[0], bb[3] - bb[1]


def make_pic(text, out, W=540):
    f = ImageFont.truetype(FONT, 20)
    lines = []
    probe = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    for raw in text.split("\n"):
        if not raw:
            lines.append(""); continue
        while raw:
            w, _ = text_w(probe, raw, f)
            if w <= W - 80:
                lines.append(raw); break
            lo, hi = 1, len(raw)
            while lo < hi:
                mid = (lo + hi + 1) // 2
                ww, _ = text_w(probe, raw[:mid], f)
                if ww <= W - 80: lo = mid
                else: hi = mid - 1
            lines.append(raw[:lo]); raw = raw[lo:]
    line_h = 34
    pad_top, pad_bottom = 36, 40
    H = pad_top + pad_bottom + len(lines) * line_h + 30
    img = Image.new("RGB", (W, H), (243, 244, 246))
    d = ImageDraw.Draw(img)
    f_time = ImageFont.truetype(FONT, 16)
    d.text((24, 12), "09:41", font=f_time, fill=(90, 90, 90))
    d.text((W - 60, 12), "●○○", font=f_time, fill=(90, 90, 90))
    y = pad_top
    for ln in lines:
        d.text((40, y), ln, font=f, fill=(45, 45, 45))
        y += line_h
    d.ellipse((W//2 - 9, H - 22, W//2 - 3, H - 16), fill=(180, 180, 180))
    d.ellipse((W//2 - 3, H - 22, W//2 + 3, H - 16), fill=(180, 180, 180))
    d.ellipse((W//2 + 3, H - 22, W//2 + 9, H - 16), fill=(180, 180, 180))
    img.save(out, quality=92)
    print("OK", out)


def write_txt(dir_, title, lines):
    s = f"《{title}》微头条文案\n\n"
    for i, ln in enumerate(lines, 1):
        s += f"{'①②③'[i-1]} {ln}\n"
    s += "\n配图：片段1/2/3 任选\n"
    p = os.path.join(dir_, "微头条文案.txt")
    open(p, "w", encoding="utf-8").write(s)
    print("OK", p)


for dirname, (s1, s2, s3, texts) in PLAN.items():
    outdir = os.path.join(BASE, dirname, "微头条")
    os.makedirs(outdir, exist_ok=True)
    make_pic(s1, os.path.join(outdir, "片段1.jpg"))
    make_pic(s2, os.path.join(outdir, "片段2.jpg"))
    make_pic(s3, os.path.join(outdir, "片段3.jpg"))
    write_txt(outdir, dirname, texts)

print("全部完成")
