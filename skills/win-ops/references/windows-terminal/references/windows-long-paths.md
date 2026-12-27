# Windows 长路径支持（LongPathsEnabled）——通用坑

2026-08 实测。任何「深层路径（>260 字符）操作报 `[WinError 3] 系统找不到指定的路径`」的场景，即使目标目录明明存在，先查长路径设置。

## 检查与开启（需管理员权限）

```bash
reg query "HKLM\SYSTEM\CurrentControlSet\Control\FileSystem" /v LongPathsEnabled   # 0x0 = 关闭
reg add "HKLM\SYSTEM\CurrentControlSet\Control\FileSystem" /v LongPathsEnabled /t REG_DWORD /d 1 /f
reg query "HKLM\SYSTEM\CurrentControlSet\Control\FileSystem" /v LongPathsEnabled   # 应为 0x1
```

- reg add 输出可能是 GBK 乱码但 exit_code=0 即成功，用 reg query 验证
- 对**新启动的进程**生效，已运行进程不受影响（所以修完重跑命令即可，无需重启机器；Python 3.6+ manifest 已声明 longPathAware）

## 典型受害者

- `hermes update` 的 ZIP 解压 staging（site-packages 深嵌套 i18n 文档路径）→ 报 `ZIP update failed: [..., '[WinError 3] 系统找不到指定的路径。']`，现有安装保留原样
- 其他把文件解压/拷贝到长嵌套路径的工具同理

## 教训

遇到 WinError 3 先怀疑「路径太长」而不是「路径不存在」——用 `reg query` 查 LongPathsEnabled 只需一条命令，比排查文件系统快得多。
