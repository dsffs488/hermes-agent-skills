# RTX 4060 Laptop 8GB 本地大模型实测（2026-08-09）

硬件：RTX 4060 Laptop 8GB（WDDM，CUDA 13.3）+ i7-13700H + 16GB 内存，Windows 11，git-bash。

## 推理速度
| 模型 | 上下文 | 状态 | prefill | 生成 |
|---|---|---|---|---|
| qwen3:8b Q4_K_M (5.0GB) | 小 prompt | 全 GPU | - | 40-43 t/s |
| qwen3:8b | 15K ctx（num_ctx 16384） | 全 GPU | 1338 t/s | 12 t/s |
| qwen3:8b | 15K ctx（num_ctx 32768） | offload | - | 4.7 t/s（211ms/token） |
| qwen3:8b | Hermes 14.6K ctx | 全 GPU | 1375 t/s | 12.3 t/s |

结论：8GB 卡 + 8B Q4 = 全 GPU 上限 num_ctx ~16384（权重 5GB + KV 2.6GB ≈ 7.6GB，日志显示 vram 5.9GiB 加载）。num_ctx 32768 时 KV 5.2GB 超显存 → offload → 速度跌 60%。

## KV cache 估算
qwen3-8b：~160KB/token（f16）→ 16K=2.6GB，32K=5.2GB。公式：2 × kv_heads × head_dim × layers × 2B。

## 下载速度（多线程分段，seg_download.py）
| 源 | 单连接 | 64 线程 test | 实际 full |
|---|---|---|---|
> ⚠️ **状态（2026-10-29 老板令）**：本机 Ollama 与其模型库 `D:\model` 已全部删除，本文档仅作**重装参考**，下列路径/环境变量现均不存在。

| GitHub release-assets（OllamaSetup.exe 1.56GB） | 25KB/s | 1.16MB/s | 1.27MB/s（1172s） |
| hf-mirror.com（qwen3-8b Q4_K_M 5GB） | 0.9MB/s | 3.78MB/s | 8.85MB/s（542s） |

## 模型源地址
- Qwen3-8B GGUF: `hf-mirror.com/Qwen/Qwen3-8B-GGUF/resolve/main/Qwen3-8B-Q4_K_M.gguf`（5.0GB 单文件）
- Qwen2.5-7B GGUF: `hf-mirror.com/Qwen/Qwen2.5-7B-Instruct-GGUF/resolve/main/qwen2.5-7b-instruct-q4_k_m-00001-of-00002.gguf` + `-00002-of-00002`（各 ~2.4GB，需 cat 合并）
- Ollama 安装包 v0.32.6: `ollama.com/download/OllamaSetup.exe`（302 → release-assets.githubusercontent.com）
- 查仓库文件：`curl -s "https://hf-mirror.com/api/models/<repo>" | python -c "import sys,json; [print(f['rfilename']) for f in json.load(sys.stdin)['siblings']]"`

## 环境布局（本机）
- Ollama 安装：`%LOCALAPPDATA%\Programs\Ollama\ollama.exe`（winget 安装，PATH 可能未刷新）
- 模型库：`D:\model`（OLLAMA_MODELS 环境变量，setx 用户级永久）
- 导入产物：D:\model\blobs + D:\model\manifests
- Hermes profile：bendi-agent（custom provider → http://localhost:11434/v1）

## 推理请求注意
- curl -d '中文' 在 git-bash 走 GBK 乱码 → 用 Python httpx 发请求
- think:false 参数：/api/generate 和 /v1/chat/completions 都支持（qwen3 关思考）；直调有效，经 Hermes 仍外泄
