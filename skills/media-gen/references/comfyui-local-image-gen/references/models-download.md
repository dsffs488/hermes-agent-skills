# ComfyUI 模型下载地址（国内可用源）

> 实测可用源（2026-09）：hf-mirror.com（302→aws cdn，分段脚本 ~3-10MB/s）；阿里云 pytorch-wheels 镜像（torch wheel ~4-11MB/s）。
> 下载器：`local-llm-deployment` 技能的 `scripts/seg_download.py`（full 模式；绝对输出路径时段文件落目标盘）。

## 主模型 checkpoints → models/checkpoints/

| 目标文件名 | 大小 | URL |
|---|---|---|
| sd_xl_base_1.0.safetensors | 6.9G | https://hf-mirror.com/stabilityai/stable-diffusion-xl-base-1.0/resolve/main/sd_xl_base_1.0.safetensors |
| realvisxl_v5_fp16.safetensors | 6.9G | https://hf-mirror.com/SG161222/RealVisXL_V5.0/resolve/main/RealVisXL_V5.0_fp16.safetensors |
| juggernautXL_v9.safetensors | 7.1G | https://hf-mirror.com/RunDiffusion/Juggernaut-XL-v9/resolve/main/Juggernaut-XL_v9_RunDiffusionPhoto_v2.safetensors |
| animagine-xl-3.1.safetensors | 6.9G | https://hf-mirror.com/cagliostrolab/animagine-xl-3.1/resolve/main/animagine-xl-3.1.safetensors |

> 真人写实首选 **RealVisXL V5**（皮肤质感/人像）；Juggernaut v9 写实通用；animagine 是动漫。

## VAE / 放大 → models/vae/ 、 models/upscale_models/

| 目标 | 大小 | URL |
|---|---|---|
| sdxl_vae.safetensors | 335M | https://hf-mirror.com/stabilityai/sdxl-vae/resolve/main/sdxl_vae.safetensors |
| 4x-UltraSharp.pth | 67M | https://hf-mirror.com/lokCX/4x-Ultrasharp/resolve/main/4x-UltraSharp.pth |

## ReActor 换脸 / 人脸检测修复

| 模型 | 目标目录 | 大小 | URL |
|---|---|---|---|
| inswapper_128.onnx | models/insightface/ | 554M | https://hf-mirror.com/datasets/Gourieff/ReActor/resolve/main/models/inswapper_128.onnx |
| buffalo_l.zip（**需解压**到 models/insightface/models/）| models/insightface/ | 288M | https://hf-mirror.com/datasets/Gourieff/ReActor/resolve/main/models/buffalo_l.zip |
| face_yolov8m.pt | models/ultralytics/bbox/ | 52M | https://hf-mirror.com/Bingsu/adetailer/resolve/main/face_yolov8m.pt |
| GFPGANv1.4.pth | models/facerestore_models/ | 348M | https://hf-mirror.com/datasets/Gourieff/ReActor/resolve/main/models/facerestore_models/GFPGANv1.4.pth |
| sam_vit_b_01ec64.pth | models/sams/ | 375M | https://hf-mirror.com/ybelkada/segment-anything/resolve/main/checkpoints/sam_vit_b_01ec64.pth |

## IPAdapter FaceID（多照片锁脸换场景四件套）

| 模型 | 目标目录 | 大小 | URL |
|---|---|---|---|
| ip-adapter-faceid-plusv2_sdxl.bin | models/ipadapter/ | 1.49G | https://hf-mirror.com/h94/IP-Adapter-FaceID/resolve/main/ip-adapter-faceid-plusv2_sdxl.bin |
| ip-adapter-faceid-plusv2_sdxl_lora.safetensors | models/loras/ | 372M | https://hf-mirror.com/h94/IP-Adapter-FaceID/resolve/main/ip-adapter-faceid-plusv2_sdxl_lora.safetensors |
| CLIP-ViT-H-14-laion2B-s32B-b79K.safetensors | models/clip_vision/ | 2.53G | https://hf-mirror.com/h94/IP-Adapter/resolve/main/models/image_encoder/model.safetensors |
| buffalo_l（同上，共用）| — | — | — |

> 下载 clip_vision 时目标名必须存为 `CLIP-ViT-H-14-laion2B-s32B-b79K.safetensors`（源文件名是通用的 model.safetensors）。
> LoRA 单连接 curl 易截断（只拿到 1KB）→ 一律用分段脚本。

## 写实皮肤增强 LoRA → models/loras/

| 目标文件名 | 大小 | URL | 触发词 |
|---|---|---|---|
| skin_texture_style_v3.safetensors | 912M | https://hf-mirror.com/Chroma111/CivitAI-Archive/resolve/main/580857/691191/skin%20texture%20style%20v3.safetensors | `skin texture style` / `detailed skin pore` / `realistic skin` |

> ⚠️ URL 里目录 580857/691191 是**版本id**，换版本（v4/v1 等）要换这层数字（v4 曾测 404，用 v3 这份稳）。
> 用法：`LoraLoaderModelOnly` 串联进 FaceID 链（Unified→skin_texture→faceid_lora），强度 0.8-1.0 成熟肤感最好；实测 32 线程分段 10.7MB/s。

## torch wheels（阿里云，比官方快 2 倍）

基地址：`https://mirrors.aliyun.com/pytorch-wheels/cu130/`

```
torch-2.12.1%2Bcu130-cp313-cp313-win_amd64.whl        # 1.9G
torchvision-0.27.1%2Bcu130-cp313-cp313-win_amd64.whl  # 8.8M（必须配 torch 2.12.1）
torchaudio-2.11.0%2Bcu130-cp313-cp313-win_amd64.whl   # 1.7M
```

- 查某 cuda 目录下的完整 torch 列表：`curl -s https://mirrors.aliyun.com/pytorch-wheels/cu130/ | grep -oE 'torch-2\.[0-9.]+%2Bcu130-cp313[^"]*\.whl'`
- 备用源：官方 `https://download.pytorch.org/whl/cu130/`（~2MB/s）、交大 `https://mirror.sjtu.edu.cn/pytorch-wheels/cu130/`
- **版本配对**（下载前必查，否则 import 报 nms 缺失）：`curl -s https://pypi.org/pypi/torchvision/<ver>/json` 看 requires_dist 的 torch 版本钉死值。已知：0.27.1↔torch2.12.1、0.28.0↔2.13.0、0.29.0↔2.14.0。

## ComfyUI 本体

```bash
git clone --depth 1 https://ghfast.top/https://github.com/comfyanonymous/ComfyUI.git
```

插件同域克隆（`https://ghfast.top/https://github.com/<owner>/<repo>.git`）：
ComfyUI-Manager(ltdrdata) / ComfyUI-Impact-Pack(ltdrdata) / ComfyUI_IPAdapter_plus(cubiq) / comfyui_controlnet_aux(Fannovel16) / ComfyUI-KJNodes(kijai) / rgthree-comfy(rgthree) / ComfyUI_essentials(cubiq)。

ReActor 例外：`Gourieff/ComfyUI-ReActor` 的 git clone 经镜像会弹认证 → 改用 zip：
```
https://ghfast.top/https://github.com/Gourieff/ComfyUI-ReActor/archive/refs/heads/main.zip
```
下载后 `zipfile.extractall()` 再把 `ComfyUI-ReActor-main` 改名为 `ComfyUI-ReActor`。
