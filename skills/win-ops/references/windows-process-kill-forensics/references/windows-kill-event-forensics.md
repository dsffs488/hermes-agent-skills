> ⛔ 历史参考：`D:\Hermes` 已于 11-14 删除，勿照跑。
# 案例：Hermes gateway 凌晨"崩溃" = Windows Update 计划内重启强杀

> 2026-08-28 真实排查。用户早上看到"崩溃"，问"我人不在电脑旁，电脑怎么会杀你"——先猜关机被否，事件日志 30 秒定真凶。

## 时间线（全部系统自动行为）
```
02:36  Windows Update 开始下载（WindowsUpdateClient 事件 44）
02:37  开始安装：Intel Corporation Driver Update 10.29.0.12389（事件 43）
02:37  安装成功（事件 19）→ 更新排队等待重启
04:58:05  MoUsoCoreWorker.exe（C:\WINDOWS\uus\AMD64\，NT AUTHORITY\SYSTEM）
         发起计划内重启（Event 1074，原因代码 0x80020010，"系统: Service Pack (计划内)"）
04:58:25  EventLog 6006（事件日志服务正常停止=重启流程）
04:58:36  LastBootUpTime（系统启动完成）
04:59:25  开机自启的 Hermes gateway 重新拉起（gateway.log 新 PID 7276）
```
旧 gateway（PID 21188）最后心跳 04:57:45，被重启强杀 → lifecycle_ledger 在 04:59:25 记：
`Previous gateway life ... exited UNCLEANLY (no exit path ran — SIGKILL / OOM / VM death)`

## 关键日志位置
- `D:\Hermes\logs\gateway-exit-diag.log`：gateway.start 时间线 + previous_unclean_exit（prior_pid、最后心跳）
- `D:\Hermes\logs\gateway.log`：lifecycle_ledger 警告 + 新 gateway 启动
- `D:\Hermes\logs\errors.log`：同日会话级警告（非致命）

## 归因判定口诀
- 心跳停 → 重启前几分钟，且 WindowsUpdateClient 有"安装成功"记录 → Windows Update 重启（99% 案例）
- 心跳停 + 无 Windows 更新活动 + 1074 请求者不是 MoUsoCoreWorker → 进一步查 6008 / Kernel-Power 41 / 电源计划休眠
- 有 6008 或 Kernel-Power 41 → 硬断电/蓝屏，查系统日志崩溃转储

## 顺带发现（不致命，可提一句）
更新后 gateway 日志可能有插件加载失败（如 wecom-platform: cannot import name 'default_backend' from 'cryptography.hazmat.backends'）——cryptography 新版移除该 API，只影响该平台插件，主功能不受影响，属依赖兼容问题不是崩溃。