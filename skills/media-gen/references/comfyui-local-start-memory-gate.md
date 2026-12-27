⚠️**启动口径（2026-10-21 实测修正）**：真身 `$TOOLS/ComfyUI`，解释器 `_venv311\Scripts\python.exe`（`venv\` 不存在；`_launch_8188.py` 与 `_server_8188.bat` 里的 `D:\AI\ComfyUI` 是废路径）⇒ 从 Hermes 调起必须**剥离 `PYTHONPATH`/`PYTHONHOME`**（否则报 `numpy._core._multiarray_umath` 缺失，看着像 torch 坏了）。

⚠️**内存门**：起服务后先读 `http://127.0.0.1:8188/system_stats` 的 `ram_free`，**≥6GB 才有戏**。实测可用内存 ~3.9GB 时：SDXL 报 `GET was unable to find an engine to execute this computation`（cuDNN 无引擎，真因=内存）、SD1.5 加载 checkpoint 直接硬崩（faulthandler dump，端口随后 000）⇒ **不要连试、不要换 torch**，先把内存腾出来（本机最大头=Hermes 桌面窗口自身 5.7GB，需用户重启窗口）。详见 `resource-guard` §六之二。

✅**推荐调用方式**：别用网页 UI，走 `/prompt` API 客户端脚本（现成样例：`$WORK_DIR\写作\_出海运营\新书B-开书包-20261021\封面\comfy_bg.py`，含 CheckpointLoader/CLIP×2/EmptyLatent/KSampler/VAEDecode/SaveImage 图 + `/history` 轮询 + 自动拷回目标目录）。
