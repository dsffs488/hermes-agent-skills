# SiliconFlow 生图 API（Qwen-Image）实测配方

> 2026-08-31 小说推广视频实战。内置 image_generate（dashscope/wan2.7）401 时用硅基生图。

## 调用（无 SDK，纯 urllib）
```python
import json, urllib.request, time
key = "<SILICONFLOW_API_KEY>"
def gen(prompt, out_path, size="768x1344"):
    body = {
        "model": "Qwen/Qwen-Image",
        "prompt": prompt,
        "image_size": size,
        "batch_size": 1,
        "num_inference_steps": 20,
        "guidance_scale": 3.0,
    }
    req = urllib.request.Request(
        "https://api.siliconflow.cn/v1/images/generations",
        data=json.dumps(body).encode("utf-8"),
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=180) as r:
        resp = json.loads(r.read().decode("utf-8"))
    url = resp["images"][0]["url"]  # 临时 URL，立即下载
    with urllib.request.urlopen(url, timeout=120) as ir:
        data = ir.read()
    with open(out_path, "wb") as f:
        f.write(data)
```

## 尺寸映射
- 竖版 9:16（抖音/小说封面）：`768x1344`
- 方形 1:1：`1024x1024`（默认）
- 横版 16:9：`1344x768`

## 关键坑
- 返回 url 是 s3 **临时 URL**——到手就 download，别存着过后再下
- 同步返回约 26s/张；批量循环加 time.sleep(1) 防限流
- prompt 英文更稳，末尾加 "No text, no watermark" 防生成干扰文字
- 后端不是精确 1080x1920 时，用 PIL cover 裁剪铺满
- key：付费档 `SILICONFLOW_API_KEY`（Qwen-Image）；免费档 `SILICONFLOW_FREE_KEY`（Kwai-Kolors）
