---
name: local-vision-ocr
description: "Use when 识别图片里的字（证件/截图）。Hermes 现役直接用 vision_analyze；本文件仅作 Ollama 本地视觉的重装部署手册（本机 Ollama 2026-10-29 已移除）。"
whenToUse: "要用 Ollama 本地视觉模型重装部署做图片文字识别时用。"
domain: productivity
---

> 本技能只管 Ollama 本地视觉的重装部署手册（现役已移除）；现役识别图片文字见 `deepseek-vision-ocr`。

# 本地视觉模型 OCR（ollama qwen2.5vl）

> ⚠️ **状态（2026-10-29 老板令）**：本机 Ollama **已彻底移除**——程序从未安装/已不存在，`~/.ollama`、`%APPDATA%\ollama app.exe`（WebView 数据 132MB）、模型目录 `D:\model` 全部删除，`config.yaml` 的 `providers.ollama` 与 `model.ollama_num_ctx` 已摘除。
> 本文档**仅作重装时的部署手册**：照做前必须先重装 Ollama 并重新拉模型，不要再假设本机已有 ollama 服务、本地模型或 `D:\model`。

## 触发
- 需要识别图片中的文字：证件（营业执照/身份证）、截图、照片里的字
- vision_analyze 报 400 no channel / 当前模型不支持图像（deepseek 系无视觉）
- 证件隐私敏感，不想上传云端

## 环境（❌ 已废止：2026-08-30 当时状态，现全部不存在）
- ~~ollama 0.33.1 已装~~（已删）：C:\Users\$USER\AppData\Local\Programs\Ollama\ollama
- ~~视觉模型 **qwen2.5vl:7b**（6GB）已下载，存放位置 **D:\model\**~~（模型目录已删）
- ~~用户级环境变量 OLLAMA_MODELS=D:\model~~（已无此变量）
- GPU：RTX 4060 Laptop 8G，CUDA 加速可用

## 坑（先读，全是实测踩过的）
0. ⚠️ **先验 /api/tags 再 OCR（2026-09-02 实测）**：`/api/tags` 返回空模型列表 = 运行中的服务指向了错误的模型目录（默认 ~/.ollama/models 而非 D:\model），模型文件明明在 D:\model 却调用报错。启动 serve 后必须先 `GET /api/tags` 确认 `qwen2.5vl:7b` 可见，再发起识别
1. ⚠️ **OLLAMA_MODELS 设了对已运行的 ollama 服务不生效**——服务启动时读一次变量，之后改环境变量不会热加载。图片仍会被下到 C:\Users\<user>\.ollama\models。正确流程：
   - 停 ollama：`powershell Stop-Process -Name 'ollama','ollama app' -Force`（⚠️ 2026-09-02 实测：只杀 11434 端口那个进程，会有托盘/守护进程自动拉起新实例继续占端口——要连 "ollama app" 托盘一起杀，`Get-Process -Name *ollama*` 全停；一条 Stop-Process -Name 'ollama' 不够）
   - 迁移：`mkdir -p D:/model && cp -r ~/.ollama/models/manifests D:/model/ && cp -r ~/.ollama/models/blobs D:/model/`
   - 带变量重启 serve：`OLLAMA_MODELS="D:\\model" ollama serve`（后台，listen 成功后再验 /api/tags）
   - 验证：`curl http://127.0.0.1:11434/api/version` + `/api/tags` 看到 qwen2.5vl:7b
2. 下载中断会留 `*-partial` 文件；重新 pull 自动续传
3. 画面过曝/反光导致识别不全 → 先增强再识别（见下）
4. ⚠️ **数字类关键字段（税号/账号/编号）识别结果必须跑两遍比对一致再用**（2026-09-02 开票信息场景）：一次整图 + 一次增强图，两次输出一致才写入文档，防止 OCR 看错数
5. ⚠️ PDF 无文本层（营业执照/开票信息扫描件）→ pymupdf `get_pixmap(dpi=200)` 先转 PNG 再走本 OCR 流程

## 识别流程
```python
import base64, json, urllib.request
with open(img, 'rb') as f:
    b64 = base64.b64encode(f.read()).decode()
payload = {"model": "qwen2.5vl:7b",
           "messages": [{"role": "user", "content": prompt, "images": [b64]}],
           "options": {"temperature": 0}}
req = urllib.request.Request("http://127.0.0.1:11434/api/chat",
    data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
# 流式响应，逐行取 d["message"]["content"] 拼接
```
prompt 要明确："请逐字读出所有文字字段，图片上没有的写'无'。"

## 质量增强技巧（重要）
- 整图识别只出前几字段 → 图可能过曝/反光：PIL 先增强（autocontrast cutoff=2 + 锐化 1.8 + 高光压缩 point 函数），存 PNG 再识别
- 仍不全 → 分区裁剪（上/中/下 1/3 段）放大 2x 分别识别，合并字段——证件 OCR 的终极手段
- 身份证/正常光图只需轻微对比+锐化，别过度增强

## 其他备注
- 文档/PDF 提取（pymupdf/marker-pdf）：见 ocr-and-documents 技能；本技能专管"图片里的字"
- 工程盖章场景（红章抠图）：见 stamp-extraction 技能
