# shell hooks：把「开工体检／任务闸」从靠记性变成真跑（2026-12-25 落地）

## 结论
Hermes 自带 shell hooks（`agent/shell_hooks/`），config.yaml 顶层 `hooks:` 按事件挂命令。已挂两条：
- `hooks.on_session_start` → `py $WORKSPACE/scripts/索引/钩子-开工体检.py`（timeout 150）
- `hooks.on_session_end` → `py $WORKSPACE/scripts/索引/钩子-任务闸.py`（timeout 260）
- `hooks_auto_accept: true`（否则 hook 不在 allowlist 里**静默不跑**）

## 三个坑（不踩就白挂）
1. **stdout 必须是 JSON**。非 `pre_tool_call/pre_verify/pre_llm_call` 的事件走 `_parse_context`：只认 `{"context": "..."}`，纯文本 stdout 会被当「没贡献」丢掉（`parsed: <none>`）。所以要用包装脚本（`钩子-*.py`）跑真脚本、把尾部结论包成 JSON。
2. **`hermes hooks doctor` 说 "not allowlisted" 不等于没生效**：`_resolve_effective_accept` 认 `hooks_auto_accept: true`，doctor 只看 allowlist 文件。要真写 allowlist 就 `HERMES_ACCEPT_HOOKS=1 hermes hooks test <event>` 或 TTY 里确认。
3. **只有 `pre_tool_call`/`pre_verify`/`pre_llm_call` 能拦**（exit 2 或 `{"action":"block"}`）。`on_session_start` 只能注入 context——退 1 不会阻止开工，所以包装脚本把 rc 写进 context 首行（「❌ 退 1：不许开工」），靠我读到就停。

## 命令
- 看：`hermes hooks list`；体检：`hermes hooks doctor`；试跑：`HERMES_ACCEPT_HOOKS=1 hermes hooks test on_session_start`
- 改：`hermes config set hooks.on_session_start '[{"command": "py $WORKSPACE/scripts/索引/钩子-开工体检.py", "timeout": 150}]'`（**不要**直接 patch config.yaml）
- 事件名全表在 `hermes_cli/plugins.py` 的 `VALID_HOOKS`（含 on_session_start/on_session_end/pre_tool_call/post_tool_call/pre_verify/subagent_stop…）

## 实测（2026-12-25）
- `hooks test on_session_start`：exit=0，6.7s，parsed 出 context ✓
- `hooks test on_session_end`：exit=0，33.2s，落盘 `工作区\_tmp\任务闸-最近一次.txt` ✓
- 耗时：开工体检 6s、任务闸 34s → 所以任务闸只挂 session_end，别挂 pre_verify（每轮 34s 太贵）
