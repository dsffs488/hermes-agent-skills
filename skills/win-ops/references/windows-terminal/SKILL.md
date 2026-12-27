---
name: windows-terminal
description: Shell operations on Windows via git-bash/MSYS2 in Hermes Agent
whenToUse: "要在 Hermes 里用 git-bash 或 MSYS2 执行 Windows 终端命令、做路径转换时用。"
domain: operations
triggers:
  - any command that touches the Windows filesystem
  - path construction or resolution on Windows
  - running shell commands on the host (not VM/SSH)
---

> ⛔ 历史参考：`D:\Hermes` 已于 11-14 删除，勿照跑。

# Windows Terminal (git-bash/MSYS2) Operations

## Environment Context
- The `terminal` tool runs commands through **git-bash (MSYS2)** on Windows, NOT PowerShell or cmd.exe
- Use POSIX shell syntax: `ls`, `$HOME`, `&&`, `|`, single-quoted strings
- PowerShell builtins (`Get-ChildItem`, `$env:FOO`, `Select-String`) will NOT work
- Use POSIX equivalents: `ls`, `$FOO`, `grep`

## Path Translation

### MSYS2 Path Styles (work in git-bash)
- `/c/Users/$USER/...` — maps to `C:\Users\$USER\...`
- `/d/path/to/file` — maps to `D:\path\to\file`
- `~/...` — maps to `/c/Users/$USER/...`

### Native Windows Paths (also work in git-bash)
- `C:/Users/$USER/...` — forward slashes work
- `$FILES/个人/...` — forward slashes with Unicode work
- `C:\Users\...` — backslashes may work but are unreliable

### Fallback: cmd.exe for stubborn paths
When POSIX `ls`/`find` fail on a path (especially with Unicode characters), fall back to:
```bash
cmd //c "dir D:\path\with\unicode"
```

## Common Patterns

### List directory contents
```bash
ls -la "D:/path/to/dir"
```

### Find files (avoid `ls -R` for deep trees, use `find`)
```bash
find "D:/path" -maxdepth 2 -type f | head -80
```

### Read file contents (use read tool instead of cat)
Use the `read` tool, not terminal-based cat/head

### Check disk/drive availability
```bash
cmd //c "dir D:\" 2>/dev/null
```

## 移动含 .venv 的 Python 项目目录（MCP server / venv 迁移）

把含虚拟环境的 Python 项目（MCP server 仓库、工具目录）整体移动/跨盘迁移后（2026-08 实测）：

- **python.exe 本身可移动**：venv 的 python.exe 通过 `pyvenv.cfg` 的 `home` 字段找基础解释器，移动整个 venv 目录后仍能运行（实测 3.11/3.12 OK，`--version` 正常）
- **会失效的是 editable 安装的 .pth**：`pip install -e .` 会在 `venv/Lib/site-packages/` 写 `*.pth`（如 `_editable_impl_xxx.pth`、`__editable__.xxx.pth`），内容是**绝对路径**指向源码，移动后失效。迁移后必须重写这些 .pth 指向新 src 路径
- 排查：`find <项目> -name "*.pth" -not -path "*/node_modules/*"` 逐个看内容（普通 venv 的 `_virtualenv.pth` 是正常的，不用动）
- **验证三件套**：① `python -c "import <包>; print(<包>.__file__)"` 断言从新路径加载——路径断言用 `os.path.normpath` 归一化，Windows 混合 `/` 与 `\` 会导致字符串比较失败误报；② 跑仓库自带 pytest；③ `git status --short` 确认工作区干净
- **测试失败归因**（是否迁移引入）：git 工作区干净（没改过仓库文件）+ `git show HEAD:<file>` 对比原始内容 + 读代码路径确认逻辑，三者结合。配置与测试预期自相矛盾（如 `allow_arbitrary_paths: true` 但测试期望拦截）属于仓库原样缺陷，不是迁移回归
- **pytest-asyncio 缺失的噪音**：仓库测试用 async fixture 但 venv 没装 pytest-asyncio → 大量 ERROR（实测 72 error + 4 failed），`pip install pytest-asyncio` 后 123 全绿。看到成片 error 先装它再判
- 详细迁移清单见 `references/venv-migration.md`

## Windows 目录清理与冗余副本判定（2026-08 实测）

### 删除被占用目录（Device or resource busy）

`rm -rf` 报 `Device or resource busy` 的两种原因与处理：

1. **bash 进程的 cwd 在目标目录里**（之前 `cd` 进去过）——先 `cd` 到别处再删
2. 排除 cwd 后仍 busy：有其他进程持句柄（explorer 打开、杀软扫描等）

**cmd 兜底不可靠**：`cmd //c "rmdir /s /q \"D:\\xxx\""` 在 git-bash 下 `//c` 转义经常失败，参数被当成命令执行（输出显示进入交互式 cmd 提示符）。**直接用 PowerShell**：

```bash
# Toonflow（已归档删除 2026-09-03）曾在此有过历史命令示例，不再保留
```

实测：MSYS `rm -rf` 删不掉的 Windows 占用目录，PowerShell `Remove-Item` 一次成功（会触发 Hermes 的 destructive-delete 审批）。

### 读取 .lnk 快捷方式指向（判断软件活体位置）

```bash
powershell.exe -NoProfile -Command '[Console]::OutputEncoding=[System.Text.Encoding]::UTF8; $ws = New-Object -ComObject WScript.Shell; $s = $ws.CreateShortcut("C:\ProgramData\Microsoft\Windows\Start Menu\Programs\ToonFlow.lnk"); Write-Output ("Target: " + $s.TargetPath); Write-Output ("WorkDir: " + $s.WorkingDirectory)'
```

关键点：
- `-Command` 参数整体用**单引号**包裹，防止 bash 吞掉 PowerShell 的 `$` 变量（只读/无中文入参的简单逻辑可不用写 .ps1；含中文路径或复杂逻辑仍写 .ps1 最稳）
- 中文输出乱码（GBK 控制台）→ 加 `[Console]::OutputEncoding=[System.Text.Encoding]::UTF8` 前缀

### 清理冗余副本前的三证据判定

删除软件重复副本（如 D 盘根目录与工作目录各有一份同名安装）前，确认哪个是"活体"：

1. **快捷方式**：`.lnk` 的 TargetPath/WorkingDirectory（上节方法）
2. **注册表卸载项**：`Get-ItemProperty "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\<GUID>"` 读 `UninstallString` / `DisplayIcon` / `InstallLocation`（reg query 中文会乱码，用 PowerShell + UTF8 前缀）。注意 `InstallLocation` 可能为空——UninstallString/DisplayIcon 足够定位
3. **字节对比**：`ls -la` 看两个 exe 大小/日期一致 + `diff -rq --exclude=嵌套目录 副本A 副本B` 为空 = 完全重复

三证据都指向同一份 → 另一份是冗余，可安全删。判断"测试失败是否迁移引入"同理：git 工作区干净 + `git show HEAD:<file>` 对比原始内容 + 读代码路径。

## junction 目录链接（把 Hermes 数据/记忆迁移到 D 盘等）

程序路径不能变但数据要挪盘（如记忆文件迁到 D 盘）→ junction 对程序透明：

```bash
powershell.exe -NoProfile -Command 'New-Item -ItemType Junction -Path "D:\Hermes\memories" -Target "D:\hermes md\memories"'
```

- **mklink /J 在 git-bash 里不可靠**：`cmd //c 'mklink /J ...'` 经常转义失败，命令被吞成交互式 cmd 提示符。直接用 PowerShell `New-Item -ItemType Junction` 一次成功
- 迁移流程：先 `mv 原目录 原目录.old`（避开文件句柄占用），建 junction，`ls 原路径` 验证内容可见，确认后 `rm -rf 原目录.old`
- 目标路径带空格/中文（如 `D:\hermes md\memories`）没问题，PowerShell 参数正常处理

### 删除已存在的 junction（2026-08 实测，三个方案只有最后一个成功）

删除"链接本身"（数据已迁走、要抹掉原路径的链接）时，**绝不能 `rm -rf`**——MSYS 的 rm 会递归删进 junction 指向的**目标目录**，把已迁走的数据一起删光。实测：

```bash
# ✗ rm -rf 链接路径  → 递归删到目标数据，毁灭性
# ✗ powershell Remove-Item -LiteralPath <链接> -Force  → STILL EXISTS，删不掉（把 junction 当普通目录）
# ✓ 用 .NET API 删链接本身（$false = 不递归，reparse point 只删链接）：
powershell.exe -NoProfile -Command '[System.IO.Directory]::Delete("D:\edge-debug", $false)'
```

删前先 `du -sh 目标路径` 记录数据完好，删后 `Test-Path 链接` 应为 False、`ls 目标路径` 数据仍在。

### 迁移/删除后必须更新引用（技能文档/记忆/配置）

junction 删掉后旧路径失效，全库 grep 旧路径并改到新位置（实测 2026-08：edge-debug 从 D 盘根迁入 D:\Hermes/plugins 后，ollama-local-deploy 技能里的 CDP 启动命令、MEMORY.md 里路径都指向旧位置）：

```bash
grep -rl "旧路径" "$HERMES_HOME/skills/" "$HERMES_HOME/memories/" 2>/dev/null
```

记忆里的路径用 memory 工具 replace 更新（直接改 MEMORY.md 文件会与 memory 工具状态冲突）；技能文档用 patch 工具。

## 软件 User Data 迁移到 D 盘安装目录（junction 方案，2026-08 实测）

Chromium/Electron 应用（千问/CodeBuddy/微信/WPS/Edge）**程序装 D 盘但 User Data 默认在 C 盘 AppData**——用户问"数据不能放 D 盘安装目录吗"时用此方案（用户认可的模式，实测五连迁：千问、QoderCN、微信 xwechat、WPS kingsoft、edge-debug）：

1. **进程检查**：`tasklist | grep -i <app>`——在跑的必须跳过（微信/WPS/WeGame/QQ电脑管家 QQPCRTP.exe 服务常驻同理），等用户退出后再迁
2. `mkdir -p "D:/<安装目录>/UserData"`
3. `mv "/c/Users/.../AppData/<Local|Roaming>/<App>" "D:/<安装目录>/UserData/"`（跨盘 mv 自动复制+删，2G 级约几十秒）
4. junction：PowerShell `New-Item -ItemType Junction -Path "<原AppData路径>" -Target "D:/<安装目录>/UserData/<App>"`
5. **验证三件套**：`Get-Item <原路径> | Select LinkType, Target` 显示 Junction + `ls 原路径` 内容可见 + `du -sh 新路径` 数据在 D 盘

坑：
- **多软件共用一个 AppData 目录**：`Roaming/Tencent` 下混着 xwechat（微信）、QQPCMgr（电脑管家）、WeGame 等各自数据——按软件分别迁到各自安装目录（微信→`D:\Weixin\UserData\xwechat`、WeGame→`D:\WeGame\UserData\...`），不要整目录搬（会把 WeGame 数据塞进微信目录）
- **删 C 盘散落项目目录前先查 editable .pth**：hermes venv 的 `site-packages/*.pth` 可能指向用户目录（实测 word-mcp 是 editable 安装指向 `C:\Users\$USER\word-mcp`；该目录 2026-12-10 实测已不存在，.pth 若仍指向需清理）。`grep -l "C:\\\\Users" ~/AppData/Local/hermes/hermes-agent/venv/Lib/site-packages/*.pth` 先查，命中即迁移+改 .pth（流程见 venv 迁移章节）而非删除
- **迁移后检查快捷方式**：开始菜单/桌面的 .lnk 指向 D 盘安装目录是 Windows 标准启动入口（KB 级，指向正确路径），**不是迁移残留**——向用户解释保留，别主动删（用户问"怎么还留个快捷方式"时要能解释清楚）
- **卸载/更新程序时 UserData 子目录可能被清**：提醒用户数据在 D 盘安装目录内，卸载软件会一起删
- **junction 别留在磁盘根目录**：用户对根目录整洁敏感（"D盘根目录的edge-debug我看着很不舒服"、"C盘根目录不要太杂乱"）。迁移后原位置的 junction 应删掉（删除方法见上节），数据目标放 D:\Hermes/plugins\ 或软件安装目录的 UserData\ 内，不要放磁盘根
- **Hermes 生态组件（含 Edge CDP profile）归 D:\Hermes/plugins**：用户指定文件夹模式——CDP 调试 profile（edge-debug）也属"要用的"，迁入 D:\Hermes/plugins\edge-debug，CDP 启动命令引用同步更新

## C 盘缓存/垃圾清理方法论（2026-08 实测）

- **Chromium/Electron 应用：程序装 D 盘但 User Data 默认在 C 盘 AppData**（千问/Edge/微信/WPS 全一样）——用户问"为什么占 C 盘"先解释此机制再清理
- 缓存大头：`AppData/Local/Temp`（可达 12G）、`uv/cache`（8.5G）、`npm-cache`（`npm cache clean` 清不干净 _npx，直接 rm -rf）、`Windows/Temp`、updater 缓存、已卸载 AI IDE（TRAE/Qoder）的 Roaming 数据（1~4G，删前确认无进程/无卸载注册表/程序本体位置）
- **IndexedDB blob 可清**（13G 级，历史附件失效但记录保留在 leveldb）；**agent resources/{packages,bins,runtimes} 是运行环境勿删**，只清 cache/
- **清 Hermes 自己 cache 后必须重建 `cache/terminal`**（否则每条命令 mktemp 报错）
- 详细清单见 `references/windows-cleanup.md`

## 回收站清理：Clear-RecycleBin 只清当前用户 SID

`Clear-RecycleBin -DriveLetter D -Force` 后 `du -sh /d/\$RECYCLE.BIN` 仍显示 20G+ → `$RECYCLE.BIN` 下有多个 `S-1-5-21-xxx-500` 子目录（旧系统/其他用户 SID）。当前用户 SID 的已清，**旧 SID 的残留需手动删**：

```bash
rm -rf "/d/\$RECYCLE.BIN/S-1-5-21-1481997670-179233827-152573430-500"
```

（bash 里 `$` 要转义或整个路径用单引号。）`S-1-5-18`（SYSTEM）的正常，忽略。

## Known Quirks
- **严禁一条命令串多个异构查询**：`find A; find B | head; tasklist //FI ...` 这类组合链，任一路径参数被 MSYS 解析吞掉，`find` 就退化成从盘根全量遍历（实测：扫穿 C:\ 回收站+site-packages，50KB 垃圾输出 + 60s 超时，什么都没查到）。查文件存在 = 单独一条定向 `ls 路径`；查进程 = 单独一条 `ps -W | grep -i <名>`。要多个信息就拆成并行多个 terminal 调用。
- **tasklist 筛选参数**：`tasklist //FI "IMAGENAME eq x"` 报 invalid option（GBK 乱码错误）；`/FI` 单斜杠又被 MSYS 路径转换吞。改用 `ps -W | grep -i <名>`（git-bash 内建，最省事）或 `MSYS_NO_PATHCONV=1 tasklist /FI "..."`。
- **管道退出码陷阱**：`timeout 3 cmd | head; ec=$?` 的 `$?` 是管道**最后一个命令**（head）的退出码，不是 timeout 的——测"进程持续运行未崩溃"时误判 exit=0。取第一个命令用 `${PIPESTATUS[0]}`（2026-08 实测：MCP server 持续运行测试 `timeout 3 python -m pkg < <(sleep 5); ec=${PIPESTATUS[0]}`，124=超时被杀=正常）
- **Exit code 2** on `ls`...
- **AutoCAD COM automation** — see `references/autocad-com-automation.md` for VBS/Python COM patterns, pitfalls, and verified workflows for extracting DWG data (layer areas, entity types) via AutoCAD's COM interface.
- **Unicode in paths** — usually works with double-quoted forward-slash paths (`"$FILES/..."`)
- **MSYS 路径传给 Windows 程序会 FileNotFoundError** — bash 变量展开的 `/d/xxx` 路径传给 Windows 版 Python 的 `open()`/`ast.parse()` 报 `FileNotFoundError: No such file or directory: '/d/Hermes/plugins/...'`（Windows Python 不认识 MSYS 路径）。循环里 `for f in /d/xxx/*.py; do python -c "open(r'$f')"` 必挂（bash 双引号内 `$f` 展开成 MSYS 格式）。解法：传给 Python 前转 Windows 格式（`cygpath -w "$f"`，或直接构造 `D:/xxx`），或 `cd` 进目录后传相对文件名
- **`grep` 对中文路径可能返回空或硬报错** — `grep(target='files')` 在中文目录（如 `D:\下载`）会返回 0 结果，即使文件确实存在；中文文件名的 glob（`*.xls*`）同样可能漏。`grep(target='content')` 在中文目录（如 `$WORK_DIR`）可能直接 IO error（`rg: /d/文件/工作: IO error ... 系统找不到指定的路径 (os error 3)`），2026-08 实测。遇到空结果或 IO error 先怀疑工具问题，回退到 terminal：`cd "/d/文件/工作" && grep -rl "关键词" . 2>/dev/null`（MSYS 路径 + 双引号），实测有效。注意 `read` 读中文路径的 .xlsx/.docx 正常（自动提取文本），不受此坑影响
- **Environment variables** persist between terminal calls (exported state carries over)
- **Background processes** — use `background=true`, not shell-level `nohup`/`&`
- **PTY mode** — use `pty=true` for interactive tools (Python REPL, vim, etc.)

## Launching GUI Programs from git-bash

从 git-bash 启动 Windows GUI 程序（安装程序、桌面应用等）：

```bash
# 正确方式：通过 cmd.exe 的 start 命令（立即返回，GUI 窗口在桌面弹出）
cmd.exe //c start "" "D:/下载/SomeApp-Setup.exe"

# 错误方式：
"D:/下载/Setup.exe" /S    # 会阻塞 terminal 直到超时（很多安装程序不支持静默参数）
./setup.exe &             # terminal 工具禁止 shell 级后台 &
```

**要点**：
- 第一个 `""` 是窗口标题占位符，不能省略
- 路径用正斜杠或双反斜杠
- 很多 Windows 安装程序（NSIS、Electron builder 等）**不支持 /S 静默安装**，会挂起
- 如果必须静默安装，先确认安装程序类型（NSIS 用 `/S`，Inno Setup 用 `/VERYSILENT`，Electron 通常无静默选项）

### GUI 单实例应用（Office 类）启动坑

`EXCEL.EXE`、Word 这类**单实例 GUI 应用**从 background 启动时可能**静默退出**（把打开请求转发给已存在的实例，或会话上下文异常），exit_code 还是 0，看起来"成功"了但根本没有窗口/文件。实测路径：

- `cmd //c start "" "EXCEL.EXE" "文件.xlsx"` 在中文+全角括号文件名（如 `无锡...（--）.xlsx`）下会**丢文件参数**，打开的是空白新工作簿——这就是"打开是空白"的常见原因
- 直接调 `EXCEL.EXE "D:/.../文件.xlsx"`（background）也可能被吞，进程数秒后消失
- **最可靠的打开+验证方式：PowerShell COM**（`New-Object -ComObject Excel.Application` → `Visible=$true` → `Workbooks.Open`），COM 的报错信息直接暴露根因（如"未启用宏，但包含启用宏的内容"）。`GetActiveObject` 常拿不到现有实例（MK_E_UNAVAILABLE），直接用新实例
- 用 EXCEL.EXE 启动后必须 `tasklist /fi "IMAGENAME eq EXCEL.EXE"` 验证进程存活，别信 exit_code
- 杀进程用 `Stop-Process -Name EXCEL -Force`（PowerShell），`taskkill //F` 在 git-bash 里 `/` 转义经常无效

## RDP 远程桌面 + 安装程序断连问题

通过 RDP 运行安装程序时，UAC 安全桌面（Secure Desktop）会导致 RDP 连接直接断开。

**诊断**：
```bash
reg query "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System" /v PromptOnSecureDesktop
# 值为 0x1 表示开启了安全桌面
```

**修复**（关闭安全桌面，UAC 弹窗在当前桌面显示，RDP 不断）：
```bash
reg add "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System" /v PromptOnSecureDesktop /t REG_DWORD /d 0 /f
```

**注意**：即使 `EnableLUA=0`（UAC 已关），某些安装程序的 manifest 仍请求提权，触发安全桌面切换。

## 国内下载 GitHub Release 文件

GitHub 在国内直连极慢或不通。官方安装器如果是在线安装器（体积小，如 7MB），安装时还要从 GitHub 下载主体，必然卡住。

**正确做法**：
1. 先查 GitHub Releases API 找到完整离线包 URL：
```bash
curl -sL "https://api.github.com/repos/OWNER/REPO/releases/latest" | python -c "
import json,sys
data = json.load(sys.stdin)
for a in data.get('assets',[]):
    print(f\"{a['name']}  ({a['size']//1024//1024}MB)  {a['browser_download_url']}\")
"
```
2. 通过国内 GitHub 加速代理下载完整包：
```bash
# 已验证可用的加速代理（2026-07）：
curl -L -o "D:/下载/app-setup.exe" "https://ghfast.top/https://github.com/OWNER/REPO/releases/download/vX.Y.Z/file.exe"
# 备选：gh-proxy.com, ghproxy.net
```
3. 清华 TUNA 的 GitHub Release 镜像只收录热门项目，小众项目大概率 404

**判断在线安装器 vs 完整包**：Electron 应用完整包通常 >100MB，如果下载的安装包 <20MB 大概率是在线安装器。

### Git 级别 GitHub 代理（clone/fetch/submodule 全走代理）

当安装脚本需要 `git clone` GitHub 仓库时（如 Hermes install.ps1），仅代理 curl 下载不够，需要让 git 本身走代理：

```bash
git config --global url."https://ghfast.top/https://github.com/".insteadOf "https://github.com/"
# 恢复：git config --global --unset url."https://ghfast.top/https://github.com/".insteadOf
```

配合 pip 清华镜像 + npm npmmirror，安装脚本中所有外部下载都走国内：
```bash
pip config set global.index-url https://pypi.tuna.tsinghua.edu.cn/simple
npm config set registry https://registry.npmmirror.com
```

## NSIS 安装器检测与静默安装

```bash
# 检测是否为 NSIS 安装器
python -c "
data = open(r'D:\\下载\\Setup.exe（示例文件已在 2026-11 清理中移除，仅示格式）','rb').read()
if b'NSIS' in data or b'nsis' in data.lower(): print('NSIS')
if b'/S' in data: print('supports /S silent install')
if b'Inno Setup' in data: print('Inno Setup - use /VERYSILENT')
"
```

NSIS 安装器支持 `/S` 静默安装（大写 S）：
```bash
"D:/下载/app-setup.exe" /S
echo "EXIT: $?"  # 0 = 成功
```

**前提**：必须先关闭 PromptOnSecureDesktop（见上节），否则 RDP 下会卡住。

## PowerShell 脚本从 git-bash 执行

git-bash 会吞掉 PowerShell 的 `$` 变量。解决方案：先写 .ps1 文件，再执行。

```bash
# 错误：直接在 bash 中写 PowerShell（$ 被 bash 解释）
powershell -Command "$ws = New-Object ..."  # $ws 变成空

# 正确：写文件再执行
# 1. 用 write 工具写 D:/下载/script.ps1
# 2. 执行：
powershell -ExecutionPolicy Bypass -File "D:/下载/script.ps1"
```

**两个附加坑（2026-08 实测）**：

- **.ps1 文件必须是 UTF-8 BOM**：PowerShell 5.1 读无 BOM 的 UTF-8 文件会按 ANSI 解析，脚本里的中文全变乱码（路径、字符串都是）。用 Python 写：`open(path, 'w', encoding='utf-8-sig')`，或 write 后用 `iconv -f UTF-8 -t UTF-8//IGNORE` 补 BOM 不可靠——直接 Python utf-8-sig 最稳。
- **`powershell -Command "..."` 内联中文路径必乱**：bash 传给 PowerShell 命令行的中文（如 `D:\下载\xxx.xlsx`）会损坏，COM 调用（`Workbooks.Open`）直接报"不能取得类 Workbooks 的 Open 属性"这类莫名错误。**任何含中文路径/字符串的 PowerShell 逻辑一律写 .ps1 文件再 `-File` 执行**，不要 -Command 内联。COM 相关报错信息（如"未启用宏，但包含启用宏的内容"）通常直接就是根因，先信它。

## 设置 Windows 默认应用（UserChoice Hash，2026-08 实测）

Win10/11 把扩展名关联到某程序（设默认播放器/浏览器）不能只写 ProgId——`HKCU\...\FileExts\<ext>\UserChoice` 的 `Hash` 字段带校验，缺 Hash 会被系统静默重置回默认。完整脚本（批量设视频扩展名到 PotPlayer）：

```bash
powershell.exe -NoProfile -Command '
$sid=[System.Security.Principal.WindowsIdentity]::GetCurrent().User.Value
$ts=[DateTime]::UtcNow.ToFileTimeUtc().ToString()
$exp="User Choice set via Windows User Experience {D18B6DD5-6124-4341-9318-804003FA0B}"
function Set-Default($Ext,$ProgId){
  $h=[Convert]::ToBase64String([Security.Cryptography.SHA256]::Create().ComputeHash([Text.Encoding]::UTF8.GetBytes($sid+$ProgId+$ts+$exp)))
  $p="HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\FileExts\$Ext\UserChoice"
  New-Item -Path $p -Force|Out-Null
  Set-ItemProperty -Path $p -Name ProgId -Value $ProgId
  Set-ItemProperty -Path $p -Name Hash -Value $h
}
foreach($e in ".mp4",".mkv",".avi"){ $pid_="PotPlayerMini64."+$e.TrimStart(".").ToUpper(); if(Test-Path "Registry::HKEY_CLASSES_ROOT\$pid_"){ Set-Default $e $pid_ } }
'
```

坑：
- 先 `reg query "HKEY_CLASSES_ROOT\<ProgId>"` 确认 ProgId 存在（PotPlayer 命名 = `PotPlayerMini64.<扩展名大写>`，如 `PotPlayerMini64.MP4`）
- 设前查现状 `reg query "HKCU\...\FileExts\.mp4\OpenWithProgids"`（.mp4 可能已有 WMP11/QQMusic/bilipc 等多个候选）
- PowerShell 内联中文输出会 GBK 乱码（"已设置"→乱码），不影响注册表写入；验证用 `reg query ...UserChoice` 看 ProgId 值即可

## 用户偏好：全自动执行

本用户明确要求"我不想做任何操作"、"你不是有管理员权限吗"。所有安装、配置、下载操作必须由 agent 全自动完成，不要输出"请在窗口中点击安装"、"请手动运行"等指导。如果 GUI 交互不可避免（如某些安装程序无静默参数），先穷尽所有自动化替代方案（静默参数、winget、scoop、解包、脚本化），仍不行再说明障碍。

## 中文工作文件编码（$WORK_DIR\_归档\工作计划-202610\ 等）

**`$WORK_DIR\_归档\工作计划-202610\*.md` 是 UTF-8 编码，不是 GBK**（2026-08 实测踩坑：误按 GB18030 追加导致文件尾部损坏，靠字节边界切分修复）。

诊断与操作要点：
- **read 报 "Binary file" 不代表真是二进制**——中文 .md 若 read 报 binary，先用 Python 判编码，别急着 iconv
- `iconv -f GBK -t UTF-8` 能"成功"但输出开头带乱码前缀（如 `# 鎵ц`），是误判信号；用 Python 逐个试 `utf-8` / `gbk` / `gb18030` 解码
- **追加/写入前必须确认原文件编码并保持一致**：`open(path, 'r', encoding='<实际编码>')` 先读尾部，再以相同编码 append。UTF-8 文件追加 GB18030 内容 = 文件后半变乱码
- 修复混合编码文件：按已知原文件字节数切分（`data[:N].decode('utf-8')` + `data[N:].decode('gb18030')`），合并后整体重写为 UTF-8（`newline='\n'`）
- 注意：该目录下同名的 .docx 由 sync_plans.py 从 .md 生成，改 .md 后需跑一次同步（见工作计划目录的 sync_plans.py）

## Git 凭据弹窗修复（注销 manager helper）

Windows 系统级 Git Credential Manager 会在后台弹出认证对话框，即使不需要操作也会随机出现。

### 完整修复步骤

```bash
# 1. 杀死后台进程
taskkill /f /im git-credential-manager.exe

# 2. 禁用系统级 manager helper（编辑 C:/Program Files/Git/etc/gitconfig）
#    [credential] 段下改为:
#    helper =
#    空值 = 禁用，不是删除

# 3. 设全局内存缓存（24小时过期，终端输一次密码不再弹窗）
git config --global credential.helper "cache --timeout=86400"
```

### 原理

- 系统级 `credential.helper=manager` 是 Git for Windows 默认安装时写入的，调用 `git-credential-manager.exe` 处理认证
- GCM 会缓存 token 但在后台刷新时弹出 Windows 凭据对话框
- 设为空值（`helper =`）禁用 GCM，使用内存 `cache` helper 替代——只在你主动 `git pull`/`fetch`/`push` 时在终端内输一次密码，不主动弹窗
- 如果用户有 Azure DevOps 或其他依赖 OAuth 的 repo，「helper =」可能影响，届时按需恢复

### 排查

```
git config --system --list | grep -i cred   # 系统级
git config --global --list | grep -i cred   # 全局
tasklist | grep -i git-credential            # 进程是否存活
```
- **MSYS 路径转换吞掉 Windows 命令参数**：`taskkill /F /IM xxx.exe` 中的 `/F` 会被 MSYS 转成路径。解决：`MSYS_NO_PATHCONV=1 taskkill /F /IM msedge.exe`。同理影响所有带 `/` 前缀参数的 Windows 命令（`netstat /an`、`cmd /c` 等）。`cmd //c`（双斜杠）是另一种绕过方式。
- Do NOT use `cat`/`head`/`tail` to read files — use `read` tool
- Do NOT use `grep`/`rg`/`find` for content search — use `grep` tool（唯一例外：中文路径下 grep 返回空或 IO error 时，见上方 Known Quirks 的 grep 回退）
- Do NOT use `sed`/`awk` for file edits — use `patch` tool
- Do NOT use `ls` for file discovery — use `grep(target='files')` tool
- Reserve terminal for: builds, installs, git, processes, network, package managers
- **winget 在国内也可能失败**：winget 源虽然能搜索到包，但实际下载 URL 往往指向 GitHub Releases，国内直连会报 `InternetOpenUrl() failed 0x80072efd`。遇到此情况改用 ghfast.top 代理手动下载
- **RDP 下运行安装程序前**必须先关闭 PromptOnSecureDesktop，否则 UAC 安全桌面切换导致 RDP 断连

## 附：本技能 references

- `references/windows-long-paths.md` — Windows 长路径支持（LongPathsEnabled）——通用坑
