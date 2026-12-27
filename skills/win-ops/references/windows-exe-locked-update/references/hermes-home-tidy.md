# HERMES_HOME 空间整理与备份策略（2026-08-29 实测，当时 HERMES_HOME=%LOCALAPPDATA%\hermes）

> **现行家目录已迁到 `$HERMES_DATA`**（2026-11 起）。本文的清理/备份思路通用，
> 但所有 `%LOCALAPPDATA%\hermes` 路径都要换成 `$HERMES_HOME` 再执行；C 盘那个目录实测已不存在。

## 空间扫描命令

```bash
cd "$LOCALAPPDATA/hermes"
du -sh --exclude=hermes-agent ./* | sort -rh | head -30                    # 顶层目录
cd hermes-agent
du -sh --exclude=.git --exclude=venv --exclude=node_modules ./* | sort -rh | head -15
cd .. && find . -maxdepth 2 -type f -size +20M 2>/dev/null                 # 散落大文件
```

总占用约 4.3G，大头是不可删项，可安全清理的通常只有 ~60M。

## 目录可删性对照

可安全删（冗余/过期/一次性）：
- `state-snapshots/<ts>-pre-update/` —— 更新前自动 db 快照，与 `update-backups/db-<ts>/` 及全量 zip 内副本**同一天 3 份冗余**，留一份即可
- `update-backups/db-<ts>/` —— 与 state-snapshots 重复的 db 快照（全量 zip 里还有第三份）
- `gateway-stderr.log` —— 旧 stderr 日志（曾把 7/28 旧 MCP 连接失败误判为当下故障，先看修改时间）
- `.playwright-mcp/` —— playwright console 日志缓存
- 一次性产物：`cover-check.png` 类截图；`hermes-agent/<时间戳>` NDJSON（会话导出，一次调试遗物）
- `logs/` 活动日志（agent.log/errors.log）正常轮转，不用管

不可删（大头，动不了）：
- `venv`（~2.4G，运行环境，重建费劲；zip 备份特意排除=可重建但没必要）
- `.git`（~430M，更新机制依赖）
- **`pw_edge_profile` / `pw_qidian_profile` —— 浏览器登录态**（Edge MCP、番茄/起点后台），删了要重新扫码登录，永远别当普通缓存清
- `node`（~100M）/ `lsp`（~85M）/ `bin`（~42M）/ `apps`（~73M）—— 运行时组件
- `state.db` / `memory_store.db` —— 核心库；`*.db-wal` 比 db 大是 WAL 模式正常现象，不是垃圾

git 管理文件（tests/website 等源码包）别手动删，会被 git 当修改，下次 pull 起冲突。

## 更新前手工打包排除清单（内置 `hermes backup` 更规范）

打包：config.yaml、auth.json、providers.json、models.json、sessions、profiles、skills、cron、kanban、自定义插件。
排除（可重建或登录态）：`hermes-agent/venv`、`node_modules`、`.git`、`pw_*_profile`、`node`、`lsp`、`bin`。

## 更新处置验证脚本（对他人/agent 报告的逐条核对）

拿到"已更新完成"的处置报告时，实测核对：

```bash
hermes --version      # 版本 + upstream commit + "Up to date"
hermes update --check # 实时 fetch
cd /d/Hermes/hermes-agent && git rev-list --count HEAD..origin/main   # =0
cat /d/Hermes/gateway_state.json | grep -o '"code_sha":"[^"]*"'     # 与最新 commit 比对
ls /d/Hermes/hermes-agent/.update-incomplete 2>&1                    # 不应存在
```

## stash 处置（不可逆操作先存档）

更新流程遗留的 stash（如 "On main: before final update"）先别急着 pop/drop：

```bash
git stash show -p stash@{0} > "%HERMES_HOME%\update-backups\stash_<日期>_<stash名>.patch"  # 先存档
wc -l "<存档路径>"   # 确认档写全再 drop
git stash drop stash@{0}
git stash list        # 空 = 完成
```

stash 内容常是历史 bundled skills 删除等大变更（几十万行级），pop 会把大量文件带回工作区（用户环境技能体系已是自定义，删除是常态）——但**先 show -p 留档再 drop**，用户可随时反悔。存档放 update-backups 目录与备份同处。

## 上游 issue 提交流程（对 NousResearch/hermes-agent，2026-08-29 实测）

更新故障想回报上游时：

1. **先重复扫查再提**：`gh search issues --repo NousResearch/hermes-agent "<关键词>" --json number,title,state`，用 2-3 组同义词各扫一次。实例：update_check 缓存 stale 已有 5 个 open 重复（#23681/#40944/#11327/#20728/#45556）且代码已修（`_invalidate_update_cache` 在 update_cmd.py），再提=噪音；editable 映射失效无重复 → 提了 #97819（正文里明确与相近 issue 区分：#83529 Linux 权限失败、#70211 npm 损坏）
2. **提交用 --body-file**：正文写 md 文件再 `gh issue create --repo <repo> --title "<标题>" --body-file <file>`，避免 bash 引号问题；草稿归档 D:\下载\抓取归档\issue-*.md
3. **回读验证**：`gh issue view <N> --repo <repo> --json number,title,state,url` + body 关键段校验，不能只信 create 的返回 URL
4. 判定"已有重复"的标准：同症状 open issue ≥3，或代码里已存在对应修复函数 → 不新提，可选在最近的 open issue 下补评论强化证据

