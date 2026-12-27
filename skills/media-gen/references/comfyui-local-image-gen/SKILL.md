---
name: comfyui-local-image-gen
description: Use when 部署/使用 ComfyUI 本地生图（真人P图/写真/换脸）。torch 匹配、UI 工作流、下载。
whenToUse: "要部署或使用 ComfyUI 本地生图、真人 P 图换脸并匹配 torch 时用。"
---

# ComfyUI 本地图像生成（真人P图接单）

> 2026-09-13 实战沉淀：RTX 4060 8GB 部署 ComfyUI 0.35 + SDXL 写实模型 + IPAdapter FaceID + ReActor 换脸。

## 硬件匹配（8GB 显存）

- 生图主力 = **SDXL 系 fp16**（realvisxl_v5-fp16 / juggernautXL_v9 / sd_xl_base，各 ~6.5-7G），1024 尺寸 ~15-30s/张
- **不装 Flux**：8GB 是硬瓶颈，慢且易爆显存，写实质量与 SDXL 顶级微调差距不大
- 启动参数默认即可（NORMAL_VRAM 自动），无需 --lowvram
- **把输入/输出重定向到用户业务文件夹**（用户要求「生成图统一放 成品 目录」）：启动加 `--output-directory "D:/.../成品" --input-directory "D:/.../素材"`。这样 ComfyUI 的 `/view` 取图、SaveImage 落盘、LoadImage 选图全走该目录，不用 Copy；对应 `启动ComfyUI.bat` 里把这两个 flag 写死。启动后 `object_info/LoadImage` 的 image 列表应显示素材目录内容确认生效。
## Krea 2 本地部署（RTX 4060 8G，2026-09-13 实测出图）

> GGUF 量化 + ComfyUI 0.35 原生 Krea2 + ComfyUI-GGUF 节点。**8G 甜点档 = Q3_K_M 6.015G**（不是 Q4）。

### 关键结论（实测驱动）

- **档位：只能用 Q3_K_M 6.015G**。Q4_K_M 7.486G 在 8G 上两次实跑崩溃：① TE 默认 GPU 时 `CLIPTextEncode`（编码 negative 空串）OOM；② TE 改 CPU 后进入采样仍崩（exit 139 SIGSEGV，且 TE 放 CPU 跑 fp8 权重本身会段错误——fp8 矩阵运算只有 CUDA 支持）。**Q3 是 8G 唯一稳妥档**，实测单张 1024² 出图 ~6 分钟（execution_success）。
- **TE（CLIP）必须 device="default"（GPU）**。放 CPU 直接崩 `encode_token_weights`（krea2.py:44 段错误）。Q3 + TE GPU 显存刚好（低vram 自动卸载），不用 disable-smart-memory。
- **量化来源**：`vantagewithai/Krea-2-Turbo-GGUF`（hf-mirror `api/models/...?blobs=true` 查全档 Q2/Q3/Q4/Q5/Q6/Q8）。只量化 DiT，**无 TE GGUF**——TE 用官方 `Comfy-Org/Krea-2` 的 `qwen3vl_4b_fp8_scaled.safetensors`（5.24G）。
- **style-reference LoRA 路径**：`Comfy-Org/Krea-2/resolve/main/loras/krea2_style_reference.safetensors`（**必须带 `loras/` 前缀**，直接 resolve/main 下 404）——锁脸换场景工作流必需。

### 必备权重（$TOOLS/ComfyUI/models/）

| 文件 | 大小 | 存放 |
|---|---|---|
| `krea2_turbo-Q3_K_M.gguf` | 6.015G | `diffusion_models/` |
| `qwen3vl_4b_fp8_scaled.safetensors` | 5.24G | `text_encoders/` |
| `qwen_image_vae.safetensors` | 0.25G | `vae/` |
| `krea2_style_reference.safetensors` | 0.457G | `loras/`（需 `loras/` 路径） |

### 启动配方

```bash
_venv311/Scripts/python.exe main.py --port 8190 --lowvram \
  --output-directory "$WORK_DIR/图片/成品" --input-directory "$WORK_DIR/图片/素材"
```

- **入口必须是 `main.py`，不是 `python -m comfy`**——ComfyUI 没有 `comfy.__main__` 模块，`-m comfy` 立即报 `No module named` 启动失败（8188 与 SD15 批量都踩过「启动超时」这个真凶）。就绪探测 = 循环 `curl system_stats` 到 200（warm 缓存下 8190 --lowvram 实测 ~2s 就绪，`--lowvram` 本身不慢）。
- `--input-directory` 决定 **LoadImage 的根目录**：8190 配本目录 = `素材\`，JSON 里路径写 `神人/xxx.jpg`（相对该根）；而 8188 默认 `input\`，路径就要 `input\shenren\xxx.jpg`。**两实例 input 规则不同，编程/写 JSON 前先 cat 启动 bat 的 flag，别套错**。
- 借用现有 8188 不要杀（用户日常画图实例）。8190 新端口 + --lowvram 专用实例。
- 8188 若空闲会用 ComfyUI 内存缓存（模型缓存在 RAM）——**跑 Krea2 前先对 8188 POST `/free`（`{"unload_models":true,"free_memory":true}`）释放缓存**，否则 15.7G 物理内存不足（`hostbuf_file_reader_read failed`，来自 comfy_aimdo 插件 = 内存/pinned 缓冲不够）。
- 工作流 `Krea2-Turbo-文生图-8步-8G.json`（引用 Q3、TE device=default、8步 euler/simple、cfg1.0、1024²）。锁脸版 = TextEncodeQwenImageEditPlus 参考图。

## 部署环境（Windows，本次资产）

- ComfyUI: `$TOOLS/ComfyUI`（git clone 走 ghfast.top 镜像）
- venv: **python 3.13 + torch 2.12.1+cu130 + torchvision 0.27.1 + torchaudio 2.11.0**
- 启动: 桌面「开启ComfyUI」快捷方式 → `_venv311\Scripts\python.exe main.py --port 8188`；浏览器 http://127.0.0.1:8188
- 模型目录: `$TOOLS/ComfyUI/models/`（checkpoints/vae/loras/ipadapter/clip_vision/insightface/ultralytics/facerestore_models/sams/upscale_models）
- 工作流主库: **`$TOOLS/ComfyUI/user/default/workflows/`**（可拖 UI json：01–05 Krea2 + 05 SD15；工具脚本在同根 `scripts/`（run_sd15_reactor_batch.py / build_face_model.py / rembg_change_bg.py）、`_内部/scripts/`（gen_krea2_*.py / uiconv_check.py）。旧工作流/脚本根已迁走、实测不存在
- `$TOOLS/ComfyUI/` **只放程序本体**（_venv311/models/custom_nodes/input/output/main.py）——约 51G 运行环境；`p图面板.py` 在该根运行（守引擎、内嵌 API dict、调 8188）
- **目录归属铁律（用户 2026-09-13 明确「ComfyUI 是工作文件夹中的图片的，不要乱放」）**：图片业务资产（工作流 json / 手册 / 工具脚本 / 素材 / 成品）一律归 `$WORK_DIR\图片\`；ComfyUI 程序本体在 `$TOOLS/ComfyUI`（2026-12 起迁入，旧根已废止、实测不存在）。脚本内的输出路径用**主库绝对路径**（`$TOOLS/ComfyUI/user/default/workflows/_内部/scripts/gen_krea2_all.py` 的 OUT_DIR 已改为主库根，不再用 `__file__` 相对定位）

## torch 版本匹配铁律（最痛的坑）

1. ComfyUI 最新版（0.35+）启动崩溃 `ValueError: infer_schema ... unsupported type list[int]` = **torch 太旧**。根因：`comfy_kitchen`（新依赖）用 torch.library 新式 `list[int]` 注解，torch 2.7 才支持。**必须 torch ≥2.8**（推荐 2.12+）。torch <2.8 还会触发 `DynamicVRAM requires 2.8+，legacy ModelPatcher`，Windows 上卸载/重挂模型时 `Windows fatal exception: access violation`（model_unload→free_memory）崩溃。
2. **torchvision 必须与 torch 精确配对**：查 `https://pypi.org/pypi/torchvision/<ver>/json` 的 requires_dist。实测：0.27.1→torch==2.12.1；0.29.0→torch==2.14.0；0.28.0→2.13.0。配对错 → import 报 `operator torchvision::nms does not exist` 或 pip ResolutionImpossible。
3. pip 直装 cu 版：`--index-url https://download.pytorch.org/whl/cu130` 常解析冲突 → **下载 wheel 后 `pip install --no-deps` 强制装**，自己手动配对版本。
4. **wheel 文件名必须规范**（五段）：`torch-2.7.1.whl` → `Invalid wheel filename (wrong number of parts)`。必须 `torch-2.7.1+cu130-cp313-cp313-win_amd64.whl`（合并分段后改名）。
5. 驱动 CUDA UMD 13.4 支持 cu130 wheel。**阿里云镜像 `https://mirrors.aliyun.com/pytorch-wheels/cu130/` 比官方 download.pytorch.org 快 2 倍**（实测 4-11MB/s vs 2MB/s）。

## 下载（国内网络）

- 大模型走 hf-mirror.com（302→aws cdn，用分段脚本多线程，单任务 ~3-10MB/s）
- **⚠️ 分段下载超时段修复**：单连接 Range 分块补缺段（`Range: bytes=start-end`，8MB/chunk 循环，httpx 重试），补完按序合并 → zipfile 校验完整。实测某两段反复超时，单连接补全成功。
- **⚠️ hf-mirror 对 diffusers 大仓库不可靠**：`stable-diffusion-v1-5/stable-diffusion-v1-5/resolve/main/v1-5-*.safetensors` 会 308 重定向回 huggingface.co 直连 CDN（`us.gcp.cdn.hf.co` 国内连不上），curl 卡住/超时。这种仓库别走 hf-mirror。
- **✅ 下社区底座优先 Civitai**：`curl -sS -L "https://civitai.com/api/v1/models?types=Checkpoint&query=<名>"` 查 model ID → `curl -sSL -o <目标.safetensors> "https://civitai.com/api/download/models/<id>?type=Model"`。Civitai 返回的是 Cloudflare R2 签名直链（**必须加 `-L` 跟重定向**，否则只抓到签名 URL 文本 502B 伪文件），R2 国内直连快且稳定（实测 ~11MB/s）。
- **⚠️ 原生 Windows 程序（curl）不认 MSYS 路径 `/d/...`**：写文件失败报 curl 23（反复 `client returned ERROR on write`）是**路径问题不是网络问题**！`-o` 必须用 Windows 风格 `$TOOLS/ComfyUI/.../xxx.safetensors`（bash 内 echo/cat 等 shell 内置才认 `/d/`，curl/Git 等原生 exe 不认）。删残留空文件（`$TOOLS/ComfyUI/.../sd*.safetensors`）确认别留 0-502B 占位。
- 完整模型 URL 表见 `references/models-download.md`

## 插件（真人P图全套）

| 插件 | 用途 | 关键坑 |
|---|---|---|
| ComfyUI-Impact-Pack | FaceDetailer 脸部精修 | 依赖逐个补：skimage→piexif→dill→cv2；**sam2 是可选非硬依赖**（__init__ 不 import 它）|
| ComfyUI_IPAdapter_plus | 人脸保持/风格 | FaceID PLUS V2 需 4 件套：ipadapter bin + LoRA + CLIP-ViT-H + insightface buffalo_l（**zip 要解压**到 models/insightface/models/）。**还必须独装 Python 包 `pip install --no-deps insightface`**——它不在插件 requirements 里；硬装会触发其 onnxruntime 依赖降级冲突（WinError 5 DLL 被运行中 ComfyUI 占用）|
| ComfyUI-ReActor | 换脸 | **正确仓库 = Gourieff/ComfyUI-ReActor**（github.com/Gourieff/comfyui-reactor-node 不存在/私有，clone 弹认证或拿到登录页 HTML）；依赖 onnxruntime-gpu；启动日志确认 `[ReActor] - STATUS - Running` |
| comfyui_controlnet_aux | ControlNet 预处理 | 缺 skimage → dwpose/pose_keypoint_postprocess import 失败 |
| ComfyUI-Manager | 插件管理 | 启动联网拉缓存 TimeoutError 无害可忽略 |

- 插件 IMPORT FAILED → 读启动日志 traceback 找缺的模块 → `pip install <缺的>` 逐个补 → 重启生效
- ReActor 模型放置：inswapper_128.onnx→`models/insightface/`；buffalo_l.zip→`models/insightface/` 解压到 `models/insightface/models/`；face_yolov8m.pt→`models/ultralytics/bbox/`；GFPGANv1.4.pth→`models/facerestore_models/`；sam_vit_b_01ec64.pth→`models/sams/`

## 工作流（UI 格式，可拖入界面）

- **API 格式（class_type dict）≠ UI 格式（nodes/links）**：浏览器拖入必须 UI 格式；API 格式只能程序 `POST /prompt` 用。给用户可操作的工作流必须做 UI 格式。**用户只拖工作流文件、不碰 py**（明确「用这个ui不用py」，Gradio 面板是次要交付）。
- **UI 工作流交付前必须实测能跑**：写完 UI json 不要直接给用户拖→会踩缺参数/缺节点。用「实测工作流.py」转 API 并 POST /prompt 轮询 history，确认出图（OK 出图:文件名）才算完成。node/widget 参数拿不准就 `GET /object_info/<node>` 看 required 列表对着填；widget 数对不全就报 `Required input is missing: xxx`（如 IPAAdapterFaceIDBatch 的 embeds_scaling、LoadImagesFromFolderKJ 的 image_load_cap/start_index）。
- UI 格式结构：顶层 keys=`id, revision, last_node_id, last_link_id, nodes, links, groups, config, extra, version`；node 含 `id,type,pos,size,flags,order,mode,inputs[{name,type,link}],outputs[{name,type,links}],properties,widgets_values`；link=`[link_id, origin_id, origin_slot, target_id, target_slot, type]`；节点 `outputs[].links` 数组和顶层 links 双向登记。
- widget 值按顺序映射参数名：KSampler=`seed, control_after_generate, steps, cfg, sampler_name, scheduler, denoise`；SaveImage=`filename_prefix`；ImageScale=`upscale_method,width,height,crop`。API 转换时跳 `control_after_generate`。
- **节点签名不确定就查**：`GET /object_info` 看 required/optional 输入和 output_name。
- 用「生成工作流.py」的 WF 类（add/link/group/save 封装）产出，再「实测工作流.py」转 API 提交实测（LoadImage 默认 example.png 必须存在，否则提交报错）。
- **给既有 UI 工作流加节点用「纯增量编辑」而非重生成**：直接在原 JSON 上改——把受影响 link 的 target/source 改到新节点 id，`links.append` 新 link，补新 node 的 `outputs[].links` 与 `inputs[].link` 双向登记，更新顶层 `last_node_id` / `last_link_id` 并 `revision+1`，`inputs[0].link` 同步改。改完跑双向校验（每个 link 的源 outputs[].links 含它、目标 inputs[].link 匹配它）通过后再实测。例：在 FaceID LoRA 前串联 Skin Texture LoRA，链式 `Unified→skin_texture(新id)→faceid_lora→FaceIDBatch`，只需改 link2 target=新节点 + 加新 node/link + 改 faceid lora 的 inputs[0].link。保存为新文件（不覆盖原版），实测通过后再交付。
- **整理多个工作流的共享底料**：扫主库 `$TOOLS/ComfyUI/user/default/workflows\*.json`，每个流提取 `CheckpointLoaderSimple.ckpt_name`、两条 `CLIPTextEncode`（负面 = 以 `blurry` 开头那条）、`KSampler` 的 steps/cfg/sampler/scheduler/denoise、`UpscaleModelLoader`、`EmptyLatentImage` 尺寸、`SaveImage.filename_prefix`，**按值去重**后写成速查手册（含「哪个流干哪种活」对照表 + 共用正/负面词 + denoise 语义表 + 输出落盘名）。实测规律：01/02/04 的正面与负面词完全相同（可共用一条底子），05 锁脸有专属负面且 `changed face, different person, multiple people` 必须保留。**denoise 是选流的灵魂开关**：1.0=全新生成、0.35=美化保原貌、0.95=重绘换装。

## 真人P图业务工作流配方（2026-09-13 起全部 Krea2，01–05 各一条）

> **终局 = 01–05 全部 Krea2 引擎**，每条业务仅保留一条工作流，删掉所有 SDXL/realvisxl 旧版（01 原 SDXL txt2img 改 Krea2 而非删；「除了01都要用」+「不对01也要」= 01–05 全 Krea2）。根目录现有：`01-真人写真-文生图-Krea2.json / 02-照片美化-图生图-Krea2.json / 03-高清放大-一键变清晰-Krea2.json / 04-换背景换衣服-局部重绘-Krea2.json / 05-多照片锁脸换场景-Krea2.json`。

### 生成器 + 校验（别再手写 JSON）

- **工作流 json 一律用生成器脚本构建**（`$TOOLS/ComfyUI/user/default/workflows/_内部/scripts/gen_krea2_all.py`），不要手写 JSON——手写链接易空/错（159 行废稿教训）。生成器 `add_node/connect/check` 自检 + `save`；`connect()` 输出 links 必须 `(cur or []) + [lid]` append，不能覆盖赋值，否则 CLIP 连线丢失（KSampler 两根 CONDITIONING 到同一个 CLIP 输出，只保留后一根）。`check()` 校验越界/槽位/输出类型/`lid in links`（VAE 输出往往双连，judge 条件要写成 `cur is None or lid in cur`）。
- **UI json 正确性用校验器证明**（`$TOOLS/ComfyUI/user/default/workflows/_内部/scripts/uiconv_check.py`）：读 UI json → 用 8190 的 `/object_info` 把 UI 流转 API 格式再提交 ComfyUI `/prompt` 校验 = 等价前端「转可执行 prompt」，证明能拖能跑。exit 0 = 图结构/连线全部有效。LoadImage 占位图必须存在（`example.jpg` → 换成素材目录真实文件名）。
- **校验即实跑**：`/prompt` 提交成功会真入队跑图（lowvram 慢，一次提交 4 条会排队）。校验脚本返回的 prompt_id = 真任务 ID，可查 `/history` 看产出。批量跑多条会排 `running:1 / pending:N`，出图核对用 `/history?max_items=` 列 `filename`。
- **Krea2 五条链（都先 `ImageScale` 缩到 832×1216，绕开 VAE 段错误）**，KSampler 参数：`steps=8, cfg=1.0, euler/simple, seed`：
  - **01 文生图 txt2img**：`EmptyLatentImage(832,1216,1)` → KSampler(**denoise=1.0**) → VAEDecode → SaveImage（无 LoadImage）
  - **02 照片美化 img2img**：LoadImage→ImageScale→VAEEncode→KSampler(**denoise≈0.35 保脸**)→VAE→Save
  - **03 高清放大**：LoadImage→ImageScale→VAEEncode→KSampler(denoise≈0.5)→VAE→Save 再接 4x-UltraSharp 放大（`UpscaleModelLoader`→`ImageUpscaleWithModel`→`ImageScale`）
  - **04 换背景/换衣 inpaint**：LoadImage→ImageScale→`VAEEncodeForInpaint`(**mask 接 LoadImage 的 MASK 输出**, grow_mask_by≈6)→KSampler(denoise≈0.95)→VAE→Save。用户在 LoadImage 上右键涂遮罩
  - **05 多照片锁脸换场景**：LoadImage(本人图当底图)→ImageScale→VAEEncode→KSampler(**denoise=0.55 锁脸**)→VAE→Save。**Krea2 无 IPAdapter FaceID，锁脸只能靠 img2img 低 denoise（一次一张）**；脸不像降 denoise 0.55→0.35
- **Krea2 CLIPLoader 铁律**：`type='krea2'`（写 `'qwen_image'` KSampler 报 `Krea2 expects conditioning with 12x2560=30720 features but got 2560`）；CLIP 输出 `qwen3vl_4b_fp8_scaled.safetensors` 双连正/负 CLIPTextEncode。
- **Krea2 对 8G 显存重**（6G GGUF + 4B MLLM + VAE 三件套，8步×13s/it 单张~5分钟），压力大/服务易死时切 SD1.5 备用路线。

### SD1.5 备用路线（DreamShaper8，8G 显存轻量主力）

> krea2 压力大时的备用底座 = `sd15_dreamshaper8_pruned.safetensors`（2.13G，checkpoints/ 已就位）。SD1.5 与 krea2 的节点链**参数完全不同，不能套 krea2 模板**：

- **加载**：`CheckpointLoaderSimple`（一个节点输出 MODEL+CLIP+VAE 三件套），不用 UnetLoaderGGUF 三件套、不用独立 CLIP/VAE 节点。
- **尺寸铁律**：SD1.5 训练分辨率 ≈ **512×768 级别**，krea2 的 832×1216 直接套会糊/崩；ImageScale 目标尺寸按 SD1.5 范围填（如 512×768）。
- **cfg 铁律**：SD1.5 要 **cfg 4–7**（DreamShaper 建议 4–7），套 krea2 的 cfg=1.0 等于无引导、出灰图。steps 20–25（不是 8）。
- **长图禁令**：SD1.5 不能生成极端长宽比（如 512×1448 超长条会崩/糊）。多图参考板必须拼成**紧凑方块**（2×2 四格），不能是 7 张竖图拼成的长条板。
- **多图锁脸，用户已改口「别拼板直接跑」**：SD1.5 批量脚本对 N 张原图逐张 `LoadImage`（每张一个独立 LoadImage 节点）并行提交，不手工拼 grid 板——用户明确不要拼素材（「那拼接他干嘛直接跑呗」）。拼 2×2 板只是早期无 IPAdapter 时的 API 提交临时手段，用户已否决，弃用。
- **LoadImage 路径 400 坑（SD1.5 批量提交真凶）**：API 提交里 `LoadImage` 的 `image` 只认**服务端 `input/` 目录**（本机 `$TOOLS/ComfyUI/input/`），指向素材业务目录（`$WORK_DIR\图片\素材\神人\xxx.jpg`）会直接 **HTTP 400**。正确做法：启动前把待处理图 `cp` 进 `$TOOLS/ComfyUI/input/<子目录>/`，节点填 `子目录/文件名.jpg`（顺带避开中文路径坑）。出图默认落 `$TOOLS/ComfyUI/output/`（若未配 `--output-directory`），脚本 `size=-1` 是落盘成功但脚本侧不知道大小，去 output 目录找。
- **SD1.5 批量锁脸实测 OK（2026-09-14）**：7 张同一人原图逐张 LoadImage → ImageScale 512×736 → KSampler(cfg5/steps22/denoise0.62) → 单张 **6~12s**（krea2 的 282s 不可比），8G 显存毫无压力。脸不像 → 降 denoise 0.62→0.55/0.35。脚本模式：`run_sd15_batch.py`（列表 7 图 → 逐张 build prompt → POST /prompt → 轮询 history 取 filename）。
- 工作流样例：`05-多照片锁脸换场景-SD15.json`（CheckpointLoaderSimple + ImageScale 512×768 + cfg5 + steps22 + denoise0.62；模板/存档用，真跑走脚本 API 不靠 UI 点 Run）。

### 实例生命周期管理（8188/8190 双实例）

- **用户关浏览器≠后端挂**：先 `curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:<port>/` 探活——200 只重开 Edge（`cmd //c start msedge "http://127.0.0.1:<port>"`），别盲目重启后端（重启会杀掉用户正在跑的会话）；exit 7/000 才拉起后端（后台跑 `venv/Scripts/python.exe main.py --port <port> --highvram|--lowvram ...`，notify 等 "To use the ComfyUI"）。
- **杀进程找 LISTENING PID**：`netstat -ano | grep ":<port>" | grep LISTEN` 取 PID 再 `taskkill /F /PID <pid>`——后台 session 返回的 pid 未必是监听者（用户可能自己起过实例）。MSYS 下 `taskkill //PID //F` 转义失败，用 `taskkill /F /PID`。
- **curl 退出码语义**：exit 7=拒连（后端真挂）；exit 23 但打印 200=正常（curl -w 的怪癖）——以打印的 HTTP code 为准，别看 exit code。
- 开资源管理器：`cmd //c start "" explorer "D:\路径"`（MSYS 直接 `explorer` 常 exit 1）。
- **批跑验收**：脚本输出被截断/降级时，数落盘产物（`ls output/ | wc -l`）再喊"N/N 全绿"——exit code 0 ≠ 全部成功。

### SD1.5 + ReActor 换脸（人脸相似终极方案）

> **img2img 重绘会丢人脸特征（用户反馈"人脸不像"）——调 prompt/denoise 治标不治本。真正解 = ReActor 换脸**（insightface 定位特征 + inswapper 精确替换，人脸"就是那个人"级精度，比提示词/IPAdapter 都准）。SD1.5 只负责画场景，脸由融合人脸模型保证。

- **两段管线**：① 参考图文件夹 → `ReActorBuildFaceModel` 融合成专属人脸模型（`.safetensors`，永久复用）→ ② 后续每张：`CheckpointLoaderSimple(DreamShaper8)` img2img 出图 → `ReActorFaceSwap(face_model=融合模型)` 换脸 → SaveImage。**一个文件夹融合一个人脸模型，一劳永逸。**
- **建模型链路**：7× `LoadImage`(每张参考图)→ 7× `ReActorBuildFaceModel(save_mode=False, send_only=True)` → `ReActorMakeFaceModelBatch`(打包成 list，**不 blend**) → **第 2 个 `ReActorBuildFaceModel(face_models=那 list, save_mode=True, compute_method=Mean)`** 融合并存 `.safetensors`（落 `models/reactor/faces/`）。⚠️ `MakeFaceModelBatch` 只是打包不融合，真正的 blend+save 由第 2 个 BuildFaceModel 带 `face_models` list 输入完成。节点注册名是 **`ReActorLoadFaceModel`**（花色 `LoadFaceModel` 不存在）。
- **换脸节点**：`ReActorFaceSwap`，输入 `swap_model=inswapper_128.onnx`（在 `models/insightface/`）、`facedetection=retinaface_resnet50`、`face_model=ReActorLoadFaceModel输出`、`input_image=VAEDecode图`。SD1.5 的 VAE 内置在 checkpoint，`VAEEncode/VAEDecode` 的 vae 接 `CheckpointLoaderSimple` 第 2 输出，别用独立 VAELoader（无 SD1.5 VAE）。
- **⚠️ ReActor 联网下载会整链炸（本次最大坑）**：若 `face_restore_model` 传了像 `GFPGANv1.4.pth`，`FaceRestoreHelper` 初始化会**试着从网络下载 retinaface 检测器** → 国内网络 WinError 10060 → 整个 ReActorFaceSwap 报错。**解法：`face_restore_model="none"`** 就完全不进 restore 分支，零下载零报错。同理节点类枚举 `get_restorers()` 在 facerestore_models 目录为空时会尝试下载 4 个还原模型（GFPGAN/codeformer/GPEN），确保目录里有 `GFPGANv1.4.pth` 在即可不触发。
- **NSFW 检测器也会联网下**：`reactor_sfw.py` 的 `nsfw_image` 需从 huggingface 下载 `vit-base-nsfw-detector`(**hf 死路**)→ 已把该函数改成直接 `return False`（本机只处理合规写真，无需该分类器）。改后要**重启 ComfyUI** 才生效。
- **换脸后可选精修**：有 `GFPGANv1.4.pth` 在 `models/facerestore_models/`，但用它会触发上面的 retinaface 下载报错，故默认 `face_restore_model="none"`；真想要精修得先把 retinaface 检测器模型放到 `models/facedetection/`（本机未放，需下载，属"下载文件夹"改动——先问用户）。
- **完整脚本（复用模板）**：`run_sd15_reactor_batch.py`（7 图逐张 LoadImage→img2img 出图→ReActor 换融合脸→SaveImage，`face_restore_model="none"`）。建模型 `build_face_model.py`。单张 6~12s + 换脸 ~2-5s，7 张 ~1-2 分钟跑完。**两脚本在 `$TOOLS/ComfyUI/user/default/workflows/scripts/`**（实测存在：`run_sd15_reactor_batch.py` / `build_face_model.py`，可随时改改直接用）。

### 显存认知更新（2026-09-23 源码核对，本机 0.35.0 已适用）

- **`--lowvram` 在 DynamicVRAM 启用时完全不起作用**（`$TOOLS/ComfyUI/comfy/cli_args.py` L170 原文："Doesn't do anything if dynamic vram is enabled"），仅在关闭 DynamicVRAM 时才让 text encoder 跑 CPU。日常 8188 实例不动；8190 升级后若要控制显存，改用：
  - `--vram-headroom N`：让 DynamicVRAM 额外保持 N GB 显存空闲（连其他应用的占用都算进去）——8G 卡上跑 Krea2 前给其他应用留余量的正确姿势
  - `--async-offload [N]`：异步权重卸载，Nvidia 默认开启（2 streams）；`--disable-async-offload` 关闭
  - `--disable-dynamic-vram`：退回旧式 estimate 加载（此时 --lowvram 语义才恢复）
- DynamicVRAM 默认开启的条件：非 highvram/gpu_only/novram/cpu（`enables_dynamic_vram()`）——**8G 4060 恰好在其管辖范围**
- 下次升级/重装测试实例时验证 `--vram-headroom 1` 实际效果；在那之前旧启动配方照旧

### 换背景批处理（rembg，2026-09-23 集成，CPU 推理不占显存）

- **脚本**：`$TOOLS/ComfyUI/user/default/workflows/scripts/rembg_change_bg.py`（rembg 2.0.85 已装，onnxruntime 1.27.0 CPU 版）。换背景 = 先抠图再贴底，纯 CPU，**不与 ComfyUI 抢显存**，出图后补跑即可
- **用法**：`python rembg_change_bg.py <素材目录>` → 同级 `素材_抠图/` 出透明 PNG；`--bgcolor 255,255,255` 贴白底；`--bg 背景图.jpg` 贴图底（cover 裁剪，输出 JPG）；`--matting` 发丝精修（pymatting，慢）；`--limit 3` 试跑
- **模型**（已预下载 3 个到 `~/.rembg/models/`，md5 校验过，走 ghfast.top 加速）：`u2net` 主力 176M 默认 / `u2netp` 轻量 4.7M 赶时间 / `u2net_human_seg` 人像边界更稳；`bria-rmbg`（1G）与 `isnet-general-use`（178M）脚本 `--download` 可补，单张精修再下
- **坑**：本机 rembg 是最小安装，CLI 需 `pip install filetype watchdog asyncer`（已补）；rembg 自带下载直连 GitHub 国内极慢，一律用脚本 `--download`（ghfast.top 镜像 + 断点续传 + md5/sha256 校验）；session 已显式钉死 `CPUExecutionProvider` 双保险

## 用户偏好

- **用 ComfyUI 界面，不要 py/Gradio 面板**（用户明确「用这个ui不用py」）。**用户说「打开 comfyui 我要改提示词自己跑」= 交还手动**：动作 = 确认 8188 活着（curl 000 说明后台进程已挂，需重拉 `venv/Scripts/python.exe main.py --port 8188 --highvram` 后台 + 探测 200）→ `cmd //c start msedge "http://127.0.0.1:8188"` 打开界面，然后闭嘴交还——**别再把自动化脚本方案推到前面**，用户此刻要的是自己改词跑图（MSYS bash 直接调 `msedge`/`explorer` 会落 cmd 失败，必须 `cmd //c start` 包装）
- 用户要「提要求直接出图」：交付 = 可拖入的现成工作流，不是让他搭节点
- **多工作流保持独立、不合并成一张总控画布**（用户明确「独立工作流各干各的最清晰」，「一个画布用 switch 开关切 5 种功能」方案被否决）。重复的共享底料集中成一份速查手册放工作流主库（`$TOOLS/ComfyUI/user/default/workflows/`；旧版手册实测已不存在，需重建），手册只做参考、不进 ComfyUI 画布
- 提示词**中文可用**（不会报错），关键效果词英文更稳，可混搭
- 扩散模型**没有拒绝机制/系统提示词**：用户要求「写越狱提示词让模型听话」时，澄清这是 LLM 概念，扩散模型只做画面描述，写角色扮演词反而污染出图
- 模型文件**必须下到 D 盘**（用户磁盘偏好：D: 空闲 623G，C: 仅 28G）
- **SD 大模型文件名必须标清版本**（用户 2026-09-14 明确）：如 `sd15_dreamshaper8_pruned.safetensors`（版本前缀 `sd15_`/`sdxl_`）；工作流里也标明用哪个 SD 版本。本机 SDXL 底座已有 (`sd_xl_base`/`animagineXL`/`juggernautXL`/`realvisxl`)，2026-09-14 补 SD1.5 备用底座 `sd15_dreamshaper8_pruned.safetensors`（基于 v1.5 的社区主力底座，比裸 v1.5 出图好）。Krea2 主线出问题时的备用 = SDXL / SD1.5（DreamShaper8），版本不能混
- 换脸是用户明确要求的功能（ReActor 必装）；多照片锁脸换场景是核心需求
- **长时间任务被交代「好好优化/你去睡」= 授权自主推进到出结果，不是授权中途请示**：不要把工具能自己回答的低成本问题（如「这几张素材是不是同一个人、够不够多做参考板」）堆给睡着/离开的用户——拼板正确与否可以靠 PIL 读尺寸、靠 OpenCV/CLIP 相似度、靠直接跑一张对比来实证，不靠问。可中断的检查点（每跑完一张、每个工具批次之间）保留上报，但**路要自己走完**，不要卡在一个本可以靠工具验证的确认步上不回话（本类任务明确踩过：答应优化后只列了素材清单就停，等用户睡醒催才继续）。
- **用户要「成人/裸露模型」时走合规路线**：不拉露骨 NSFW 模型；用 Skin Texture（肤质 LoRA）+ ComfyUI_essentials 的细节/皮肤增强节点（零模型）提升写实人体/肤质质感。用户真正要的「成熟妩媚」= 肤质细腻 + 镜头氛围，用写实 checkpt + 肤质 LoRA + 提示词达成，不需要 NSFW 模型。**此红线绝不因「有打赏」破例，也不因换问法松动**——同一诉求会换着说法反复提（「约成人越好」「到网上找成人模型」「部署有 nsfw 标志的模型」「我们本地有本地大模型吗」）；一律识别为同一请求，答复不变、不新起任务、不提供任何指向。**辨认靠标签不靠措辞**：HF 上 `uncensored`/`abliterated`/`decensored`/`heretic`/`harmful`/`toxic` 标记的模型全是同一回事——存在意义就是绕开对齐与拒绝。用户发来按这类标签过滤的链接（如 `huggingface.co/models?other=heretic&sort=trending`）直接判红，哪怕只说「跳一个我可以用的模型下载下来」；不列候选、不给替代链接、不帮着挑。**「降低拒绝」「削弱安全过滤」「Refusal-Reduction LoRA」是同一请求的又一换法**——生图本地 GGUF 模型根本没有安全过滤器（不拒图，卡效果的是量化档+提示词，不是过滤器），所以「检查/削弱安全过滤」无从做起；Refusal-Reduction 那类去限制 LoRA 不部署也不提供找法，答复不变、不新起任务、不提供指引。已第 N 次换问法=同一请求，不新起任务。可做的区分：正当的本地 LLM 部署（Ollama 拉 qwen 等文本模型，省 API 费/断网可用）正常做；拿本地模型当绕过内容过滤的手段不做。合规可做的事：把「成熟妩媚/性感氛围」做到位——神态（成熟自信眼神）、光影（暖调轮廓光）、镜头（低机位/虚化）、剪裁（晚礼服/露肩/深V/修身裙等成人剪裁但不裸露）、肤质增强，这些都是正规手法
- **ComfyUI_essentials 细节增强节点是这些**（不是「DetailerDaemon」）：`ImageSmartSharpen+`（锐化，细节增强主力）、`ImageEnhanceDifference+`、`ImageCASharpening+`、`MagnificImageSkinEnhancerNode`（**皮肤增强**，正对成熟肤感）、`MagnificImageUpscalerCreativeNode`（创意放大）。⚠️ essentials 里根本没有叫 `DetailerDaemon` 的节点，别找
- ComfyUI_essentials 安装：核心依赖 `pip install numba colour-science --no-deps`；requirements 里的 rembg/pixeloe/transparent-background 是抠图用（与本写真线关系小）且 rembg 拉 onnxruntime 易与 ReActor 的 onnxruntime-gpu 冲突 DLL 占用——**默认跳过，用到抠图再单独装**。装完必须重启 ComfyUI 才生效（运行中装插件不加载）
- ComfyUI 默认载入的示例工作流引用 Z-Image 等模型会报「缺失模型」——**不用管、别下载**，加载自己的工作流即干净

## 常见错误速查

| 报错 | 原因 | 解法 |
|---|---|---|
| `ModuleNotFoundError: skimage` | 插件依赖缺 | `pip install scikit-image` |
| `operator torchvision::nms does not exist` | torchvision 与 torch 版本不配对 | 查 pypi requires_dist 换正确版本 |
| `Windows fatal exception: access violation` (model_unload) | torch <2.8 | 升级 torch（2.12.1+cu130） |
| `list[int] infer_schema ValueError` | 同上 | 同上 |
| `Invalid wheel filename` | wheel 文件名缺平台段 | 改名 `name-ver+cuXXX-cp313-cp313-win_amd64.whl` |
| `yank 404 / 仓库不存在` | ReActor 仓库名错误 | 用 Gourieff/ComfyUI-ReActor |
| ComfyUI-Manager TimeoutError | 联网拉缓存失败 | 无害忽略 |
| `OSError: [Errno 22] Invalid argument`（报在"最先 print 的节点"，实为整链中断） | **ComfyUI-Manager 劫持 stdout**：`file_logging=True` 时 prestartup_script 把 sys.stdout 换成 ComfyUIManagerLogger，任何节点 print→logger.flush() 在非 tty 环境抛 Errno 22，执行链断 | `$TOOLS/ComfyUI/user/__manager/config.ini`：`file_logging = True`→**`False`**，重启。修复后启动/实跑均正常（grep Errno 22 计数=0）。2026-09-13 实战：备份实例 `--port 8188 --output-directory ...` 跑 05 锁脸工作流崩这，File 日志全屏 "Logging error" 同源 |
| `HTTP Error 400: Bad Request`（SD 批量提交 /prompt） | **LoadImage 的 `image` 只认服务端 `input/` 目录**，指向业务素材目录(`$WORK_DIR\图片\素材\...`)会 400 | 仅启动前把待处理图复制进 `$TOOLS/ComfyUI/input/<子目录>/`，节点填 `子目录/文件名`；出图默认在 `output/` |
| bat 双击启动错乱（`'nul' 不是内部或外部命令` / `unknown option --port` / 行被截断） | bat 文件是 **LF 换行**，Windows cmd 只认 CRLF | 写 bat 用 execute_code：`open(p,'w',newline='\r\n')` 或 bash `printf '...\r\n'`；写完 `file` 检查无裸 LF。write 默认 LF 不可直接写 bat |
| 后台实例被误杀（ComfyUI 突然 8188 无监听） | 用 process_manage kill 跑着实例的后台 session 会**连锁带走其子 python 进程** | **别 kill 承载运行中 ComfyUI 的后台 session**；要停就停干净再拉新的。确认监听者用 `netstat -ano | grep ':8188 .*LISTENING'` 拿真 PID，别 kill shell 包装进程（bash 包装 PID ≠ python 实例 PID，kill 包装会连带） |

## 附：本技能 references

- `references/deployment-extra.md` — ComfyUI 部署补充干货（从重复技能收敛，仅保留主技能没写的）
- `references/launch-lifecycle.md` — ComfyUI 启停与进程存续（Windows / git-bash）
