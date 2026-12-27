## ComfyUI 通用工作流线（2026-11-17 由顶层技能并入）

原顶层技能 `comfyui` 已整目录搬入 `references/comfyui/`（正文、references、scripts、tests、workflows 五个目录一并搬过来）。凡 ComfyUI 相关——工作流 JSON、模型与自定义节点依赖、执行/查依赖/批量/监控脚本——先读 `references/comfyui/SKILL.md` 再按需取细则。**该子技能正文里的 `references/`、`scripts/`、`workflows/` 路径以 `references/comfyui/` 为根读取**（如 `references/comfyui/scripts/run_workflow.py`、`references/comfyui/workflows/sdxl_txt2img.json`）。

- **与 `comfyui-local-image-gen` 的分工**：那份管本地部署与真人 P 图/写真的启动、torch、下载口径；本份管通用工作流执行（参数注入、依赖检查、批量扫描、WS 监控、Comfy Cloud）。本机启动口径、内存门、独立窗口启动仍以本文件上方对应段落为准。
- **与通义万相的区别**：ComfyUI = 本地跑扩散模型（0 元、照片不出机，受 GPU 与内存门约束；也可选官方 Comfy Cloud 付费档）；通义万相 = DashScope 云端 API，按张/按秒计费（调法见 `token-image-gen` 子技能），用 Token Plan key，生成前必须先报预算。模型 ID 与单价一律查 `model-pack`。
- **红线继承**：工作流 JSON 等同任意代码（自定义节点跑 Python），不可信来源的 workflow 先审查再跑；i2v 视频生成仍按成本红线默认停用，重跑前先问。

> **已知审核误报**：`references/comfyui/` 里 `COMFY_CLOUD_API_KEY` 的几处示例（`your-comfyui-key`、`comfyui-...`、以及 `comfyui 子目录里的 _common.py` 里存的是**环境变量名**常量）会被 `skill_audit` 判成「明文 token 赋值」，2026-11-17 逐行核过：全是占位符，**没有真密钥**，不必再查。
