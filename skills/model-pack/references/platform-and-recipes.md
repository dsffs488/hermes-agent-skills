# 平台与调用（清单状态 · 配方 · 环境变量作用域 · 合规红线）

> 本页吸收自：4 份已归档旧碎片（平台合规、七牛取价、调用配方、环境变量作用域；2026-12-08 合并后已删除）
> 真值指针：价 → `../prices.json`；配置 → `data/config.yaml`；key 只在 `data/config.yaml` / `data/.env`，**任何文档/回报/截图里不出现 key**。

## 1. 平台清单与状态（2026-12-27 核 config.yaml）

| 平台 | 端点 | 状态 | 定位 |
|---|---|---|---|
| **Command Code / MOAT** | `https://api.commandcode.ai/inference/v1`（OpenAI 兼容） | **历史主平台**（2026-12-14～12-26 为主平台；2026-12-27 起因「MoAT 跨国充值费率太高」切回 TokenPlus） | 非主平台；现仅 `moat-剩余`（`chat_completions`，含 flint/gemini-4-carbon 等）与 `claude-形状`（`anthropic_messages`）两段用剩余算力、用完即弃；境外调用走代理 |
| **TokenPlus（词元优选）** | `https://api.tokenplus.cn/v1`（OpenAI 兼容） | **主平台**（2026-12-27 起；国内平台，直连不走代理） | 现行五档段名 `l0-轻量`/`l1-主力`/`l1w-写作`/`l2-强判读`/`l3-定生死`（`name: TokenPlus`），`key_env: HERMES_PROVIDER_TOKENPLUS_API_KEY`；价见 `prices.json` |
| **七牛（qnaigc）** | 国内 `api.qnaigc.com/v1`／海外 `openai.sufy.com/v1` | **403 `account_billing_suspended` 停用** | 停用，不承担现役主链/备用路由（历史曾承担海外模型）；key 仍有效（`/models` 200） |
| **千问云（DashScope）／千问MaaS** | 理解/向量/重排 `maas.qianwenaiapi.com/compatible-mode/v1`；生成类直连 `dashscope.aliyuncs.com` | **专档 `千问MaaS` 为 `enabled: false`、`_status: retired`**（保留别删） | 不进 Hermes 聊天主链；以下千问媒体接口细节作历史/辅助参考 |

### 1.1 tokenplus 规范
- **无公开 RPM/TPM**，响应头无 `x-ratelimit-*`/`retry-after`——**不可预判限流**，实测 8 并发安全，自律 ≤8。**无额度查询 API**（`/v1/credits` 实测 404）→ 只能控制台 + 短信余额预警。
- 错误码：`402`=余额不足；**`429` 既可能请求过频也可能额度不足**；`403` 先查项目预算/密钥限额；`404`=model_not_found；`504`=上游超时。退避：`429/502/503/504` 指数退避（base 1s、上限 ~30s、加抖动）+ 切 fallback；`400/401/403/404/413` **不重试**。
- 显式 `models` 备选列表做 fallback（默认 `allow_fallbacks=true`）；**`session_id` 亲和 15 分钟**提升 prompt cache（缓存价约正价 1/20，长会话务必同会话连打）。推理模型 `max_tokens` 过小 = `content` 空。
- **portal 价目是三层，缺一层就会误判「无 cache 定价」**：`price_comparison` 里每条 `details` 带 `price_field` ∈ `input_price` / `cache_price` / `output_price`（cache 那条 `usage_key=prompt_cache_hit_tokens`）。判某模型有没有缓存价，只认原始 portal JSON 里的 `cache_price`；**只抓了 input/output 两层就断言「平台无该字段」是错的**——代价是把有缓存价的模型错杀出长会话主链。抓到全三层再算什么价，或直接用 `抓TP价目.py`（它三层都解析）。

### 1.2 七牛取价口径（单位错 1000 倍的坑）
两个端点缺一不可：① `GET https://api.qnaigc.com/v1/models`（Bearer key）只给 `id/context_length/max_tokens/service_status`，**无价**；② `GET https://web-api.qiniu.com/api/proxy/ai-inference/inapi/v2/models?order=asc&sort=rank&page=1&page_size=300`（公开、带 `Referer` 更稳，约 131 条）**有价 + 退休日 + 定价规则**；`keyword` 无效，过滤在本地做。
- **单位**：`pricing_rules_v2[0].details_v2` 里 `unit_price` 是**每 `unit_size` 个 token 的价**，不是每 token 也不是每百万：`yuan_per_M = unit_price × 1e6 / unit_size`（`unit_size=1000` 时就是 `×1000`）。直接当元/M 用会**小 1000 倍**；量级自检：国产 flash 输入应在 0.1–1 元/M。
- **终极校验是拿真实账单反解**：挑一次已知 `in=/out=` 与实扣金额的调用解二元一次方程；误差 1000 倍＝单位算错。
- **实付/原价/折扣三字段必须一起看**：只盯 `in_actual` 会把「原价下调」误判成「降价促销」；快照必须同时落 `in_base/out_base/discount`。
- 平价 `output/cache/ncache`；峰谷 `*_peak/*_offpeak` → 期望价 `E=(1-s)·offpeak+s·peak`，`s=0.21` 与 tokenplus 同口径才能比。**缺 `cache` 项时缓存读按输入价计**（显著高估总账）＝「无 cache 定价禁入长会话主链」的来源。
- **先过滤再比价**（「131 款」是宣传口径）：`output_modalities` 不含 `text` → 不是对话模型；`retirement_at` 非空 → 已排定下线；`service_status` 非 `available` → 不选。实测 131 → **可用文本模型约 37 条**。
- **海外模型国内池查不到价，去海外池**：`GET https://openai.sufy.com/v1/market/models?overseas=true`（Bearer key，实测 240 条，含 claude/gpt 全系）。**国内端点对海外模型输出硬顶 8192**（含 reasoning）→ 长正文走海外端点；判据：日志 `out=8192` 且正文为空＝撞顶。`ask.py` **无 `--site`**，指定端点用 `ask_key.py --site oversea`。
- **同模型跨平台归一化**（不做这步会漏掉一半重叠）：去厂商前缀（含 `minimax/minimax-m3` 重复前缀、`doubao-seed-2-1` vs `seed-2.1`）→ 去 `.`/`-`/`_` → 小写 → 日期统一 8 位；实测救回 **27 组**重叠（只按原 ID 配只能配出 20 组），结果见 `selection-and-pricing.md` §3.4。

## 2. 调用配方（三条）

### 2.1 curl
```bash
# tokenplus：模型列表 / 对话（含图像输入）
curl -s https://api.tokenplus.cn/v1/models -H "Authorization: Bearer $TOKENPLUS_API_KEY"
curl -s https://api.tokenplus.cn/v1/chat/completions \
  -H "Authorization: Bearer $TOKENPLUS_API_KEY" -H "Content-Type: application/json" \
  -d '{"model":"qwen/qwen-3.7-flash","messages":[{"role":"user","content":[{"type":"text","text":"描述这张图"},{"type":"image_url","image_url":{"url":"https://..."}}]}],"max_tokens":2000}'
# 千问云·理解/向量/重排（OpenAI 兼容）：$BASE/embeddings、$BASE/rerank，BASE=https://maas.qianwenaiapi.com/compatible-mode/v1
- 各能力路径（`…/api/v1/services/` 下 video-generation / image2video / 3d-generation / music-generation（403 需邀测）/ image2image / rerank / multimodal-embedding）查官方文档；在役媒体位 ID 见 `decision-notes.md`。
- **返回体解析**：图在 `output.choices[0].message.content[].image`（**不是** `output.results[].url`）。`usage` 位置因模型而异：图像生成类在**顶层** `response.usage`（按 `output_image_type` × 张数核价），**视频类才在 `output.usage`**（成本 = `output_video_duration × 单价`）。
- **多模态向量**（`qwen3-vl-embedding` / `tongyi-embedding-vision-*`）不支持 OpenAI 兼容，走 DashScope 原生；图像/视频/3D/音乐生成走兼容 base_url 会 **400**。专用翻译模型 `qwen-mt-flash`/`-plus` 只吃 `user`/`assistant` 角色（带 `system` 400）。
- **国内端点一律绕系统代理直连**（`dashscope.aliyuncs.com`/`maas.qianwenaiapi.com`/`api.tokenplus.cn` 走本机 7892 会超时或丢 TLS）：脚本内 `build_opener(ProxyHandler({}))`，shell 内 `NO_PROXY='*'`。

### 2.2 hermes CLI
```bash
hermes -z "只回答两个字：可以" --provider "l3-定生死" -m "moonshot-ai/kimi-k3.2-flash"   # 必须带 --provider
hermes -p <经理名> config set model.default <id>                        # 经理 profile 单独设
```
- **少了 `--provider` 就发给默认 provider** → `HTTP 404 model not found`；`provider: custom` 时必须删掉 `model.base_url`。改完**重启 gateway**，否则旧会话仍按旧 ID 发请求；**会话级覆盖**：会话自己存 `model` + `model_config.provider` + `gateway_runtime{provider,base_url,model}`，任一处是旧值就仍按旧模型计费（细则 → `slots-and-config.md` §2.3）。
- 换档后必须端到端实调一次，**两把 key 各调一遍**（GM 的 `TOKENPLUS_API_KEY_GM` + 经理的 `TOKENPLUS_API_KEY`）：模型在清单里 ≠ 这把 key 有额度。探针 `max_tokens=8`；`content` 空但 `reasoning_tokens > 0` = **调通了**。

### 2.3 ask.py
```bash
cd /d/agent/工作区 && python scripts/其他/ask.py -t <域> -L <级> "<prompt>" > _tmp/<活名>.md 2> _tmp/<活名>.err
echo "退出码:$?"; wc -c _tmp/<活名>.md     # 再 read_file 真读回
```
- **输出分两路**：正文走 stdout，`[用模] 类型→模型|耗时|in=…out=…|金额` 走 stderr。**文件里只有统计行 ＝ 正文为空**（推理 token 吃光预算），不是调用失败也不是权限问题；排障分开重定向再 `wc -c` 验正文非空。
- `--batch` 批次文件和 `--out-dir` **用 ASCII 名**（git-bash 把中文路径传给原生 python 会 FileNotFoundError）。
- **推理模型 `max_tokens` = 思考 + 正文，要正文 N 字给 ≥3N**（实测 Opus 5.5 要 4000 字：`9000` → 全计成 `reasoning_tokens`、正文 0 字；`32000` → 出 8500 字）。**只支持文本的模型别传图**（看 `input_modalities`）。
- **跨通道搬请求体**：两平台参数不通用——`enable_thinking` 仅千问云支持（搬到词元优选会 400），词元的 `reasoning` 千问云也不认；先落最小集 `model/messages/max_tokens/stream`。

## 3. 环境变量作用域（改了不生效怎么办）

**症状**：改了 `.credentials.yaml` / `.env` 里 provider 的 key 后，`delegate_task` 子代理立即报 `custom:<name> rejected your API key`（0.2s 秒败＝旧 key 被 401），但同 key 用 curl / 新起 `hermes` 正常。

**根因（2026-10-13 实证闭环）**：Hermes 的 secret scope 与 provider 配置是**按 agent 轮次在轮首建快照**——轮中改 `.env`、改 `config.yaml`（包括临时加 `key_cmd`）对**当轮**派工全部无效；**下一条用户消息触发的新轮自动重建即恢复**。**不需要重启网关**（10-13 22:05/22:07 两轮 401 → 22:10 新一轮同样配置直通）。

**判定法（三步分离「配置错」vs「快照陈旧」）**：① `curl -H "Authorization: Bearer <新key>" <base>/v1/models` 通 → key 没问题；② `hermes -z "回复OK" -m <model> --provider <name> --cli` 新进程通 → 是当前网关进程快照陈旧；③ 两关全过 → 不改任何东西，直接在**新轮次**派一次最小任务复验。

**派工链路验证 SOP（换 provider/换 key 后必做）**：① curl 验 key + `/v1/models` → ② 多轮 tool-calls 闭环冒烟 → ③ **等下一个用户轮次**再 `delegate_task` 派只跑 `echo` 的最小任务（当轮派＝必测旧快照，白跑）→ ④ 全过才宣布切换生效。

**已回滚的弯路**：`key_cmd`（`command_token_source.py`，`shell=True` 执行、stdout 即 token）曾当救急挂上——实证它和 config 一样受轮首快照限制、当轮不生效，且引入对外部脚本的常驻依赖（脚本挂＝整条 key 解析挂），**已撤**；`key_env` + `.env` 足够，不需要 `gateway restart`（scope 每轮重建，重启属过度操作）。

## 4. 合规红线

- **key 只留在 `data/config.yaml` / `data/.env`**：用「文件仅本人可读 + 备份排除 config + 任何文档/回报/截图里不出现 key」管。**`${ENV}` 可以用在 `api_key` 上**（2026-12-08 实测纠正：`hermes_cli/config.py:1441 _expand_env_vars` 会递归展开，本机 7 个 provider 里 6 个就是 `${ENV}` 且正在跑）。真正的坑：**ENV 变量名写错/未定义时静默展开成空串 → 401，报错像「key 无效」**，所以改完 key 必须实测一次真实调用。
- **免费额度只给经理/子代理，不给总经理（GM）**——GM 走词元优选通道；主链禁用免费 token。
- **免费额度机制**：每模型独立、用尽**不自动切换**模型；**仅抵实时推理**（不抵 Batch/调优/部署/自定义模型/PAI-DSW/OSS）；**90 天**过期作废不补发；主账号/RAM 共享；仅华北2（北京）。权益页逐模型「**免费额度用尽即停**」开关＝隔离杠杆（批量开、主力关；用尽返回 400 `AllocationQuota.FreeTierOnly`）。
- **key 语义**：`sk-sp-`（Token Plan 专属）不消耗免费额度，但 **Token Plan 数据用于模型优化 + 严禁自动化调用（仅限交互式），违者封 Key**；通用 `sk-ws-`/`sk-` 消耗免费额度。抵扣顺序：免费额度 ＞ 资源包 ＞ 按量付费，**没有「跳过免费直扣按量」开关**。
- **探针纪律**：异步接口只要**通过参数校验就真建任务**（不会因「输入草率」自动取消）→ **探在不在时输入必须故意缺字段/给非法 URL**。
- **任务对账（核账权威手段，只读零成本）**：`GET …/api/v1/tasks?page_no=1&page_size=100` 列任务、`/tasks/{task_id}` 查 `output.usage`；**`status=FAILED` 不计费、不耗免费额度**（实测 4 例＝0 计费），不用等控制台就能自己核账。
- **内容审核全自动**（输入+输出），`DataInspectionFailed`＝改 prompt；反复试探边界＝滥用检测。思考模型默认开思考、按输出价计费 → 高频/批量显式 `enable_thinking:false`。**Batch** 费用 = 实时价 50% 但**不抵扣免费额度**。
- **429**：千问云 RPM/TPM 账户级（所有 key + 业务空间共享），`RPS=RPM/60`，突发即 429、一分钟重置；七牛按 UID 限流时**换模型无效**（`UID rate limit reached`），只能等配额重置。

---

## 5. 补遗（2026-12-08 从旧碎片并入，原文未改）

### 5.1 千问云 key 与权威清单（承 §2）
- **千问云的 key 就是阿里云百炼（DashScope）原生 key**：假 key → `401 InvalidApiKey`；真 key 直连 `dashscope.aliyuncs.com` 通过。**所以生成类不需要另配 key，也不需要「申请开通」另一套凭据。**
- **权威可调用清单 = 百炼原生** `GET https://dashscope.aliyuncs.com/api/v1/models?page_size=200&page_no=N`（Bearer `$QIANWEN_API_KEY`，实测 200）→ **354 个模型**，比兼容网关 `maas…/compatible-mode/v1/models`（**176**）多 **210** 个。落盘：`_模型选型\平台模型ID-百炼原生.txt`。**生成/媒体类一律以 354 清单为准。**
- maas 网关只暴露 176 个兼容模型，且**只转发部分原生路径**（`video-generation/video-synthesis` 转发 200，`multimodal-generation/generation` 返 404）→ **生成类直连 `dashscope.aliyuncs.com`，别走 maas。**

### 5.2 媒体位实测可调 ID（2026-10-15，承 §2.1）
| 能力 | 实测可调 ID | 实测不可调（别用） |
|---|---|---|
| 视频 | `wan2.7-i2v`·`wan2.7-t2v`·`wan2.2-i2v-flash`·`wan2.6-i2v(-flash)`·`wan3.0-video(-prime)`·`happyhorse-1.1-i2v/t2v`·`MiniMax/MiniMax-H3`·`kling/kling-v3-*`·`vidu/viduq3-*`·`pixverse/pixverse-v6-*` | —（清单内无「t2v 只文本」陷阱） |
| 图像编辑 | `wanx2.1-imageedit` **0.14 元/张（免费 500 张）**·`wan2.5-i2i-preview` 0.20（免费 50 张）·`wan2.7-image(-pro)` | **`qwen-image-edit`/`-plus`/`-max` 全不可用**（两清单均无，`Model not exist`） |
| 数字人 | `videoretalk` 0.08/秒·`pixverse/pixverse-lipsync` 0.12/秒·`wan2.2-s2v`(+`wan2.2-s2v-detect`) | **`liveportrait` 不可用**（`Model not exist`，虽 THEval 榜第一） |
| 音乐 | —（需逐模型邀测） | **`fun-music-v1`/`-preview` → 403 AccessDenied（需邀测开通）** |
| 3D | `Tripo/Tripo-H3.1`·`Tripo/Tripo-P1.0`（**必须带 `Tripo/` 前缀**） | 字面 `Tripo-H3.1`（无前缀）不存在 |
| 向量/重排 | `qwen3-vl-embedding`·`tongyi-embedding-vision-flash(-plus)`·`qwen3-rerank`·`qwen3-vl-rerank`·`qwen3.7-text-*` | 字面 `tongyi-embedding-vision`（无 `-flash/-plus`）不存在 |
| TTS | `qwen3-tts-flash`·`MiniMax/speech-2.8-hd`·`qwen-audio-3.0-tts-plus`·`qwen-audio-3.1-tts-flash`/`-next` | **`qwen-audio-3.1-tts-plus` 无此 ID**（「plus 级」用 3.0-plus） |

### 5.3 实测报错 = 最准的参数规格（2026-10-15 实抓，比文档可靠）
| ID | 真实参数要求（实测报错回推） |
|---|---|
| `wan2.7-i2v` | 必填 **`input.media`**（不是 `img_url`）；`parameters.resolution` 仅接 `720P`/`1080P` |
| `wan3.0-video-prime` | 可纯文生视频（`input.prompt` 即可）；实测 **5s / 1080P / 30fps → ¥9** |
| `MiniMax/MiniMax-H3` | 纯文本场景**必须显式给 `parameters.ratio`**（16:9/4:3/1:1/3:4/9:16/21:9，不能 `adaptive`） |
| `videoretalk` | 必填 **`input.video_url`——它是视频驱动，不是图片驱动**（图驱动的对口型用 `pixverse-lipsync` / `wan2.2-s2v`） |
| `paraformer-v2`（异步转写） | `input.file_urls` 传数组；URL 无效 → `SERVER_ERROR`、`usage={}` |

### 5.4 MiniMax-H3 官方参数规格（2026-10-15 抓官方文档，实测对齐）
来源：`help.aliyun.com/zh/model-studio/minimax-video-generation-api-reference`。
- 端点：官方示例 `POST https://{WorkspaceId}.cn-beijing.maas.aliyuncs.com/api/v1/services/aigc/video-generation/video-synthesis`；通用域 `POST https://dashscope.aliyuncs.com/api/v1/services/aigc/video-generation/video-synthesis` 实测可达（探针返回「参数校验失败」而非 Model not exist → 路由存在）。
- 必带头：`X-DashScope-Async: enable`（异步必需）、`Content-Type: application/json`、`Authorization: Bearer $QIANWEN_API_KEY`。
- `input.prompt` 必选，≤ **7000 字符**；`input.media[]` 可选，元素 `{type, url}`，类型 `first_frame`(≤1)/`last_frame`(≤1)/`image_url`(参考图 ≤9)/`feature`(参考视频 ≤3)/`driving_audio`(参考音频 ≤3)，**图生视频与多模态参考生视频互斥**。
- `parameters.resolution` **必选**，仅 **`768P`/`2K`** —— ⚠️ **没有 1080P**（要 1080P 只能走 `wan3.0-video-prime`）；`parameters.ratio` 文生视频必填且不能 `adaptive`、图生视频恒为 `adaptive`；`parameters.duration` **必选整数 [4,15] 秒**（按秒计费）；`watermark` 默认 `false`。
- 素材约束：图 JPG/JPEG/PNG/WEBP/HEIC/HEIF，边长 [256,5760]px，宽高比 [0.4,2.5]，≤30MB；视频 MP4/MOV，H.264·H.265+AAC·MP3，单段 [2,15]s 总 ≤15s，[23.976,60]fps，≤50MB；音频 WAV/MP3，单段 [2,15]s 总 ≤15s，≤15MB。
- **2K 档单价未取得（以百炼控制台为准，勿编）**；任务 24h 有效。

```bash
# 文生视频最小可用请求体（ratio 必须给具体值）
curl -s https://dashscope.aliyuncs.com/api/v1/services/aigc/video-generation/video-synthesis \
  -H "Authorization: Bearer $QIANWEN_API_KEY" -H "Content-Type: application/json" -H "X-DashScope-Async: enable" \
  -d '{"model":"MiniMax/MiniMax-H3","input":{"prompt":"..."},"parameters":{"resolution":"768P","ratio":"16:9","duration":5,"watermark":false}}'
# 图生视频（首帧）——此时 parameters 里不要给 ratio
#   "input":{"prompt":"...","media":[{"type":"first_frame","url":"https://..."}]}
```

### 5.5 千问云生成类端点与返回体（承 §2.1）
```bash
# ★图生图/文生图（qwen-image-3.x 系）——2026-10-15 端到端验收通过
curl -s https://dashscope.aliyuncs.com/api/v1/services/aigc/image-generation/generation \
  -H "Authorization: Bearer $QIANWEN_API_KEY" -H "Content-Type: application/json" \
  -H "X-DashScope-Async: enable" \
  -d '{"model":"qwen-image-3.0","input":{"messages":[{"role":"user","content":[{"text":"..."}]}]},"parameters":{"size":"1024*1024","n":1,"prompt_extend":false,"watermark":false}}'
# 轮询（15s 一次；实测 qwen-image-3.0 1024×1024 约 15.6s 完成）
curl -s https://dashscope.aliyuncs.com/api/v1/tasks/{task_id} -H "Authorization: Bearer $QIANWEN_API_KEY"
```
- 旧世代（`z-image-turbo` / `qwen-image-plus·max` 系）仍走 `POST …/services/aigc/text2image/image-synthesis`；qwen-image-3.x 若要同步模式走 `POST …/services/aigc/multimodal-generation/generation`（异步更稳，推荐）。
- 其余路径：数字人 `…/services/aigc/image2video/video-synthesis`；3D `…/services/aigc/3d-generation/generation`；音乐 `…/services/aigc/music-generation/generation`（当前 403，需邀测）；图像编辑 `…/services/aigc/image2image/image-synthesis`；原生重排 `…/services/rerank/text-rerank/text-rerank`；多模态向量 `…/services/embeddings/multimodal-embedding/multimodal-embedding`。
- **状态机**：`PENDING → RUNNING → SUCCEEDED / FAILED / CANCELED`；建议 **15s** 轮询；`task_id` **24h** 有效。
- **429**（限流，按**主账号**合并，不同模型额度独立）：`Requests rate limit exceeded` / `Allocated quota exceeded` / `Request rate increased too quickly`，**通常 1 分钟内自恢复** → 指数退避。
- 请求失败不产生费用、不耗免费额度；图像按**成功张数**计费。

### 5.6 千问云理解/向量/重排的补充（承 §2.1）
- embedding 单次 ≤20 行、单行 ≤128K；`dimensions` 可指定（如 1024）。
- **专用翻译模型语言方向**走顶层 `translation_options: {"source_lang":"Chinese","target_lang":"English"}`，不给则自动识别。
- Batch（文件式提交）覆盖：文本生成/多模态理解/向量/重排。
- **能力位去留靠对照实测，不靠直觉**：同一任务取 3–6 个**差异化**样本（文学/网文 · 英文口语 · 术语密集的正式文本）双跑「专用模型 vs 通用主力」，按「谁更地道/更准」计胜负并同时比价。经验格局：专用 MT 只在**术语锁定**（`retention money`、`inclusive of taxes` 这类合同术语）上更标准，文风/口语输给通用大模型，价格还更贵——**先测后留，别因为「专用」就默认更强**。
- **UA `DashScopeUserBot` 会被部分第三方站拦截**（抓取场景注意）。

### 5.7 千问云免费额度细节（承 §4）
- 注册自动发放：文本类累计 >7000 万 token，**每模型约 100 万、独立不互通、用尽不自动换模型**；同主体重新注册不可再领；未到账去权益页「去认证」。
- 不可抵扣：Batch 批量调用、**内置工具**、微调、部署、自定义模型。
- 查询：权益页 `platform.qianwenai.com/home/benefits`（维度：可用/即将过期 7 天/余额偏低 ≥80%/不可用）或 CLI `qianwen usage free-tier --format json`（逐模型剩余+到期，分钟级延迟）。CLI=OAuth 设备码，**须老板本人浏览器 SSO 一次**（`qianwen login`），会话与 API key 两套凭证。
- 活动：OPC 每日登录送 2000 积分；按月账单满返券（用 20 返 20，最高返 200 元）；**Night Plan 22:00–08:00 Qwen3.8 系 4 折**；邀请有礼至高 1000 元。优惠券自动优先抵即将过期券、不可提现/延期、每账号 ≤50 张。活动方有权变更。**额度池现金价值仅 ¥100–200，真金在活动权益，别为额度过度设计。**
- 典型额度：图像 `z-image-turbo` 100 张、`wanx2.0-t2i-turbo` 500 张、`qwen-image-3.0*` 10 张；视频 `happyhorse*` 10 秒、`wan2.x` 50 秒、数字人 100 秒、人脸 1800 秒；TTS/ASR 各 1 万字符 / 3.6 万秒；向量/重排各 100 万 token；第三方托管模型无额度。
- GM 用 `qwen3.8-flash` 必吃其自带 ~100 万额（混合价计 ≈¥1 量级），如实向老板报量级即可，不再想办法绕。

### 5.8 词元优选的历史定性与计费（承 §1.1）
- **老板定性演变（2026-10-15）**：日间曾判「新平台不稳禁作 GM 主链」；当晚老板与客服谈定 **SLA（出一次故障赔 ¥500 代金券）**后推翻前判，拍板 **GM 主力＝词元优选（GM 专属新 key），fallback 千问云保底**。
- 计费：flash 折后 ¥0.5 入 / ¥2 出 / ¥0.02 缓存每 M；无常规免费额度；首充赠代金券活动 2026-10-10~11-11（最高 30%、上限 1000 元、180 天、全场通用）。
- 显式 fallback 链示例：`qwen-3.8-flash → glm-5.3-flash → qwen-3.7-flash`。
- `session_id` 亲和命中 prompt cache 看 `prompt_cache_hit_tokens`。

### 5.9 七牛取价的补充路径（承 §1.2）
- QINIU key 在 `Hermes/data/.env` 的 `HERMES_PROVIDER_QINIU_*_API_KEY`（`config.yaml` 里是 `${...}` 占位，不是明文）。
- **两条独立判据都要保留**：**`/v1/models` 里没有 ≠ 不能用**（实发 `max_tokens:1` 看返回码）；**国内池没有价 ≠ 查不到价**（换海外池端点再查一次）。
- **价格不必登录也能拿到：七牛海外商品按厂商官网标价（USD）实时同步、不额外加价**（它赚的是自己拿货的批发差）。取价路径是「官网价 × 汇率」，不是去爬 portal 订阅页：
  - Anthropic：`curl -sSL https://www.anthropic.com/pricing`，静态 HTML，正则抓 `Input $X / MTok`、`Output $X / MTok`、`Prompt caching Read $X`。每个价格块把**模型名放在末尾**，容易错位一格，对齐时以名字为锚。
  - OpenAI：`developers.openai.com` 对 curl 返 403，改 `browser_exec` 打开，或从 Artificial Analysis 模型页取。AA 模型页 URL 是 slug 形式（`/models/gpt-6-2-sol`），未收录的小型号会 404——**404 不等于不存在**，回官网再试。
- **拿到价必须交叉验证一次**：用旧台账里的「50K 输入 + 5K 输出单次成本」反解二元一次方程得单价，与官网 USD×汇率比，误差应 <5%（实测反推 13.8/69 元/M vs 官网 13.35/66.75，差 3%＝汇率波动）。对不上就是七牛加价或型号不同，不能当官网价用。
- `portal.qiniu.com` 全路径跳 SSO、`www.qiniu.io` 是 OpenResty 默认页、`qiniu.com/en` 回跳中文站——这些只阻断「读 portal 订阅页」，**不阻断取官方价**，别因为爬不到 portal 就去要老板登录。
- 海外版若按美元标价，先换算成人民币再和国内平台比：汇率现查 `curl -s https://open.er-api.com/v6/latest/USD`，回复里注明汇率取值时刻与含税口径。
- **账单反解的误差判读**：误差稳定在一个固定百分比（实测 Opus 5.5 解析 27.6/138 元/M，三次真实调用 in/out=20961/25228、15/3、14/45 反解误差稳定在 3.4%）＝系统性折扣/汇率，是正常的；误差是 1000 倍就一定是单位算错。
- **过滤明细（实测 131 条）**：48 条带退休日、33 条非文本输出、4 条非 available → **真正可用文本模型约 37 条**。对老板汇报用「过滤后 37 款」，不能用平台宣传的 131 款。
- 归一化对照示例：`qwen/qwen-3.7-flash`↔`qwen/qwen3.7-flash`、`moonshot-ai/kimi-k3.1-pro`↔`moonshotai/kimi-k3.1-pro`、`minimax/m3`↔`minimax/minimax-m3`、`deepseek/deepseek-v4-flash-0731`↔`deepseek/deepseek-v4-flash-20260731`。
- **免费额度吃干方案（方案 C）——状态：未拍板·已搁置**（老板 10-15 晚拍板 GM=词元优选，本方案仅留作千问云免费额复活时备用）：① 派工改道（经理档案 model + 主配置 delegation 从 tokenplus 切 `custom:qianwen` 通用 key，tokenplus 降级为应急备胎）② 停付线（权益页把所有派工候选模型批量开「免费额度用尽即停」＝派工零现金消耗；GM 的 `qwen3.8-flash` 不开）③ 到期优先轮转（按到期日升序、剩得多优先烧；报 `AllocationQuota.FreeTierOnly` 或剩余 <20% 就轮换出池）④ 守望（老板 `qianwen login` 后挂 cron 每日跑 `qianwen usage free-tier --format json`，报「快过期+剩得多」清单驱动轮转）⑤ 大批量文本可走 Batch（实时价 50%，但免费额度不可抵 Batch）与夜间 4 折窗口叠加省钱。

### 5.10 成本速算（先算再干，承 §2）
| 场景 | 公式 | 例 |
|---|---|---|
| 图像 | 张数 × 单价 | 50 张草稿（`qwen-image-3.0` 0.18）= **¥9**；50 张封面成品（`qwen-image-3.0-pro` 2k 0.5）= **¥25**；专用编辑 `wanx2.1-imageedit` 0.14（**免费 500 张**） |
| 视频 | 秒数 × 单价（部分模型=输入+输出秒数合计） | 30 秒 768P（`MiniMax/MiniMax-H3` 0.5）= **¥15**；30 秒 1080P（`wan3.0-video-prime` 1.8，合计计费）= **¥54** |
| TTS | 汉字数 ×2 ÷10000 × 单价 | 1 万字小说 ≈ 2 万字符 ×0.8 = **¥1.6** |
| ASR | 秒数 × 单价 | 60 分钟音频（`fun-asr-flash` 0.00022）= 3600×0.00022 = **¥0.79**；极省 `paraformer-v2` = **¥0.29** |
| 向量 | token ÷1e6 × 单价 | 100 万 token 灌库 = **¥0.125**（Batch 半价 ¥0.0625） |
| 理解（多模态） | 输入 token ÷1e6 × 输入价 + 输出 ÷1e6 × 输出价 | 100 张图（~1.5K token/张）用 qwen-3.7-flash ≈ 0.15M×0.13 = **¥0.02** |


## Command Code / MOAT 接入（历史：2026-12-14～12-26 为**主平台**；2026-12-27 起仅留 `moat-剩余`/`claude-形状` 烧剩余算力）

老板 2026-12-14 决定：主力换成 Command Code 的 MOAT 会员（原话「tokenplus 的 token 质量太差、响应比任务还长」）。（**历史决策**：2026-12-27 老板以「MoAT 跨国充值费率太高」为由切回 TokenPlus 主平台；本节以下 yaml、代码、价格与代理规则均为 2026-12-14～12-26 历史记录，其中端点与 key 现仅供 `moat-剩余`/`claude-形状` 两段用剩余算力时参考。）

### 端点与 key（MOAT 历史配置示例）
```yaml
base_url: https://api.commandcode.ai/inference/v1     # OpenAI 兼容（历史主平台默认；现仅 MoAT 剩余/Claude 形状 段使用，非主平台）
base_url: https://api.commandcode.ai/inference        # Anthropic 兼容（Claude 系专用）
api_key: ${HERMES_PROVIDER_COMMANDCODE_API_KEY}       # 在 Hermes/data/.env
api_mode: chat_completions
```

### 四个必踩的坑（都实测过）

1. **`reasoning_effort` 不认 `none`**。传 `none` 直接 400：`expected one of "off"|"low"|"medium"|"high"|"xhigh"|"max"`。要关思考写 `off`，不是 `none`（tokenplus/千问那边才是 `none`）。
2. **Cloudflare 拦 urllib 默认 UA**，返回 `403 error code: 1010`。任何自建探活脚本必须带正常 `User-Agent`，否则看起来像 key 坏了。`requests` 默认 UA 能过，裸 `urllib` 不能。**2026-12-20 补第二条同因**：**走 7890 代理**也回 1010——MoAT 境内可直连，探活用 `ProxyHandler({})` + `User-Agent: Hermes/1.0 (model-pack probe)` 实测六档全 200。判据：**先假设是自己的请求头/代理不对，不要先判模型不可用**；`探测可调性.py` 是现成范本。
3. **Claude 系挂 OpenAI 端点报 400 `not supported on this endpoint`**：模型 ID 是 `claude-opus-5-5`（**不带 `anthropic/` 前缀**），且只能走 `/messages`（带 `anthropic-version: 2023-06-01`）。**能不能用取决于代理出口地区**：香港节点报 `permission_error: provider refused`，**切台湾节点后 Opus/Sonnet/Haiku 5.5 全部 2–3 秒正常返回**；GPT 全系（6.3/6.2/6.1/6）代理直连都通。→ 别把单系列的地区性失败写成「账号级限制」。
4. **偶发 `ConnectionResetError 10054`**：个别请求（实测 Qwen4-Max）会断一次，重试即通。不是配置问题，重试逻辑要留着。

### 可调用性矩阵（清单里有 ≠ 调得到）

**原则**：价格表、`/models`、榜单给出的 id 都只是**候选**。把候选变成「可选项」的唯一动作是**真打一次请求**——而且**必须打对这个 id 真实所在的平台**。

**最贵的教训：单平台测全部会批量假死。** 一轮在 MOAT 单平台上测 31 个 id，报出「约三分之一回 400 unsupported」，看起来证据链完整、每处引用都很自信；扩到四平台（MOAT / TokenPlus / DeepSeek 官方 / 千问）重测后 **真·调不通 = 0 个**——那批 400 里绝大多数是**拿 TokenPlus/七牛的 id 去问 MOAT**。同一 id 换平台结果相反是常态：`minimax/m4`、`kimi-k3.1-pro`、`qwen-3.8-max`、`deepseek-v4.1-flash-1017` 在 MOAT 全 400、在 TokenPlus 全 200。所以矩阵的键必须是 **(平台, id) 复合键**，不是裸 id。

**三个假死来源，判死前逐个排掉**：
1. **`prices.json` 的 `platform` 字段写错**——它是「该 id 属于哪个平台」的唯一真源，标错就会拿错端点去问，症状与「模型被下架」一模一样。（实例：`anthropic/claude-opus-5.5` 被标成 MOAT，实际在七牛，误判为「唯一真·调不通」。）
2. **拿 `content` 是否为空当判据**——推理型模型在 `max_tokens` 小的时候会把预算全花在 reasoning 上，`content` 恒空但 HTTP 200。用「输出非空」判活会让整批模型假失败（实测 15/15 全报失败，改成只认状态码后 14/14 通过）。**判活一律只看 HTTP 状态码**；要看证据就读 `reasoning_content`，或直接把 `max_tokens` 给到 ≥300。
3. **平台 `/models` 列表里查不到就判没有**——列表不是白名单，别名/未公开 id 仍可能可用（TokenPlus 的 `qwen/qwen-3.8-flash` 不在列表、实测 200）。

做法（`py 技能/model-pack/scripts/探测可调性.py`，四平台并发，数百条约 2–3 分钟）：
1. 按 `prices.json` 每条的 `platform` 字段选端点，逐 (平台, id) 发最小请求；`max_tokens` 给 **≥300**。
2. 记录**状态码 + 错误体首行**，落 `工作区/_数据/可调性矩阵-<日期>.json`。
3. `cp` 快照到 `技能/model-pack/data/callable-<日期>.json`，`评分.py` 用 `{(platform,id): state}` 复合键查，只把 `unsupported` 判死；没测过的平台（如七牛无余额）记 `unknown`，**照常参与排名并标 `tier_block='本机未测'`**——「没验」≠「不能用」。

**另一支必跑的脚本**：`py 技能/model-pack/scripts/config模型实测.py` —— 上面测的是「平台有什么」，它测的是「`config.yaml` 里写了什么」，逐个 (provider 段, model) 真打一遍，顺带校 `model.provider` 与 `providers:` 键是否对得上。两关都绿才算没把死模型写进配置。

**失败码判别（判错会得出完全相反的结论）**：

| 回包 | 含义 | 处置 |
|---|---|---|
| 200（`content` 空也算） | 可调 | 进候选池；空内容只是预算给了思考 |
| 400 `Model ... is not supported on this endpoint` | 该 id 在此端点不提供服务 | 标 dead，**唯一算「不可用」的一种**；但先确认这个 id 是不是本属于别的平台（见上「三个假死来源」） |
| 400 `expected one of "off"\|"low"...` | `reasoning_effort` 传了 `none` | 改 `off`（MOAT 专用写法） |
| 400 `The product is not activated` / `Model not exist` | 平台未开通该商品 / 平台真没这个 id | 前者去控制台开通，后者才是没有 |
| 403 `error code: 1010` | Cloudflare 判 bot = **你没带 UA**，不是 key 坏 | 加 `User-Agent` 重试 |
| 403 `account_billing_suspended` / `Model access denied` | 账户欠费停用 / 该 key 无此模型权限 | 欠费＝充值即可用，**不判死**；权限＝换 key 或开通 |
| `region` / `permission_error: provider refused` | 代理出口地区 | 换节点重测，**不写进结论** |
| 429 | 限流 / 额度 | 降速重试；**模型存在，不算死** |
| 超时 / `SSL: UNEXPECTED_EOF_WHILE_READING` / `ConnectionResetError` | 代理或 TLS 抖动 | 重试一次；**不要写进「调不通」计数** |

**同一模型多种 id 写法要分别测**：`minimax/m4` 回 400、`minimax/minimax-m4` 回 200，是同一个模型两种写法。id 写错与模型下线在回包上分不开，只有并测才能定位——这也是「别相信价格表里的 id 拼写」的来源。

**换掉一个推荐必须 grep 全库**：被否掉的 id 会散落在 L0 记忆 / SOUL / L1 / SKILL.md / 多个 references 里，**只改一处等于没改**。做法：`grep -rn "<旧 id>" 记忆/ 技能/ 配置/` 列出全部命中点逐个改，改完复跑 `check_doc_numbers.py` + 体系门禁。**改原句，不许用「更新：其实……」追加在旧结论下面**——追加等于留下两条互相矛盾的现役口径。

### 网络（MOAT 境外平台规则）：MOAT 调用走代理；TokenPlus 国内直连
本机 `HTTP(S)_PROXY=127.0.0.1:7890`。**探测/自建脚本测 MOAT 等境外站若用 `--noproxy '*'` 直连会误判"用不了"**——Claude 那次错判就是这么来的。对 MOAT 的"某模型不可用"结论，都要在**走代理**的前提下复测一次再下。偶发 `ConnectionError`/`SSL EOF` 是代理抖动，**重试一次基本就通**，不要当模型故障。**（注意：此条只针对 MOAT 等境外端点；现行主平台 TokenPlus `api.tokenplus.cn` 为国内平台，直连不走代理。）**

### 已验证可用的模型（2026-12-14 逐档实跑通过）
`deepseek/deepseek-v4.1-flash`、`xiaomi/mimo-v2.6-pro`、`xiaomi/mimo-v2.6-flash`、`z-ai/glm-5.3-flash`、`zai-org/GLM-5.3`、`Qwen/Qwen4-Max`、`minimax/minimax-m4`、`google/gemini-4-carbon`、`google/gemini-4-argon`、`stealth/glyph-cluster:free`

### 拉 MOAT 平台全量模型名（MOAT 历史/剩余池拉法：实时 `/models`，2026-12-25 实测 119 款）

查 MOAT 上能用的模型时**实时拉一次**，别背价表（价表 117 条 ≠ `/models` 119 条）。MOAT key 在 `$HERMES_DATA/.env` 的 `HERMES_PROVIDER_COMMANDCODE_API_KEY`（**MOAT 历史拉法，现仅用于 `moat-剩余`/`claude-形状` 段；TokenPlus 主平台拉目录改用 `HERMES_PROVIDER_TOKENPLUS_API_KEY` 打 `https://api.tokenplus.cn/v1/models`**）：

> **2026-12-25 快照**：`data/moat-catalog-20261225.json` 119 款（12-20 为 115）。新增 4 个：`claude-opus-5-6`、`claude-sonnet-5-6`、`subquadratic/subq-savant-1.5`、`tencent/hy4.1-flash`；无下架。新增 4 个**尚无 MOAT 价**（价表停在 12-14）→ 要报价得老板在 `commandcode.ai/settings/moat` 导一次表。

```python
import re, json, urllib.request
env = open(r"$HERMES_DATA/.env", encoding="utf-8").read()
key = re.search(r'HERMES_PROVIDER_COMMANDCODE_API_KEY="?([^"\n]+)', env).group(1).strip()
req = urllib.request.Request("https://api.commandcode.ai/inference/v1/models",
                             headers={"Authorization": "Bearer " + key, "User-Agent": "curl/8.0"})  # 无 UA → CF 403 1010
d = json.loads(urllib.request.urlopen(req, timeout=30).read())
print(len(d["data"]))  # 119（2026-12-25）
json.dump(d, open(r"$AGENT_HOME/_tmp/models_raw.json", "w", encoding="utf-8"), ensure_ascii=False)
```

- 每条字段：`id / name / context_length / supported_endpoints`。**`supported_endpoints` 必须先看**：12 个 claude 只有 `/messages`（走 chat/completions 必 400；id 是裸名 `claude-*` 无 vendor 前缀），gpt-6*/6.1*/6.2*/6.3* + gpt-5.3-codex/5.4/5.5/5.6-* 等 18 个只有 `/chat/completions`，80 个 chat+responses，4 个三端全有，1 个 chat+messages。
- 按 vendor 前缀可数：`deepseek/`(7) `Qwen/`(12) `google/`(9) `meta/`(9) `moonshotai/`(6) `zai-org/`(6) `z-ai/`(2) `xai/`(3) `xiaomi/`(3) `tencent/`(4) `stepfun/`(3) `thinkingmachines/`(4) `MiniMaxAI/`(3) `minimax/`(2) `inclusionai/`(2) `nvidia/`(2) `subquadratic/`(2) `stealth/`(2) `amazon/`(1) `mistral/`(1) `meituan/`(1) `ornith/`(1) `sakana/`(1) `recursive/`(1) `reflection/`(1)。**`claude-*` 与 `gpt-*` 是裸 id，没有 vendor 前缀**。
- 免费 5 个（`:free` 后缀）：`recursive/flint-v1.1:free`、`reflection/beam-contributor:free`、`stealth/crux-alpha:free`、`stealth/glyph-cluster:free`、`subquadratic/subq-savant-1.4:free`。
- **`/models` 里有 ≠ 能调**（仍要实发请求，见 SKILL §0.24 #6）；价表里有、`/models` 没有的（如 Muse Ember 1.1 历史条目）也不要照价表直接启用。
- 预算/长度判断用 `context_length`（gpt 系 400k–1.05M、claude 1M、claude-haiku-4-5-20251001 200k）。

### 自检器的两个假警报（不是配置错，先查这里再改配置）

`check_pack.py` 报 FAIL 时，先分清是「你真的配错了」还是「检查器判据过窄」——两种都出现过，盲改配置会把对的改错：

1. **`models = [...]（期望含 X）`**：检查器把「只允许一个模型」当成默认，挂多个备选池就误报。档位里挂候选池（`models: [主, 备1, 备2]`）是正当用法，判据应是**默认模型在池里即可**，不是列表必须等于单元素。
2. **`HTTP 403 error code: 1010`**：这是 Cloudflare 判 bot，不是 key 坏、不是模型下线。检查器用裸 `urllib` 且没带 `User-Agent` 就会被拦（`requests` 默认 UA 能过）。给探活请求加 `User-Agent` 即可。
3. **`SSL: UNEXPECTED_EOF_WHILE_READING`**：境外平台走本地代理时的 TLS 抖动，重试即通；不是配置错。

判据：遇到上面三类，**先拿同一 key/同一模型用 `requests` 或 `curl --noproxy '*'` 手打一次**。手打通 → 是检查器的事，改检查器；手打也不通 → 才是配置/key 的事。

### `reasoning_effort` 的合法值因平台而异（跨平台搬配置必炸）

| 平台 | 关思考写法 | 传错的表现 |
|---|---|---|
| Command Code / MOAT | **`off`** | 传 `none` → 400 `expected one of "off"\|"low"\|"medium"\|"high"\|"xhigh"\|"max"` |
| tokenplus / 千问云 | `none` | — |

所以 `providers.<档>.extra_body.reasoning_effort` **不能从旧档直接拷**（MOAT 的 `off` 为该平台历史/剩余段专用写法；现行 TokenPlus 用 `none`）。新建档一律先用手打一个最小请求验一次，再写回 config。

### 价格口径（以下均为 MOAT 历史会员口径，2026-12-14～12-26；现行 TokenPlus 按 token 人民币实付，价见 `prices.json`）
- MOAT 页给的是**会员实付价**；`pricing-limits` 页给的是 **list 价（at cost，无加价）**。
- DeepSeek / V4 系有**峰谷价**：页面显示的是 off-peak（17h/天），peak 翻倍。peak = UTC 01–04 与 06–10（周一至五）= **北京时间 09–12、14–18**，正好是白天工作时间。报价格必须两档都给。
- 会员费：定价页 `$10/月`（pay as you go），文档页写 `$5/month`——两个数都对，报价时都说清。
- **订阅（Go/GOAT/Pro）和 MOAT 是两套商品**：Pro $20/月送 $110 额度，MOAT $10/月只打折不送额度。

### 代理地区决定哪些模型能用（2026-12-14 实测，务必看）

Command Code 的部分型号按**请求来源地区**做封锁，报错是 `This model isn't available in your region` / `The provider refused this request`（未扣费）。**这看起来像"账号没权限"，实际是代理出口节点的问题。**

| 代理出口 | Claude 全系 | Muse 全系 | 其他 |
|---|---|---|---|
| 香港 HK | ✗ 拒绝 | ✗ 403 | ✓ |
| **台湾 TW** | **✓ 全通** | ！ 当日宕机（同时 403） | ✓ |

判据：**任何模型报 region/refused，先 `curl -x http://127.0.0.1:7890 https://ipinfo.io/json` 看出口国家，换节点重测**，别急着判定「该模型不可用」。

**搜 region 报错时还要区分「地区封锁」与「平台故障」**：两者的话术完全一样。地区封锁——换节点就好（Claude）；平台故障——换哪个节点都 403（Muse 当日全球宕机就是这种）。**两个不同地区节点都失败时，先问一句「这模型今天是不是在故障」，不要当永久不可用写进结论**。Muse Ember 1.1 智能分 40.8，当时（MOAT 历史）比当时 L2（GLM-5.4）便宜（历史单价见 `references/moat-prices-<日期>.json`）。

另：**GPT 系模型 ID 不带 `openai/` 前缀**（`gpt-6.3-astra` 而非 `openai/gpt-6-luna`），Claude 系走 `/messages` 且 ID 是连字符形式（`claude-opus-5-5`）。
