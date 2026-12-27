# AI 短片成片流水线（分镜 → 首帧 → 图生视频 → 配音/配乐 → 剪辑 → 质检）

适用：宣传片、参赛片、漫剧单集、任何「AI 出画面 + 旁白 + 配乐」的 60–120 秒成片。
目标产物：一条可直接投稿/发布的 1080p MP4 + 封面 + 合规留痕文档，且每段有 JSONL 日志可回溯。

## ① 目录骨架（先建，别边做边拼）

```
<项目>/
  00-立项书.md            # 为什么打这条赛道/题材、技术路线、片长规格、出品人
  工具/                   # shots.json, 旁白.json, gen_frames.py, gen_clips.py,
                          # gen_voice.py, gen_bgm.py, assemble.py, make_cover.py, qwlib.py
  素材/首帧/*.png  素材/视频/*.mp4  音频/*.wav
  留痕/*.jsonl  留痕/qc/*.png  留痕/fonts/*.ttc
  成品/<片名>-1080p.mp4  成品/封面-*.jpg
  03-报名填写稿.md  04-合规与AI工作流留痕.md   # 有投稿/参赛才要
```

分段建工：`shots.json`（分镜）→ `旁白.json`（文案）→ 各 gen 脚本 → `assemble.py`。每个 gen 脚本**跳过已存在的产物**（判据用文件大小，例如首帧 >20KB、视频 >100KB），失败/中断后直接重跑即可续。

## ② 四段流水线（顺序不能换）

1. **分镜**：`shots.json` 每镜一条 `{id, dur(s), prompt(英文), vo(旁白文案)}`。prompt 统一后缀「no text, no letters, no captions, no watermark」——**中文一律后期压字，绝不让生成模型出字**（必乱码）。
2. **首帧**：`qwen-image-3.0` 之类文生图，出 1280×720（16:9）底图。先跑 1 镜看图，再批量。
3. **图生视频**：`MiniMax/MiniMax-H3` 等 i2v，单镜 6s 起步。本地图必须先变成服务端可读资源（上传拿 `oss://` 临时地址），**提交头必须带 `X-DashScope-OssResourceResolve: enable`**，否则 i2v 读不到图。先跑 1 镜验链路，再批量（批量脚本后台化 + 每镜 `[ok]/[FAIL]` 单行日志）。
4. **声音**：旁白走 TTS（`qwen3-tts-flash` + 固定 voice，中文纪录片腔=语速偏慢、句尾下沉）；配乐**优先程序化生成**（numpy 合成，见 §⑤）。
5. **剪辑**：`assemble.py` 一次成型（§③）。
6. **质检**：ffprobe + loudnorm 报表 + 抽帧读字（§⑥）。

## ③ 剪辑：时间轴 + 混音一条命令搞定

- 规格 `W,H,FPS = 1920,1080,24`；H.264 + AAC 48k 立体声。
- 每镜段 = 镜头时长 + 略富余（6s 素材切 6.58s 段更稳）；片头 3.0s、片尾 5.0s。
- `timeline` 一律用公式算出来并打印（`s02 = 3.0 + 6.583333`），**绝不手写死时间**；旁白起点 = 镜头起点 + 0.1s。
- **旁白塞不进镜头**：算 `atempo = raw / slot`，只加速不减速；实测 1.006–1.133 听不出差别，超过 ~1.15 就改文案而不是硬压。
- 混音链固定：`amix=inputs=N:normalize=0:dropout_transition=0,alimiter=limit=0.95,loudnorm=I=-16:TP=-1.5:LRA=11`。
- **响度归一化必须写在混音链末端**，不要事后再转一道码：漏了这一步成片实测只有 **-24 LUFS**（手机外放明显偏小）。
- 所有 ffmpeg 子进程 `cwd=` 指到工作目录、字体/文本用**相对路径**。

## ④ 中文压字（Windows ffmpeg 血坑）

- `drawtext` 的 `fontfile` 写 `C:/Windows/Fonts/msyhbd.ttc` 会 **exit 127**（Windows 盘符路径 + 引号被 ffmpeg 解析坏）。
- 正解：把 `msyhbd.ttc`/`msyh.ttc` 拷进 `留痕/fonts/`，代码里用 `fonts/msyhbd.ttc` 相对路径，`run(args, cwd=工作目录)`。
- `textfile` 同理：写进 `留痕/txt/<name>.txt` 并只传相对路径，绝对路径在滤镜里不稳定。
- 首行/末行多行文案用多个 drawtext 串联，逐行给定 y，别用 `\n`。

## ⑤ 配乐：程序化生成优于找素材

numpy 合成原创曲（例：D 五声音阶钟琴 + 低频垫 + 海风噪声，`np.random.default_rng(seed)` 固定可复现），导出 16-bit WAV，长度略超片长，`assemble.py` 里 `atrim`+淡入淡出。
好处：**零版权纠纷、零 API 花费、可无限重出**，且对外声明可以老实写「配乐为本片原创合成音轨，非 AI 生成」。

## ⑥ 质检三件套（缺一不可）

1. `ffprobe -v error -show_entries format=duration,size:stream=width,height,r_frame_rate,codec_name` —— 尺寸/时长/编码。
2. `ffmpeg -i out.mp4 -af loudnorm=print_format=summary -f null NUL`（Windows 用 `-f null NUL`）—— 目标 I≈-16 LUFS、TP≤-1.0、LRA 10–14。
3. 抽 3 帧（片头/中段/片尾）落 `留痕/qc/`，用 VL 逐字读画面上所有文字：**署名/AI 声明/片尾文案必须与真实生产方式逐项一致**（画面、配音是 AI 就写 AI；配乐是自研就写原创合成，别一并写成 AI 生成）。

## ⑦ 合规（参赛/投稿必做）

- 画面**右上角常驻 AI 生成标识**，片头/片尾各有完整声明行；成片与封面都带标识。
- 留 `04-合规与AI工作流留痕.md`：模型名与版本（画面/视频/配音/配乐分列，非 AI 的写清「自研程序化」）+ 流水线示意 + 每条 JSONL 日志的路径与内容。多数 AI 赛事把「完整留存创作过程」写成硬性条款。
- **逐赛道读 AI 条款**，不要用一个赛道的禁令外推全部：同一活动里「AI 音视频赛道」是鼓励用 AI，而「原创小说赛道」可能明文要求真人原创、禁 AI 生成/续写/改写 ⇒ 后者一律弃投，别为了报名去签「本人独立创作」的承诺。
- 赛事常见硬约束：每人每赛道限 1 部、提交后不可换稿、不得植入广告/二维码/引流链接、封面不能为空（`video/mp4,video/mov`）。**这些在动手做片前就读清**，否则返工。

## ⑧ 成本

- i2v 是整条链里最贵的一段（按秒计），且只能整段重出。**先出 1 镜验链路，再批量**；文案/时间轴错了改脚本重剪（近乎 0 元），不要重跑生成。
- 老板已明确：视频模型花费过高时**暂停使用**，只做剪辑层调整；生图/TTS 降为「必要才跑」。新增重生成前先问一句。

## ⑨ 坑速查

| 现象 | 真因 / 解法 |
|---|---|
| i2v 提交后拿不到结果 | 缺 `X-DashScope-OssResourceResolve: enable`，或本地图没先上传成 `oss://` |
| 成片声音偏小 | 混音链漏 `loudnorm=I=-16:TP=-1.5:LRA=11` |
| drawtext exit 127 | 字体用了 `C:/Windows/Fonts/...` 绝对路径 → 拷到工作目录用相对路径 + `cwd` |
| 画面里出现乱码汉字 | 生成 prompt 没写 `no text`；中文只能后期压字 |
| 旁白被下一镜截断 | 只算 raw 时长没算 slot，漏了 `atempo` 微加速 |
| 片尾声明与实际不符 | 声明行必须逐项对齐生产方式，改完抽帧 VL 复核 |
| 批量生成中途失败 | 脚本按文件大小跳过已完成项，重跑即续 |
