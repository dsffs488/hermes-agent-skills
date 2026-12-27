# 国内网络下载源实测（2026-08 测）

## GitHub Release 大文件

- 直连 `https://github.com/<org>/<repo>/releases/download/<tag>/<file>` → 302 到 `release-assets.githubusercontent.com`（Azure Blob）
- 单连接被 QoS 限速：25KB/s~1MB/s（curl 显示预计 13-18 小时）
- 多线程分段：64 线程实测 1.16MB/s，128 线程未见提升，16 线程 0.34MB/s
- release 签名 URL 约 1 小时过期——脚本每次重新请求 302 拿新鲜直链

## ghproxy 类镜像（2026-08 全部失效，不要浪费时间）

ghfast.top、gh-proxy.com、github.moeyy.xyz、ghproxy.net、gh.ddlc.top、gh.llkk.cc、ghproxy.cc、ghproxy.cfd、ghps.cc、gitproxy.click 均无法下载（0 字节 / 连接失败 / 302 回源站）。

## 高校/云厂商 github-release 镜像（ollama 未被镜像）

- 清华 TUNA `mirrors.tuna.tsinghua.edu.cn/github-release/ollama/ollama/` → 404
- 中科大 USTC → 404；腾讯云 → 404
- 华为云 → 返回 200 但内容是 SPA 门户页（HTML ~11KB），不是文件——**注意识别 SPA 兜底页陷阱**，用 `file` 或看 size 判断
- 结论：github-release 镜像只覆盖热门项目子集，ollama 不在内

## HuggingFace 镜像 hf-mirror.com（模型下载首选）

- `https://hf-mirror.com/<repo>/resolve/main/<file>` → 302 到 `us.aws.cdn.hf.co/xet-bridge-us/...`（Xet/CDN）
- 单连接 ~0.9MB/s；64 线程分段 3.78MB/s
- 支持 Range（`accept-ranges: bytes`），可分段
- 首次连接建立慢（20 秒内 0 字节是正常的，-L 跟随 + 耐心）
- 查仓库文件列表：
  ```bash
  curl -s "https://hf-mirror.com/api/models/Qwen/Qwen3-8B-GGUF" | python -c "import sys,json; [print(f['rfilename']) for f in json.load(sys.stdin)['siblings']]"
  ```

## Ollama 相关 URL

- 安装包：`https://ollama.com/download/OllamaSetup.exe`（1.45GB，302 到 GitHub assets，限速）
- 模型仓库：`registry.ollama.ai` 能连通但国内拉取慢，GGUF 走 hf-mirror + `ollama create` 导入
- 已知模型仓库/文件：`Qwen/Qwen3-8B-GGUF` → `Qwen3-8B-Q4_K_M.gguf`（5.0GB，5027783488 字节）

## 代理

- 本机注册表残留 `ProxyServer 127.0.0.1:7890`（Clash 配置），但 ProxyEnable=0 且端口无监听——代理未运行，不要假设代理可用
- 检查顺序：`env | grep -i proxy` → `netsh winhttp show proxy` → 实际 `curl -x` 连通测试
