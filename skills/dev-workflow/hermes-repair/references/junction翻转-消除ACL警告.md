# memories/skills 是指向 home 外的 junction → hermes_dir_acl 每次都刷警告

## 症状

每条 `hermes` 命令（含 `hermes config set`）都刷：

```
WARNING hermes_dir_acl: Not granting the current user access to $HERMES_DATA\memories
while elevated (junction, symlink or other reparse point): an elevated grant never follows a junction
```

## 根因

v1.0.0 新增 `hermes_dir_acl`：启动时给 HERMES_HOME 下的用户目录授 ACL（保证非提权进程也能读写）。
它以**安全为由拒绝跟随 reparse point**（junction 可被换成指向系统目录的攻击），所以遇到 junction 直接跳过 + 警告。

历史布局：`Hermes/data/memories` → junction → `$HERMES_DATA/memories`（真身在 home 外）。

## 修法：把真身搬进 home，外面留反向 junction

不要删 junction 就完事，也不要把两边都变实体（会分叉）。顺序必须是这样：

```python
import os, shutil, subprocess
J = r"$HERMES_DATA\memories"        # 现在是 junction
REAL = r"$HERMES_DATA/memories"                       # 现在的真身
# 0) 先备份真身
#    cp -r "$HERMES_DATA/memories" "$AGENT_HOME\_备份\记忆-<日期>-翻转前"
os.rmdir(J)                                   # 只删 junction，不碰目标
shutil.move(REAL, J)                          # 真身搬进 home（同盘 rename，瞬时）
subprocess.run(["cmd", "/c", "mklink", "/J", REAL, J])
```

结果：`Hermes/data/memories` 是**实体目录**（ACL 可授、零警告），`$HERMES_DATA/memories` 是反向 junction（老路径、脚本、`skills.external_dirs` 全部照常）。skills 同样一套，只是多 68MB。

## 坑

1. **`cmd //c rmdir` 在 git-bash 里不可靠**：`//c` 会被当成路径，直接开交互 shell。用 Python `os.rmdir(J)`，或 `subprocess.run(["cmd", "/c", ...])`。
2. **`rm -rf` 对 junction 会删到目标内容**，绝对禁用；只允许 `os.rmdir`。
3. **顺序不能反**：先删 junction 再 move，否则 `shutil.move` 报 `cannot move to a subdirectory of itself`（路径解析穿过了 junction）。
4. 移动时 Hermes 正在跑没关系（同盘 rename），但**正在写的大目录**（如 worker 在跑）可能因句柄失败，挑空闲时做。
5. 之后 `cd` 进 `$SKILLS\xxx` 在 git-bash 下偶发失败，Python / `read_file` 访问正常——不是目录坏了。

## 验证

- `hermes config get model.default` 输出里**没有任何 ACL 警告**
- `python -c "import os; print(os.path.isjunction(r'$HERMES_DATA\memories'))"` → `False`
- 技能查询、记忆读写、11 个 profile 的 `skills.external_dirs` 全部正常
