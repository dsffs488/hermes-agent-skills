---
name: mcp-server-building
description: Use when building custom MCP servers. MCP SDK v2 only.
whenToUse: "要用 MCP SDK v2 自建 MCP server，给 Hermes 接入自定义工具与数据源时用。"
---

> ⛔ 历史参考：`D:\Hermes` 已于 11-14 删除，勿照跑。

# MCP Server Building (Hermes, MCP SDK v2)

## SDK 选型

Hermes venv 使用 **MCP SDK 2.0.0**。**不能使用 FastMCP**——fastmcp 3.4.4 与 MCP SDK 2.0.0 冲突（ImportError: cannot import name 'McpError'）。

## MCP SDK v2 核心 API

### 正确写法（MCP SDK v2 用 add_request_handler，不是装饰器）

v2 的 `Server` 类已移除 `list_tools`/`call_tool` 装饰器。必须用 `add_request_handler`：

```python
from mcp.server import Server
from mcp.server.models import InitializationOptions
from mcp.server.context import ServerRequestContext
from mcp.server.stdio import stdio_server
from mcp.types import (
    ListToolsResult, Tool, ListToolsRequest,
    CallToolResult, TextContent, CallToolRequest,
)

server = Server("my-server")

TOOLS = [
    Tool(
        name="tool_name",
        description="工具描述",
        inputSchema={"type": "object", "properties": {}},
    ),
]

async def handle_list_tools(
    ctx: ServerRequestContext, params: ListToolsRequest
) -> ListToolsResult:
    return ListToolsResult(tools=TOOLS)

async def handle_call_tool(
    ctx: ServerRequestContext, params: CallToolRequest
) -> CallToolResult:
    name = params.name
    args = params.arguments or {}
    if name == "tool_name":
        text = args.get("param", "")
    else:
        text = f"未知工具: {name}"
    return CallToolResult(content=[TextContent(type="text", text=text)])

server.add_request_handler("tools/list", ListToolsRequest, handle_list_tools)
server.add_request_handler("tools/call", CallToolRequest, handle_call_tool)

async def main():
    async with stdio_server() as (read, write):
        await server.run(
            read, write,
            InitializationOptions(
                server_name="my-server",
                server_version="1.0.0",
                capabilities={"tools": {}},
            )
        )

if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
```

## v1 vs v2 差异

|  | v1 (老 SDK) | v2 (Hermes venv) |
|--|-------------|------------------|
| `from mcp.server.fastmcp import FastMCP` | 可用 | ❌ 不存在 |
| `@server.list_tools()` | 可用 | ❌ 装饰器已移除，改用 add_request_handler |
| `InitializationOptions` | server_name 即可 | 需 +server_version + capabilities |

## 注册自定义 MCP 到 Hermes

```bash
hermes mcp add <name> --command "<venv python>" --args "<server.py>"
```

- 注意：`hermes mcp add` 没有 `--connect-timeout` 旗标；`--args` 是 `argparse.REMAINDER`，会把其后所有 token（含 `--connect-timeout 15`）吞进 `<server.py>` 的启动参数。真正的连接超时键是 config 中 `mcp_servers.<name>.connect_timeout`（秒，默认 30），需要自定义时在 config.yaml 该 server 条目下配置 `connect_timeout: 15`。
- 如果 add 因连接超时失败，先前台直跑验证 server 本身，并检查 `mcp_servers.<name>.connect_timeout` 配置
- 连接成功但 "reported no tools" → list_tools handler 未注册
- 注册成功但 disabled → hermes mcp configure <name> 启用

## 排错

1. 查 `$HERMES_DATA\logs\mcp-stderr.log` 看真实错误（该文件仅 MCP 启动失败时运行时生成）
2. 前台直跑验证 init + tools/list 响应
3. 确认 python 路径用 Hermes venv 的 python