# -*- coding: utf-8 -*-
"""dashscope_gen.py — 通义万相 图片/视频生成 CLI（DashScope 异步 API）

需要环境变量 DASHSCOPE_API_KEY。
  py dashscope_gen.py image "雨夜街道" --model wan2.7-image-pro --size 1024*1280 --out out.png
  py dashscope_gen.py video "镜头推进" --model wan2.7 --duration 5 --out out.mp4
  py dashscope_gen.py image "test" --dry-run     # 只打印请求，不调用
"""
import argparse
import json
import os
import sys
import time
import urllib.request

API = "https://dashscope.aliyuncs.com/api/v1"
ENDPOINTS = {
    "image": "/services/aigc/text2image/image-synthesis",
    "video": "/services/aigc/video-generation/video-synthesis",
}


def req(method, url, key, body=None):
    data = json.dumps(body, ensure_ascii=False).encode() if body is not None else None
    headers = {"Authorization": "Bearer " + key, "Content-Type": "application/json"}
    if body is not None:
        headers["X-DashScope-Async"] = "enable"
    r = urllib.request.Request(url, data=data, headers=headers, method=method)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(r, timeout=60) as resp:
        return json.load(resp)


def payload(kind, a):
    if kind == "image":
        return {
            "model": a.model or "wan2.7-image-pro",
            "input": {"prompt": a.prompt},
            "parameters": {"size": a.size, "n": 1},
        }
    return {
        "model": a.model or "wan2.7",
        "input": {"prompt": a.prompt},
        "parameters": {"duration": a.duration, "size": a.size},
    }


def extract(kind, out):
    if kind == "image":
        results = out.get("results") or []
        return results[0].get("url") if results else None
    return out.get("video_url") or (out.get("results") or [{}])[0].get("url")


def main():
    ap = argparse.ArgumentParser(description="DashScope 图片/视频生成")
    ap.add_argument("kind", choices=["image", "video"])
    ap.add_argument("prompt")
    ap.add_argument("--model", default="")
    ap.add_argument("--size", default="1024*1024")
    ap.add_argument("--duration", type=int, default=5)
    ap.add_argument("--out", default="")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    body = payload(a.kind, a)
    url = API + ENDPOINTS[a.kind]
    if a.dry_run:
        print(json.dumps({"url": url, "body": body}, ensure_ascii=False, indent=2))
        return 0
    key = os.environ.get("DASHSCOPE_API_KEY", "").strip()
    if not key:
        print("[dashscope] 未设置 DASHSCOPE_API_KEY", file=sys.stderr)
        return 2
    d = req("POST", url, key, body)
    task = (d.get("output") or {}).get("task_id") or d.get("task_id")
    if not task:
        print("[dashscope] 没拿到 task_id：%s" % json.dumps(d, ensure_ascii=False)[:300], file=sys.stderr)
        return 1
    print("[dashscope] task %s，轮询中…" % task)
    for _ in range(120):
        time.sleep(3)
        s = req("GET", API + "/tasks/" + task, key)
        st = ((s.get("output") or {}).get("task_status") or "").upper()
        if st in ("SUCCEEDED", "SUCCESS"):
            link = extract(a.kind, s.get("output") or {})
            if not link:
                print("[dashscope] 成功但没找到 URL：%s" % json.dumps(s, ensure_ascii=False)[:300], file=sys.stderr)
                return 1
            out = a.out or ("out.png" if a.kind == "image" else "out.mp4")
            urllib.request.urlretrieve(link, out)
            print("[dashscope] 已下载 %s（%d 字节）" % (os.path.abspath(out), os.path.getsize(out)))
            return 0
        if st in ("FAILED", "CANCELED", "UNKNOWN"):
            print("[dashscope] 任务失败：%s" % json.dumps(s, ensure_ascii=False)[:300], file=sys.stderr)
            return 1
    print("[dashscope] 轮询超时", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())