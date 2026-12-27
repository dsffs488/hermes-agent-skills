# 免 MSI Center 控风扇/模式：替代方案全表（Windows）

选路见 SKILL.md §1。下表的「路线」列＝①（固件 WMI `MSI_ACPI`，免驱动）/ ②（内核驱动打 EC 端口）。

| 工具 | 仓库 | 路线 | 能力 | 备注 |
|---|---|---|---|---|
| **GhostDeck** | `wygodad/ghostdeck` (C#, MIT) | ① | 风扇曲线 / Cooler Boost / profile 三挡 / 充电阈值 / 键盘灯 / Fn/Win 互换 | **本机主方案，支持表已列 `1585EMS1` tested**；有 CLI + `ghostdeck://` 协议 + OSD；原名 MSI Profile Switcher |
| **M-Control** | `Sakura-Lhy0409/M-Control-Releases` (闭源免费) | ① | 风扇曲线/全速/性能模式/电池上限/**GPU MUX**/校色/灯效 | 中文，明说不要求装 MSI Center；需 UAC |
| **YAMDCC** | GitHub 已归档 → `codeberg.org/Sparronator9999/YAMDCC` (C#) | ① | 老牌 MSI Center 克隆（CLI+GUI+服务） | 需内核驱动；支持机型清单无 `1585EMS1`，要自建 config + 调 EC 调试器 |
| **FanControl + MsiEc 插件** | `Omelnyk55/FanControl.MsiEc` (MIT) | ② | 让 FanControl 能控 MSI 风扇 | 内置机型白名单无 `1585EMS1`，须在同目录放 `FanControl.MsiEc.json` `{"additionalFirmwarePrefixes":["1585EMS1"]}`；写前读 EC 固件版本、不在白名单自禁用、每字节读回校验、EC 侧 80°C 保底转速 |
| **Wattkin** | `CoppingEthan/Wattkin` (.NET 单 exe) | ① | 充电阈值 + 性能模式 + 风扇模式 + 键盘灯 + GPU 切换，**自带 Fn 键接管**（WMI 事件 → CycleProfile） | 会自装 + 自动更新 + 开机自启；本机型号未实测；**与 GhostDeck 抢同一 EC，不能并跑** |
| **MsiFan** | `eduardomv13/MsiFan` (C#) | ① | 风扇曲线 + 电池上限 | 小项目 |
| **M-Tool** | `kutaykalay/M-Tool` (GPL-3.0) | ① | 托盘：曲线/Cooler Boost/性能模式/充电上限 | beta，写入只覆盖 P65 9SE |
| **MsiFanControl** | `kykc/MsiFanControl` (MIT) | ① | 风扇 | 停更（2020），需自带 MOF dll |
| **Nyx** | `theAbdoSabbagh/Nyx` (Python) | ① | Dragon Center 替代 | 2024 停更，10 代机 |
| **MSIRuntime** | `OldePSN00b/MSIRuntime` (PowerShell) | ① | 模块化 `MSI_ACPI` | 仅 GE77HX |
| **DeltaControl** | `Cozarax/DeltaControl` (Rust) | ① | 风扇 | 仅 Delta 15 |
| **MSI_laptop_fancontrol** | `spspwl12` (PowerShell 单脚本) | ① | >68°C 自动开 Cooler Boost | 极简 |

**辅助/工具类**：`MsiEcRamEditor`（EC RAM 调试）、HWiNFO64（读数）、MSI Afterburner（只能控 GPU 风扇）、`ElXreno/msi-gpu-switcher`（MUX）。
**Linux 专用（Windows 不可用）**：OpenFreezeCenter、isw、mlfc、MsiController。
**官方遗留**：MSI **Silent Option**（2015）＝社区共识「过时别碰」；某 MSI 工厂调试小工具＝官方不公开分发、来源版本混杂，**安全风险，别用**。

## 三类功能可拆开解决

| 需求 | 可选 |
|---|---|
| 风扇 | GhostDeck / YAMDCC / FanControl+MsiEc / M-Control / EC 手写（`0x98` bit7、`0xD4`） |
| 性能模式 | GhostDeck profile / YAMDCC / ThrottleStop / UXTU / Windows 电源计划 + BIOS |
| 充电阈值 | GhostDeck / Wattkin / M-Control / EC `0xD7`（`BC`/`D0`/`E4`） |

## 「不是你一个人」证据链（用户问过）

- MSI 官方论坛：要求把 Silent 模式还回来的投票帖；以及控诉「MSI Center 更新把 Silent 模式删了」的帖子（2025-04 起）→ MSI 自己把功能做丢，是替代工具热度的直接触发点。
- FanControl 官方 issue #2177 被作者 close，FAQ 写死 **「Laptops and most proprietary pre-built desktops are not supported.」** → **笔记本上 FanControl 界面空白不是本机问题**，别在它身上耗时间。
- GhostDeck 原名 MSI Profile Switcher，slogan＝**「one byte brings Silent back」**。
- TechPowerUp thread 325909：FanControl/LHM 看不到笔记本风扇＝通病（不止 MSI）。
- 中文圈（贴吧「微星部分笔记本风扇控制开源软件」帖）在推的正是 **YAMDCC + GhostDeck**。
- 软件聚合站（MajorGeeks / SourceForge / alternativeto / Softpedia / FossHub）**没有**「MSI Center 替代品名单」——已查证不存在，别再去找。
