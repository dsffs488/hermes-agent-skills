# Blender 5.2 LTS 实战踩坑记录

## 环境
- Blender 5.2.0 LTS (2026-07-14), Steam 安装
- Windows 11, python 3.13 (系统) / 3.11 (hermes venv)

## 已踩坑

### 1. World 节点不能按名称访问
```python
# ❌ Blender 5.2 报错: KeyError: 'Background'
bg_node = world.node_tree.nodes['Background']

# ✅ 必须先 clear() 再 new()
nodes = world.node_tree.nodes
nodes.clear()
bg = nodes.new('ShaderNodeBackground')
out = nodes.new('ShaderNodeOutputWorld')
links.new(bg.outputs['Background'], out.inputs['Surface'])
```

### 2. EEVEE_NEXT 不存在
`BLENDER_EEVEE_NEXT` 在 5.2 LTS 中不存在，只有三个选项：
- `BLENDER_EEVEE`
- `BLENDER_WORKBENCH`
- `CYCLES`

### 3. CYCLES 慢得离谱
- CYCLES: ~50 秒/帧 (即使简单场景)
- EEVEE: ~0.5 秒/帧
- 规则：预览/快速迭代用 EEVEE，最终成品考虑 CYCLES（但要预留时间）

### 4. Blender MCP 连不上
- 安装：`git clone https://github.com/ahujasid/blender-mcp` → `pip install -e .`
- Blender addon 路径：`%APPDATA%/Blender Foundation/Blender/5.2/scripts/addons/blender_mcp/__init__.py`
- 启用方式：Blender → Edit → Preferences → Add-ons → 搜索 "MCP" → 勾选
- 端口：9876
- 问题：Hermes MCP server 连接不稳定 ("Connection closed")
- 结论：**直接用脚本方式，不纠结 MCP**

### 5. DeprecationWarning（可忽略）
- `World.use_nodes = True` → 6.0 移除
- `Material.use_nodes = True` → 6.0 移除
- 当前 5.2 仍可用，只是有警告

## 已验证的工作流

```
小说章节 → plan-agent 提取分镜 → 手写 Blender Python → blender --background → FFmpeg 合成
```

### 分镜 prompt 模板
```
从以下小说片段提取一个N秒3D动画分镜（5-8个镜头），给出每个镜头的景别、运镜、时长、场景元素。

[粘贴原文]

输出格式：
镜头N: [景别] [运镜] [时长秒] [描述场景元素和动作]
```

### 渲染命令
```bash
"/d/Steam/steamapps/common/Blender/blender.exe" --background --python scene.py
```

### 合成命令
```bash
ffmpeg -y -framerate 24 -i frame_%04d.png -c:v libx264 -pix_fmt yuv420p -preset fast output.mp4
```

### 帧数公式
秒数 × 24fps = 总帧数
15秒=360帧, 5秒=120帧, 2秒=48帧

## Demo 项目
- 旧路径（文件已不在盘上）：`$WORK_DIR\视频\demo\demo.mp4`（太空场景）
- 旧路径（文件已不在盘上）：`$WORK_DIR\视频\xinghai\xinghai_ch1.mp4` (星海贪饕·护民壕觉醒，15秒7镜)
