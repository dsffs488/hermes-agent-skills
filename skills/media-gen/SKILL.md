---
name: media-gen
description: "AI生图(ComfyUI/通义万相)/PS合成/AI音乐(ACE-Step/海绵)一站式。"
whenToUse: "要 AI 生图/PS 合成/AI 音乐这类媒体产出时。"
version: 1.0.0
license: MIT
platforms: [windows]
metadata:
  hermes:
    tags: [media-gen]
last_updated: 2026-11-14
category: 内容媒体
---

# media-gen

> **模型选型**：生图/生视频/配音/音乐/3D 的模型 ID、单价与默认/质量档一律查 **`model-pack`** 技能（双平台实价），本技能只管流程与工具链；本机能干的（ComfyUI 本地出图/出音乐）优先本机（0 元）。
>
> **免费生图腿（L4 千问通道）**：`wan2.7-image` 走的是 **`/chat/completions` 而不是 `/images/generations`**，`content` 必须是数组，返回在 `output.choices[0].message.content[0].image`（OSS 签名 URL）；23 秒出 2048×2048。**只能当封面初稿**——报纸/招牌上是 AI 伪文字、手部与手持道具畸形，商用必须重绘或抹掉。完整调用格式与坑见 `model-pack` §0.26。

## 子技能索引（全文在 `references/<名>/SKILL.md`，用 read 取）

| 子技能 | 触发 |
|---|---|
| ai-image-generation | Use when 程序化生图（封面/配图）。内置 401 时换硅基 Qwen-Image。 |
| comfyui-local-image-gen | Use when 部署/使用 ComfyUI 本地生图（真人P图/写真/换脸）。torch 匹配、UI 工作流、下载。 |
| comfyui | 通用扩散工作流执行（txt2img/img2img/inpaint/放大/视频/音频、批量参数扫描、Comfy Cloud）。已并入本技能 `references/comfyui/`，含脚本、测试与工作流。 |
| novel-factory | 内容生产管线（图文视频批量）。**注意：这是顶层技能 `$SKILLS\novel-factory`，不在本技能的 references/ 下。** |
| token-plan-image-gen | Token Plan通义万相图生API：正确格式、常见错误、Blender管线集成。 |
| photoshop | Automate Photoshop via COM+JSX. Use when P图/效果图/合成. |
| ai-music-generation | Use when generating AI music locally with ACE-Step. |
| short-drama-pro | 短剧编剧全流程：选题→故事方案→角色→20-100集分集目录→单集剧本→爽点/钩子/付费卡点自检。触发：漫剧/短剧剧本创作。(阿里百炼官方) |
| script-to-storyboard | 剧本→标准分镜表（镜号/景别角度/画面/人物/场景/音效），附转换脚本（在该子技能里）自动转换。短剧剧本进AI视频生成前的中间环节。(阿里百炼官方) |
| music-workflow | AI 音乐变现管线：本地 ACE-Step 出歌 + 海绵音乐（字节 Music5.3）候选主战场；抖音爆款=伤感情歌 75-95BPM。发布由用户亲自。 |
| youtube-content | YouTube 转录→摘要/推文/博客。取文脚本 `references/youtube-content/scripts/fetch_transcript.py`（2026-12-07 由 `media/` 空壳分类目录整目录并入，G1）。 |

## 红线与口径（要点）

⚠️红线：只做合规写真，不装NSFW模型。ComfyUI用独立窗口启动+curl探活，勿占会话进程。

⚠️**成本红线（老板令，长期有效）**：AI **视频生成（i2v，按秒计费）默认停用**，重跑前必须先问一句；生图/TTS 降为「必要才跑」。文案/分镜/时间轴/剪辑层改动近乎 0 元，优先在这一层改（改脚本重剪，不重跑生成）。

- 去水印 / 局部修复（本地 IOPaint·LaMa，0 元）→ `references/去水印与局部修复.md`；真人 P 图接单口径 → `references/真人P图接单.md`；AI 短片成片流水线（分镜→首帧→i2v→TTS→ffmpeg→质检）→ `references/ai-shortfilm-pipeline.md`。原文三条口径逐字 → `references/口径与指针摘要.md`

## 本机操作口径（要点；全文在 references/）

- **免费云端生图腿**：`pollinations.ai`，无需 key、经代理；匿名只有 `sana` 一个模型，每 IP 45s 一张（超限 402 `FREE_LIMIT`），`width/height` 不被采纳（别为尺寸重试）；只当底图，压字在目标分辨率上做。→ `references/pollinations-free-leg.md`
- **ComfyUI 启动**：真身 `$TOOLS/ComfyUI` + `$TOOLS/ComfyUI/_venv311/Scripts/python.exe`；从 Hermes 调起必须**剥离 `PYTHONPATH`/`PYTHONHOME`**；起服务先读 `/system_stats` 的 `ram_free`，**≥6GB 才有戏**；别用网页 UI，走 `/prompt` API 脚本。→ `references/comfyui-local-start-memory-gate.md`
- **ComfyUI 通用工作流线**（与 `comfyui-local-image-gen`、通义万相的分工、工作流 JSON 等同代码的红线、已知审核误报）→ `references/comfyui-general-workflow.md`
- **模型选型**（生图/视频/配音/音乐/3D 的 ID、单价、档位）一律查 `model-pack`；本机能干的优先本机（0 元）。
