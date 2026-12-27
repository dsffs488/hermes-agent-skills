## MSI Pulse 15 B13VFK 拔电闪屏诊断实录（2026-09-04）

### 机器
- MSI Pulse 15 B13VFK：Intel 13代 + RTX 4060 Laptop + Intel Iris Xe 双显卡
- NVIDIA 驱动 616.64（2026-08-24 更新，很新）| 核显驱动 2023-03（旧）
- 8-bit 面板（用户确认，切不到 10-bit）| 独立显卡直连（用户确认有 MUX）
- 装 MSI Center + NVIDIA App

### 症状演变与判断
1. 更新驱动后"屏幕偶尔闪" → 后明确"一拔电源就闪，满屏横线一闪一闪（持续）"
2. 出推动力的是"拔电瞬间" → 电源相关，不是随机 bug
3. 切 10-bit 无效 → 面板本身 8-bit
4. 用户纠正："英伟达应该没有bug"、"可能是其他的设置问题，你好好设置下" → 放弃驱动回滚叙事，转设置排查

### 关键诊断输出（复现参考）
- `nvidia-smi --query-gpu=driver_version --format=csv,noheader` → 616.64
- `Get-CimInstance Win32_VideoController`：NVIDIA 有 CurrentHorizontalResolution=2560x1440（正在输出），核显分辨率空（没驱动内屏）→ 当前就是独显直连在跑
- `powercfg /getactivescheme` → 平衡计划（唯一）；自适应亮度 ADAPTBRIGHT=关闭（已排除）
- `ls /c/Windows/System32/DriverStore/FileRepository/ | grep -i nv` → 无 nv_dispi 目录（旧驱动已清，无法靠 DriverStore 回滚）
- `reg query HKLM\...\{4d36e968...}\0001` → 只有 CudaDriverFiles/Cvulid 等，**无 PowerMizer/PerfLevelSrc/PerfLevelDC** ➜ 现代驱动电源设置在注册表里找不到
- `Screen.BitsPerPixel` → 32（桌面位深，非输出色深）

### 网上查证（用于区分，非结论）
- NVIDIA 616.56 曾报屏幕闪烁 bug（8-bit 色深触发，切 10-bit/ACM 可缓解，官方计划 9-10 修复）。但本案例用户明确反对"驱动 bug"判断，且拔电触发模式不符。
- 结论：本案例结论=设置优先（NVIDIA 电源管理模式最高性能 / 关 G-Sync / 固定刷新率→拔电不闪），未确认前不写死根因。

### 进展一（2026-09-04）：NVIDIA 设置路径
会话停在给用户设置路径：①NVIDIA App 电源管理模式=最高性能优先 ②关 G-Sync ③关动态刷新率 ④恢复默认→重启。用户将自行用 NVIDIA App 界面操作。

### 进展二（2026-09-10）：复发+热相关+ACM
- 用户反馈闪烁复发，且观察到"温度高一点就出现"
- 尝试 ACM 注册表方案（EnableAcmSupportDeveloperPreview + AutoColorManagementEnabled）后闪烁暂时消失，但热时复发 → ACM 治标不治本
- 用户回忆此前有人通过"强制控制在一个状态"的设置解决了 → 对应处理器最大状态 99%（禁 Turbo Boost）
- 结论：根因大概率是内屏排线受热膨胀接触不良（游戏本通病），99%限频降低整机发热是缓解手段，非根治

## 教训（已纳入主SKILL）
- 用户对自己硬件（8-bit 屏 / MUX / 双卡）最清楚，别猜，采信 or 先问
- 别让网上的"已知 bug"报道主导归因，用户打断即转向设置路径
- 现代 NVIDIA 驱动电源设置在注册表查不到（PowerMizer 移除），别浪费时间翻注册表，走 NVIDIA App
- ACM 注册表方案可能缓解但掩盖根因：闪烁复发且热相关时，直接进降温和外接二分
- 用户说"强制控制在一个状态"通常指处理器最大状态 99%（禁 Turbo Boost），不要绕弯路
