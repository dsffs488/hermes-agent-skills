---
user-invocable: true
name: local-llm-deployment
description: "部署本地大模型（Ollama+GGUF）：显存匹配、国内网络下载、模型导入、接入Hermes profile。"
whenToUse: "要用 Ollama 本地部署 GGUF 大模型、匹配显存并接入 Hermes 时用。"
category: operations
tags: [ollama, local-llm, gguf, hf-mirror, download, bendi-agent, qwen]
---

> ⛔ 历史参考：`D:\Hermes` 已于 11-14 删除，勿照跑。

# Local LLM Deployment（本地大模型部署）

> ⚠️ **状态（2026-10-29 老板令）**：本机 Ollama **已彻底移除**——程序从未安装/已不存在，`~/.ollama`、`%APPDATA%\ollama app.exe`（WebView 数据 132MB）、模型目录 `D:\model` 全部删除，`config.yaml` 的 `providers.ollama` 与 `model.ollama_num_ctx` 已摘除。
> 本文档**仅作重装时的部署手册**：照做前必须先重装 Ollama 并重新拉模型，不要再假设本机已有 ollama 服务、本地模型或 `D:\model`。

在 Windows 上部署本地大模型：选模型 → 下载（国内网络）→ 装 Ollama → 导入 → 接 Hermes。

## Trigger

- 用户要部署/安装本地大模型、本地 Ollama、离线模型
- 下载 GitHub Release / HuggingFace 模型在国内太慢
- 要把本地模型接入 Hermes（如 bendi-agent profile）

## 1. 硬件检测 → 模型规模匹配

```bash
nvidia-smi | grep -E "NVIDIA|MiB"     # 显卡型号 + 显存
grep MemTotal /proc/meminfo           # 内存
```

| 显存 | 推荐模型规模（Q4_K_M 量化） |
|---|---|
| 6-8GB | 7B-8B：qwen2.5:7b（4.4GB，无思考，agent 干活首选）或 qwen3:8b（5GB，更强但带思考，全 GPU 上下文极限 ~16K） |
| 12-16GB | 14B（qwen2.5:14b）或 8B 高精度 |
| 24GB+ | 32B（qwen2.5:32b）或 70B 部分 offload |

中文场景首选 Qwen 系列。8GB 显存跑 32B Q4 会大量 offload 到内存，3-8 tok/s，不推荐。8GB 卡全 GPU 上下文预算：权重 5GB + KV 2.6GB ≈ 16K（见 Pitfalls num_ctx 条目）。

## 2. 下载（国内网络关键步骤）

**症状**：GitHub release-assets 和 ollama.com 直连被限速 25KB/s~1MB/s，ghproxy 类镜像大多已失效，清华/中科大/华为/腾讯的 github-release 镜像无 ollama（404 或 SPA 兜底页）。

**方案**：Python 多线程分段下载（Range 并发绕过单连接限速），64 线程实测 GitHub 源 1.16MB/s、hf-mirror 源 3.78MB/s。

```bash
# 测速（每线程 1MB，10-20 秒出结果）
python scripts/seg_download.py test 64 "<url>" "out.bin"
# 完整下载（断点续传，中断后重跑同命令续传）
python scripts/seg_download.py full 64 "<url>" "<绝对路径>"
```

已知可用源（2026-08 实测）：
- Ollama 安装包：`https://ollama.com/download/OllamaSetup.exe`（302 到 release-assets.githubusercontent.com，限速 → 用分段脚本）
- 模型 GGUF：`https://hf-mirror.com/<repo>/resolve/main/<file>.gguf`（302 到 us.aws.cdn.hf.co，64 线程 ~3.78MB/s）
- Qwen3-8B: 仓库 `Qwen/Qwen3-8B-GGUF`，文件 `Qwen3-8B-Q4_K_M.gguf`（5GB，单文件）
- Qwen2.5-7B: 仓库 `bartowski/Qwen2.5-7B-Instruct-GGUF`，文件 `Qwen2.5-7B-Instruct-Q4_K_M.gguf`（4.68GB，**单文件**；Qwen 官方仓库同款是双分片，避开）
- 查仓库文件名：`curl -s "https://hf-mirror.com/api/models/<repo>" | python -c "import sys,json; [print(f['rfilename']) for f in json.load(sys.stdin)['siblings']]"`

详细实测数据见 `references/china-download-sources.md`；推理速度/显存/源地址实测见 `references/benchmarks-4060-8gb.md`。

## 3. 安装 Ollama

```bash
# 安装包在 Temp 下（装完即删，勿放模型目录）
"$TEMP/OllamaSetup.exe" /SILENT
ollama --version   # 装完自动注册服务，无需手动启动
```

winget 安装（`winget install --id Ollama.Ollama`）走的是同一个 GitHub 源，国内同样慢。

## 4. 模型存储目录（用户偏好：不占 C 盘）

```bash
mkdir -p /d/model
setx OLLAMA_MODELS "D:\\model"   # 用户级环境变量，永久生效
```
Ollama 的模型库（blobs/manifests）存到 OLLAMA_MODELS 指向的目录。设完需重启 ollama 进程才生效。

## 5. 从 GGUF 导入模型（绕开 registry.ollama.ai）

registry.ollama.ai 在国内慢，直接 `ollama pull` 会卡。改用 hf-mirror 下载 GGUF 后导入：

```bash
# Modelfile 内容（见 templates/Modelfile）：
#   FROM D:\model\qwen3-8b-q4_k_m.gguf
#   PARAMETER num_ctx 16384     # 必须显式设！Ollama 默认 2048；大小见 Pitfalls num_ctx 条目
cd /d/model && printf 'FROM D:\\model\\xxx.gguf\nPARAMETER num_ctx 16384\n' > Modelfile
ollama create qwen3:8b -f Modelfile
# 分片 GGUF（-00001-of-00002 等）**不要 cat 合并**！实测合并后加载报 `missing tensor 'output_norm.weight'`（llama.cpp 分片 tensor 数据跨片交错，简单 cat 数据错位；改 header 的 split.count 只过检查、救不了数据）。直接选**单文件源**：bartowski 仓库 `bartowski/Qwen2.5-7B-Instruct-GGUF` 的 `Qwen2.5-7B-Instruct-Q4_K_M.gguf`（4.68GB 单文件）。Qwen 官方 GGUF 仓库的 q4_k_m/q4_0 都是双分片，避开。
# 改 num_ctx 后重跑 create 同模型名即覆盖（blob 复用，很快）
```

## 6. 验证

```bash
ollama list
ollama run qwen3:8b "你好"        # 交互验证
curl -s http://localhost:11434/api/chat -d '{"model":"qwen3:8b","messages":[{"role":"user","content":"hi"}],"stream":false}'
```

## 7. 接入 Hermes（bendi-agent profile）

命名规则同现有 profile（plan-agent / best-agent 的 X-agent 风格）：

```bash
hermes profile create bendi-agent
```

config.yaml 关键段（完整模板见 `templates/bendi-agent-config.yaml`，2026-08-09 实测可用）：
```yaml
custom_providers:
- base_url: http://localhost:11434/v1
  extra_body:
    think: false            # qwen3 关思考（直调有效，经 Hermes 仍可能外泄）
  key_env: OLLAMA_API_KEY
  model: qwen2.5:7b         # 默认用无思考模型，agent 输出干净
  name: ollama
model:
  api_key_env: OLLAMA_API_KEY
  base_url: http://localhost:11434/v1
  context_length: 65536     # 必须 ≥64K，否则 Hermes 初始化直接报错
  default: qwen2.5:7b
  ollama_num_ctx: 65536     # 骗过 Hermes ≥64K 检查（Ollama /v1 忽略此参数）
  provider: custom:ollama
```
.env 加占位 key（Ollama 本地不校验，但 Hermes 要求 env 存在）：
```bash
echo 'OLLAMA_API_KEY=ollama' >> D:\Hermes\profiles\bendi-agent\.env
```
验证：`hermes -p bendi-agent chat -q "你好" -Q`（首次调用含模型加载 + Hermes 初始化，1-2 分钟属正常）

## Pitfalls

- **段文件落盘位置**：输出为绝对路径（如 `D:\model\x.gguf`）时段文件直接写到输出同目录，不占 C 盘临时空间——符合用户"大文件存 D 盘"偏好；合并完成后段文件自动删除。相对路径才落到 TEMP。
- **段文件命名冲突**：多线程脚本按输出文件名生成段文件前缀；两个下载任务同时跑必须用不同输出名，否则段文件互相覆盖（表现为测速虚高 8000MB/s 或 WinError 32 文件占用）。
- **302 重定向**：httpx 客户端必须 `follow_redirects=True`，否则 HEAD 探测拿到的是 20 字节重定向页（total=20），分段下载全下错内容。github release / hf-mirror 都是 302。
- **探测确认**：下载前确认 `accept-ranges: bytes`，不支持 Range 的源不能分段。
- **setx 后不立即生效**：OLLAMA_MODELS 需重启 ollama 才生效；当前 shell 也读不到新值（要新开终端）。
- **profile 创建警告可忽略**：`hermes profile create` 报 "Skills could not be seeded" 和 PATH 提示不影响使用，`bendi-agent` 包装命令在 `~/.local/bin/`。
- **Windows 路径传参**：脚本输出路径用 `D:\\model\\x.gguf`（bash 里双反斜杠），脚本内部用 `os.path.isabs` 识别绝对路径。
- **Hermes 硬检查上下文 ≥64K**：`hermes -p bendi-agent chat` 报 "Ollama loaded `xxx` with only 16,384 tokens ... needs at least 64,000" → config 里 `model.ollama_num_ctx: 65536` + `model.context_length: 65536`。Hermes 检查的是配置值；Ollama /v1/chat/completions 忽略 num_ctx，实际运行时上下文仍由 Modelfile `PARAMETER num_ctx` 控制。设 16384 反而触发检查失败，必须 65536。
- **num_ctx 决定显存与速度（8GB 卡实测）**：qwen3-8b Q4 权重 5GB + KV ~160KB/token。num_ctx 16384 → 全 GPU，15K 上下文生成 12 t/s（prefill 1338 t/s）；num_ctx 32768 → KV 5.2GB 超显存 → 部分层 offload → 4.7 t/s。Ollama 默认 num_ctx 仅 2048，必须显式 PARAMETER。7B Q4（4.4GB）留更多 KV 余量。
- **qwen3 全系带思考模式**：think:false 直调 /v1/chat/completions 有效（含带 tools 时），但经 Hermes 请求路径思考片段仍混入输出（脏 + 慢）。agent 干活模型选无思考的 qwen2.5:7b；qwen3:8b 留给需要推理的场景。判断思考外泄：输出里出现 "还要注意/总结：/First,/" 等无标签推理片段。
- **qwen2.5-7b Q4_K_M 双分片坑**：Qwen 官方仓库 `Qwen/Qwen2.5-7B-Instruct-GGUF` 的 q4_k_m 分两片（-00001/-00002）。**cat 合并不可靠**：分片 tensor 数据跨片交错，合并后 Ollama 报 `error loading model: missing tensor 'output_norm.weight'`；即使写脚本把 GGUF 头 `split.count`（key 就叫 `split.count`，vtype uint16，不是 general.split_count）改 1 通过 Ollama 的 split 文件名检查，数据错位依旧 → 加载失败。**正确做法：用 bartowski 单文件** `bartowski/Qwen2.5-7B-Instruct-GGUF` 的 `Qwen2.5-7B-Instruct-Q4_K_M.gguf`（4.68GB，无分片）。排查脚本 `scripts/fix_gguf_split.py`。
  - ✅ **例外（2026-09-13 Ollama 0.34.0 实测成功）**：**不要 cat**，而是在 `Modelfile` 里写**两个 `FROM` 行**（每行一个分片，顺序分片1→分片2），`ollama create -f Modelfile` 会正确拼接导入（`parsing GGUF / verifying conversion / success`）。qwen2.5:7b 已用此法从 Qwen 官方双分片导入成功并跑通。Ollama 新版原生支持多 FROM 分片 GGUF，无需 bartowski 单文件绕道。
- **长命脚本别放 $TEMP**：Windows Temp 目录会被系统清理。本次下载脚本放 $TEMP 中途被删，后台下载进程静默失败（exit 2 "can't open file"，段文件 0 字节，难排查）。下载脚本等长命资产放 `C:\Users\<user>\` 等稳定位置。
- **taskkill 在 git-bash 的 MSYS 转义坑**：`taskkill //F //IM` 报「无效参数」，`cmd //c '...'` 双引号被吃掉 → 用 `powershell -NoProfile -Command "Stop-Process -Name 'ollama' -Force"`。
- **curl -d 中文变乱码**：git-bash 下 curl -d '中文' 走 GBK 编码污染请求体（模型回复乱码/答非所问）。中文请求用 Python/httpx 发，编码干净。

## Hermes 接入实测（bendi-agent 会话踩坑）

- **skill seeding 失败**：`hermes profile create` 常报 exit 1，新 profile 的 skills/ 为空 → 手动 `cp -r D:\Hermes\rmes/skills/* <profile>/skills/`
- **系统提示词膨胀超上下文**：技能+工具定义让请求涨到 17.7K tokens，超过 16K num_ctx → Ollama 400 `exceeds the available context size`，Hermes 压缩也压不动。解法：qwen2.5-7b KV cache ~56KB/token（28层×4 kv_heads），32K 上下文约 1.8GB + 权重 4.4GB = 6.2GB 全 GPU → Modelfile 设 `num_ctx 32768`。对比 qwen3-8b ~160KB/token（40层×8 heads），16K 即到极限。选模型先算 KV 预算
- **auxiliary.compression 撞 64K 检查**：报 `set auxiliary.compression.context_length to override` → config 加 `auxiliary: compression: context_length: 65536`
- **Hermes 会重写 config.yaml**：运行时自动格式化、加注释、加 platform_toolsets 段 → patch 前必须先重读文件（否则 old_string 匹配失败）
- **8B 模型工具执行粗糙**：能自主调工具但质量一般（查目录只列部分结构）。简单任务 OK，复杂多步任务用云模型 profile

## 本地模型能力边界（8B 实测）

- **web_search 需要 key**：Exa/Firecrawl/Parallel/Tavily 四选一（都有免费档）。无 key 时 Hermes 直接隐藏工具（日志 `check_web_api_key returned False`），模型看不到。配置：`hermes -p bendi-agent tools` 选 Web Search 配 Tavily key
- **浏览器 CDP 9222**：`msedge.exe --remote-debugging-port=9222 --user-data-dir="D:\Hermes/plugins\edge-debug" --no-first-run about:blank`。国内网站 GBK 编码 → 工具 UTF-8 解码抛 UnicodeDecodeError，8B 不会处理 → 引导用 curl 抓网页而非浏览器
- **创意 vs 机械任务（2026-08-09 实测）**：qwen2.5:7b 生成 5 个标题变体 → 几乎全一样（只换 emoji）、带乱码前缀。结论：机械重复任务（套模板、格式整理、数据记录）交给本地 AI；创意/文案必须主力云模型
- **model_catalog 排除内置 provider**：config 加 `model_catalog: excluded_providers: [所有内置 provider]`，避免本地 profile 误走云端

## 多模态模型（当 Hermes 的眼睛）

vision 辅助（vision_analyze 看图）可以走本地多模态模型，零 API 成本。推荐 **qwen2.5vl:7b**：中文多模态最强，7B 适合 8GB 显存。**注意区分**：qwen2.5 纯文本（qwen2.5:7b）和 -vl 多模态（qwen2.5vl）是两个模型，纯文本看不了图。

### 下载源（unsloth 单文件 + mmproj）

多模态 GGUF 需要**两个文件**：主体（LLM）+ mmproj（视觉投影器）。unsloth 仓库有现成单文件：

```
https://hf-mirror.com/unsloth/Qwen2.5-VL-7B-Instruct-GGUF/resolve/main/Qwen2.5-VL-7B-Instruct-Q4_K_M.gguf   # 主体 4.36GB
https://hf-mirror.com/unsloth/Qwen2.5-VL-7B-Instruct-GGUF/resolve/main/mmproj-F16.gguf                        # mmproj 1.26GB
```

### 导入（双 FROM）

```bash
# Modelfile 两个 FROM：主体 + mmproj（缺 mmproj 会丢失视觉能力）
printf 'FROM D:\\model\\qwen2.5-vl-7b-instruct-q4_k_m.gguf\nFROM D:\\model\\mmproj-F16.gguf\nPARAMETER num_ctx 8192\n' > /d/model/Modelfile-vl
ollama create qwen2.5vl:7b -f /d/model/Modelfile-vl
```

显存预算（8GB 卡）：主体 4.36 + mmproj 1.26 ≈ 5.6GB，num_ctx 8K 全 GPU 无压力。

### 接入 Hermes（auxiliary.vision 走本地）

```bash
hermes config set auxiliary.vision.provider custom
hermes config set auxiliary.vision.base_url "http://localhost:11434/v1"
hermes config set auxiliary.vision.model "qwen2.5vl:7b"
hermes config set auxiliary.vision.api_key "ollama"   # 占位，ollama 不校验
```

配好后 vision_analyze 看图走本地多模态。**配置变更要下次新会话才生效**（当前会话已跑主力模型，不会中途切换）。

## Support Files

- `scripts/seg_download.py` — 多线程分段下载（Range+断点续传+302跟随），`test` 模式测速、`full` 模式下载
- `scripts/fix_gguf_split.py` — GGUF 头 split.count 修正（仅排查用，救不了 cat 合并的数据错位）
- `templates/Modelfile` — Ollama 导入模板（FROM + PARAMETER num_ctx）
- `templates/bendi-agent-config.yaml` — Hermes 本地模型 profile 完整配置
- `references/china-download-sources.md` — 国内下载源实测数据
- `references/benchmarks-4060-8gb.md` — 4060 8GB 推理速度/显存实测
