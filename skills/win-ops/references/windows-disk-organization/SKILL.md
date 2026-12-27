---
name: windows-disk-organization
description: Use when 整理磁盘/驱动器根目录或工作文件夹。分类顶层条目、判定在用vs残留、删前查引用、散落文件归位。
whenToUse: "要整理磁盘或工作文件夹、判定在用与残留并归位散落文件时用。"
version: 1.0.0
author: hermes-curator
license: MIT
category: windows
tags: [windows, disk, cleanup, organization, git-bash, files]
related_skills: [windows-python-scripting, comfyui-local-image-gen]
---

# Windows 磁盘 / 文件夹整理

## When to Use
用户说“某盘根目录很乱，整理整理”“整理工作文件夹”、清理驱动器顶层残留时。

## 核心原则
只清 **残留 / 空壳 / 重复副本**；**不动已安装软件**（注册表 + 服务绑定，搬走软件就废）、不动系统保留项、不动核心资产目录。

## 工作目录架构（用户定稿，长期维护目标）
`$WORK_DIR` = **工具/ + 作品域 两分**：
- `工具/` = AI 维护包养：脚本（`工具/脚本/<域>/`：小说/音乐/工程/宣传/通用/_archive）、AI 软件（`工具/AI/`）、共用资源。**工作要用的东西全在这**
- 作品域（`小说/ 音乐/ 图片/ 视频/ 游戏/ 工程/ 电商/`）= 只放作品，不放脚本/中间产物（用户铁律：作品文件夹只留正文.docx+封面.jpg）
- `工作记忆/` = AI 跨会话工作档案；`工作计划/` = 给用户看的板块计划
- 脚本迁移规则：迁完在原目录留一张引导 md（`_脚本已迁移至工具.md`）指向新位置，旧目录不留实体脚本
- ⚠️ **迁移前先静态验证**：grep import 关系确认无跨目录引用 + 确认入口脚本用 `__file__` 定位路径（而非写死绝对路径）→ 满足才可整体移动

## 步骤
1. **枚举顶层（别用 `du`）**
   - 目录：`find /d/ -maxdepth 1 -type d`；散落文件：`find /d/ -maxdepth 1 -type f`
   - ⚠️ `du -sh /d/*` 全盘统计会超时 exit 124；用 `ls -la` / `find -maxdepth 1` 快速枚举
2. **三类分桶**
   - 系统保留（`$RECYCLE.BIN` / `System Volume Information` / `pagefile.sys` / `DumpStack.log.tmp`）→ 不动
   - 已安装软件目录（7-Zip / ps / DaVinci Resolve / steam / WeGame / Weixin / WPS Office / 千问办公 / 视频播放器 / 手心输入法 / JianyingPro / epic / bilibili / douyin / 作家助手 / Thunder / QianwenApp …）→ 不动
   - 资产/工作目录（文件 / 下载 / model / AI / Hermes/plugins / hermes md / Documents …）→ 按用途归位
3. **删任何目录前先查引用**：grep `config.yaml`、相关脚本、技能是否引用该路径
   - 典型：两个拼写几乎一样的目录（如 `Hermes/plugins` vs `hermes chajain`）→ 对比两者内容 + 看 config 实际引用哪个（正确拼写那个），另一个是误建副本才删
   - ⚠️ 别对整棵 hermes 目录 `grep -rln`（太慢，易 exit 124）——直接 grep `config.yaml` 与具体文件
   - ⚠️ 清理 **scripts 目录**时：先 grep 正式脚本的**硬引用相对路径**——凭据 json（cookies/token/credentials）常被管线脚本 `open('fanqie_token.json')` 之类硬引用，看着像临时产物（tmp_*/sync_state*/一次性探针）也**不能动**；分类前先列出保护清单（哪些 py 引用了哪些 json/py），移动后再 grep 一遍确认无残留引用
4. **删前先归档，不直接 rm**：拿不准或用户说"不要了"的目录/文件，先移动到工作区旁的 `_归档/<分类>/<原名>-<日期>`（保留可恢复性），用户确认后再删；相对路径 mv 易误建到当前目录下——用绝对路径 + 先 `mkdir -p` 目标
5. **空壳目录先探再删**：`D:\c`、`D:\d` 这类一层层空目录链，先 `find` 看有没有藏真文件；藏着真文件先归位到对应工作区、再删壳
6. **散落文件归位**：主题资料 PDF → 知识库对应分类（如 `$VAULT\\<分类>\`）；业务成品 → 对应工作区
7. **交付汇报**：清掉了什么 + 为什么、留下什么 + 为什么不动，一次说清
8. **删除内容后做技能引用审计**：`grep -rln <已删名/路径> "$SKILLS"`，把命中分两类处置
   - **教训案例引用（教材）** → 保留。挂掉的书/失败业务线在教训库里的引用（如番茄挂书教训库、技能里"某书死于 XX 指标"、字数 CV 指纹）是跨会话防重犯的素材，不要删
   - **可执行脚本的示例路径/参数** → 泛化。脚本注释/文档里的示例若指向已删的具体路径（`python verify_chapters.py "D:/.../<已删书>"`），改成通用占位符（`<书目录>`），否则未来照抄即撞死路径。**写技能脚本示例时就用占位符，别写某本真书/真目录路径**——那本书删了示例就烂了
   - **运行时残留**（agent.log、session dump、*_store.db）里的旧会话关键词是运行痕迹，不是违规内容也不是技能/记忆条目，单独说明、不并入技能审计结论
9. **整理收尾必须含"记忆+技能"陈述**（用户默认期望，"记忆和技能整理没有?"）：文件夹整理完后主动汇报三层——记忆更新了哪些条目、技能补/修了哪些节、哪些引用保留为教训案例；并列出未清的运行时残留待用户拍板。不要只报文件夹层面

## 脚本整合（scripts 归拢）
用户抱怨“脚本太多/乱/一个任务几个脚本”时：
1. **先归档一次性脚本**：读脚本头提取用途（docstring + 修改时间），生产工具 vs 一次性排查脚本（`probe_*`/`call_*`/`catch_*`/`capture_*`/`verify_*` 多为事故排查遗留，问题解决后不会再碰）分桶；一次性脚本 `mv` 到 `脚本\_archive\YYYY-MM-DD\<业务>\`，只移不删
2. **查 import 依赖再决定动不动文件**：grep 各脚本 `import <共享模块>` 与 `sys.path.insert(0, os.path.dirname(...))`——共享模块（如 fanqie_api / token_ledger / deslop_check）一旦与入口脚本分离即断链；共享模块被大量脚本依赖时不要搬文件，改为留原位置 + 建统一索引
3. **同任务多脚本 → 统一入口 dispatcher**（不重写原逻辑）：建薄入口 `python <task>.py <action>`，argparse 收集剩余参数后 `subprocess.run([sys.executable, 原脚本] + extra, cwd=脚本目录)` 调原脚本；原脚本保留不动，零回归风险
4. **建统一索引 README**：`脚本\README.md` 一张表列全部业务线 → 脚本位置 → 用途 → 有无统一入口；业务脚本留在原目录（避免 import 链 + 硬编码相对路径断裂），索引替代“翻目录找脚本”
5. **验证入口真的能跑**：`python <entry>.py --help` 显示 usage 只是第一关；再跑一个真实子命令确认调度生效——真实命令因做网络/IO 活而超时，恰恰证明 dispatcher 转发正确

## 用户规矩（硬约束）
- **`D:\下载` 豁免**：整理任务中完全不碰下载区（用户：“下载文件夹不用管”）。下载区里的散落文件即使违反“归位工作区”规矩，也**默认不动**，只在汇报里提一句。
- **`$WORK_DIR\工程` 操作必须先问**，不擅自删/改。
- 只清残留 / 空壳 / 重复副本；已安装软件与核心资产一律不动。

## 空间清理（C 盘告急，按实测收益排序）

C 盘只剩几个 GB 时，先按下面顺序扫（本机实测值，重新测量后再动手）：

| 目标 | 实测体积 | 做法 |
|---|---|---|
| `%LOCALAPPDATA%\uv` | **5.9 GB** | `uv cache clean`（只清缓存，**本体不能删**） |
| `%LOCALAPPDATA%\Temp` | 4.7 GB / 近 2 万文件 | 遍历删 mtime 早于 1 小时的文件，占用中的跳过 |
| VS 安装器 `C:\ProgramData\Microsoft\VisualStudio\Packages` | 1.3 GB | 装完即可删 |
| `%LOCALAPPDATA%\electron\Cache` | 546 MB | 直接删（重下走镜像） |
| `%LOCALAPPDATA%\npm-cache` | 414 MB | 直接删或 `npm cache clean --force` |
| Edge `Default\Cache` + `Code Cache` | 437 MB | **先查 `Get-Process msedge`，在跑就跳过**，不擅自关用户浏览器 |
| `$HERMES_HOME\cache` 下 `state-snapshots` 等 | 数百 MB | **不在 C 盘**（现行 `$HERMES_DATA`）；旧快照可删；`scratch/` 里有在办项目的中间产物，别整目录删 |

- **`C:\ProgramData\Package Cache` 不能删**（1.3 GB 级别）：它是 VS 修复/卸载要用的负载，删了以后 Build Tools 出问题只能重装。删的是上面那张表里的 `VisualStudio\Packages`，两者别搞混。
- **Temp 必须按 mtime 过滤**：无差别全删会把正在运行的程序（输入法、办公软件）的临时文件一起干掉，表现为程序莫名的文件错误。忽略占用中的文件（`except` 直接跳过）比「先关程序再删」安全。
- **Hermes 的 scratch 目录 24 小时自动清理**：前一天生成的「清理方案 json / 校验脚本」第二天就不在了，别假设它还在——重新测量，几秒钟的事。
- **测量用纯 Python `os.walk` 求和**，别用 `du`/`find`（慢、易超时）；也别在 bash 双引号里用 `sed 's|/|\\|g'` 拼 PowerShell 路径（`\|` 提前结束 s 表达式，报 `unterminated 's' command`，量出来全是 0 MB 假值）。
- **判后台任务存活不要用 MSYS 的 `ps -p <pid>`**：它看不到原生 Windows 进程，会误报「已结束」导致白重启——用 `Get-Process -Id <pid>`（有值才算在跑）。
- **收尾报实数**：清理前后各读一次 `shutil.disk_usage('C:\\').free`，用差值为准，不要拿各目录体积相加当作释放量。

## Pitfalls
- **合并看似相同的脚本时，绝不凭头部重写**：两个脚本头部读起来一模一样（同流水线换 provider），但正文各自积累了生产逻辑（不同重试策略、state 文件、token 记账、世界观 prompt 表、二次扩写分支）——重写必然丢逻辑。先 diff 全文；差异通常只有少量常量（API_URL/MODEL/KEY_ENV/输出目录），能参数化就参数化，不能就 dispatcher 调原脚本，原文一个字节不动。
- 移动脚本前 grep `sys.path.insert` 与相对路径 `open('xxx.json')`——共享模块与凭据文件的硬引用一旦分离即断链，恢复要靠 grep 反向定位。
- 原生 Windows 工具（python、`py_compile` 等）读不了 git-bash `/d/` 路径 → 用 `D:/` 原生盘符路径（详见 windows-python-scripting 坑 2）
- 目录总大小用 `du -sh` 慢且易超时；先 `find -maxdepth 1` 枚举
- 判定目录用途以 config 实际引用为准，不凭目录名猜；名字接近的重复目录务必 diff 内容再决定
- 凭据 json 文件名/位置由正式脚本硬编码，**不要按"临时/无用"外观归类**——误移管线凭据会让所有依赖它的脚本当场失效，且恢复要靠 grep 反向定位
- 删除内容时用户说"发布的平台上有，本地不留"——先归档再删，等用户确认；已发布平台内容与挂掉的业务线先整体移 `_归档`，不逐文件挑
- **移动/合并带工具链的目录前，grep `.bat`/`.cmd`/`.ps1`/`.lnk`/工作流 json 里的绝对路径**：图形工具（ComfyUI 等）的启动 bat /快捷方式常把工作目录写死（如某目录同时当 input+output），跨目录移动即断链且报错难查。只查脚本和 `config.yaml` 不够——磁盘目录合并因这条被冻结到最后处理
- **脚本目录迁走后 `__pycache__` 残留会让 `rmdir`/`rm -rf` 失败报 "Directory not empty"**：先 `find <dir> -name __pycache__ -type d` 清掉再删；实在删不掉不影响使用，别卡在这

### 2026-11-09 实测补充（D 盘大整理踩的五个坑）

- **空目录不等于垃圾，可能是配置目标**：删 `$WORK_DIR\图片`（当时 0 文件）后，ComfyUI 的 `_launch_8188.py` 里 `--output-directory $WORK_DIR\图片\成品` / `--input-directory ...\素材` 全断。**判定步骤**：删任何目录前，先用它最后一级名字 grep 一遍 `*.py` / `*.bat` / `*.yaml` / `*.json` / `*.lnk`。空目录尤其可疑——它空着往往正因为它是个"输出目标"。
- **移到回收站 ≠ 释放空间**：`[Microsoft.VisualBasic.FileIO.FileSystem]::DeleteDirectory(..., 'SendToRecycleBin')` 或 `Remove-Item` 进回收站后，文件仍在 `$Recycle.Bin` 里占磁盘。实测 5,047MB 进了回收站，D 盘可用空间一个字节没变；清空后才真释放。**要省空间就必须彻底删**（或删完立刻清空回收站）。
- **"很久没动" ≠ "能删"，必须有证伪证据**：删 18.5GB 的 ACE-Step 用的不是"8 月后没动过"，而是用户自己写的 README「17 首已全部发布，**该线已证伪**、暂不投产能」+ `output\` 里只有一个 0 字节 ledger。反过来，GPT-SoVITS 停了 1.5 个月也**不能删**——它只是停用，没有证伪。**判据：证伪证明 > 停用时长**。
- **删"重复副本"前必须算哈希，不能按文件名和大小判**：`归档\工程-2026Q4\青阳结算工作区` 2186 个文件看着像旧版备份，哈希比对后只有 115 个（152MB）与现行位置重复，**2071 个（2.16GB）是独有的**（10 月整改过程、微信群照片、微信数据库导出）。按名字删就全没了。
- **删带 `.git` 的目录要先解除只读属性**：`shutil.rmtree` 与 `Remove-Item -Recurse -Force` 都会在 `.git\objects\pack\*.idx` 上报 `[WinError 5] 拒绝访问`（62 个目录全失败）。正确顺序：
  ```powershell
  Get-ChildItem -LiteralPath $t -Recurse -File -Force | ForEach-Object { $_.Attributes = 'Normal' }
  Get-ChildItem -LiteralPath $t -Recurse -Directory -Force | ForEach-Object { $_.Attributes = 'Directory' }
  Remove-Item -LiteralPath $t -Recurse -Force
  ```
- **大整理一律"只移动不删除"**：历史进 `_归档\<主题>-<YYYYMM>\`，并在 `_归档\README-归档说明.md` 里逐项写明"是什么、什么时候的东西、为什么不能删"。用户几个月后只会看这份说明。
