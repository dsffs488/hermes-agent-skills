---
user-invocable: true
name: ai-content-pipeline
description: "小说到番茄、AI 漫剧、抖音的整条内容流水线：选题→正文→分镜→短视频投流。要批量产出内容或搭自动化产线时用。"
whenToUse: "要把小说批量转成番茄稿、AI 漫剧、抖音短视频的整条流水线跑起来时。"
tags: [novel, fanqie, douyin, manga, pipeline, deepseek, content, publishing, polish]
triggers:
  - 写小说
  - 番茄发布
  - AI漫剧
  - 抖音推广
  - 小说流水线
  - 批量写章节
  - 漫画分镜
  - 内容发布
  - 润色小说章节
  - 批量润色
last_updated: 2026-11-14
version: 1.0.0
---


# AI 内容流水线

> **各环节模型选型一律查 `model-pack` 技能**（文本/多模态/图/视频/配音/BGM/3D/向量/重排的默认与质量档 + 双平台实价），不在本流水线内另选模型；封面属质量档不省钱。


全自动工作流：写小说 → 润色 → 番茄发布 → AI漫剧 → 抖音推广。

## 架构

```
create_book(DeepSeek策划) → write_chapter(逐章) → polish_batch(plan-agent润色)
                                                         ↓
                                              publish_fanqie(番茄发布)
                                                         ↓ 到20万字
                              illustrate_chapter(分镜) → create_episode(视频)
                                                         ↓
                                                  publish_douyin(推广)
```

## 批量润色（用 plan-agent）

写完的章节统一用 Token Plan 的 plan-agent（千问3.8，阿里内测最强）批量润色。

### 硬性要求
- **每章至少 4500 字**（死要求，不足必须补写）
- 保持原有人物性格、情节走向、世界观设定
- 只优化文笔：画面感、节奏感、对话生动性
- 直接输出完整章节，不要前言和解释

### 执行方式

```bash
cd "$WORK_DIR\小说\<书目录>"
python polish_v1.py   # 逐章润色，输出到 润色版/第X卷_XXX/
```

> ⚠️ **2026-12-12 核实：`polish_v1.py` 本机不存在**，全盘（含 `$FILES`、`_备份`、`_归档`）都搜不到；配套的旧书目录（末日余晖等）也不在盘上。**这一节是历史流程记录，不是可执行能力。** 现行润色走 `novel-factory` 的 `references/novel-chapter-editing/`（`polish_tokenplan.py` 那套）。

脚本自动：
- 提取 docx 文本 → plan-agent 润色 → 保存 txt+docx
- 按卷分目录输出（第一卷_法则崩塌 / 第二卷_真理之路 ……）
- 支持断点续传（已有文件跳过）
- 打印字数验证

### 润色 prompt 模板

```
润色以下小说章节，要求：
1. 保持原有人物性格、情节、世界观
2. 优化画面感、节奏感、对话生动性
3. 每章至少4500字
4. 直接输出完整润色后章节，不要前言和解释

[章节标题]
[章节正文]
```

## Profile 路由策略

所有 AI 任务按优先级分配模型：
1. **plan-agent**（qwen3.8-max-preview，阿里内测最强，TokenPlan已购额度）→ 首选全能，全力消耗
2. **default**（现行 `deepseek/deepseek-v4.1-flash-1017`）→ 通道故障时 GM fallback=千问云顶上
3. **best-agent**（kimi-k3，按量最贵）→ 仅前两个都搞不定的难题兜底，不杀鸡用牛刀

### 额度管理
- plan-agent Token Plan 额度用完即停，等每月刷新（如8月3日）
- 番茄每日有发布字数限制，润色不必赶工
- 批量润色用后台脚本跑，`notify_on_complete=true` 完成通知

## 番茄定时发布（草稿箱→每日自动发布）

**关键约束**：番茄作家后台 **没有内置定时发布功能**，只有"存草稿"和"下一步"（立即发布）。定时发布必须通过外部脚本+计划任务实现。

### 发布流程

1. 章节先存进草稿箱
2. **发布走 `novel-ops` 技能的番茄发布线**（现行做法看那份技能的 references：发章 SOP 与对账）；Hermes 时代那套 `daily_publish_all.py` + 计划任务已随系统删除（2026-11-14）
3. 番茄后台本身没有定时发布，任何「每天自动发」的方案都要外部触发，**cron/计划任务须老板点名才建**

### 技术要点

- **草稿箱URL**：`chapter-manage/{BOOK_ID}?type=2`（type=1 是已发布章节）
- **草稿列表倒序**：页面显示最新在前，脚本需 `.reverse()` 按章节号正序发布
- **发布操作**：打开草稿编辑页 → 点击"下一步" → 点击"提交"
- **草稿编辑URL**：`/main/writer/{BOOK_ID}/publish/{chapter_id}/?enter_from=modifydraft`
- **草稿预览URL中**：`preview/{BOOK_ID}&{chapter_id}`，用 `&` 分隔 book_id 和 chapter_id
- **Edge CDP 自动检测**：bat 脚本先 curl 9222 端口，不通则自动启动 Edge
- **每本书每天发布 2 章**（CHAPTERS_PER_DAY=2，可在脚本中调整）

### 两本书配置

| 书名 | BOOK_ID | 目录名 | 注意 |
|------|---------|--------|------|
| 星海贪饕 | 7664546720365169689 | 星海贪饕 | — |
| 末日：我能改写物理法则 | 7664860852985547801 | **末日余晖** | ⚠️ 目录名≠书名 |

### 文件位置

- 发布脚本：无现成封装（Hermes 时代的 daily_publish_all.py / .bat / publish_all.log 已删）
- 现行：`novel-ops` 的番茄发布线；书目录下的 `publish_log.json` 仍可作历史对账凭证
- 计划任务：`schtasks /query /tn "FanqieDailyPublish"`（若已不存在返回空，属正常）

### 管理命令

```bash
# 查看计划任务
schtasks /query /tn "FanqieDailyPublish" /fo LIST
# 手动触发
schtasks /run /tn "FanqieDailyPublish"
# 删除
schtasks /delete /tn "FanqieDailyPublish" /f
# 修改时间（如改为每天8点）
schtasks /change /tn "FanqieDailyPublish" /st 08:00
```

### 参考

- 草稿箱 UI 结构与选择器：`references/fanqie-draft-ui.md`
- MCP 注册坑：`references/mcp-registration-pitfalls.md`

## MCP Server

**现状（2026-11-14）**：Hermes 时代那个「小说工作流」MCP server 已不存在（`D:\Hermes\mcp-servers\` 已无）。

DSH 下接 MCP 走 bundle（**⛔ 以下仅 DSH 侧历史做法，Hermes 侧没有 bundle/`hermes mcp add`，别照跑**），三条路：① `@deepseek-ai/dsh-mcp-client`（单个 server）；② `@deepseek-ai/dsh-mcp-manager`（设置驱动的一队 server，带运行状态/重启/探针）；③ 纯配置的 MCP bundle（模板在技能 `dsh-doc` 里，加载它后按目录索引找 MCP bundle 那一篇）。工具集
**不再有 `hermes mcp add` 命令，也别手写 `config.yaml`**（DSH 没有这个文件）。Hermes 时代那个「参数被塞进 args 数组」的 bug 记录保留在 `references/mcp-registration-pitfalls.md`，仅作历史参考，别照它的解法做。
详见 `references/mcp-registration-pitfalls.md`。

## 3D 动漫短剧管道（已跑通）

> ⭐ 漫剧开工前先读 `references/openmontage-playbook.md`（OpenMontage吸收笔记：八阶段同构流水线/CHAI三轴自审门/checkpoint决策日志/角色动画不许静图假动）；写万相视频提示词时用 `video-prompting` 技能（含 Wan2.2/WanAnimate2 规范+character-sheets 角色一致性工作流）。

小说章节 → 3D动漫短剧 → 红果发布。已完成概念验证。

### 技术栈
- **Blender 5.2 LTS**（安装位置以本机实际为准，别照抄旧盘符路径）
- **输出目录**：`$WORK_DIR\图片视频\视频\`
- **风格**：三渲二/NPR，脚本自动化
- **引擎**：EEVEE（预览/迭代），CYCLES（最终成品，慢50倍）

### 管道流程
```
小说 → plan-agent提取分镜 → Blender脚本 → 背景渲染 → FFmpeg合成
```

### 已验证 demo
- 这两个 mp4 已在 2026-11 的清理中不在盘上；结论保留：15 秒 / 7 镜 / 360 帧的三渲二短片跑得通，重做时按同参数起步

### 我能做的
- Blender Python 脚本自动化：场景搭建、灯光、材质、相机运镜、关键帧动画
- `blender --background --python script.py` 批量渲染
- plan-agent 从章节生成分镜脚本

### Blender 5.2 踩坑记录
→ `references/blender-5.2-pitfalls.md`（节点访问、引擎名、MCP连接失败等）

⚠️ `dashscope-media` MCP 已删除。之前它的工具定义会在每次 API 调用中注入系统提示词（~2K token/call）。

**现在没有封装脚本了**：Hermes 时代那个 `dashscope_gen.py`（提交→轮询→下载一条命令搞定）随 Hermes 退役一起删了（2026-11-14），别再照抄那三条命令。

现行生图/生视频通路：走 `media-gen` 技能（ComfyUI 本地 / 通义万相 API 直调），模型 ID 与单价查 `model-pack`。要调用 DashScope 用 Token Plan key（`sk-sp-`），与 LLM 推理共享同一配额；**先生图/生视频前照样要报预算**（生成类 API 红线）。

### 11 个工具

| 工具 | 功能 | 依赖 |
|------|------|------|
| `create_book` | DeepSeek 策划新书 | DeepSeek API |
| `write_chapter` | 写一章（3500-6000字） | DeepSeek API |
| `batch_write` | 批量写多章 | DeepSeek API |
| `generate_panel` | 生成单张漫画图 | DashScope 万相 |
| `illustrate_chapter` | 章节→漫画分镜 | DeepSeek + DashScope |
| `create_episode` | 分镜→AI漫剧视频 | edge-tts + ffmpeg |
| `login_platform` | 浏览器登录（保存会话） | Playwright |
| `publish_fanqie` | 发布到番茄小说 | Playwright |
| `publish_douyin` | 发布到抖音 | Playwright |
| `pipeline_status` | 查看进度 | — |
| `run_pipeline` | 全自动流水线 | 全部 |
