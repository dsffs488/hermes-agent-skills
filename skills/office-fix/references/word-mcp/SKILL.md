---
name: word-mcp
description: 使用 word-mcp 自动化控制 Microsoft Word：启动/关闭/新建/打开/编辑/格式化/表格/PDF导出。
whenToUse: "要用 word-mcp 控制 Word 新建编辑格式化文档或导出 PDF 时用。"
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [Word, DOCX, Office, Automation, MCP, COM]
    category: productivity
    related_skills: [docx]
---

> ⛔ 历史参考：`D:\Hermes` 已于 11-14 删除，勿照跑。

# Word MCP Skill

通过 MCP Server 自动化控制 Microsoft Word（COM 接口，需 Windows + 已安装 Word）。

## 配置

`$HERMES_DATA\config.yaml` 中 `mcp_servers` 添加：

```yaml
mcp_servers:
  word-mcp:
    command: D:/Hermes/hermes-agent/venv/Scripts/python.exe
    args:
      - -m
      - word_mcp
    enabled: true
```

配置后需要 `/reload mcp`（v1.0.0 起；旧写法 `/reload-mcp` 已废弃）或重启 Hermes。

MCP Server 代码位于 `C:\Users\$USER\word-mcp\`（2026-12-10 实测该目录已不存在，需按本文重建）。

## 工具一览

6 个工具以 `mcp_word_mcp_word_*` 前缀注册：

| 工具 | 用途 |
|------|------|
| `word_launch` | 启动/关闭/显示/隐藏 Word |
| `word_document` | 新建/打开/保存/PDF/关闭/信息 |
| `word_text` | 输入文字/读取/查找/替换/删除 |
| `word_format` | 字体/段落/页面设置/分页符 |
| `word_table` | 创建/填充/读取表格 |
| `word_system` | 服务器状态/Word版本 |

## 常用工作流

### 启动 Word + 新建文档 + 写内容 + 保存

```
word_launch: operation="start", visible=true
word_document: operation="new"
word_text: operation="type", text="内容..."
word_document: operation="save", path="C:/Users/$USER/Desktop/report.docx"
```

### 打开已有文档 + 追加内容

```
word_document: operation="open", path="C:/Users/$USER/Desktop/doc.docx"
word_text: operation="type", text="追加内容", position="end"
word_document: operation="save"
```

### 格式化文档

```
# 先选中文字，然后：
word_format: operation="font", data={"name": "微软雅黑", "size": 14, "bold": true}

# 设置段落居中
word_format: operation="paragraph", data={"alignment": "center"}

# 设置页面边距
word_format: operation="page_setup", data={"left_margin": 2.5, "right_margin": 2.5}
```

### 创建表格并填充

```
word_table: operation="create", rows=3, cols=4
word_table: operation="fill_row", data={"row": 1, "values": ["姓名","年龄","部门","备注"]}
word_table: operation="fill_cell", data={"row": 2, "col": 1, "text": "张三"}
word_table: operation="auto_format", data={"style": "grid"}
```

### 导出 PDF

```
word_document: operation="save_as_pdf", path="C:/Users/$USER/Desktop/report.pdf"
```

## 注意事项

1. **Windows Only** — 依赖 COM 接口和 pywin32，仅 Windows 可用
2. **需要已安装 Word** — Word 必须已安装（Office 2016+ 或 Microsoft 365）
3. **COM 初始化** — 首次调用工具时自动初始化 COM，无需手动操作
4. **隐藏模式** — `word_launch(operation="hide")` 可在后台运行不打扰用户
5. **文件路径** — 支持绝对路径和相对路径；另存为 PDF 前必须先有活动文档
6. **表格索引** — 表格操作默认操作文档中最后一个表格；多表格场景建议先创建后操作
7. **异常恢复** — 如果 Word 崩溃，重新 `word_launch(operation="start")` 即可重连
