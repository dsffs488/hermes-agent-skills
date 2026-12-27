# WPS COM 直接改单元格 / 表格文字

触发：含嵌入图（richData 的 `vm` 格或 DISPIMG）的 xlsx，或 docx 表格，只改几格文字/公式，不想碰 zip 结构。

## 启动骨架

```python
import win32com
win32com.__gen_path__ = r'C:\Users\<user>\AppData\Local\Temp\gen_py_ok'   # 必须在 import client 之前
import win32com.client as w
app = w.Dispatch('KET.Application')      # 表格；文字用 KWPS.Application
app.Visible = False; app.DisplayAlerts = 0
wb = app.Workbooks.Open(path)            # 只验不改时加 ReadOnly=True
...
wb.Save(); wb.Close(True); app.Quit()
```

## 行号规矩（最容易的静默错）

- **xlsx**：`ws.Range("P8").Value = "..."`（A1 记法），没有坑。
- **docx 表格**：`doc.Tables(1).Cell(r, c).Range.Text = "..."` 是 **1 基，且表头算第 1 行**。按「数据第几行」直接当 r 填会整体错一行——把上一个子目的内容写到下一个子目的格，**不报错、不抛异常**。写前先把 `t.Cell(r, 1).Range.Text` 打印一遍，确认「这个 r 对应哪一行」再动手。
- **合并单元格只有左上角可写**：`R9:S9` 合并时写 `S9` 静默无效（读回是空，且不报错）。写前先 `ws.Range(ref).MergeArea.Address` 看合并区，写左上角那个地址。
- `doc.Content.InsertParagraphAfter()` ＋ `doc.Paragraphs(doc.Paragraphs.Count).Range.Text = ...` 可以把说明段追加到表格之后。

## 读回时这几个返回值要认得

- rich value 图格（「置于单元格内」）：`Range.Value == -2146826273`、`Range.Text == '图片'`——这是**这格有图**的硬证据，不是错误值。
- DISPIMG 图格：`Range.Value` 直接是 `=DISPIMG("ID_...",1)` 公式串。
- pywin32 动态 dispatch 下 `MergeArea.Address` / `Range.Address` 是**属性**，加 `()` 会报 `'str' object is not callable`。
- 改完必须逐格读回打印「原值 → 新值」，`Save()` 返回成功不算完成。

## 与 zip 微创的取舍

- 优势：合并区、行高、样式、图 全由 WPS 自己维护，不用操心 XML 元素顺序、`vm`/`valueMetadata` 登记、sharedStrings 共用（一个 `<si>` 被多格共用）。
- 代价：WPS 保存会重编码 media，并且**会真的丢图**——实测 30 张 DISPIMG 存一次变 20 张，文件能正常打开、不报任何错。所以：**只读核验一律 `Open(..., ReadOnly=True)` + `Close(False)`，绝不来 `Save()` / `Close(True)`**；要改格优先走 zip 级 `xlsx_set_cells.py` 把值/缓存直接写准，不靠 WPS 算。真非存不可时，存完立刻数 `xl/media/*` 成员数、查 `xl/cellimages.xml` 是否还在，掉了就从 `_备份` 原件重做，不要在掉图的产物上补图。**换图、比字节、数 media 这类断言必须放到最后一次 WPS 保存之后重跑**，否则断言测的是旧包。
- `CalculateFull()` 只用来读回值是对的，但**算完就存**是上面那个丢图坑的高频触发路径；读值用只读方式打开、要哪格算哪格（`Range(ref).Calculate()` 再 `.Value`），别做全簿重算+保存。
- 收口一定要跑目标场景的机检（结算簿就是 `construction-settle/scripts/settlement_precheck.py`）：图块数 / media 数 / 工作表数 / 算式一致性全绿，再加一次 WPS 只读打开看关键格真显示。

## 只读核验的固定动作

`Workbooks.Open(path, ReadOnly=True)` → 遍历需要断言的格 → `wb.Close(False)`。断言三样：图的 `-2146826273`/`=DISPIMG`、`Hyperlinks.Count` 累加、关键文字格内容。全册超链接数用 `sum(wb.Worksheets(i).Hyperlinks.Count for i in ...)` 一次报总量。
