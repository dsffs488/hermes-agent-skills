# Windows C 盘缓存/垃圾清理方法论（2026-08-11 实测）

一次清理战果参考：C 盘 148G 从 14G 剩余(91%) → 54G 剩余(64%)，释放 ~40G
（Temp 12G + uv 8.5G + npm 3.2G + Windows Temp 0.8G + 千问 IndexedDB blob 13G + Trae 3.4G + updater 缓存 0.6G + 其他）

## 大目录分析流程

```bash
df -h /c                                  # 看剩余空间
du -sh /c/Users/$USER/* | sort -rh | head -15   # 用户目录大头
du -sh /c/Users/$USER/AppData/Local/* | sort -rh | head -15
# 逐层下钻：AppData → Local/Roaming → 应用目录 → User Data → Default → 具体缓存
```

## Chromium/Electron 应用数据位置（核心知识点）

**程序本体装 D 盘，但 User Data 默认在 C 盘 AppData**——这是 Chromium 内核的统一机制，
Edge/微信/WPS/千问桌面版全一样。用户问"X 为什么不装在 D 盘却占 C 盘"时先解释这个，
再给清理方案（D:\QianwenApp（示例文件已在 2026-11 清理中移除，仅示格式） 是程序，C:\Users\...\AppData\Local\Qianwen\User Data 是数据）。

User Data 里大头通常：
- `Default/IndexedDB/<origin>.indexeddb.blob` —— 网页应用二进制存储（AI 会话生成媒体缓存，能到 13G）
- `Default/IndexedDB/<origin>.indexeddb.leveldb` —— 数据库索引（聊天记录/结构化数据，几十~几百M）
- `Cache` / `Code Cache` / `GPUCache` / `Service Worker` / `remote_resource_cache`

清理原则：
- **可清**：blob 目录、Cache 系、Crashpad、ulog、remote_resource_cache
- **保留**：leveldb（索引/记录）、登录态、qianwen_user_info 之类配置
- 清 blob 的风险：历史会话的图片/附件打不开（文字记录还在）——删前说明

## agent 运行环境（qwen-agent 类）勿删核心

`User Data/qwen-agent/resources/` 里：
- `packages`(1.5G) / `bins`(250M) / `runtimes`(160M) = agent 执行代码的运行环境，**删了功能坏**
- `cache`(380M) = 纯缓存，可清
- 判断依据：用户最近是否还在用（看目录 mtime，如 `ls -lat AppData/Local/Qianwen/`）

## 缓存清理清单（实测可安全删）

| 目标 | 大小级 | 命令 |
|------|--------|------|
| AppData/Local/Temp | 可达 12G | `rm -rf Temp/*`（被占用文件自动跳过） |
| C:\Windows\Temp | ~1G | `rm -rf /c/Windows/Temp/*` |
| AppData/Local/uv/cache | 可达 8.5G | `rm -rf uv/cache`（uv 按需重建） |
| AppData/Local/npm-cache | 可达 3.2G | `rm -rf` 整个目录（`npm cache clean --force` 清不干净 _npx 残留，实测清了仍剩 2.2G） |
| 应用 updater 缓存（`@zcodedesktop-updater`、`toonflow-updater`） | ~600M | `rm -rf`（软件更新时重下） |
| 360se6（Roaming，浏览器残留） | ~200M | `rm -rf` |
| 已卸载软件的 Roaming 数据（TRAE/Qoder 类） | 1~4G | `rm -rf`（见下节确认） |

## AI IDE（TRAE/QoderCN/Claude Code）数据删除

用户不用了 → 数据在 `AppData/Roaming/<IDE>`（几 GB 级）+ `~/.<ide>` 配置。删前确认三件事：
1. 无进程：`tasklist | grep -i <ide>`（空=没跑）
2. 无卸载注册表项：`reg query "HKLM\...\Uninstall" -s | grep -i <ide>`（无=绿色/便携，直接删）
3. 程序本体位置：`ls AppData/Local/Programs/ | grep -i <ide>`（可能已不在，只剩数据）

## C 盘根目录散落项清理（2026-08 实测）

系统标准目录（Windows/Program Files/ProgramData/Users/Recovery/msys64 等）别动，其余散落项：

| 项目 | 大小 | 处理 |
|------|------|------|
| `$360Section` | ~9K | 360 浏览器残留，删 |
| `KDubaSoftDownloads` | 0 | 金山毒霸下载目录，空则删 |
| `OneDriveTemp` / `Temp` / `tf_inst` / `vss_backup` | 0 | 空目录/临时，删 |
| `Output.txt` 等根目录散文件 | 1K | 垃圾，删 |
| `tmp\`（C:\tmp） | 可达 62M | 清内容：OllamaSetup.exe 安装包（装完没用）、ffmpeg.zip、测试文件 |
| `Autodesk\IM` `Autodesk\WI` | ~76M | Autodesk 安装管理器临时目录，清（AutoCAD 更新会重建） |
| `MSI\` | ~1M | 微星主板工具，**保留**（软件在） |
| `inetpub` | — | IIS 默认目录，留着（系统组件） |

注意 `C:\tmp` 与 `C:\Temp` 是两个目录，都查。

## Tencent AppData 残留清理（Roaming/Tencent）

微信 4.x 数据在 `Roaming/Tencent/xwechat`（可迁 D:\Weixin\UserData），但同目录混着多家软件数据：

- **QQPCMgr**（电脑管家 327M）+ **WeGame**（186M）= 独立软件数据，进程在跑（`QQPCRTP.exe` 服务常驻、`wegame.exe`）时**不能动**；电脑管家不用则卸载比迁数据干净
- **几十个 SDK 小目录**（QQLive/WGLogin/CTLogin/TXSSO/beacon/qimei/libsdk/DeskUpdate 等，KB 级）= 历史 SDK 残留，进程退出后 `rm -rf` 清（QQNTOpenSDK 的 login.db 被电脑管家占用时会 Device busy，随电脑管家一起处理）

## 坑

- **清 Hermes 自己的 cache 目录会连带破坏 cache/terminal**：terminal 工具用它写命令快照，
  删后每条命令报 `mktemp: failed to create file via template '.../cache/terminal/hermes-snap-...'`。
  清完必须 `mkdir -p "$HERMES_HOME/cache/terminal"` 重建（现行 `HERMES_HOME=$HERMES_DATA`，不在 C 盘）
- 删除软件重复副本前先做三证据判定（快捷方式 .lnk 指向 + 注册表 UninstallString + 字节对比），见 SKILL.md 主文
- 回收站 Clear-RecycleBin 只清当前用户 SID，旧 SID 残留手动删，见 SKILL.md 回收站节
