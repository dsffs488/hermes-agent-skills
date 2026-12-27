---
name: windows-display-gpu-troubleshooting
category: windows
description: "Windows 屏幕闪烁/花屏/横纹/黑屏等显示问题诊断。触发：屏幕闪、横线、驱动更新后异常、拔电/插电切换异常。"
whenToUse: "要诊断 Windows 屏幕闪烁花屏横纹或驱动更新后显示异常时用。"
version: 1
---

# Windows 显示/显卡问题诊断

## 触发条件

- 屏幕闪烁/花屏/满屏横线/黑屏/分辨率异常
- 显卡驱动更新后出现显示异常
- 插电/拔电切换时显示异常

## 第一步：拿关键事实（并行命令）

- `nvidia-smi --query-gpu=driver_version,name --format=csv,noheader` → 独显驱动版本
- `nvidia-smi --query-gpu=temperature.gpu,clocks_throttle_reasons.active --format=csv,noheader` → 当前温度与降频状态
- `Get-CimInstance Win32_VideoController | Select Name,DriverVersion,DriverDate` → 驱动日期，判断新旧
- **CurrentHorizontalResolution 有值的 GPU = 正在输出显示的那张**（双显卡机器判断是独显还是核显在驱动内屏）
- `powercfg /getactivescheme` → 当前电源计划
- `powercfg /q SCHEME_CURRENT SUB_PROCESSOR PROCTHROTTLEMAX` → 最大处理器状态（100%=睿频开，99%=睿频关）
- `powercfg /q SCHEME_CURRENT | iconv -f GBK -t UTF-8` → 详细电源设置（中文系统输出 GBK，git-bash 直接读乱码，必须 iconv）
- 查 DriverStore 残留旧驱动：`ls /c/Windows/System32/DriverStore/FileRepository/ | grep -i nv`（搜 nv_dispi 等）

## 第二步：症状分类（用户观察数据权重 > 网上结论）

- **"插电正常、拔电才闪"** = 电源状态相关 → 优先查 NVIDIA 电源管理模式/G-Sync/刷新率/自适应亮度，别归咎随机驱动 bug
- **"随机闪烁，无规律"（不依赖拔电/插电）** = 非电源相关 → 设置方案全部试过后，优先试 ACM 注册表方案，别直接跳 DDU。常见于 8-bit 面板 + NVIDIA 616.x 驱动
- **"温度高才闪，凉了正常"** = 热相关 → 优先怀疑内屏排线受热膨胀接触不良（游戏本通病），或 GPU 功耗档热切换不稳。先查 GPU 温度和散热配置，别归咎驱动
- **"满屏横线一闪一闪"（持续）** ≠ 切换瞬间闪一下 → 显示输出异常，查 GPU 功耗档切换、G-Sync 重同步、刷新率
- **"切 10-bit 无效"** → 先确认面板是否原生支持 10-bit（8-bit 面板切了也白切），别把 10-bit/ACM 当通用兜底

## 第三步：设置优先排查（用户明确偏好：先当设置问题，不急着归咎驱动/回滚）

### 3a. 通用设置（任何闪烁类型先试这组）
1. NVIDIA App → 设置 → 全局图形设置 → **电源管理模式 = 最高性能优先**（拔电闪首选，避免拔电瞬间掉功耗档）
2. NVIDIA App → 显示器 → **关 G-Sync / VRR**
3. Windows 设置 → 系统 → 屏幕 → 高级显示 → **关动态刷新率**，刷新率固定原生值
4. NVIDIA App → **恢复默认设置** → 重启
5. 全部试完仍闪 → 进 3b 或 3c

### 3b. 随机闪烁/非电源相关 → ACM 注册表方案
Windows 11 ACM（Auto Color Management）在 8-bit 面板 + NVIDIA 616.x 驱动上有已知缓解效果。通过注册表开启：
1. `HKLM\SYSTEM\CurrentControlSet\Control\GraphicsDrivers` → 新建 DWORD `EnableAcmSupportDeveloperPreview` = 1
2. `HKLM\SYSTEM\CurrentControlSet\Control\GraphicsDrivers\MonitorDataStore\<内屏识别码>` → 新建 DWORD `AutoColorManagementEnabled` = 1
3. PowerShell `Restart-Service NVDisplay.ContainerLocalSystem -Force` 重启显示服务
4. 或 `Stop-Process -Name dwm -Force` 重启 DWM（屏幕闪一下恢复）
注意：ACM 可能治标不治本，若闪烁复发且伴随"温度高才闪" → 进 3c

### 3c. 热相关闪烁（"温度高才闪，凉了正常"）→ 降温和强制锁定策略
用户习惯说法："强制控制在一个状态"。核心思路是降低整机发热或防止状态切换：
1. **处理器最大状态设 99%**（关掉 Intel Turbo Boost，大幅降低 CPU 发热）：
   - `powercfg /setacvalueindex SCHEME_CURRENT SUB_PROCESSOR PROCTHROTTLEMAX 99`
   - `powercfg /setdcvalueindex SCHEME_CURRENT SUB_PROCESSOR PROCTHROTTLEMAX 99`
   - `powercfg /setactive SCHEME_CURRENT`
2. **MSI Center → 用户场景 → 极致/均衡模式**（别用静音模式，风扇不给力积热）
3. **MSI Center → 风扇转速设置自定义曲线**，最低转速不低于 30%
4. **外接显示器测试** — 热的时候接外屏：外接不闪=内屏排线问题（物理维修），外接也闪=GPU 端问题
5. 若 3c 全部无效 → DDU 安全模式回滚驱动，或联系售后检修内屏排线

优先顺序：先降 CPU 温度（99%限频），再调散热策略，最后外接显示器二分定位。

## 驱动静默升级（会话内可完成，屏幕只黑闪几次，无需重启）

选版判据——先读 release notes 再动手：
- 按 **bug ID** 跨多版本 PDF 追踪 known issue：同一 bug 在旧版 notes 里消失 ≠ 修了，可能只是删了那行字，新版会再出现；用 pymupdf 提文本对比，别肉眼看网页
- 新版 Fixed General Bugs=N/A 且 open issue 与现版完全相同 → 增量小；现版零崩溃可不升，升也无新风险
- notebook GPU 必须下 notebook 包，URL 规律：`https://us.download.nvidia.com/Windows/<ver>/<ver>-notebook-win10-win11-64bit-international-dch-whql.exe`；先 HEAD 拿 Content-Length，下载完字节数必须一致再用

执行三步：
1. `<exe绝对路径> -s -noreboot` 静默安装（大文件走代理 curl -x，后台下载+轮询体积测速）
2. 装后验证：`nvidia-smi --query-gpu=driver_version` 已切新版；事件日志 Id=1000 最近 30 分钟 Count=0；ACM 两键（GraphicsDrivers + MonitorDataStore）原地换驱动**不丢**，仍要 reg query 复核
3. 删安装包（约 1GB）

## 版本盘点陷阱（MSI 等 OEM 软件）
- MSI Center 主程序是 UWP：注册表 Uninstall 键查不到，必须 `Get-AppxPackage *MSI*`；Uninstall 里只有 SDK/NBFoundation 组件版本
- OEM 灯效/助手类进程（LEDKeeper2 等）反复崩 = 软件自身 bug，最新版也修不了。⚠️纠正：**禁用其计划任务 = 键盘背光全灭**（它就是灯效维持进程），属用户可感知的功能损失，不能当「无害止血」。正确姿势=保留任务、只在崩溃取证层面处理；确要禁用必须提前告知会失去键盘灯效。

## 坑（实测）

- **现代 NVIDIA 驱动（610+）的电源/性能设置不在 HKLM 注册表**（PowerMizer/PerfLevelSrc 等已移除，reg query 查不到）→ 只能 NVIDIA App 界面改，别浪费时间翻注册表
- **ACM 注册表方案可能治标不治本**：EnableAcmSupportDeveloperPreview + AutoColorManagementEnabled 可缓解 8-bit 面板随机闪烁，但若复发且热相关，问题根源是硬件排线而非软件
- `$_` 在 git-bash 传给 PowerShell 会被 bash 吃掉（变成 /c/Users/...）→ 用单引号包整个 `-Command '...'`
- `Screen.BitsPerPixel=32` 是桌面位深，**≠ 输出色深（8bpc/10bpc）**，别拿它判断
- **不要猜硬件能力**（MUX/独显直连有没有、是不是双卡）——用户对自己机器最清楚，先问或直接采信用户说法
- 网上"已知驱动 bug"报道 = 候选假设，不是结论；用户说"没 bug / 是设置问题"时，按设置路径走，别反复推销回滚
- **热相关闪烁别重复试软件方案**：若用户明确说"温度高才闪"，跳过 NVIDIA 电源管理和 ACM，直接进 3c 降温和外接二分。热闪烁的根因 80% 是内屏排线受热接触不良

## 参考

- 完整案例（MSI Pulse 15 拔电闪屏）：references/msi-pulse-15-flicker-case.md
