# ComfyUI 部署补充干货（从重复技能收敛，仅保留主技能没写的）

## UI 格式工作流骨架：抄官方模板最稳
手写 UI json 易漏字段。官方安装包自带成稿模板：`venv/Lib/site-packages/comfyui_workflow_templates_json/templates/image_sdxl_simple.json`——照它的 nodes/links/widgets_values 结构改，比自己搭省事且不踩缺字段坑。

## 升级 torch 后旧依赖必须重装
换 torch/torchvision 版本会触发 numpy/sympy 等依赖变更，**镜像目录逐个确认 wheel 200 后，`pip install -r requirements.txt` 重跑一次最稳**，避免旧依赖锁死崩溃。

## 点火冒烟（部署后必做，快速确认）
```bash
venv/Scripts/python.exe main.py --port 8188 --disable-auto-launch   # 后台
# 就绪：日志出现 "To see the GUI go to: http://127.0.0.1:8188"，且
curl -s http://127.0.0.1:8188/system_stats    # 非空 JSON = 服务活着
curl -s http://127.0.0.1:8188/object_info | grep -c KSample  # 关键节点在
# 插件失败查 import times 段 IMPORT FAILED → traceback 找缺模块 → 补装重启
```

## 镜像返回 HTML = 仓库名错，不是网不好
github 镜像代理对不存在的仓库返回登录页 HTML（~154KB），不是 zip。下载后判 `data[:2]==b'PK'`；git clone 假名会被镜像要 Username 卡死。改名/换名以 web 搜索为准，老教程名常已改名（如 ReActor 是 `Gourieff/ComfyUI-ReActor`）。