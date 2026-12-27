# 数据库 schema 比进程新（version skew）

> **什么时候用**：Hermes 拒绝某个操作，提示 `state.db was upgraded by a newer Hermes, and this older Hermes cannot …`，或某些数据操作“明明语法对却被拒”。
> **用前查**：`SELECT * FROM schema_version` 与 `hermes --version` 两个值。
> **做完验**：报错消失，操作按官方命令走通。

## 症状

不是崩溃、不是权限错，而是 **Hermes 主动拒绝**：库里的 `schema_version` 比当前进程代码期望的更新。典型原话：

```
Refused to delete a session that has gateway runtime history:
state.db was upgraded by a newer Hermes, and this older Hermes cannot delete such sessions.
Downgrading is unsupported. Run hermes update to go back to the newer release,
or restore the pre-update snapshot.
```

## 机制

`state.db` 里存了新版 Hermes 写入的运行时记录（如 `schema_version=34`）；当前跑的 gateway / 桌面端进程是旧版本，它不认识这些记录，于是拒绝改写，以免把新格式写坏。

**这是保护，不是 bug。** 去绕它、去 DROP 触发器、去改删除顺序，都是错的方向。

## 判据

```bash
python -c "import sqlite3;print(sqlite3.connect(r'<state.db>').execute('SELECT * FROM schema_version').fetchall())"
hermes --version
```

- 两者**对不上**（CLI 说 v0.23.6，库是 schema 34，但 gateway 进程偏旧）→ 就是错位。
- 两者**对得上、裸 SQL 仍被拒** → **不是错位，是保护机制本身**：只要会话带 gateway 运行时记录（`session_turn_leases` / `runtime_epoch` 有行），裸 SQL 一律拒，**与版本无关**。此时不要再去找什么“业务层 bug”，直接换官方命令。实测：v0.23.6 + schema 34 完全对齐，裸 `DELETE FROM sessions` 照样被这句报错挡下，`hermes sessions delete` 一次就过。

**坑：`hermes --version` 报的版本不代表正在跑的那个进程**。CLI 与 gateway / 桌面端是两回事（见「双 Python」与「一台机器三份 Hermes」两节），以实际报错方为准。

## 对策（按代价排序）

1. **改用官方命令**：绝大多数读/写会话的操作都有 CLI 等价物，它们内置了跨版本处理。例如删会话用手写 SQL 被挡时，`hermes sessions delete <id> --yes` 能直接删通；它一次只收一个 id，批量就循环调（19 个会话循环跑实测全部成功）。
2. **压缩库要停 gateway**：`hermes sessions optimize-storage` 在 gateway 活着时**会自己拒绝**——"Rewriting the database under a live writer is how every agent ends up refusing turns with the retired state.db-wal error"。先 `hermes gateway stop` 再跑。它建议的 `--force` 是“接受风险”的意思，**不要用**。
   - 停 gateway 会断当前会话，所以这属于**收尾动作**：要么写成用户双击的脚本交给他执行，要么安排在最后一轮。干这之前先把能验证的都验完。
2. **对齐版本**：`hermes update` 回到新版；或按提示恢复 `state-pre-update` 快照。
3. **不要做的事**：`PRAGMA ignore_check_constraints`、DROP 触发器、`--force` 重写库。这些把“可控的拒绕”换成“库写坏的不可逆”。

## 连带影响

同一个错位会同时挡住好几类操作，别当成多个独立 bug 分别修：会话删除 / 归档、`optimize-storage`、部分 `state_meta` 写入。遇到第二个同类拒绝时，先回来查是不是同一个根因。
