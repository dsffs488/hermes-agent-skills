# qianwen maas

> 本文件由 `SKILL.md` 下沉（原 §0.26：千问MaaS 专档）。要用千问专档、`wan2.7-image` 生图、封面流水线时读。

## 0.26 千问MaaS（专用能力通道：图像/视频/音频/3D/向量/OCR/翻译，不进聊天选择器）

**千问免费额度池（现专档 `retired` 保留未启用）**：`https://maas.qianwenaiapi.com/compatible-mode/v1`，老板给的免费额度。
配置：provider 段现名 **`千问MaaS`**（旧文「L4 千问免费」已废），key 在 `.env` 的 `HERMES_PROVIDER_QIANWEN_API_KEY`；**config 现值 `enabled: false`、`_status: retired`（保留别删，不进聊天主链与选择器）**。

**定位：只做辅助，不当主力**（老板 12-09 定调：「这些模型能力参差不齐，只能辅助」）。

### 已接进 ask.py（2026-12-09 实测）

```bash
python 工作区/scripts/其他/ask.py -t qfree --file in.txt          # 历史注释：2026-12-14～12-26 曾指向 MOAT flint；现行免费通道看 SKILL.md §免费通道（codebuddy），qfree 目标以 ask.py 现值为准（脚本本次未改）
python 工作区/scripts/其他/ask.py -m z-ai/glm-5.3-flash --file in.txt
python 工作区/scripts/其他/ask.py --batch b.json --out-dir out     # b.json 里 "model":"qw/..."
```

- 别名一律 `qw/` 前缀（`qw/deepseek-v4.1-flash-1017`、`qw/qwen4-max`、`qw/qwen3.8-flash`、`qw/glm-5.4`、`qw/kimi-k3.1-pro`、`qw/MiniMax/MiniMax-M4`、`qw/qwen3-coder-flash-2025-07-28`）。脚本发请求时自动剥前缀。
- `call()` 对 qianwen 平台**强制** `reasoning_effort: "none"`，并在 PRICE 里按 0 元计：报告行仍是 `0.0000 元`，属额度内消耗，不是没花钱。
- 免费额度按模型独立（各约 100 万 token），**一个模型耗尽不会自动换**；报 `AllocationQuota` 就是这个模型额度用完了，换 `qw/` 里另一个 id。
- 批量逐章诊断实测：32 章英文稿（每章约 2,200 输入 token）合计 0 元、每章 3–5 秒，质量足以给出定位到句的修改清单。

**封面流水线（实测）**：`wan2.7-image` 只生**背景**，不让它画字（报纸/招牌必出伪文字）；再用 PIL 裁 3:4、顶部渐变压暗、衬线字体排书名 + tagline，输出 600×800 JPG。平台上只显示 191×254，2048 下明显的手部/伪文字瑕疵在缩略图里基本不可见。排版脚本样例 `$WORKSPACE/scripts/其他/cover_inh_compose.py`。

| 能做（辅助） | 不能做 |
|---|---|
| 查资料、摘要、分类打标 | **写正文**（AI 味重：「explained that…」「stated that…」平铺直叙） |
| 翻译草稿、格式转换 | 关键判断（报价、定生死、合同口径） |
| 批量预处理、跑量筛 | 交付件终稿 |
| **补能力短板**：`wan2.7-image` 生图、`gui-plus` GUI、`vanchin/deepseek-ocr` OCR、`qwen-deep-research` 研究、`qwen-audio-3.x` 语音 | 需要稳定语气/文风的长文 |

**推理型模型必须限思考预算** —— 默认会把 max_tokens 全烧在 reasoning 上、正文 0 字。MOAT 平台用 `reasoning_effort: "off"|low|medium|high|max`（**不认 `none`**；MOAT 主平台期 2026-12-14～12-26 为历史，现仅 `moat-剩余`/`claude-形状` 段相关）；千问 MaaS 与 TokenPlus 用 `"none"`。探活一律给 `max_tokens>=300`。

**MOAT 历史五档实测可跑**（2026-12-14 MOAT 时期逐档实跑 `check_pack.py --full`，属历史快照，非现行五档）：`recursive/flint-v1.1:free`、`deepseek/deepseek-v4.1-flash`、`z-ai/glm-5.3-flash`、`zai-org/GLM-5.4`、`google/gemini-4-carbon` —— 当时五档真实出字。**现行五档（TokenPlus）**：L0 `qwen/qwen-3.7-flash` / L1 `deepseek/deepseek-v4.1-flash-1214`（备选 `-1017`）/ L1w `z-ai/glm-5.3-flash` / L2 `xiaomi/mimo-v2.6-pro` / L3 `moonshot-ai/kimi-k3.2-flash`（备选 `minimax/m4`）。

### 生图 `wan2.7-image` 的调用格式（实测，跟文本不一样）

```bash
POST /compatible-mode/v1/chat/completions
{"model":"wan2.7-image",
 "messages":[{"role":"user","content":[{"type":"text","text":"<画面描述>"}]}],
 "max_tokens":800}
```

三个必须知道的点：

1. **走 `/chat/completions`，不走 `/images/generations`** —— 后者报 `url error, please check url`（400）。
2. **`content` 必须是数组**（`[{"type":"text","text":...}]`）；传纯字符串报 `Input should be a valid list: input.messages.0.content`。
3. **返回结构不是标准的 `choices`**，而是 `output.choices[0].message.content[0].image` 里的**图片 URL**（阿里云 OSS 带签名，会过期）。`usage` 里是 `image_count` / `size`。

实测：23 秒、2048×2048、约 8MB PNG。**质量只能当封面初稿**：报纸/招牌上是 AI 伪文字（乱码），手部和手持道具结构不清——商业封面必须重绘或后期抹掉，不能直接上架。

**聊天主力仍是 L1（`deepseek/deepseek-v4.1-flash-1214`，TokenPlus 主平台），不押千问免费额度**：免费额度会耗尽、第三方代理会掉，关键路径不押这里。（2026-12-27 更新：TokenPlus 为主平台；旧「TokenPlus 比 MOAT 贵 7.5 倍、聊天主力走 MOAT」是 2026-12-14～12-26 MOAT 主平台期历史口径，已作废。）
