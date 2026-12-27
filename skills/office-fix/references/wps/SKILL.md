---
name: wps
description: Automate WPS Office on this Windows machine — create/edit/save 文字(.docx) / 表格(.xlsx) / 演示(.pptx) and convert to PDF via PowerShell COM automation (KWPS / KET / KWPP Application). Use when the user asks to work with WPS documents.
whenToUse: "要用 COM 自动化 WPS 文字表格演示并转 PDF 时用。"
disable-model-invocation: true
user-invocable: true
---

# WPS Office Automation (按需)

WPS Office 12.1 is installed at `D:\WPS Office\12.1.0.28022\office6\` (`wps.exe` = 文字, `et.exe` = 表格, `wpp.exe` = 演示). COM ProgIDs `KWPS.Application` / `KET.Application` / `KWPP.Application` are registered under the user hive. This skill loads only when the user types `/wps`.

## ProgIDs (MS-Office-compatible object model)

| Component | ProgID | MS equivalent |
|---|---|---|
| 文字 Writer | `KWPS.Application` | `Word.Application` |
| 表格 Spreadsheets | `KET.Application` | `Excel.Application` |
| 演示 Presentation | `KWPP.Application` | `PowerPoint.Application` |

WPS reimplements the Office object model — `Documents/Document`, `Workbooks/Worksheets/Cells`, `Presentations/Slides/Shapes` all exist with the same names — so standard Office COM patterns work after swapping the ProgID.

## PowerShell recipes

### 文字 → .docx

```powershell
$w = New-Object -ComObject KWPS.Application
$w.Visible = $false
$doc = $w.Documents.Add()
$w.Selection.TypeText("Hello WPS")
$doc.SaveAs2("D:\out\demo.docx", 12)     # 12 = wdFormatXMLDocument
$doc.Close($false); $w.Quit()
```

### 表格 → .xlsx

```powershell
$e = New-Object -ComObject KET.Application
$e.Visible = $false
$wb = $e.Workbooks.Add()
$wb.Worksheets.Item(1).Cells.Item(1,1).Value2 = "Hello"
$wb.SaveAs("D:\out\demo.xlsx", 51)       # 51 = xlOpenXMLWorkbook
$wb.Close($false); $e.Quit()
```

### 演示 → .pptx

```powershell
$p = New-Object -ComObject KWPP.Application
$ppt = $p.Presentations.Add()
$s = $ppt.Slides.Add(1, 1)               # 1 = ppLayoutText
$s.Shapes.Item(1).TextFrame.TextRange.Text = "Hello"
$ppt.SaveAs("D:\out\demo.pptx", 24)      # 24 = ppSaveAsOpenXMLPresentation
$ppt.Close(); $p.Quit()
```

### Save-as PDF (from an already-open object)

```powershell
$doc.ExportAsFixedFormat("D:\out\demo.pdf", 17)  # Word: 17 = wdExportFormatPDF
$wb.ExportAsFixedFormat(0, "D:\out\demo.pdf")    # Excel: 0 = xlTypePDF
$ppt.SaveAs("D:\out\demo.pdf", 32)               # PPT: 32 = ppSaveAsPDF
```

If `SaveAs` throws on optional-parameter overload resolution, use `SaveAs2` (Writer) or pass the format argument positionally as shown.

## Caveats

- **Interactive session required.** COM launches a real WPS process; `Visible=$false` hides the window but it still needs an interactive desktop (won't run from a Windows service / Session 0).
- **Not 1:1 with Office.** Most methods match, but some properties/enums/constants differ; verify each call and fall back to a different overload if one throws.
- **First-run / ads / login dialogs** in the personal edition can block automation; professional/enterprise is cleaner.
- **Recent builds may break COM** (e.g. 12.1.0.22529). If `New-Object -ComObject KWPS.Application` throws "class not registered", the installed build stripped COM registration.

## MCP alternative (same underlying requirement)

`wps-office-mcp` / `wps-cli` exist on GitHub/npm, but they are COM wrappers — they still need the local WPS COM registration, and their tools stay resident in context. The `/wps` skill is the lighter on-demand fit.
