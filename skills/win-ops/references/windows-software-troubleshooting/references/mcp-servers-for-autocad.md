# AutoCAD MCP Server 生态

## 社区项目（按 GitHub Stars 排序）

| 项目 | Stars | 语言 | 说明 |
|------|-------|------|------|
| **daobataotie/CAD-MCP** | ★449 | Python | 通用 CAD MCP Server，支持 AutoCAD COM |
| **zh19980811/Easy-MCP-AutoCad** | ★219 | Python | 基于 MCP 的 AutoCAD 集成服务器，支持自然语言操作 |
| **jdilla1277/agentcad** | ★66 | Python | CAD CLI + MCP server for AI agents |

## Easy-MCP-AutoCad 实测

### 仓库地址
`https://github.com/zh19980811/Easy-MCP-AutoCad.git`

### 依赖
- Python 3.10+
- AutoCAD 2018+（需 COM 接口）
- Windows OS

### 核心依赖
- `pyautocad`（封装了 COM 操作）
- `pywin32`（COM 底层）
- `pyinstaller`（可选，打包 exe）

### 核心文件
- `autocad_manager.py` — COM 连接管理器（与 win32com 原生方案一致）
- `server.py` — MCP 服务器（33KB，主体逻辑）
- `db_manager.py` — SQLite 数据库存储 CAD 元素
- `main.py` — 入口

### 工具 API
| 功能 | 描述 |
|------|------|
| `create_new_drawing` | 创建新图纸 |
| `draw_line/polyline/rectangle/circle` | 基础绘图 |
| `draw_text` | 添加文字 |
| `create_layer` | 创建或修改图层 |
| `move/rotate/copy_entity` | 实体编辑 |
| `highlight_entity/highlight_text_matches` | 高亮 |
| `scan_all_entities` | 扫描并入库 |
| `count_text_patterns` | 统计文本模式 |
| `execute_query` | 执行 SQL 查询 |

### 注意事项
- 项目标注"维护有限"，但核心功能完整
- COM 连接实现与直接 `win32com.client.Dispatch("AutoCAD.Application")` 相同，所以 COM 锁死/多进程问题同样存在
- 需通过 MCP 配置（claude_desktop_config.json）集成

### 安装方式
```bash
git clone https://github.com/zh19980811/Easy-MCP-AutoCad.git
cd Easy-MCP-AutoCad
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

### MCP 配置（claude_desktop_config.json）
```json
{
  "mcpServers": {
    "easy-autocad": {
      "command": "C:/path/to/.venv/Scripts/python.exe",
      "args": ["C:/path/to/project/server.py"]
    }
  }
}
```
