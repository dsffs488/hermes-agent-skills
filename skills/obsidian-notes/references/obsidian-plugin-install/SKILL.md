---
name: obsidian-plugin-install
description: "手动给 Obsidian 装社区插件（离线/无应用商店）：文件放置+注册+重启+验证；排障：打开错误库/下载被墙。"
whenToUse: "要离线手动安装 Obsidian 社区插件或排查装错库、下载被墙时用。"
platforms: [windows]
---

# Obsidian 社区插件手动安装与排障

触发：要给 Obsidian 装社区插件（Smart Connections 等），没有网络商店访问，或插件装了不生效（含模型下载被墙、embedding 为 0 的完整修法）。

## ⚡ 安装三件套

1. 在 vault 内建 `.obsidian/plugins/<plugin-id>/`，放齐三个文件（缺一不可）：
   - `manifest.json`（插件 id/版本/minAppVersion）
   - `main.js`（**打包后的 bundle**，不是仓库源码！源码 src/main.js 只有几 KB，release 的 main.js 约 1.5MB）
   - `styles.css`
2. 注册到 `$VAULT/Obsidian知识库/.obsidian/community-plugins.json`（JSON 数组，写入插件 id）
3. **完全重启 Obsidian**——插件只在启动时加载，运行中丢文件不生效。

## 🔍 装了不生效？先查这个（最常见根因）

**Obsidian 可能打开的是另一个库。** 全局配置 `%APPDATA%/obsidian/obsidian.json` 控制打开哪个 vault（`"open": true`）。目标库没注册进去 → 它的插件永远不会加载。

排查顺序：
1. `cat %APPDATA%/obsidian/obsidian.json` —— 看 `vaults` 里 `open:true` 指向哪；目标库是否在列表里（只列一个库=其他库没注册）
2. 修复：备份 obsidian.json → 加目标库条目（自己造个 id）→ `"open": true`（其他库改 false）→ 重启
3. 验证加载：插件会在 vault 写索引目录（如 Smart Connections 生成 `.smart-env/`），且 vault `.obsidian/` 下配置文件 mtime 刷新

## 🛠 进程操作（Windows git-bash）

- 杀 Obsidian：`powershell -Command 'Stop-Process -Name "Obsidian" -Force'`（`taskkill //F //IM` 在 git-bash 下 `//` 转义会报错）
- 启动：`powershell -Command 'Start-Process "<exe路径>"'`（`cmd //c start` 会进交互提示符不启动）
- exe 常见位置：`$LOCALAPPDATA/Programs/Obsidian/Obsidian.exe`

## 🌐 下载被墙

- raw.githubusercontent.com 常超时 → 用镜像前缀 `https://ghfast.top/https://raw.githubusercontent.com/...`
- main.js 从 **release 资产**拉（`/releases/download/<ver>/main.js`），不要从仓库源码路径拉
- GitHub API 走镜像常乱码/失败 → 用 release 直链 + ghfast 镜像最稳

## 🔬 CDP 调试 Obsidian（查插件运行时状态）

插件装了但行为异常（索引没生成/embedding 为 0），光看文件不够，直接查运行时：

1. 带调试端口重启：`Start-Process "<Obsidian.exe>" -ArgumentList "--remote-debugging-port=9222","--remote-allow-origins=*"`（不带 allow-origins 时 websocket 连不上报 403）
2. `curl http://127.0.0.1:9222/json` 列 target（page + worker）
3. python websocket 连 page 的 webSocketDebuggerUrl，`Runtime.evaluate` 查插件：
   - `app.plugins.plugins['<id>'].settings` —— 配置是否生效
   - `app.plugins.plugins['<id>'].SmartEnv` / `embeddingModel` —— 模型是否实例化（`embeddingModel: null` = 模型加载失败，不是没导入）
   - `app.plugins.plugins['<id>'].manifest.version` —— 确认加载的是新版
4. 注意：**transformers 的模型下载/embedding 跑在 worker 里**，页面 CDP 的 Network/Fetch 域看不到 worker 请求；要抓得连 worker target。
5. 验证 eval 通不通先跑 `1+1`（返回 2 才继续）。

完整可复用 python 模板 + Smart Connections 状态文件速读见 `references/cdp-debug-obsidian.md`。

## 🧩 模型下载被墙（Smart Connections 专用，2026-08-30 排查记录）

- 症状：sources 导入成功（31篇）但 embedding 0 条；event_logs 有 `embed_model:load_failed`；SmartEnv 里 `embeddingModel` 为 null
- 根因：插件强制 `env.allowLocalModels = false`，模型从 huggingface.co 下载；国内直连被墙 → 加载失败
- 已确认事实：huggingface.co 直连不通；hf-mirror.com 通（模型文件 302 正常）；机器有代理 127.0.0.1:7890 但未启用（ProxyEnable=0）
- 已踩坑（无效方向，勿重复）：
  1. 手动布 ~/.cache/huggingface/hub/models--TaylorAI--bge-micro-v2/ —— 无效，transformers.js v4 用浏览器 Cache API 不读磁盘缓存
  2. CDP Fetch 域拦截 huggingface.co→hf-mirror.com —— 不覆盖 worker 请求，拦截 0 条
  3. 只注入 remoteHost 不额外处理 —— 首次失败后插件状态卡死（embeddingModel 不实例化、import_queue 0），只修 URL 不重建缓存仍无效
- ✅ 已验证有效修复（2026-08-30 最终成功，31/31 嵌入完成）：
  1. 改 main.js 注入 `env.remoteHost = 'https://hf-mirror.com/';`——位置：worker 源码字符串 `transformers_v4_worker_default` 中 `env.allowLocalModels = false;` 之后（这就是运行时真正执行的代码；另一处 `get_transformers_module` 同名代码是死代码，改那里无效）
     ⚠️ **尾斜杠必须带**：transformers 默认值是 `'https://huggingface.co/'`，remotePathTemplate 为 `'{model}/resolve/{revision}/'`；缺尾斜杠会拼出 `https://hf-mirror.comTaylorAI/...` 直接失败（本会话第一版注入就栽在这）
  2. 清缓存强制全量重建（**保留 smart_env.json**，含用户设置）：`rm -rf .smart-env/{smart_sources,smart_blocks,smart_contexts,smart_components,event_logs,lookup_lists,connections_lists,context_items,embedding_models}`
  3. 重启 Obsidian → 事件日志出现 `embedding:started → progress → items:embedded → embedding:completed` 即成功
  4. 验证：smart_sources.ajson 每条含 `"embedding":{"default":{...}}`（引用向量文件 `mf_*`）；字段名是 `embedding` 不是 `embeddings`，`model_key` 不一定存在，别按这两项 grep 判空

## 已验证案例（2026-08-30）

- Smart Connections v4.7.2 手动安装成功：本地 transformers embedding（TaylorAI/bge-micro-v2），零 API key 离线可用；ver 从 manifest.json 的 version 字段拿，release tag 同名
- 排障全程：插件文件就位+注册 + 重启 → 仍无效 → 查 obsidian.json 发现开的是 `D:\\下载\\sgw` → 注册知识库 vault open:true → 重启 → `.smart-env/` 生成、31 篇笔记索引进索引 ✅ → 但 embedding 0（huggingface 被墙）→ 注入 remoteHost='https://hf-mirror.com/'（带尾斜杠）+ 清 .smart-env 缓存全量重建 → `embedding:completed`，31/31 全部嵌入 ✅
- 会话末尾遗留：插件注入后 `main.js.bak-20260830` 是原版备份；误开的 `D:\下载\sgw` 库（2026-12-10 实测目录已不存在；obsidian.json 里若有残留可清理，open:false）

## ⚠️ 经验教训（2026-08-30 排障耗时半天总结）

- **排障顺序决定成败**：插件不生效 → 先查 obsidian.json（开错库是最常见且最先要排除的）→ 再查模型下载（网络）→ 最后才怀疑插件逻辑。本会话最初浪费在 CDP/索引分析上，其实开错库是根因之一
- **改 main.js 要改对位置**：插件打包后可读 grep 定位，但同名代码可能出现两处（真实 worker 源码字符串 vs 死代码），用 `grep -o 'env\.remoteHost[^;]*;' main.js` 确认改的是运行时真正执行的那份
- **失败后的卡死状态**：插件首次初始化模型失败后不会自愈（embeddingModel 缺失、队列空）——清缓存重建是最快路径，别反复重启等它自己好

# 插件与 vault 注册（实测真相）（原 obsidian-notes SKILL.md 整节下沉，2026-12-08，一字未改）

## 插件与 vault 注册（实测真相）

- **插件目录名必须等于 manifest.json 的 `id`**，不等就加载不上（典型：目录 `claudian`、id `realclaudian`）。装完逐个比对，改名后同步 `community-plugins.json`。
- **真正生效的库注册表是 `%APPDATA%\obsidian\obsidian.json`**；vault 内 `$VAULT/Obsidian知识库/.obsidian/obsidian.json` 多半是残留，里面常有已不存在的死路径。两处都查，以 APPDATA 那份为准。
- 检索类插件（smart-connections 等）索引陈旧时，把 `.smart-env/smart_sources` **移出到备份再留空目录**让插件重建，比删掉安全；移之前确认 Obsidian 没在跑。
- **改 vault 的 `.obsidian` 前整目录备份**（含 plugins/workspace.json），Obsidian 崩溃排查全靠它。

