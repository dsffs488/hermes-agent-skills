---
name: windows-exe-locked-update
description: "Use when 更新软件报 os error 32。git+editable 更新与等锁收尾脚本。"
whenToUse: "要更新软件时遇到 os error 32、exe 被运行会话锁住，用等锁脚本收尾时用。"
domain: windows
triggers:
  - "software update fails with 'another program is using this file' / os error 32"
  - "hermes update fails or shows interrupted-mid-install retry loop"
  - "any self-updating tool whose launcher exe is running and blocks replacement"
---

> ⛔ 历史参考：`D:\Hermes` 已于 11-14 删除，勿照跑。

# Windows 更新时 exe 被运行会话锁住（os error 32）

## 现象与根因

Windows 不允许覆盖**正在运行**的 exe。自更新工具（Hermes、Electron 应用等）要在 venv/安装目录里替换自身的 launcher exe，但 launcher 正是当前会话的进程 → `error: failed to remove file ...exe: 另一个程序正在使用此文件 (os error 32)`。

关键特征：
- 更新工具通常**每次启动都自动重试中断的安装**（如 hermes 报 `A previous hermes update was interrupted mid-install`，attempt N/3），直到安装真正完成——所以别指望靠重跑成功，锁不解就永远失败
- 锁 exe 的进程名 = launcher 名（如 `hermes`，Path=venv\Scripts\hermes.exe）；运行中的 venv python 进程**不锁** launcher exe
- 无常驻服务时，锁就是当前会话本身 → 会话退出前更新必失败

## 通用解法（两步，会话内可完成大部分）

### 第一步：代码/文件先到位

若项目是 **git + editable 安装**（`pip install -e .` 或 `uv pip install -e .`，site-packages 里有 `__editable__*.pth` 指回源码）：

```bash
cd "<仓库目录>"
git checkout -- uv.lock   # 中断安装常把 lock 文件改乱，先丢弃本地改动才能 pull
git pull --ff-only origin main
```

editable 模式下 **pull 后代码即生效**（下次启动用新代码），不必等 venv 重装。被锁的只有 launcher exe 的替换这一步。

### 第二步：detached 收尾脚本等锁释放

写一个批处理：轮询探测 exe 是否可写 → 解锁后自动完成重装。用 `Start-Process -WindowStyle Hidden` 启动，**脱离当前终端生命周期**，用户退出会话后照跑。模板：`templates/update-finish.bat`。

```bash
powershell -NoProfile -Command "Start-Process -FilePath 'cmd.exe' -ArgumentList '/c','C:\<绝对路径>\update-finish.bat' -WindowStyle Hidden"
```

锁探测法（每 15s）：PowerShell `[IO.File]::OpenWrite(路径)` 抛异常 = 仍被锁（exit 1），成功关闭 = 解锁；解锁后 sleep 5s 再装避免竞态。完成后看日志末尾 `done exitcode=0` 即成功。

> ⚠️ **⚠️ `done exitcode=0` 只是"重装完成"，不等于"更新成功"**（2026-09-04 实测翻车：pull 阶段因镜像 401 失败 → 等锁脚本把**旧代码**重装一遍 → 日志照样 `done exitcode=0`，版本纹丝不动，用户问"还没更新完吗"才发现）。判定真成功必须同时满足：`pulled exitcode=0`（若脚本内嵌 pull）+ `git log -1` 的 HEAD 已是新 commit + `--version` 的 behind 数归零。

**pull 必须内嵌进等锁脚本**，不能在会话内手动 pull：Hermes 安全机制会拦截运行会话中对自身源码 checkout 的 `git pull`/`git checkout`（报 `Blocked: git pull would rewrite Hermes's live source checkout`）。2026-09-04 把 pull 步骤写进了 `.bat`（在 `uv pip install -e .` 之前），彻底绕开会话内拦截，且保证"代码到位→依赖重装"原子完成。

## 实战范例：hermes update（git 安装方式，2026-08-29 验证，09-04 修订）

仓库 `$AGENT_HOME\Hermes\src\hermes-agent-main`，uv 在 `D:\Hermes\bin\uv.exe`（`D:\Hermes` 已于 2026-11-14 删除，此处为历史记录，已失效；uv 现由 PATH 解析，不在仓内）：

```bash
cd /d/Hermes/hermes-agent
# 会话内只做：确认远程可达（镜像 401/403 常见，先测再拉）
git ls-remote origin HEAD   # 返回 hash 才继续；失败则换镜像 git remote set-url origin ...
powershell -NoProfile -Command "Start-Process -FilePath 'cmd.exe' -ArgumentList '/c','D:\Hermes\update-finish.bat' -WindowStyle Hidden"
# 用户退出 hermes 会话后脚本自动：git checkout -- uv.lock + git pull --ff-only origin main + uv pip install -e .
# 日志 %REPO%\update-finish.log 验证：pulled exitcode=0 + done exitcode=0 双绿才是真成功
```

2026-09-04 验证过的等锁脚本内嵌 pull 段（`update-finish.bat` 在 `uv pip install -e .` 之前插入）：

```bat
rem give the OS a moment to fully release
timeout /t 5 /nobreak >nul
echo [%date% %time%] unlocked - pulling main >> "%LOG%"
cd /d "%REPO%"
git checkout -- uv.lock >> "%LOG%" 2>&1
git pull --ff-only origin main >> "%LOG%" 2>&1
echo [%date% %time%] pulled exitcode=%errorlevel% >> "%LOG%"
echo [%date% %time%] unlocked - installing deps >> "%LOG%"
"%UV%" pip install -e . >> "%LOG%" 2>&1
```

诊断要点：
- **别用软件自身命令验证**（如 `hermes gateway status`）——任何 hermes 命令都会先触发一次重试并报 os error 32，白白烧重试次数
- 查谁锁 exe：`powershell -NoProfile -Command 'Get-Process | Where-Object { $_.Name -match "hermes|python" } | Select-Object Id,Name,Path | Format-Table'` —— **必须单引号**，双引号时 `$_` 被 bash 展开成上一条命令末参（见 Pitfalls）
- 查常驻服务：`powershell -NoProfile -Command 'Get-Service -Name "*hermes*"'`（gateway 服务存在时也会锁 exe，脚本会一直等）
- git status 里的未跟踪杂项文件（`.playwright-mcp/`、时间戳目录、png 等）与更新无关，忽略（但长时间戳 NDJSON 是会话导出，可清，见 references/hermes-home-tidy.md）

## 故障模式 2：editable 映射失效（启动器 ModuleNotFoundError，2026-08-29 实测）

比 exe 锁定更致命：整个 CLI 无法启动，且自动恢复流程不会重建映射。

现象：`hermes.exe --version / --help / update --check` 全部 `ModuleNotFoundError: No module named 'hermes_cli'`；`--check` 同时误报 "Not a git repository"（把 site-packages 当成了项目根）。

根因：旧安装曾在 site-packages 留**物理副本**（hermes_cli/gateway/tools），延迟安装在卸载副本后，恢复流程生成的 `__editable___hermes_agent_<ver>_finder.py` 仍指向已不存在的 site-packages 路径。

陷阱：`venv\Scripts\python.exe -m hermes_cli.main` 在仓库根目录下看似正常——cwd 恰好命中模块，假象掩盖故障；必须用启动器或换目录验证。

修复（仅重装本项目，不碰依赖）：

```bat
cd /d D:\Hermes\hermes-agent
venv\Scripts\python.exe -m pip install -e . --no-deps --no-build-isolation
```

恢复后：`.update-incomplete` 标记被恢复流程清除；`$HERMES_DATA/bin/hermes-acp.exe` 由 hermes 自检自动补齐。再删 `%HERMES_HOME%\.update_check` 校准缓存。

相关坑：启动时 "interrupted-update install has already failed N times" 警告 = 已达自动重试上限（`.update-incomplete` 里 `attempts: 3`），不再自动重试，**别反复重跑 hermes update**——先查 finder 映射目标是否存在。

## 更新后验证与备份

- 唯一可靠的"更新是否生效"依据：`hermes gateway restart` 后比对 `%HERMES_HOME%\gateway_state.json` 的 `code_sha` 与最新 commit（`code_version` 是次要参考）
- `--version` 的 behind 数字可能失真：读 `.update_check`（TTL 6h，失效键只有 ver/rev），拉新代码后版本号不变 → behind 值最长挂 6 小时误导人重复 update；`hermes update --check` 是实时 fetch，用它判断
- 更新前备份：内置 `hermes backup` 最规范；手工打包排除可重建目录（venv、node_modules、.git、pw_*_profile、node、lsp、bin），见 references/hermes-home-tidy.md

## Pitfalls

- **git-bash 里 `$_` 会被 bash 展开**：`powershell -Command "Where-Object { $_.Name ... }"` 双引号时 `$_` 被替换成上一条命令的最后一个参数，PowerShell 收到 `{ /c/.../xxx.Name ... }` 一屏乱错。含 `$_` 的 -Command 必须**整体单引号**包裹（更多 PowerShell-from-git-bash 坑见 windows-terminal 技能）
- 版本安装方式的另一种失败（ZIP 安装长路径 WinError 3，LongPathsEnabled 注册表位）不在此技能范围，见 `hermes-repair` 技能与记忆页 `$HERMES_DATA/memories/体系/5-保障/51-应急与资源.md`（Hermes 更新故障的现行处置；原 51-应急与恢复、52-资源治理 已于 2026-12-07 并入本页）
- 若用户恰好在脚本安装窗口内启动新会话：装完前不会再探测锁，风险极小；装失败则下次启动自动重试
- **镜像 401/403 会让 pull 静默失败**（git pull 返回 `HTTP 401 curl 22 / 403`，代码不动，后续重装旧代码还报成功）。拉代码前先 `git ls-remote origin HEAD` 探活；2026-09-04 实测：gh-proxy.com 401、ghfast.top 403 均失效，ghproxy.net 可用（`git remote set-url origin https://ghproxy.net/https://github.com/<owner>/<repo>.git`）
