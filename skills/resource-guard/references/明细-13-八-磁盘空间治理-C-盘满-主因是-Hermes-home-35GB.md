## 八、磁盘空间治理（C 盘满：主因是 Hermes home 35GB）

**先量，别用 `du -sm */` 扫全盘**——Program Files 递归必超时（>7 分钟）。用 Python `ThreadPoolExecutor(12)` + `os.walk(onerror=lambda e: None)` 只算指定目标，35 项以内 30 秒出结果。`df -h /c /d` 秒出盘级剩余。

**Hermes home 构成实测 35.13GB**：`checkpoints/store` **19.1GB**（是个 **git 仓库**，`objects/` 占满）／`hermes-agent` 5.4GB／`tools` 2.0GB／`profiles` 1.2GB／`state-snapshots` 963MB／5 个 browser profile 共 3.6GB／`cache` 812MB／`node` 309MB。

**第一大刀是 `checkpoints` 的 `git gc --prune=now`**：松散对象 10137 个→0、pack 5 个→1 个，目录 **19.1GB → 4.66GB（省 14.6GB）**，历史一条没丢。凡是磁盘告急，先做这一刀再谈其他。

**`state.db` 能在线迁，不必等停机**：`sqlite3` 的 `backup()` API 以只读模式打开源库做增量拷贝，实测 954MB 用 5.3s、`integrity_check=ok`。只有 `VACUUM` / `optimize`（让文件变小）才必须停机——别把可在线完成的迁移推给停机窗口。

**拉软件清单读注册表，不要遍历 Program Files**（三个 `Uninstall` 键 + `EstimatedSize`，秒出）；`EstimatedSize` 只是注册表记录值，删前用 `du -sm` 复核。0–7MB 的第三方目录是卸载残留，直接删；有体积的软件**先拉清单问过再卸**。

**browser profile 判活法**（别按名字或总量杀，登录态重建成本高）：`find <profile> -maxdepth 2 -type f -newermt '2026-10-01' | wc -l` —— **近月文件数个位数=废弃**（实测 `pw_edge_profile` 只有 2 个，删掉省 823MB）；几十到上百=在用（`edge_debug_profile` 77、`browser-harness` 91、`browser-quzheng` 144、`edge-auto` 112，全留）。

**多步清理必须推进到实际删除**：老板说"整理电脑／该删的删"时，停在扫描和汇报阶段＝没干活，会被判定任务失败。每轮至少落地一处可量化的回收（MB 数），再报下一步计划；不要等确认才动（软件卸载除外，那个要先问）。

完整迁移协议（C 盘只留系统组件+编程语言、按类别迁 D 盘、`HERMES_HOME` 切换、robocopy 不删源、停机窗口）：`references/di<REDACTED_KEY>.md`。
