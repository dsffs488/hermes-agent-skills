---
name: windows-tool-install
description: Use when Windows 装工具（install.sh 拒Win/npm 超时/缺 fcntl）。镜像+垫片。
whenToUse: "要在 Windows 装工具遇 install.sh 拒 Win、npm 超时或缺 fcntl，用镜像和兼容垫片时用。"
---

# Windows 安装第三方工具（镜像选型 + 兼容垫片）

> 2026-09-04 实战沉淀：装 hermes-hud / hermes-hudui / Hermes 桌面端（Electron）时踩完的坑和验证过的路径。

## 镜像选型（国内，按优先级）

- **npm registry**：首选 `https://registry.npmmirror.com`（秒装）。清华 `https://mirrors.tuna.tsinghua.edu.cn/npm/` 大片 ETIMEDOUT（一次 280 包装了 10 分钟全超时），仅作备选。切换：`npm config set registry <url>` 后删 node_modules 重 `npm ci`
- **Electron 二进制**：`npm config set electron_mirror` 是**非法选项**（npm 会报 not a valid npm option），必须用环境变量：`export ELECTRON_MIRROR="https://npmmirror.com/mirrors/electron/"`。清华 electron-release 也不稳，npmmirror 最稳
- **GitHub git clone / release 下载**：ghfast.top、ghproxy.net、gh-proxy.com 三通道按需测试（2026-09-04 实测三者均可用且字节数一致；镜像可用性会漂移，先 `curl -sIL` 探 200 再下，别死记某通道永久失效）
- 判断镜像是否卡住：查 npm debug log 尾部是不是一排 `ETIMEDOUT`；是→换镜像

## install.sh 拒绝 Windows 的手动分解

很多第三方项目 install.sh 用 `uname -s` 判断平台，MINGW64_NT-* 一律当"Unsupported platform"退出。**此时不要改脚本，手动分解安装**，步骤与脚本等价：
1. 后端：`python -m venv venv`（Windows 激活是 `source venv/Scripts/activate`，不是 venv/bin/activate）→ `pip install -e .`
2. 前端（如有 frontend/）：`cd frontend && npm ci && npm run build`
3. 组装：按 build 脚本把 `frontend/dist/.` 复制到后端 static 目录（如 `cp -R dist/. ../backend/static/`）
4. 验证：起服务 → `curl -s -o /dev/null -w "%{http_code}" http://localhost:<port>` 应返回 200

## Unix-only 模块的 Windows 垫片（class 级模式）

报错 `ModuleNotFoundError: No module named 'fcntl'`（或 termios/grp 等）时：
1. 看用了什么：`grep -rn "fcntl" <项目>/backend/`——常见于 flock 文件锁
2. 写同名垫片：**文件名必须是 `fcntl.py`**（放项目根，不能叫别的名再指望 import 找到）——本次先命名 windows_fcntl.py 导致 import fcntl 仍失败
3. 在 import 处前插：`sys.path.insert(0, <项目根>); import fcntl`（垫片在本项目内，不用 pip 装）
4. 垫片核心：`flock(fd, op)` 用 `msvcrt.locking` 模拟（LK_LOCK/LK_NBLCK/LK_UNLCK），LOCK_EX=1/LOCK_UN=8/LOCK_NB=4 常量补齐即可，见 references/windows-fcntl-shim.md

## Electron/桌面端构建卡住排查

- `hermes desktop` 卡住无输出时：`ls apps/desktop/node_modules/ | wc -l` 只有个位数 = 依赖没装全；electron 包目录空（无 path.txt）= 二进制没下载
- 二进制下载验证：`%LOCALAPPDATA%/electron/Cache/hash/` 目录 0 字节 = 没下到
- 对策：`export ELECTRON_MIRROR=npmmirror...` + `npm install --workspace <pkg>` 先装依赖，再跑 hermes desktop
- 本机 npm cache 大（几百 MB）时多数依赖秒装，卡点只在二进制下载，别整包重删重来

## get-windows 原生依赖（Electron 桌面端 stage-native-deps 专项）

- 症状：vite build 通过后报 `[stage-native-deps] get-windows is not installed; cannot stage its win32-x64 native payload`
- 根因：get-windows 是 optionalDependency（node-pre-gyp 的 GitHub prebuilt 国内拉不到），npm ci 直接跳过 → 包目录只剩空壳 node_modules
- 修复链（2026-09-04 验证）：
  1. `npm install get-windows@9.3.0 --no-save` 会触发 node-pre-gyp 下载 GitHub releases（被墙）失败，且把包删成空壳
  2. `npm pack get-windows@9.3.0 --ignore-scripts` 从 npmmirror 拿完整 tarball（66KB），解压进 node_modules/get-windows（tarball 内层是 package/ 子目录，需移出来）；空壳先清掉
  3. 二进制从镜像下载后放 `lib/binding/napi-9-win32-unknown-x64/node-get-windows.node`（160KB）
  4. stage 脚本硬校验版本 `GET_WINDOWS_VERSION = '9.3.0'`，版本必须精确匹配，装错版本直接 fail
- node-pre-gyp 的下载 URL 打印在 npm debug log 里（`https://github.com/<repo>/releases/download/v9.3.0/napi-9-win32-unknown-x64.tar.gz`），照此构造镜像 URL

## 装完必建桌面快捷方式（否则用户找不到应用）

构建/解压安装的应用**不会自动生成桌面或开始菜单快捷方式**——程序文件躺在深层目录里，用户从桌面/开始菜单/搜索都找不到，会以为没装上（2026-09-04 实战：Hermes 桌面端装完次日用户问"我怎么找不到应用"）。

**安装流程的收尾一步必须是建快捷方式**：
```bash
powershell -NoProfile -Command "$ws = New-Object -ComObject WScript.Shell; $lnk = $ws.CreateShortcut(\"$env:USERPROFILE\Desktop\<应用名>.lnk\"); $lnk.TargetPath = \"<exe 绝对路径>\"; $lnk.WorkingDirectory = \"<exe 所在目录>\"; $lnk.Save()"
```
验证：桌面出现 .lnk，然后 `Start-Process <exe路径>` 启动 + 查进程确认窗口起来了（`Get-Process | Where ProcessName -like '*<应用>*'` 有主进程带 MainWindowTitle 才算真的开出来）。

## 用户"找不到应用"排查路径（class 级）

用户说下载/装了但找不到时，按序查，别让用户自己找：
1. 下载目录找安装包：`ls -lt ~/Downloads/ /d/下载/ | head`（find `-iname '*.exe|*.msi|*.zip'`）
2. 快捷方式：`~/Desktop/*.lnk` + `C:/Users/Public/Desktop/*.lnk` + 开始菜单 `$APPDATA/Microsoft/Windows/Start Menu/Programs/`
3. 注册表已装程序：`reg query "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall" -s | grep DisplayName`（64 位还有 `\WOW6432Node\` 分支）
4. AppData 安装痕迹：`ls "$LOCALAPPDATA/Programs/"`（多数用户级应用装这）+ `ls -lt "$LOCALAPPDATA/" | head`（新目录=新装痕迹）
5. **浏览器下载历史**（Edge/Chrome）：History 是 SQLite 且被浏览器进程锁占用，**先复制到 Temp 再读**：
   - `cp "$LOCALAPPDATA/Microsoft/Edge/User Data/Default/History" "$LOCALAPPDATA/Temp/hist.db"`
   - 查 `downloads` 表 `target_path` 字段（**不是 urls 表**，urls 没有 target_path 列）；时间戳是微秒 1601 纪元：`datetime(start_time/1000000+11644473600, 'unixepoch', 'localtime')`
   - 这是"用户到底下载过什么/装到哪"的最可靠证据（连被移到别处的安装包都能看到原始路径）

## npm 引擎版本要求（EBADENGINE）

- 症状：`npm error notsup Required: {"node":"^22.22.0 || ^24.11.0 || >=26.0.0","npm":"<11.10.0 || >=11.17.0"}` Actual v24.16.0/11.13.0——npm 11.13 落在空档
- 修法：`npm install -g npm@latest`（11.13 → 12.0.2 即过），node 版本满足就别动 node

## curl 镜像下载截断 / MSYS 路径坑

- **MSYS 的 /tmp 对原生 Windows 程序（curl/tar）无效**：curl 写 /tmp/xxx 落不到 git-bash 的 /tmp，tar 解压报怪错 `Cannot connect to C: resolve failed`——一律用 `$LOCALAPPDATA/Temp` 的 C:/ 路径
- **镜像下载 tar.gz 会静默截断**：curl 拿到 76KB 但 gzip 原始 162KB（头正常、内容不全），tar 解压报 unexpected end of file
- 可靠做法：Python urllib 下载 + `gzip.decompress` 校验完整后落盘；多镜像同 size 比对确认（本次三通道各 76231 bytes 一致）

## 相关技能

- windows-python-scripting：Windows git-bash 写 Python 脚本的坑（互补：那是写脚本，本技能是装工具）
- employee-dispatch-oversight：hermes-hud/hudui 作为员工监控工具的定位
- references/windows-fcntl-shim.md：fcntl 垫片完整实现（文件名必须 fcntl.py）
