# 会话库整理-prune与optimize（自 SKILL.md 下沉，2026-12-19）

### 会话库整理：删会话走官方 prune，自研脚本已废

`Hermes\data\state.db` 与各 `profiles\<名>\state.db` 存全部对话。整理它们有三个已实测的结论：

1. **删会话只走官方 `hermes sessions prune`**：
   ```
   hermes sessions prune --before "<时间>" --include-archived --include-pinned --force --yes
   hermes -p <经理名> sessions prune --before "<时间>" --include-archived --include-pinned --force --yes
   ```
   先 `--dry-run` 看清单。**自研 `清理会话.py` 已删除（2026-12-11）**——它删不了新版 state.db（`Refused to delete a session that has gateway runtime history`，会正确回滚），只有误导价值；删会话一律走官方 `prune`。
2. **`prune` 不回收磁盘**：删完 DB 体积几乎不变，要走 `hermes sessions optimize`（FTS 合并 + VACUUM）。**当前会话自己占着主库，optimize 必被拒**（`another process is using state.db`）——所以 VACUUM 只能等 Hermes 全停后做；经理库只要没在跑就能立刻 optimize。
3. **先归档再删**：`会话归档.py` 支持 `--db`（指定某个 profile 的库）与 `--tag`（多库批量时加文件名前缀），产出 `<out>/<id>.jsonl`（全量可恢复）+ `.md`（可读）+ `index.md`。经理库批量导出用 `--db <profile>/state.db --tag <名>-- --keep ""`。
