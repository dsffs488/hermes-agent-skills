> ⛔ 历史参考：`D:\Hermes` 已于 11-14 删除，勿照跑。
# C 盘瘦身与 C→D 迁移协议

适用：C 盘紧张（<15GB 可用）、老板要求"C 盘只留系统组件和编程语言，其余按类别放 D 盘"、或要把 Hermes 数据搬出系统盘。

## 0. 先量三件事（顺序不能反）

```bash
df -h /c /d                     # 盘级剩余，秒出
```

目录级**不要**用 `du -sm */` 扫 `C:\`：Program Files / Windows 递归会跑 >7 分钟并超时。用下面这个并行脚本，只算指定目标：

```python
import os, concurrent.futures
def size(p):
    t = 0
    for r, d, f in os.walk(p, onerror=lambda e: None):
        for x in f:
            try: t += os.path.getsize(os.path.join(r, x))
            except: pass
    return t
bases = (r'C:\Program Files', r'C:\Program Files (x86)', r'C:\ProgramData',
         r'C:\Users\<user>\AppData\Local', r'C:\Users\<user>\AppData\Roaming')
targets = [os.path.join(b, x) for b in bases if os.path.isdir(b)
           for x in os.listdir(b) if os.path.isdir(os.path.join(b, x))]
with concurrent.futures.ThreadPoolExecutor(12) as ex:
    res = sorted(ex.map(lambda p: (size(p), p), targets), reverse=True)
for s, p in res[:35]: print('%8.0f MB  %s' % (s / 1048576, p))
```

跑 >10 分钟的命令会自动转后台并通知；不要反复 poll，直接做别的清理项，等完成通知。

## 1. Hermes home 是系统盘最大单一占用（实测 35.13GB）

| 子目录 | 大小 | 性质 | 处置 |
|---|---|---|---|
| `checkpoints/store` | 19.1GB | **git 仓库**（文件检查点快照），`objects/` 占满 | `git gc --prune=now` 压缩；压不下来就迁 D |
| `hermes-agent` | 5.4GB | 程序本体（含 .git） | 迁 D |
| `tools` | 2.0GB | 工具运行时 | 迁 D |
| `profiles` | 1.2GB | 经理档案 | 迁 D |
| `state-snapshots` | 963MB | update 回滚点 | 见 SKILL.md §三之三③ |
| 5 个 browser profile | 3.6GB | 登录态 | 按活跃度留/删（见下） |
| `cache` | 812MB | scratch 外的缓存 | 可清 |
| `installs` / `node` | 908MB / 309MB | 运行时 | 编程语言类，可留 C |

**checkpoints 是 git 仓库**这一点最容易漏：它看起来像一堆快照目录，实际 `store/` 下有 `HEAD`、`refs/`、`objects/`。先 `git count-objects -vH` 看松散对象占比，再 `git gc --prune=now`；`gc` 在大库上要跑几分钟，必须放后台。

实测效果（19.1GB 的库）：松散对象 `count 10137 / size 10.29GiB` + `size-garbage 2.14GiB` → `count 0`；pack 5 个 6.22GiB → **1 个 4.54GiB**；目录 **19.1GB → 4.66GB（省 14.6GB）**，历史一条没丢。**这是单点收益最大的一刀，优先做。**

**browser profile 判活**——不要按名字或总量杀，登录态重建成本高：

```bash
for p in pw_edge_profile edge_debug_profile browser-harness-profile \
         browser-quzheng-profile edge-auto-profile; do
  echo "$(du -sm $p | cut -f1)MB  $p  近月文件: $(find $p -maxdepth 2 -type f -newermt '2026-10-01' | wc -l)"
done
```

判据：近月文件数 **个位数 = 废弃**（`pw_edge_profile` 2 个 → 删，省 823MB）；**几十到上百 = 在用**（`edge_debug_profile` 77 / `browser-harness` 91 / `browser-quzheng` 144 / `edge-auto` 112 → 全留）。

## 2. 安全速清项（不需要决策）

| 项 | 实测可回收 | 命令 |
|---|---|---|
| 用户 Temp | 216MB | `rm -rf /c/Users/<user>/AppData/Local/Temp/*` |
| 废弃 browser profile | 823MB | 按 §1 判活后 `rm -rf` |
| 回收站 | 225MB | `powershell -c "Clear-RecycleBin -Force"` |
| hermes `cache/`（scratch 外） | 数百 MB | 保留 `cache/scratch`（当前会话脚本在用） |
| `state-snapshots` 整库副本 | 约 560MB | 先做逻辑备份（sessions/messages 导出 JSONL.gz）再删 |
| `data/cache/pruned`（工具输出降级缓存） | 54MB→10MB | `find Hermes/data/cache/pruned -type f -mtime +3 -delete`（只删 3 天前的；当天文件是本会话的工具结果，留着可回捞） |
| `data/cache/uv`（uv 包缓存） | 800MB→1MB | `UV_CACHE_DIR="$HERMES_DATA/cache/uv" $HERMES_DATA/tools/uv-*/uv.exe cache clean` |
| `data/cache/pnpm/store` | 93MB（`store prune` 只清无引用包） | `pnpm.exe store prune --store-dir "$HERMES_DATA/cache/pnpm/store"`；剩下 800MB+ 是插件在引用的包，**不要再硬删** |

## 3. C→D 迁移协议

老板口径：**C 盘只留 Windows 系统组件 + 编程语言运行时（Python / Git / Node），其余按类别搬 D 盘**；Hermes 相关全部进 `D:\Hermes`，git 相关进 `D:\Git`。

### 3.1 建骨架（先查重，Windows 不区分大小写）

```bash
ls -d /d/hermes /d/Hermes 2>/dev/null   # D:\hermes 与 D:\Hermes 是同一个目录
mkdir -p /d/Hermes /d/Git
```

### 3.2 复制不删源（第一轮）

```bash
robocopy "C:\Users\<user>\AppData\Local\hermes" "D:\Hermes" /E /R:1 /W:1 /NFL /NDL /NP
```

- **第一轮绝不用 `/MOVE`**。复制完、验证完，第二轮才删源。
- `/E` 含空目录；`/R:1 /W:1` 避免被单个锁定文件拖死。
- 被占用的文件（`state.db`、`state.db-wal`、正在写的日志）会跳过并列出——这是正常的，最后单独处理（见 3.3）。
- 实测 20.17GB / 290,855 文件 / **12 分钟** / 约 1,689 MB/分 / **失败 0**；超 10 分钟的命令会自动转后台，别反复 poll，直接做别的清理项。

### 3.3 切 `HERMES_HOME`

Hermes 自身在提权路径不跟随链接时会提示：`point HERMES_HOME (or the link) at the real directory`——即 `HERMES_HOME` 是官方支持的数据目录切换方式。

```bash
setx HERMES_HOME "D:\\Hermes"      # 用户级，新进程生效；当前会话不生效
```

**不要**用 junction/symlink 替代（见 SKILL.md 记忆存储那条：提权路径不跟随 reparse point）。

**切完 HERMES_HOME 还有四处必收尾（2026-11-05 实测：漏了任何一处桌面端就打不开）**：
1. 主 config + 各 profile config.yaml 里硬编码的 C 路径（venv python `command:`、`skills.external_dirs`）批量替换成新盘——反斜杠有单/双/正斜杠三种写法，三种都要替换；历史日志/快照里的残留不改。
2. 桌面 + 开始菜单的 `.lnk` 快捷方式指向旧 C 路径的 exe，用 WScript.Shell 改 TargetPath/WorkingDirectory/IconLocation。
3. `gateway-service/Hermes_Gateway.vbs`（UTF-16LE 带 BOM）内嵌 HERMES_HOME/VIRTUAL_ENV/PYTHONPATH/python 启动行多处 C 路径，二进制读→decode('utf-16')→replace→encode('utf-16') 回写；`HermesCompactOnExit` 等计划任务动作同步改（`Get-ScheduledTask`→改 Actions→`Set-ScheduledTask`）。指向 `cache/scratch` 的一次性探测任务不用救（scratch 24h 清理，本来就死）。
4. 迁移前若有被打断的 update，删新 HOME 下 `.hermes-update-in-progress.lock`/`.hermes-update-paused-gateways.lock` 残留锁。

验证顺序：新进程 `HERMES_HOME=<新盘> hermes -z '只回答两个字：在线'` 通了，才拆 C 侧链接（`cmd //c rmdir` 只删链接本身）；拆完从快捷方式启动桌面端，看 `logs/desktop.log` 出现 `gateway is ready` 且 `errors.log` 无 `hermes_dir_acl` reparse point 警告。

### 3.4 验证（缺一不可）

重启 Hermes 后逐项确认：① 记忆能读能写（越过 trade 一次 memory 操作看回执 usage）；② 会话列表能开；③ 技能能加载（`skills_list`）；④ `state.db` 大小与迁移前一致；⑤ 旧目录还在（未删）。

**复制阶段的完整性核对要比对同名子树，不要比 SKILL.md 总数**：实测 D 盘 1467 个、C 盘 1183 个，差出来的 284 个全在 `plugins/` 下（C 盘的 plugins 是链接，`find` 不跟随，robocopy 却把内容展开了）。正确口径是逐项比 `skills/`（156=156）与 `profiles/`（324=324），两边相等即复制完整。

### 3.5 删源

验证通过、且跑满一个工作日无异常后才删 C 盘原件。删前用 `du -sm` 记一份"已迁清单"，防止事后无法核对。

## 4. 软件清单与卸装（比扫目录快一个数量级）

**拉清单读注册表，不要遍历 Program Files**：

```bash
powershell -NoProfile -Command "
\$keys='HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*','HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*','HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*'
Get-ItemProperty \$keys -ErrorAction SilentlyContinue | Where-Object {\$_.DisplayName -and -not \$_.SystemComponent} |
  ForEach-Object { [PSCustomObject]@{Name=\$_.DisplayName; MB=[math]::Round(\$(if(\$_.EstimatedSize){\$_.EstimatedSize/1024}else{0})); Loc=\$_.InstallLocation} } |
  Sort-Object MB -Descending | Select-Object -First 40 | ConvertTo-Json -Compress"
```

`EstimatedSize` 是注册表记录值，与实际目录可能不符（OneDrive 报 413MB 实际目录都不存在）——**要删的项先用 `du -sm` 复核**。

**空壳残留判据**：目录只有 0–7MB 的第三方软件项＝卸载残留（更新器/旧平台），直接删不用问（实测 `bilibili-updater` 0MB、`QuarkUpdater` 0MB、`360` 7MB、`Google` 0MB、`Ubisoft` 0MB）。用户点名"删掉哔哩哔哩"时，实际命中的往往就是这种 updater 空壳。

**卸载命令**：
```bash
winget uninstall --id <PackageId> -e --silent --accept-source-agreements   # 先 winget list 拿准 ID
cmd //c "C:\\Windows\\System32\\OneDriveSetup.exe /uninstall"              # OneDrive：winget 报 0x800401f5 Application not found
```
卸载后复查目录：实测 Windows SDK 2.3GB→57MB（干净），LibreCAD / Autodesk Genuine Service 直接删目录即可（无关键注册表依赖）。

**自建"待删"目录是最高性价比目标**：老板标记过 `D:\_待删复核` 这类目录动辄 10GB+（实测 14.7GB：torch wheel、ComfyUI 残件、微信备份重复件），先列内容确认是安装中间包/重复备份，整目录删。

## 5. 坑

- **`state.db` 被当前会话占有，但能在线迁**：`hermes sessions optimize` 会拒绝并列出持有 PID（保护，**禁 `--force`**），然而**迁移**不需要停机——SQLite backup API 走读事务，5 秒级完成且结果一致：

```python
import sqlite3
s = sqlite3.connect('file:$HERMES_DATA/state.db?mode=ro', uri=True)
d = sqlite3.connect(r'$AGENT_HOME\_备份\state.db')
s.backup(d)          # 源头只读打开，backup 是增量拷贝，不加写锁
print(d.execute('pragma integrity_check').fetchone())   # 必须 ok
```

实测 954MB 用时 5.3s，会话数/消息数与源一致、`integrity_check=ok`。**只有 VACUUM（文件变小）才必须停机**——两件事不要混为一谈，否则会把可在线完成的工作推给停机窗口。
- **磁盘剩余不是磁盘容量**：`df` 的 Size 是总量，看 Avail。旧笔记里「可用 147.87GB」实际是 148GB 的总容量，错了一整个数量级。
- **`du` 全盘超时不是磁盘慢**，是 Windows 小文件数量太多；按目标并行才是正解。
- **删软件前必须问**：老板明确"暗区突围、WeGame、Steam、壁纸软件留着"，其余不常用软件（如 B 站客户端）**先拉清单问过再卸**。但清理垃圾文件/缓存不需要问，别把两者混为一谈导致什么都不做。
- **给原生 exe 传 MSYS 风格路径会静默无效**：`UV_CACHE_DIR=/d/agent/...` 让 `uv cache clean` 回 `No cache found at: /d/agent/...`（明明目录就在那）、`pnpm store prune` 回 `Removed 0 files` 却不报错。路径类参数与环境变量值一律写 `$AGENT_HOME/...` 正斜杠原生路径；判据是**看回执数字**（`Removed 781MB` 才算清成功，`Removed 0 files` 就是路径没认出来）。
- **`rm -rf` 在 Windows git-bash 下遇长路径/保留名可能失败**，失败项单独列出来用 `powershell Remove-Item -LiteralPath -Recurse -Force` 补。
