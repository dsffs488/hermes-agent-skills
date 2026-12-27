---
name: deepseek-vision-ocr
description: 识别图片文字用 TokenPlus 多模态（选型查 model-pack）。触发：证件/截图/图片文字提取。
whenToUse: "要用多模态识别证件、截图或图片里的文字时用。"
---

> 本技能只管现役图片文字识别（TokenPlus 多模态/vision_analyze）；Ollama 本地视觉重装部署见 `local-vision-ocr`。

# 图片文字识别（TokenPlus 多模态）

> **模型选型与价格一律查 `model-pack` 技能**（单一真相源，本文件不复制价格表、不写 DSH 时代位子号）。图文提取用 TokenPlus 多模态现行档（见 model-pack §4）；Hermes 内置 `vision_analyze` 优先用（`auxiliary.vision` 网关以运行时 config 为准），需要批量脚本时按 model-pack 取 ID。

识别图片文字（营业执照/资质证书/证件/截图）用 TokenPlus 多模态（**现行档位查 `model-pack` §4，别照抄下文的旧位子①/旧 ID——那是我写这份文档时的当时值**），不走本地 ollama 视觉（慢）。Hermes 内置 `vision_analyze` 优先用（网关以运行时 config 为准）。

## Key 来源
- `TOKENPLUS_API_KEY`（User 环境变量）——**绝不硬编码进脚本/技能**；比 DeepSeek 官方 key 优先，官方直连已弃用（无额度）。

## 调用方式（脚本，与内置 vision 同一通道）
```python
import base64, json, os, urllib.request
API_KEY = os.environ["TOKENPLUS_API_KEY"]
URL = "https://api.tokenplus.cn/v1/chat/completions"

def tp_vision(img_path, prompt="请逐字读出图片中的所有文字..."):
    ext = img_path.rsplit('.',1)[-1].lower()
    mime = 'image/png' if ext=='png' else 'image/jpeg'
    b64 = base64.b64encode(open(img_path,'rb').read()).decode()
    MODEL_ID = os.environ["MODEL_ID"]  # 现行档查 model-pack §4
    payload = {"model": MODEL_ID,
        "messages":[{"role":"user","content":[
            {"type":"text","text":prompt},
            {"type":"image_url","image_url":{"url":f"data:{mime};base64,{b64}"}}]}]}
    req = urllib.request.Request(URL, data=json.dumps(payload).encode(),
        headers={"Content-Type":"application/json","Authorization":f"Bearer {API_KEY}"})
    with urllib.request.urlopen(req, timeout=120) as r:
        d = json.loads(r.read().decode())
    return d.get("choices",[{}])[0].get("message",{}).get("content","")
```

## 场景
- 识别营业执照/资质证书/安全生产许可证/身份证/开户证明/建造师证书 等工程投标文档里的图
- docx 里的图：zipfile 解 `word/media/*` 提取后逐张喂给 vision
- 不确定模型名时查 `curl https://api.tokenplus.cn/v1/models -H "Authorization: Bearer $TOKENPLUS_API_KEY"`
