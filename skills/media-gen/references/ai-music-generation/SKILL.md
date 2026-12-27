---
disable-model-invocation: true
user-invocable: true
name: ai-music-generation
description: Use when generating AI music locally with ACE-Step.
whenToUse: "要用本地 ACE-Step 模型生成 AI 音乐、做曲风与歌词制作时用。"
version: 1.0.0
author: hermes-agent
license: MIT
metadata:
  hermes:
    tags: [music, audio, ace-step, dj, vocals, generation]
    related_skills: [media-generation-pipeline]
---

# AI 音乐生成（ACE-Step 本地）

本地 AI 音乐生成，主要用 ACE-Step 1.5。**本体 2026-11-09 已删**（曾装 `$WORK_DIR/工具/ACE-Step-1.5/`，18.5GB；该线已证伪）；生成配置与账本备份在 `$WORK_DIR/音乐/_工具配置备份-ACE-Step/`，重做需重下模型重建 venv。
用户音乐板块定位：把自己的 AI 歌 DJ 化（最好带人声），不改编他人热门歌。

## When to Use
- 生成 DJ / 歌曲 / BGM / 带人声音乐
- ACE-Step 报错、配置、模型选择问题
- 音乐变现流程（见 `$WORK_DIR/_归档/工作计划-202610/板块计划/工作流总览.md`）

## 核心命令
```bash
cd "$WORK_DIR/工具/ACE-Step-1.5"
.venv/Scripts/python.exe cli.py -c config_dj.toml   # 非交互，读 TOML 配置
```
- 模型首次运行自动下载（DiT 2B turbo ~4.7GB 显存；XL 4B 需 ≥12GB）。
- GPU 显存选型表见 `README.md` 的 "Which Model Should I Choose?" 段。
- 生成后验证 mp3 有效：文件头应是 `ID3`（`open(f,'rb').read(3)==b'ID3'`）。

## 已验证配置模板
见 `templates/config_dj.toml`（人声 + 纯音乐两套，直接复制改 caption/风格即可）。
- 人声（默认主配置）：`vocal_language="zh"` + `use_cot_lyrics=true` + `thinking=true`
  + `offload_to_cpu=false` + `offload_dit_to_cpu=false`，8GB 卡约 55s/首。
- 纯音乐：`instrumental=true` + `thinking=false`，~6 秒出 2 首。
- 通用：duration=45, bpm=128, keyscale="A minor", timesignature="4"（别写 "4/4"）
- batch_size=2（8GB 卡实际只出 1 首）, audio_format="mp3", use_random_seed=true

## 关键坑（务必先读，都踩过）
1. **LM 加载 OOM（页面文件）**：`use_cot_lyrics=true` 会初始化 LM（5Hz 1.7B，走
   vLLM/nanovllm），机器页面文件/内存不足时报
   `OSError: 页面文件太小，无法完成操作 (os error 1455)`，然后 fallback 失败、
   报 `--use_cot_lyrics requires the LM handler...`。LM 只在「自动写歌词 / query 重写」
   时才需要，能不用就不用。
2. **thinking=true 触发交互卡死**：`cli.py` 多处 `input()`（约 236 行编辑提示、
   823 行歌词选择、876 行高级参数确认）。后台/非交互跑 thinking=true 会
   `EOFError: EOF when reading a line`。非交互模式务必 `thinking=false`。
3. **非交互 vs 交互 wizard**：`-c config.toml` 走非交互，但 cli.py 里歌词选择等
   仍是 `input()` 驱动；正确做法是用 TOML 字段直接喂值（instrumental/lyrics/
   use_cot_lyrics/thinking 都写死在 config 里），跳过 wizard。
4. **8GB 显存 CPU offload 段错误（exit 139）**：cli 检测显存 <16GB 会强制
   `offload_to_cpu=true`（打印 "Auto-enabling CPU offload (GPU < 16GB)"），把模型
   卸载到 CPU 时 `c10::alloc_cpu` 访问违规（0xC0000005 段错误，堆栈全是 torch_c.dll）。
   **修复**：config 里显式 `offload_to_cpu = false` + `offload_dit_to_cpu = false`
   （cli.py 约 1149 行 `for key,value in config: setattr(args,key,value)` 会覆盖
   auto_offload）。8GB 显存 DiT(4.46)+0.6B LM(1.2)+kv(0.6)=6.26GB < 8GB，根本不需要 offload。
5. **instruction.txt 残留草稿覆盖歌词（人声变纯音乐）**：cli.py 约 1616 行，`-c config`
   模式下检测到项目根目录 `instruction.txt` 存在就 preload 复用（打印 "Found ... 
   instruction.txt. Using it without editing."），不重新用 LM 生成的歌词。若该文件残留
   旧歌词（如 `[Instrumental]`），DiT 的 Lyrics Branch 会被覆盖成纯音乐、没人声。
   **修复**：生成前 `rm instruction.txt`（每次生成都会重新写入此文件，自动化务必先删）。
6. **timesignature 别写 "4/4"**：LM 生成 `<think>` 里是 `timesignature: 4`，config 写
   `"4/4"` 会与 `"4"` 不相等，cli 误判为"用户编辑了元数据"（"Edited metadata detected"），
   触发重新生成 audio codes（时间翻倍）且可能丢歌词。config 里写 `timesignature = "4"`。
7. **PotPlayer 报"无法播放"但文件正常**：mp3 经 ffmpeg 全解码通过（ID3v2.4 +
   MPEG1-L3 128kbps/48kHz 均标准）却播放失败时，先查是否装了**多个 PotPlayer
   实例**（老版 + 绿色版并存，老版抢文件打开导致失败）。查法：
   `Get-Process PotPlayerMini64 | Select Path` + 关联注册表指向哪个 exe。
   2026-08-14 已删 C盘 DAUM 老版，只留 `D:\视频播放器\PotPlayer\`。
   批量听歌：`Start-Process ... -ArgumentList 'file1','file2','file3'`（多文件自动进播放列表）。

## 带人声（已验证跑通 2026-08-14）
人声 = DiT 直接吃歌词，LM 负责自动写中文歌词。**8GB 显存（RTX 4060 Laptop）成功跑通的配置**：
- `vocal_language="zh"` + `use_cot_lyrics=true` + `thinking=true`（LM 自动写歌词）
- 歌词模型用 **0.6B**（`acestep-5Hz-lm-0.6B`，1.3GB），不是默认 1.7B。8GB 显存 tier3
  的 `available_lm_models` 只认 0.6B，但 0.6B 需手动下载（用 `download_lm06b.py`，
  HF 直连超时改走 `HF_ENDPOINT=https://hf-mirror.com`）。
- 必须同时关掉 CPU offload（见坑 4），否则段错误。
- 生成耗时：LM 写歌词 ~96s + DiT 出音频 ~26s ≈ 2 分钟/首（45s），batch_size=2 在
  8GB 卡实际只出 1 首（VRAM 紧张）。
- 纯音乐（instrumental=true, thinking=false）6 秒出 2 首，仍是零成本最快路径。
- 直接给歌词（绕过 LM，2026-08-14 已实测跑通）：`use_cot_lyrics=false` +
  `lyrics="..."`（段落用 [Verse]/[Chorus] 标记）+ `thinking=false`。
  不加载 0.6B LM，生成从 ~50s 降到 ~20s，歌词质量自己控制（0.6B 写的词很烂）。
  主题建议：别总写情歌，治愈/山海/自由系（海屿你、上春山类）也是爆款方向。
- 人声语言字段：`vocal_language="zh"`（或 en/unknown）。

## 质量调优（2026-08-14 用户验收"这歌不错"的配方）
- **杂音**：turbo 默认 `inference_steps=8` 太少会糊，拉到 12 明显改善。
  还杂就试 16 或 `sampler_mode="heun"`（二阶，更慢但更干净）。
- **时长**：无 LM 模式上限 600s。120s 歌曲 ~35s/遍（45s 时 ~20s）。
- **歌词量**：72 BPM 下约 400 字符（主歌2段+预副歌+副歌+桥段）正好唱满 120s，
  不用硬凑字数。
- **批量多跑**：`batch_gen.sh <config> <N>`——同配置跑 N 遍随机种子，本地不花钱，
  全部进播放列表让用户挑。每遍前自动删 instruction.txt。
- **主题**：治愈/山海/自由系（海边兜风、逃跑感）验收通过；纯情歌用户嫌腻。
- **已验证配置**：`config_sea.toml`（72BPM/G major/120s/inference_steps=12/直喂歌词）。

## 版权约束（用户明确）
- 只做「自己的 AI 歌 DJ 化」，不改编他人热门歌（侵权）。
- 上传平台标「AI 辅助创作」。
- 用户工作方式：AI 负责生成/准备，所有对外发布由用户亲自操作。
