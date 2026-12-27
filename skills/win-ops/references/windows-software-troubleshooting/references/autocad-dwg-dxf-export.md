# AutoCAD DWG 导出 DXF 的实战备忘

## 背景

需要从 DWG 提取数据（面积、实体统计等），但没有可用的 DWG 解析库（ezdxf 只读 DXF，不读 DWG）。
OTG（Open Design Alliance）的 ODA File Converter 能转 DWG→DXF，但下载需要登录注册。

## 方法一：AutoCAD COM 接口（推荐尝试顺序）

### VBScript 方式（最稳定）

```vbscript
' 方式A：连接已有实例
Set acad = GetObject(, "AutoCAD.Application")

' 方式B：启动新实例（需要 CAD 已注册 COM）
Set acad = CreateObject("AutoCAD.Application")
acad.Visible = False
```

**注意**：
- `CreateObject` 启动新实例可能失败（"缺少对象"），此时先手动打开一次 AutoCAD
- `GetObject` 需要在 AutoCAD 已运行的前提下使用
- **建议走 `GetObject` 连已有实例**，比 `CreateObject` 更可靠；如果两个都失败，先让用户手动打开一次 AutoCAD GUI
- VBS 走 Windows Script Host，比 Python win32com 更原生、更少兼容性问题
- `acad.Documents.Open(path)` 打开图纸后，`doc.SaveAs(path, formatCode)` 导出：
  - `24` = acDXF (AutoCAD 2010 DXF)
  - `36` = acDXF2013
  - `12` = acDXF12
- **路径不能含中文**，`Documents.Open()` 对中文路径报"文件无效"，解决：复制 DWG 到纯英文路径再打开
- **VBS 脚本中不能写中文注释**，git-bash 下 cscript 编码异常导致运行时中断
- **`Area` 属性只存在于特定实体类型**：AcDbPolyline/AcDbCircle/AcDbRegion/AcDbHatch 有 Area，AcDbText/AcDbBlockReference/AcDbLine 没有，读取时用 `On Error Resume Next` 包裹
- 面积单位为**平方毫米**，换算平方米除以 1,000,000

### Python win32com 方式

```python
import win32com.client
import pythoncom

pythoncom.CoInitialize()
acad = win32com.client.Dispatch("AutoCAD.Application")
acad.Visible = False
```

**Pitfalls**：
- Python win32com 需要在 GUI 环境下运行（系统级的 Python，不是 WSL/bash）
- `CoInitialize()` 必须在 COM 调用前执行
- 第一次 `Dispatch("AutoCAD.Application")` 可能因 COM 未注册失败，先手动启动一次 AutoCAD GUI
- 大图纸遍历 ModelSpace 可能超时（e.g. 5 分钟未返回），加超时或只取前 N 个实体
- `acad.Quit()` 方法名可能报 `AttributeError`，改用 `acad.Application.Quit()` 或忽略

### PowerShell 方式（备选）

```powershell
$acad = New-Object -ComObject AutoCAD.Application
$acad.Visible = $false
$doc = $acad.Documents.Open("D:\path\to\file.dwg")
$doc.SaveAs("D:\output.dxf（示例文件已在 2026-11 清理中移除，仅示格式）", 24)
$doc.Close($false)
$acad.Quit()
```

## 方法二：AutoCAD 批处理脚本 (/b 模式)

```
acad.exe "drawing.dwg" /b "script.scr" /nologo
```

**关键陷阱 — 弹窗阻塞**：

AutoCAD 在首次运行或遇到新环境时，可能弹出以下不可后台处理的对话框：
- 隐私声明/数据分析弹窗
- 许可协议弹窗
- 字体缺失提示（即便有 acad.fmp）
- 欢迎屏幕/新功能提示
- Autodesk Desktop Licensing 相关弹窗

**预防措施**（在启动批处理前执行）：

```bat
:: 替代字体 — 不弹字体缺失框
reg add "HKCU\Software\Autodesk\AutoCAD\R25.1\ACAD-9101:804" /v "FontAlternate" /t REG_SZ /d "gbenor.shx" /f
reg add "HKCU\Software\Autodesk\AutoCAD\R25.1\ACAD-9101:804" /v "FontAlternateBigFont" /t REG_SZ /d "gbcbig.shx" /f

:: 隐藏缺失SHX提示
reg add "HKCU\Software\Autodesk\AutoCAD\R25.1\ACAD-9101:804" /v "HideMissingShxMessage" /t REG_DWORD /d 1 /f

:: 关闭 InfoCenter
reg add "HKCU\Software\Autodesk\AutoCAD\R25.1\ACAD-9101:804\InfoCenter" /v "InfoCenterOn" /t REG_DWORD /d 0 /f
```

**SCR 脚本示例**：
```
FILEDIA 0
ATTREQ 0
HIGHLIGHT 0
CMDECHO 0
EXPERT 1
-PURGE A * N
SAVEAS DXF D:\output.dxf
QUIT Y
```

## 方法三：ODA File Converter（推荐，但需下载）

1. 访问 https://www.opendesign.com/guestfiles/oda_file_converter
2. 注册免费账号后下载
3. 命令行使用：`ODAFileConverter.exe srcDir dstDir srcFilter dstFileVersion dstFileType [Recursive [Audit [ACADVer]]]`

### 已验证的 Python 全自动方案（2026-07-17 成功案例）

AutoCAD 已打开图纸时，以下 Python 脚本可直接按图层统计面积：

```python
import pythoncom
import win32com.client

pythoncom.CoInitialize()
acad = win32com.client.Dispatch("AutoCAD.Application.25")
for i in range(acad.Documents.Count):
    doc = acad.Documents.Item(i)
    doc.Activate()
    adoc = acad.ActiveDocument
    ms = adoc.ModelSpace
    print(f"ModelSpace: {ms.Count}")
    layers = {}
    for j in range(ms.Count):
        try:
            ent = ms.Item(j)
            area = ent.Area
            if area > 0:
                layer = ent.Layer
                if layer not in layers:
                    layers[layer] = 0
                layers[layer] += area
        except:
            pass
    total = 0
    for layer, area in sorted(layers.items(), key=lambda x: -x[1]):
        m2 = area / 1e6
        total += m2
        print(f"  {layer:30s}  {m2:10.2f} m²")
    print(f"  总计: {total:.2f} m²")
pythoncom.CoUninitialize()
```

关键要点：
- `Dispatch("AutoCAD.Application.25")` 中 `25` 是版本号（AutoCAD 2026 = R25.1），根据实际版本调整
- 必须通过 `Documents.Item(i)` + `Activate()` + `ActiveDocument` 这个链才能正确访问 ModelSpace
- `Area` 属性只存在于 AcDbPolyline/AcDbCircle/AcDbRegion/AcDbHatch 等实体，其他类型抛异常，用 `try/except` 跳过
- 面积单位平方毫米，除以 1,000,000 得平方米

## 实战补充（2026-07-17）：COM 直接读取面积数据

**场景**：无锡滨湖万达广场一层平面图（2MB DWG，AutoCAD 2018 格式），需要统计各图层面积。

### 工作流

1. **让用户手动打开 AutoCAD 和图纸**（这一步绕过了 `/b` 模式的弹窗阻塞问题）
2. **通过 PowerShell/Marshal::GetActiveObject 或 VBScript GetObject 连接已有实例**
3. **直接遍历 ModelSpace，读取 `ent.Area` 属性**
4. **按图层统计面积**，输出到文本文件

### 关键发现

| 发现 | 说明 |
|---|---|
| **PowerShell COM 稳定但 Python COM 可用** | `Dispatch("AutoCAD.Application.25")` + `Documents.Item(i)` + `Activate()` + `ActiveDocument` 链式调用走通了 |
| **通道选择** | 用 Python 就足够，不需要转 VBS/PowerShell。关键在正确初始化 COM 并通过 Documents 集合访问 |
| **PowerShell > VBS > Python** | 本环境下 PowerShell `GetActiveObject` 最稳定，VBS 中文编码常中断，Python win32com 属性访问异常 |
| **路径限制** | `Documents.Open()` 对含中文名称的路径报"文件无效"，必须复制到纯英文路径（如 `D:\\floor1.dwg`） |
| **中文编码** | VBS 脚本中写中文注释导致 cscript 运行时中断，需全部用英文 |
| **Area 只在部分实体上存在** | AcDbPolyline/AcDbCircle 等有 Area，AcDbText/AcDbBlockReference 读取时抛异常 |
| **DWG 文件版本** | 头部 `AC1032` = AutoCAD 2018 格式，AutoCAD 2026 完美兼容 |
| **19527 个实体** | 大图纸遍历 ModelSpace 约需 1-2 分钟 |
| **多实例问题** | 多个 acad.exe 进程时 `GetActiveObject` 可能连到无图实例，窗口标题为 `[开始]` 而非图纸名 |
| **pywinauto** | 能定位 AutoCAD 窗口和控件，但 `type_keys` 输入到命令行不可靠（AutoCAD 2026 Ribbon 界面拦截） |
| **临时文件位置** | 不要放 D 盘根目录，应放 `D:\下载` |

### 有效 VBS 模版

```vbscript
On Error Resume Next
Dim acad, doc, ms, ent, i, area, layerName, entName, fso, outFile
Set fso = CreateObject("Scripting.FileSystemObject")
Set outFile = fso.OpenTextFile("D:\cad_rpt.txt", 2, True)
Set acad = GetObject(, "AutoCAD.Application")
If Err.Number <> 0 Then outFile.WriteLine("ERR"); outFile.Close; WScript.Quit 1
Set doc = acad.ActiveDocument
Set ms = doc.ModelSpace
outFile.WriteLine("COUNT=" & CStr(ms.Count))
n = 0
For i = 0 To ms.Count - 1
    Set ent = ms.Item(i)
    If Err.Number = 0 Then
        area = 0
        On Error Resume Next
        area = ent.Area
        If Err.Number = 0 And area > 0 Then
            entName = ent.EntityName
            layerName = ent.Layer
            If n < 300 Then
                outFile.WriteLine("A|" & CStr(i) & "|" & entName & "|" & layerName & "|" & CStr(area))
            End If
            n = n + 1
        End If
        On Error Goto 0
    End If
    Err.Clear
Next
outFile.WriteLine("TOTAL_NONZERO=" & CStr(n))
outFile.Close
WScript.Echo "Done. Non-zero: " & CStr(n)
```

### 图纸发现（万达一层）

图纸中包含明确标注的 `Layer:Area` 和 `Layer:AREA-fire` 图层的 AcDbPolyline，内置了面积数据：

```
#15 AcDbPolyline | Layer:Area      | Area: 4,782,350,000 ≈ 4,782 m²
#17 AcDbPolyline | Layer:AREA-fire | Area:   232,200,000 ≈   232 m²
#26 AcDbPolyline | Layer:砼1.5     | Area: 2,093,279,520 ≈ 2,093 m²
```

公共区域面积（`Area` + `AREA-fire` 图层）可能在 **4,000-5,000 m²** 级别。

位置：`%APPDATA%\Autodesk\AutoCAD 2026\R25.1\chs\support\acad.fmp`

格式：每行一个映射 `缺失字体;替代字体`

常见需映射的字体：
```
HZTXT;gbcbig.shx
TSSDCHN;gbcbig.shx
TSSDENG;gbenor.shx
FS;gbcbig.shx
HT;gbcbig.shx
```

注意：AutoCAD 2026 自带 `gbenor.shx`（国标西文）和 `gbcbig.shx`（国标中文大字体），不需要额外安装。

## AutoCAD 2026 关键路径速查

| 内容 | 路径 |
|---|---|
| 用户配置 (Roaming) | `%APPDATA%\\Autodesk\\AutoCAD 2026\\R25.1\\chs\\` |
| 启动脚本 | `...\\support\\acaddoc.lsp`（所有图纸加载时执行） |
| 字体映射 | `...\\support\\acad.fmp` |
| 注册表 | `HKCU\\Software\\Autodesk\\AutoCAD\\R25.1\\ACAD-9101:804` |
| 安装目录 | `D:\autocad\AutoCAD 2026\Fonts 2026 2026 2026\\` |
| 自带字体 | `D:\autocad\AutoCAD 2026\Fonts 2026\\Fonts\\` |
| 版本号规律 | R25.1 = 2026, R24.1 = 2025, R23.1 = 2024 ... |

## 弹窗阻塞完全禁用注册表（批处理模式前置条件）

使用 `/b` 批处理模式前，必须执行以下注册表修改：

```bat
reg add "HKCU\\Software\\Autodesk\\AutoCAD\\R25.1\\ACAD-9101:804" /v "FontAlternate" /t REG_SZ /d "gbenor.shx" /f
reg add "HKCU\\Software\\Autodesk\\AutoCAD\\R25.1\\ACAD-9101:804" /v "FontAlternateBigFont" /t REG_SZ /d "gbcbig.shx" /f
reg add "HKCU\\Software\\Autodesk\\AutoCAD\\R25.1\\ACAD-9101:804" /v "HideMissingShxMessage" /t REG_DWORD /d 1 /f
reg add "HKCU\\Software\\Autodesk\\AutoCAD\\R25.1\\ACAD-9101:804\\3D Device" /v "SoftwareOnly" /t REG_DWORD /d 1 /f
reg add "HKCU\\Software\\Autodesk\\AutoCAD\\R25.1\\ACAD-9101:804\\3D Device" /v "HardwareAcceleration" /t REG_DWORD /d 0 /f
reg add "HKCU\\Software\\Autodesk\\AutoCAD\\R25.1\\ACAD-9101:804\\InfoCenter" /v "InfoCenterOn" /t REG_DWORD /d 0 /f
reg add "HKCU\\Software\\Autodesk\\AutoCAD\\R25.1\\ACAD-9101:804" /v "InfoCenterOn" /t REG_DWORD /d 0 /f
```

**即使配全了以上禁用项**，首次运行/新环境的 AutoCAD `/b` 模式仍可能被隐私声明、数据分析许可、欢迎屏幕阻塞。此时优先转 COM 路径一（用户手动打开一次 CAD，然后通过 `GetObject` 连接）。
