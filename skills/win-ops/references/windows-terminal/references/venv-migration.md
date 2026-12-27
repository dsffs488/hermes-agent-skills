> ⛔ 历史参考：`D:\Hermes` 已于 11-14 删除，勿照跑。
# venv / MCP server 迁移实测记录（2026-08-11）

场景：把 Hermes 的 MCP server 仓库 + Python 脚本从 `D:\Hermes\` 迁移到 `D:\Hermes/plugins\`（跨盘、中文+空格目录名），用户要求"迁移完把原本没有用的文件夹删了"。

## 迁移对象

- 6 个 MCP server 仓库：puran-autocad-mcp（原在 C:\Users\$USER\ 根下）、bilibili-mcp-server、godot-mcp（Node）、multiCAD-mcp、novel-workflow（自定义 server.py）、oh-my-cassette
- 7 个脚本：auto_rotate.py、dashscope_gen.py、model_rotation.py、novel_batch.py、novel_new_book.py、novel_pipeline.py、novel_progress.py
- 插件：全部 bundled（内置在 hermes-agent 源码 plugins/），无独立目录，不迁移

## 执行命令

```bash
mkdir -p "/d/Hermes/plugins/mcp-servers" "/d/Hermes/plugins/scripts"
mv scripts/*.py "/d/Hermes/plugins/scripts/"
mv mcp-servers/{bilibili-mcp-server,godot-mcp,multiCAD-mcp,novel-workflow,oh-my-cassette,turbopush} "/d/Hermes/plugins/mcp-servers/"
mv /c/Users/$USER/puran-autocad-mcp "/d/Hermes/plugins/mcp-servers/"   # 跨盘跨目录
rmdir mcp-servers scripts   # 用户要求删空目录；空 turbopush 一并删
```

## 关键坑与修复

### 1. editable .pth 绝对路径失效（核心）

`pip install -e .` 写入 site-packages 的 .pth 含旧绝对路径，移动后 import 失败：

```
puran-autocad-mcp/.venv/Lib/site-packages/_editable_impl_autocad_mcp.pth
  C:\Users\$USER\puran-autocad-mcp\src          → 重写为 D:\Hermes/plugins\mcp-servers\puran-autocad-mcp\src
multiCAD-mcp/.venv/Lib/site-packages/__editable__.multicad_mcp-0.2.0.pth
  D:\Hermes\mcp-servers\multiCAD-mcp\src  → 重写为新路径
```

bilibili 的 `_virtualenv.pth`（`import _virtualenv`）和 pywin32.pth 是正常内容，不用动。

### 2. 启动方式多样性

- autocad-mcp：`python -m autocad_mcp`（包有 __main__.py，editable 装在 venv）
- multiCAD-mcp：**不是单一包**！src/ 下是多个顶层模块（server, core, mcp_tools, adapters, ui, web），启动 `python server.py`。`import multiCAD_mcp` 永远失败，别按包名猜
- novel-workflow：`python server.py`（FastMCP，依赖 hermes venv 的 mcp 包）

### 3. 测试验证

- autocad-mcp：首跑 `72 error + 4 failed`，根因 `requested an async fixture 'backend', with no plugin or hook that handled it` → 缺 pytest-asyncio。`pip install pytest-asyncio` 后 **123 passed**
- multiCAD-mcp：180 passed / 1 failed（`test_validate_export_path_blocks_traversal_attempts`）。归因：git status 干净 + `git show HEAD:src/config.json` 本来就是 `allow_arbitrary_paths: true` + `utility_mixin.py:514` 在 true 时直接放行 → 仓库原样缺陷，非迁移回归
- 路径断言注意：`D:\...` 与 `D:/...` 混用导致 `startswith` 失败误报，先 `os.path.normpath` 归一化

### 4. 配置更新

`hermes config set "mcp_servers.autocad-mcp.command" "D:/Hermes/plugins/mcp-servers/puran-autocad-mcp/.venv/Scripts/python.exe"`（config.yaml 受保护，不能 patch/write）

## 最终结构

```
D:\Hermes/plugins\
├── mcp-servers\   （6 仓库）
├── scripts\       （7 个 .py）
└── README.md      （记录启动方式 + 注意事项）
```

## 遗留注意事项

- cron 的 script 参数相对路径解析基于原 `~/AppData/Local/hermes/scripts/`（已删）→ 必须用绝对路径
- venv 移动后 pip console scripts（pip.exe 等）可能失效，用 `python -m pip` 更稳；python.exe 本身 OK
- novel-workflow 的 config 条目 args 为空（残骸），启用需 `hermes mcp add` 重配
