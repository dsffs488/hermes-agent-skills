# Obsidian CDP 调试速查（2026-08-30 实测可用）

启动（Windows git-bash → powershell）：
```
powershell -Command 'Stop-Process -Name "Obsidian" -Force; Start-Sleep -Seconds 2'
powershell -Command 'Start-Process "C:\Users\$USER\AppData\Local\Programs\Obsidian\Obsidian.exe" -ArgumentList "--remote-debugging-port=9222","--remote-allow-origins=*"'
```
必须带 `--remote-allow-origins=*`，否则 websocket 连接被拒（403）。

查 target：`curl http://127.0.0.1:9222/json`（page + 3 个 worker）。

## 最小可用 python eval 模板（依赖 websocket-client）
```python
import json, urllib.request, time
import websocket

req = urllib.request.urlopen("http://127.0.0.1:9222/json")
targets = json.loads(req.read())
page = [t for t in targets if t.get('type') == 'page'][0]
ws = websocket.create_connection(page['webSocketDebuggerUrl'], timeout=10)
ws.settimeout(1)

def ev(expr, mid, wait=10):
    ws.send(json.dumps({"id": mid, "method": "Runtime.evaluate",
        "params": {"expression": expr, "returnByValue": True, "awaitPromise": True}}))
    t0 = time.time()
    while time.time() - t0 < wait:
        try:
            raw = ws.recv()
            d = json.loads(raw)
            if d.get('id') == mid:
                r = d.get('result', {})
                if 'exceptionDetails' in r:
                    return "EXC: " + str(r['exceptionDetails'].get('exception', {}).get('description', ''))[:500]
                val = r.get('result', {}).get('value')
                return str(val)[:800] if val is not None else "None"
        except websocket.WebSocketTimeoutException:
            return "TIMEOUT"
        except Exception as e:
            return "ERR: " + str(e)[:100]

# 先验证连通
print(ev("1+1", 1))
# 插件状态
print(ev("JSON.stringify(app.plugins.plugins['smart-connections'].settings)", 2))
print(ev("app.plugins.plugins['smart-connections'].manifest.version", 3))
# 模型实例化检查：null = 模型加载失败
print(ev("(function(){var e=app.plugins.plugins['smart-connections'].SmartEnv; return JSON.stringify({embedModel: e?.embeddingModel ? 'loaded' : null});})()", 4))
ws.close()
```

## 关键坑
- 表达式返回 undefined/空时 eval 结果可能显示 None 或空——先跑 `1+1` 确认通道，再用 `JSON.stringify(...)` 包装对象。
- `JSON.stringify(app.plugins.plugins['smart-connections'].SmartEnv)` 会报 TypeError: Converting circular structure to JSON——只能探查具体成员，不能整体 stringify。
- `Object.getOwnPropertyNames(Object.getPrototypeOf(e))` 过滤 embed/process 等返回空数组不奇怪，方法可能在实例上而非原型。
- **worker 隔离**：模型下载/embedding 在 worker 线程，页面 CDP 的 Network.enable/Fetch.enable 拦截不到（本会话拦截 0 条）；需连 worker target 或改用系统级方案（代理/hosts）。
- 命令枚举 `app.getCommands()` 在新 Obsidian 可能不可用（返回 no-commands），别依赖它找插件命令。

## Smart Connections 状态文件速读
- 索引进度：`.smart-env/smart_sources/smart_sources.ajson` 每行 `"smart_sources:<文件名>": {...}`（JSONL），行数=已导入篇数
- **embedding 验证**：每条记录出现 `"embedding":{"default":{"mf_*":{...}}}` 即已嵌入；向量文件在 `smart_sources/mf_*`。注意字段名是 `embedding`（不是 embeddings），且**没有 `model_key` 字段**——别按 grep `model_key` 判空（会误判 0）
- 事件日志：`.smart-env/event_logs/event_logs.ajson`，找 `embed_model:load_failed` / `sources:import_queue_empty` / `connections:opened` 等 key；成功标志是 `embedding:started → progress → items:embedded → embedding:completed`
- 索引目录 mtime 不刷新 + embedding 计数 0 = embedding 没跑，别等，直接查模型加载；确认模型被墙后走 SKILL.md 的「模型下载被墙」修复流程（remoteHost 注入+清缓存重建）
