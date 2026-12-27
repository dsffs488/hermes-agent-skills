# AutoCAD COM 自动化与 DWG 数据提取

## 适用场景

需要从 DWG 文件中提取几何数据（面积、图层、实体类型等），但无法直接读取 DWG 二进制格式（无 ODA/Teigha 库）。

## 环境依赖

- AutoCAD 已安装在本地（COM 服务器已注册）
- Python: pywin32 / win32com
- 备选：VBScript (cscript)、PowerShell
- 窗口自动化：pywinauto（当 COM 不可用时）

## 方案对比

| 方案 | 可靠性 | 是否需要打开的窗口 | 说明 |
|------|--------|-------------------|------|
| **VBS GetObject** | 高 | 是 | 最稳定，连到正在运行的 AutoCAD，但 MSYS2/bash 下 `cscript` 有编码问题 |
| **PowerShell GetActiveObject** | 高 | 是 | 比 VBS 更稳定（无编码问题），推荐首选 |
| **Python COM Dispatch** | 低-中 | 否（启动新实例） | ActiveDocument 属性访问在重复调用后永久报 `<unknown>.XXX`，需重启 AutoCAD |
| **pywinauto** | 低 | 是 | 键盘模拟在 Ribbon 界面下不可靠（弹窗/快捷键拦截） |
| **批处理 /b 脚本** | 极低 | 否 | 被隐私声明/SHX字体映射弹窗阻塞，AutoCAD 2026 几乎不可用 |

## 已验证可靠的流程

### 首选：PowerShell GetActiveObject

```powershell
$acad = [System.Runtime.InteropServices.Marshal]::GetActiveObject("AutoCAD.Application")
$doc = $acad.ActiveDocument
$ms = $doc.ModelSpace
"Count: " + $ms.Count
for ($i = 0; $i -lt $ms.Count; $i++) {
    $e = $ms.Item($i)
    if ($e.EntityName -eq "AcDbPolyline" -and $e.Area -gt 0) {
        $e.Layer + " | " + ($e.Area/1e6).ToString("F2")
    }
}
```

优势：无编码问题，不依赖类型库缓存，不会像 Python COM 那样"用一次就坏"。

注意：PowerShell 脚本文件路径**不能包含中文字符**，否则解析器报 UnexpectedToken。把 .ps1 放到纯英文路径（如 `D:\download\`）。

### 次选：VBS GetObject（受限于 MSYS2 终端）

```
Set a = GetObject(, "AutoCAD.Application")
Set d = a.ActiveDocument
Set ms = d.ModelSpace
For i = 0 To ms.Count - 1
  Set e = ms.Item(i)
  area = e.Area
  If area > 0 Then
    WScript.Echo e.Layer & "|" & area
  End If
Next
```

关键注意：
- GetObject 必须连正在运行的 AutoCAD 实例（CreateObject 可能因权限失败）
- 遍历前用户需关闭 AutoCAD 上的所有弹窗（SHX字体映射、许可提示等）
- VBS 在 MSYS2/bash 下 `cscript` 输出中文会报编码错误，如果必须用 VBS 则用 `OpenTextFile` 写文件再读
- VBS 脚本文件路径也不能含中文，放在纯英文目录下

### Python COM（备选，可靠性较低）

```python
import win32com.client, pythoncom, time
pythoncom.CoInitialize()
a = win32com.client.Dispatch("AutoCAD.Application.25")

# 方式1：直接 ActiveDocument（经常失败）
d = a.ActiveDocument  # 可能报 <unknown>.Name

# 方式2：先通过 Documents 集合获取再 Activate（更可靠）
for i in range(a.Documents.Count):
    doc = a.Documents.Item(i)
    doc.Activate()
    time.sleep(0.3)
    d2 = a.ActiveDocument
    ms = d2.ModelSpace  # 这次可能能访问
```

注意：Python win32com 的类型库缓存可能在一次成功调用后损坏，后续调用永久报 RPC_E_CALL_REJECTED。此时需用户关闭再重开 AutoCAD 恢复。

### LISP 通过 SendCommand（无需 COM 属性遍历）

当 COM 属性访问失败但 SendCommand 可用时，直接发送 LISP 到 AutoCAD 命令行：

```python
doc.SendCommand('(setq f (open "D:\\\\download\\\\out.txt" "w"))\n')
doc.SendCommand('(vlax-for e (vla-get-modelspace (vla-get-activedocument (vlax-get-acad-object))))\n')
```

注意：LISP 字符串中的引号需双重转义；命令末尾加 `\n` 回车执行。

## 常见问题与解决

### 1. 多个 acad.exe 进程导致连错实例

PowerShell 第一次 GetActiveObject 可能连到空白实例（ModelSpace.Count=0）。检查方法：
```
$acad.Documents | ForEach-Object { $_.Name + " -> " + $_.FullName }
```
如果返回空白，需要杀掉所有 acad.exe 进程，只保留你手动打开的那个。

### 2. Python COM 用一次后永久失效

现象：第一次 scan_final.py 成功，后续所有 Python COM 调用报 `<unknown>.XXX`。
原因：win32com 的类型库缓存（gencache）损坏，或 AutoCAD COM 接口进入了错误状态。
解决：用户关闭 AutoCAD 重新打开即可恢复。

### 3. RPC_E_CALL_REJECTED (-2147418111)

AutoCAD 正忙——有弹窗、命令未完成、或正在编辑中。用户在 AutoCAD 里按 ESC 取消所有操作后重试。

### 4. 弹窗阻塞批处理模式

AutoCAD 2026 的 `/b` 脚本模式会在遇到隐私声明/SHX缺失等弹窗时永久阻塞等待用户点击。
解决：通过注册表预设字体替代和隐私设置，或者直接让用户手动打开 AutoCAD。

## AutoCAD DWG 图层命名惯例（万达项目）

从无锡滨湖万达广场图纸分析得出的典型图层命名：

| 图层 | 含义 | 典型面积范围 |
|------|------|------------|
| Area | 主要区域多段线（含各层） | 每层 ~3-5万 m² |
| AREA-fire | 消防分区 | 每层 ~2万 m² |
| AREA营业厅 | 商场公共区域（走道、中庭周边） | 每层 ~1-2万 m² |
| AREA精品店 | 商户/精品店铺区域 | 面积各异 |
| Area公摊 | 公共分摊区域 | 每层 ~1千 m² |
| Area扶梯 | 扶梯区域 | 每层 ~100-300 m² |
| Cloud* | 设计变更/修改批注（如 Cloud090724改消防意见） | 不纳入面积 |

总面积超过单层合理范围（如 26万 m² 对应整栋楼）时，说明 DWG 中绘制了**多个楼层**的区域线，
通过不同多段线或图层后缀区分。此时需进一步细分哪些多段线属于目标楼层。

## 最佳实践

1. 首选 PowerShell GetActiveObject — 最稳定，无编码问题
2. 脚本文件放在纯英文路径（如 `D:\download\`），避免中文导致的解析错误
3. 一次遍历完所有需要的数据，不要分多次连接（COM 可能中途失效）
4. 遍历前确认用户已关闭 AutoCAD 上的所有弹窗
5. 如果用户打开了两个 acad.exe 实例，杀光后让用户手动打开图纸再连
6. 所有临时输出文件放在 `D:\下载\` 或 `D:\download\`，别放根目录
7. 图层名中带中文（如"AREA营业厅"）在 PowerShell 字符串中直接写即可，不要用转义
