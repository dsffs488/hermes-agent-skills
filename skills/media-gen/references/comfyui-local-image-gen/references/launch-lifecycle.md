# ComfyUI 启停与进程存续（Windows / git-bash）

## 启动命令：`python main.py`，不是 `python -m comfy`
正确：`cd $TOOLS/ComfyUI && _venv311/Scripts/python.exe main.py --port 8188 --highvram`（在 ComfyUI 根目录跑 `main.py`）。**错误**：`python -m comfy -- --port 8188` / `python -m comfy --port 8188`——ComfyUI 没有 `comfy.__main__` 模块，立即报 `No module named comfy.__main__` 启动失败。

## 上一条：会话级 background 会被 SIGKILL——已实测这条路线也能可靠跑（2026-09-14）
launch-lifecycle 旧主张「必须独立窗口别挂会话」防御 SIGKILL；但当下 **`terminal(background=true)` 直接跑 `main.py` 在会话内起 8188 已被实证可靠**（65536 前台继承流 6s READY，`curl system_stats` 200，7 图批量跑完进程正常退出；会话内重拉起调用独立窗口那套也 OK）。两条都能用：**后台实例只要未对它的启动 session 做 process_manage kill（会连锁杀子 python），就不会被 SIGKILL**；之前「SIGKILL exit -15」多是因为用 process_manage kill 了承载它的后台 session。
- 8190（--lowvram）也能 `terminal(background=true)` 直起：实测 `venv/Scripts/python.exe main.py --port 8190 --lowvram` 后台拉起，轮询 `system_stats` 200 仅 **~2s**（进程已 warm——`--lowvram` 本身不慢，冷启动 80s 是首次 import 全部 custom_nodes 一次性成本；常驻后重起是秒级）。
- 挂了会话 background 的：不要对这个 session 用 process_manage kill（会连锁杀子进程），要好端停就 stop/让它自然退出。
- 独立窗口：`start "" /min cmd /c 启动Krea2-8190-lowvram.bat` → 轮询 200。
择一持久路线复用，别每轮换着来。

## 启动：必须用独立窗口，不要挂在 agent 会话上（旧主张，见上一条实测改）
会话级 background 进程会被 SIGKILL（process_manage 里 `exit_code: -15`），症状：watch 命中了 "Starting server" 但 `curl /system_stats` 返回 `000`。

正确做法：
```bash
cd /d/AI/ComfyUI
start "" /min cmd /c "启动Krea2-8190-lowvram.bat"
# 轮询到 200（约 20-60s）
for i in $(seq 1 12); do sleep 8; curl -s -m 5 -o /dev/null -w "%{http_code}\n" http://127.0.0.1:8190/system_stats; done
```

bat 内容等价于：`--port 8190 --lowvram --output-directory "$WORK_DIR\图片\成品" --input-directory "$WORK_DIR\图片\素材"`

打开界面给用户：`cmd //c start msedge "http://127.0.0.1:8190"`

- 8190 = Krea2 专用实例（--lowvram，8G 硬跑），日常用这个。
- 8188 = 日常实例，无 --lowvram，8G 跑 Krea2 会 OOM/段错误；其快捷方式归用户，勿擅动。
- 不要杀正在运行的实例；两个实例曾被误杀（SIGKILL）导致反复重启。

## 启动慢诊断（2026-09-13 实测结论：正常实例根本不慢）
例行实例（8188，SSD `D:` 为 NVMe WD PC SN560 非机械盘）**实测 13:04:09 启动 → 13:04:20.8 就绪 ≈ 11 秒**，插件 import 全段耗时几乎为 0（12 个插件逐段 0.0s~2.4s）。慢的**不是**插件加载/download manager 联网——那 4 秒空隙（10.022→14.118）是 `comfy_kitchen` 探测 triton/hip/cuda backend（进程级做一次，正常，`cuda available`）。**结论：ComfyUI 本体启动 ~11s 属正常，无可压缩大块。**
- 之前感知的「打开 80 秒」全来自 **8190（--lowvram Krea2 专用）实例**；且当时用 schtasks 拉起 + cold 重新 import 全部 custom_nodes + 首个请求才加载大模型，非例行成本。8G 跑 Krea2/Q3 在 --lowvram 下启动加载本来就更重，属预期。
- 常见可砍点（若确实更慢）：① Manager `file_logging=True` 劫持 stdout 拖慢（已修 False）；② 冷启动重复 import 无 `sys.modules` 缓存——**窗口期常驻（ComfyUI 开了别老关）是最大提速**，重开一次就是 11s+插件；③ 磁盘若是机械盘/满载 IO 会放大小文件耗时（本机是 SSD，不适用）。
- 判断「卡没卡」：看启动日志时间戳 gap——>10s 间隔才可疑；连续毫秒级推进就是正常 import 中。别把「起得慢」误判成「起不来」（就绪窗口设 ≥2 分钟再断）。


## 启动慢/启动异常真凶：bat 必须 CRLF + 启动器要「就绪再开浏览器」
用户日常双击的 `启动ComfyUI.bat` 若写成 **纯 LF 换行**，Windows cmd 只认 CRLF，会 `'nul' 不是内部或外部命令` / `^` 续行被截断 / 假卡死——**这就是「打开个软件怎么这么难」的直接来源**。2026-09-13 已重写（`启动ComfyUI.bat`/`启动Krea2-8190-lowvram.bat` + 新增 `_server_8188.bat`/`_server_8190.bat`），全部 CRLF（execute_code `open(...,newline='\r\n')` 写）。
- **可靠启动器模式**（用户双击的入口 bat）：① `curl system_stats` 先探端口——已在跑就直接 `start msedge` 开界面，不重复起；② 未跑则 `start "名字" /min cmd /c _server_XXX.bat` 起后端最小化窗口；③ `timeout /t 2` 循环 curl 探 200 直到就绪（`<nul set /p =.` 打进度点）；④ 就绪 `start "" msedge http://127.0.0.1:8188` 自动开浏览器；⑤ 超时给报错提示看后端窗口。
- 后端 `_server_XXX.bat` = `python main.py --port XXXX --disable-auto-launch --output-directory ... --input-directory ...` + 退出 pause。`--disable-auto-launch` 关掉 ComfyUI 自己弹浏览器（由启动器统一开，避免双开）。
- 编辑 bat 必须 CRLF 且 UTF-8：write 默认 LF——用 execute_code 写列 `newline='\r\n'`，写完 `file` 查 `with CRLF line terminators` 才算对。
- Manager 联网拖慢：`user/__manager/config.ini` 的 `network_mode = public`（默认会启动时拉 `raw.githubusercontent.com`，国内被墙会卡几秒~几十秒）→ 改 **`local`**（插件均已装好，不靠 Manager 联网）。改前 `cp` 备份。

## SaveImage 前缀必须互不重复
前缀重复会互相抢文件名（曾出现 05 和 01 都用 `Krea2_写真`，05 写成 `_00001_` 顶掉 01）：

| 业务 | filename_prefix |
|---|---|
| 01 文生图 | `Krea2_写真` |
| 02 美化 | `美化结果_Krea2` |
| 03 高清放大 | `高清结果_Krea2` |
| 04 局部重绘 | `换背景结果_Krea2` |
| 05 多照片锁脸 | `锁脸结果_Krea2` |

## 用户信号（省事的判据）
- "这是我删的 / 别查了" → 立即停止文件溯源与复盘，一句都不再解释。
- "不用跑了 / 跑几遍了 / 快" → 停止重复执行、停止交付清单，只推进一次，少汇报。
