> ⛔ 历史参考：`D:\Hermes` 已于 11-14 删除，勿照跑。
# novel-workflow MCP 注册与配置

## 注册命令（已验证可用）

```bash
echo "Y" | hermes mcp add novel-workflow \
  --command "D:/Hermes/hermes-agent/venv/Scripts/python.exe" \
  --args "server.py" \
  --workdir "D:/Hermes/mcp-servers/novel-workflow" \
  --env "DEEPSEEK_API_KEY=<REDACTED-API-KEY>"
```

## 关键坑

1. **`--args` 只放脚本名**：`--args "server.py"`，不要加 `--workdir`/`--env` 在 args 后面（会被吞进 args 列表）
2. **`echo "Y" |` 前缀**：自动确认 "Enable all N tools?" 提示
3. **config.yaml 不可直接 patch**：Hermes 安全机制阻止 agent 写 config.yaml，只能用 `hermes mcp add/remove` CLI
4. **注册后需重启 Hermes**：MCP 工具在新会话中才可用

## DashScope 图片 API（MCP 内部使用）

- 端点：`token-plan.cn-beijing.maas.aliyuncs.com/api/v1`（Token Plan key）
- 或：`dashscope.aliyuncs.com/api/v1`（标准 key）
- 图片生成是异步任务模式：POST 创建 → 轮询 task_id → 获取 URL
- `_get_api_key()` 优先级：环境变量 > .env > config.yaml

## DeepSeek API

- 端点：`https://api.deepseek.com/chat/completions`
- 模型：`deepseek-chat`（官方直连别名；现行选型走聚合=`deepseek/deepseek-v4.1-flash`，模型包②）
- 按量计费，不依赖百炼免费额度
