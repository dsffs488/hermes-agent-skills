# AutoCAD 2026 启动卡顿 case

**用户场景**：RTX 4060，i5 级别 CPU，Windows 11，AutoCAD 2026 简体中文版

**症状**：打开 AutoCAD 很卡（启动阶段）

## 诊断过程

1. 确认硬件：RTX 4060 跑 AutoCAD 2026 完全够用，2D 制图显卡不会是瓶颈
2. 确认安装位置：`D:\autocad\AutoCAD 2026 2026 2026 2026\`
3. 通过注册表定位当前配置路径：
   - `HKCU\Software\Autodesk\AutoCAD\R25.1\ACAD-9101:804`
   - R25.1 = AutoCAD 2026 (每年版本号+1)
4. 用户配置文件目录：
   - Roaming: `C:\Users\用户名\AppData\Roaming\Autodesk\AutoCAD 2026\R25.1\chs\`
   - Local: `C:\Users\用户名\AppData\Local\Autodesk\AutoCAD 2026\R25.1\chs\`

## 修复措施（三重保障）

### 1. 注册表 — 关闭硬件加速
```bat
reg add "HKCU\Software\Autodesk\AutoCAD\R25.1\ACAD-9101:804\3D Device" /v "SoftwareOnly" /t REG_DWORD /d 1 /f
reg add "HKCU\Software\Autodesk\AutoCAD\R25.1\ACAD-9101:804\3D Device" /v "HardwareAcceleration" /t REG_DWORD /d 0 /f
```

### 2. 注册表 — 禁用 InfoCenter 联网检查
```bat
reg add "HKCU\Software\Autodesk\AutoCAD\R25.1\ACAD-9101:804\InfoCenter" /v "InfoCenterOn" /t REG_DWORD /d 0 /f
```

### 3. acaddoc.lsp — 关闭图层评估/启动项
位置：`%APPDATA%\Autodesk\AutoCAD 2026\R25.1\chs\support\acaddoc.lsp`

追加内容：
```lisp
(setvar "LAYEREVAL" 0)
(setvar "STARTUP" 0)
(setvar "FILEDIA" 1)
(setvar "CMDDIA" 1)
```

## 结果

关闭硬件加速 + InfoCenter + 启动项优化后，启动速度恢复正常。

## 关键路径备忘

| 内容 | 路径 |
|---|---|
| 配置文件主目录 (Roaming) | `%APPDATA%\Autodesk\AutoCAD 2026\R25.1\chs\` |
| 启动脚本 | `%APPDATA%\Autodesk\AutoCAD 2026\R25.1\chs\support\acaddoc.lsp` |
| 注册表根键 | `HKCU\Software\Autodesk\AutoCAD\R25.1\ACAD-9101:804` |
| 硬件加速 | `...\3D Device` 下的 `SoftwareOnly` 和 `HardwareAcceleration` |
| 本地缓存 | `%LOCALAPPDATA%\Autodesk\AutoCAD 2026\R25.1\chs\` |
