# LibreOffice：重算与渲染验证

## LibreOffice（本机已装, xlsx/docx 重算与格式验证首选）

安装路径 `C:\Program Files\LibreOffice\program\soffice.exe`。用途与命令（实测过, 2026-09 惠山万达清单/金街报价单均以此重算验证）:

```bash
# headless 重算 xlsx 公式（公式落成值, 供 data_only 读取验证总计落点）
"C:/Program Files/LibreOffice/program/soffice.exe" --headless --calc --convert-to xlsx --outdir <outDir> <file.xlsx>

# docx → PDF 渲染验证（排版/对齐/缩进是否真实生效, 别只看 docx XML）
"C:/Program Files/LibreOffice/program/soffice.exe" --headless --convert-to pdf --outdir <outDir> <file.docx>
```

要点: ①跑之前确认没别的实例占用（Windows 下 headless 与已开 GUI 冲突会静默失败, 出错时 `taskkill //F //IM soffice.exe` 再试）②Excel 与 LO 计算引擎差在舍入精度, 验证公式落点以 Excel 口径(Double ROUND)为准 ③一次跑单文件, 加 `--headless` 且不弹窗, 转换完成即退出。

**LO 重算产物=最终交付件时，之后禁止再 openpyxl load→save**：openpyxl 保存只写公式不写缓存值 `<v>`，等于把 LO 刚算好的结果全清空——接收方 Excel 不自动重算就见到金额格空白。正确管线：openpyxl 完成全部写入并置 `wb.calculation.fullCalcOnLoad=True` 兜底→LO 重算→`data_only=True` 断言关键值非空→`shutil.copy2` LO 产物直拷交付，零后写。


解释器/依赖坑（多 Python、`PYTHONPATH`、OpenBLAS 假内存错）见 `环境坑.md`。
