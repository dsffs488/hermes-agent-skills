# AutoCAD COM 数据提取实战记录

## 场景

无锡滨湖万达广场一层平面图（2MB DWG，AutoCAD 2018 格式），需统计各图层面积，
从 19527 个实体中提取公共区域天花面积。

## 本用户的核心约束

1. **不做任何手动操作** — 不要说"你帮我点XXX"、"在命令行输入XXX"、"粘贴这段代码"
2. **临时文件放 `D:\下载`** — 不要放 D 盘根目录或其他位置

## 三种 COM 调用方式实测稳定性

| 方式 | 稳定性 | 说明 |
|------|--------|------|
| **Python win32com `Dispatch("AutoCAD.Application.25")`** | ⚠️ 可用，但需特定调用链 | `Dispatch` 成功获取 Version/Visible，但 `ActiveDocument.Name`/`Documents.Count` 等基本属性抛出 `<unknown>.AttributeError`。**解决的调用链**：`Documents.Item(i).Activate()` → `ActiveDocument.ModelSpace`（不直接访问 ActiveDocument 的属性，而是通过 Documents 集合 + Activate 切换后使用） |
| **PowerShell `[Marshal]::GetActiveObject`** | ✅ 推荐 | 最稳定，但多个 acad.exe 进程时可能连到无图实例（标题为 `[开始]`） |
| **VBScript `GetObject` + `cscript`** | ⚠️ git-bash 下不稳定 | 中文注释/中文路径触发编码异常，脚本中断 |

## 已验证的 Python COM 工作流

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
```

## 关键陷阱

1. **多 AutoCAD 进程问题**：`GetActiveObject` 可能连到无图实例（窗口标题 `[开始]`），此时 `ModelSpace.Count = 0`
2. **`Dispatch` 后 ActiveDocument 属性异常**：不要直接访问 `Dispatch` 返回对象的 ActiveDocument 属性，要通过 `Documents.Item(i).Activate()` + 重新获取 ActiveDocument
3. **中文编码中断 VBS**：VBS 脚本中不能写中文注释，git-bash 下 cscript 编码异常导致运行时中断
4. **图纸文件名含中文**：`Documents.Open()` 对含中文路径报"文件无效"，需先复制到纯英文路径
5. **`Area` 属性只存在于部分实体**：AcDbPolyline/AcDbCircle/AcDbRegion/AcDbHatch 有 Area，AcDbText/AcDbBlockReference 读取时抛异常
6. **pywinauto type_keys 不可靠**：可以向 AutoCAD 发送键盘输入，但 AutoCAD 2026 的 Ribbon 界面拦截命令行输入，`type_keys("EXPORT{ENTER}")` 不会到达命令行
7. **`/b` 模式弹窗阻塞**：即使配全了注册表禁用项，首次运行/新环境的 AutoCAD 仍可能被隐私声明、数据分析许可阻塞批处理流程
8. **面积单位**：平方毫米，换算平方米除以 1,000,000

## 图纸发现（无锡滨湖万达广场一层）

- 文件名：`07003-01-da-d09~14-2（一层平面图）.dwg`
- DWG 版本：AC1032（AutoCAD 2018 格式）
- 实体总数：19527
- 面积单位：平方毫米（除以 1,000,000 得平方米）
- 含面积属性的图层：约 45 个
- Area 图层含 20 个 AcDbPolyline，总面积约 35,050 m²
- AREA-fire 图层含 14 个 AcDbPolyline，总面积约 20,724 m²
- AREA营业厅 图层含 10 个 AcDbPolyline，总面积约 16,548 m²

## 面积验证

- 公开资料显示无锡滨湖万达总建筑面积约 **26 万㎡**（地上18万㎡+地下8万㎡），商业面积约15万㎡
- 图纸所有图层 AcDbPolyline 面积总和 ≈ **266,445 m² (26.6 万㎡)** → 与公开数据吻合
- **结论**：这份 DWG 中的 Area 图层包含整栋楼各层的面积线，非单层
- 仅含一层的图层：AREA营业厅 (16,548 m²)、AREA精品店 (6,431 m²) 等才是单层数据
