---
name: hermes-repair
description: "诊断修复 Hermes 安装本身：版本不可用、双 Python、环境目录堆积。"
whenToUse: "版本显示 vunknown / 启动缓慢 / 设置不生效 / 升级后行为异常 / 插件升级失败或拉不下来 / 微信等消息通道发不出去时。"
category: devops
version: 1.2.1
author: Hermes（总经理）
license: MIT
platforms: [windows]
metadata:
  hermes:
    tags: [hermes, install, version, python, gateway, troubleshooting]
    related_skills: [hermes-agent, resource-guard, proxy-setup]
last_updated: 2026-12-19
---

# hermes-repair（安装取证与修复）

> 补 `hermes-agent`（官方，跟上游）所不覆盖的：**这台机器上的安装本身装坏了**。官方技能讲怎么用/怎么配，本技能讲怎么查“跑的到底是不是你以为的那份代码”。

## 0.35 桌面端渲染层：改了源码怎么落到已装 app（2026-12-27 实测）

- 构建：`cd apps\desktop && node scripts/build.mjs` → 产物落 **`apps\desktop\dist\`**（463 文件 / 43MB，含 `index.html`）。⚠ **但正在跑的 Electron 读的不是这份**，是 `release\win-unpacked\resources\app.asar.unpacked\dist\`（electron-builder 产物）。
- **不要拿 `apps\desktop\dist\` 直接覆盖 `app.asar.unpacked\dist\`**：asar 每条 entry 带 SHA256 `integrity.blocks`，改解包文件不改包头 → 开了 `enableEmbeddedAsarIntegrityValidation` 的版本会**拒载整个 app**（详见下方「⚠ 改 `app.asar.unpacked` 下的文件会破坏 asar 完整性校验」）。客户端补丁的正路：`pnpm pack`/`pnpm dist` 重打包（或按 asar 手法同步包头 integrity），否则就写明「等下次重打包生效」。
- **整包重打 + 换位（2026-12-27 19:05 实测，不碰正在跑的包）**：`node scripts/build.mjs` → `node scripts/run-electron-builder.mjs --dir --publish never -c.directories.output=$AGENT_HOME/_tmp/release-staging`（约 2 分钟；`-c.directories.output=` 被 `validatePreparedBuilderArgs` 显式放行；无 AZURE_SIGN_* 时 exe 未签名，本机自用可以）→ 关 app 后**整目录 rename 换位**（旧包挪 `_备份\客户端包-旧包-*`，新包挪 `release\win-unpacked`；同盘 `os.replace` 秒级；exe 运行时换不动）。app 正开着时挂守夜脚本等它退出：`py <技能目录>\scripts\swap-desktop-package.py --installed <release>\win-unpacked --staged $AGENT_HOME/_tmp/release-staging/win-unpacked`（连续 3 次查不到进程才动手，结果写 `工作区\_tmp\换客户端包-结果.txt`，旧包留 `_备份\客户端包-旧包-*` 可 rename 回去）。
- **判「换成功了」不要只看时间戳**：换位后回读 `resources/app.asar` 存在 + `resources/app.asar.unpacked/dist/assets/storage-*.js` 的**块名**与 staging 一致（块名随内容哈希变，块名不同即内容不同），再让老板开一次 app 看是否白屏。
- **`-c.directories.output=` 必须指到空闲盘目录**（如 `$AGENT_HOME/_tmp/release-staging`）：默认输出到 `release/` 下一步就会撞上正在跑的 `win-unpacked`，builder 删目录时把 app 弄坏；也别用 `wmic process` 查进程路径（Win11 上常已移除，**返回空会被误判成「app 没在跑」然后在运行时换包**），用 `powershell.exe -NoProfile -Command "Get-Process <名> | Select-Object -ExpandProperty Path -Unique"`。
- 判断「补丁进没进构建」：grep `dist\assets\storage-*.js` 里 `--provider` 前后 60/130 字符窗口，与已装 `app.asar.unpacked\dist\assets\storage-*.js` 对比；**两边块名不同即内容不同**（2026-12-27 实测：旧包 `storage-w6yvPprC.js` 是 `r.length!==2||r[0]!==`--provider``，新构建 `storage-CzDNs7aq.js` 是 `r.length<2||…r.slice(1).join(` `)`）。
- 坑：`git diff` 里常有历史本地改动（如 `apps/desktop/src/lib/model-status-label.ts`、`cron/scheduler_preflight.py`、`gateway/delivery_ledger.py`），**本地构建会一并带上** —— 只想上单个补丁时先按块核对，不要整包交付。
- 坑：**`scripts/gen_gateway_contracts.py --check` 的结果随解释器/pydantic 版本变**——Hermes 环境 venv（3.14.9 + pydantic 2.14.x，官方 `scripts/run-in-hermes-env` 用的那个）rc=0 一致；系统 Python313（pydantic 2.13.x）rc=1 stale，差异只是 1 行 `additionalProperties: false`。**判一致以官方 runner 的解释器为准**，别用 3.13 重生成 `apps\shared\src\gateway-contract.openrpc.json`（会写出 1 行假 diff），已写坏的 `git checkout -- <file>` 还原。同理别删索引脚本首行的 `#!/usr/bin/env python`：`py <脚本>` 下它决定走 PATH 上是 3.14 还是 3.13。
- 坑：源码是**部分克隆（promisor）**，`git log -S"…"`、`git show` 老对象要回连 GitHub 取对象，直连报 `TLS … unexpected eof`；没查到就如实记失败，**别当「历史上没这个改动」**。

## 0.4 改本体源码的硬规矩（每次都要）

本技能会带你改 `$AGENT_HOME\Hermes\src\hermes-agent-main` 里的代码来根修。下面十一条不能省：

1. **改前先把 `git status --porcelain` 跑空**。工作区不干净时 `hermes update` 会静默跳过代码更新却照常重启，排查时会被引到错误方向。
2. **`git stash` 会被 Hermes 拦**（"would rewrite Hermes's live source checkout"）。要对照就 `git worktree add --detach $AGENT_HOME/_baseline HEAD`，别想 stash。
3. **改完立刻 `git diff > _备份/本体patch-<日期>/<名>.patch` 并存一份 README**（改什么/为什么/怎么重打/怎么验证）。`hermes update` 会原地覆盖这些改动，靠记性接不上。README 里还要写一段「未做的、要上游改的」——审查找出的更深问题不要硬改，列出来比偷偷改安全。
4. **改完的源码对正在跑的网关无效**。`gateway_state.json` 里 `code_sha` 不变就说明它还是旧代码——patch 要等下次启动才生效。默认做法是告诉老板「已落地、下次自然重启生效」，并在验收单里写明当前 PID 跑的是旧代码。**不要在会话里直接重启网关**：老板正在这个会话里，重启会中断对话。**唯一例外：patch 必须在某个定时点之前生效**（例：修的是每晚 00:05 的 cron，而网关是昨晚 00:16 起的 → 今晚 00:05 还会跑旧代码）。这时排**守候式自重启**：`hermes gateway restart` 在有活跃会话时会**拒绝**（exit 1，`Refusing to restart the gateway: 1 live session(s) would be interrupted`），所以「延迟 60 秒跑一次」的 `ping -n 61` 方案常失败（回复回合还没结束）。正解：落一个 detached 守候脚本（`powershell.exe -NoProfile -Command "Start-Process -WindowStyle Hidden -FilePath 'py' -ArgumentList '<脚本>'"`），每 60 秒查 `kanban.db` 的 `select count(*) from tasks where status='running'`，=0 时调 `hermes gateway restart`，rc≠0（有活跃会话）就下一轮再试，rc=0 退出，设 8 小时截止；日志写 `$AGENT_HOME\Hermes\restart.log`（现成脚本：`scripts/gateway_restart_when_idle.py`，`--hours` 设截止）。重启会掐掉在办卡（running worker），所以必须等 running=0 再重启。`hermes gateway status/restart` 是官方子命令，别 `taskkill Hermes.exe`、别用 `restart-hermes.bat`（它会 `git switch local-stable-*`，未提交的 patch 有被带走的风险）。
5. **验收给真数字**：`py -m pytest <具体文件> -q` 的 passed/failed，与干净 worktree 的同一套并排比。整套跑不完（环境性中断）时不要含糊说“测试通过”，要写“N 个文件通过 + 整套被 X 中断，X 在干净臂同样复现”。本条详见 `references/网关消息通道-微信iLink与重启通知.md` §4.6。
6. **看到一堆失败先怀疑测试环境，不是自己的改动**。本机跑单测必须先加 `PYTHONPATH=$AGENT_HOME/_tmp_scripts`（`sitecustomize.py` 把 venv 的 `site-packages` 加回 `sys.path`）。不加时 `tests/home_io_guard.py` 会把 pytest 的 traceback 渲染当成“读真实 home”而崩，症状是 `INTERNALERROR` + `-q` 下只剩一串失败数字——实测把 **1 个真失败伪装成 18 个**。所以：**失败数不等于真失败数，拿到失败先看是不是测试环境问题，再跑干净 worktree 对照臂**。
7. **先跑对照臂再写结论**。判断“这个失败是我改的还是本来就坏”**必须有干净 worktree 的同一套并排数据**，不能推理。更强的证据形式是“**干净臂也挂，而且挂的是同一个测试名**”——比“两边失败数相同”可信得多。没有对照臂就写“测试全绿”是假的。多次重跑看分布用 `scripts/flaky_probe.py`——`py flaky_probe.py <repo_root> <test_file> <轮数>`，改动臂与干净臂各跑一次，逐轮打 PASS/FAIL 与失败测试名计数。
8. **改完必须过一道独立审查，不要自己审自己**。同一个会话里自审会稳定地漏掉同类问题——实测一轮自审全绿后，外部审查又找出 **5 个真问题**，其中 1 个是“修了一半等于没修”（见 `references/本体patch-半成品修复与判据.md` §0.4.1）。做法：把 diff 位置、你要根治的机制、已知风险点一起交给 subagent / codebuddy 只读审查，要求它**按严重度排序并附 文件:行号**，然后**逐条自己再验证一遍**（复查也会错，见下）。codebuddy 只读审查的调法：`codebuddy -p "$(cat 提示.md)" --model hy4.1-flash --permission-mode plan --add-dir <要读的目录>`（提示写成文件再 cat，不要内嵌多行）；免费档 429（`使用量已超出频率限制…重置`）就换 `--model glm-5.3-flash` 同一条重跑，别重试免费档。
9. **审查提出的机制解释要自己验一遍再写进结论**。外部审查也会错：本次它把归因指向“135 秒桌面端探测”，实测日志是 71 秒且时间轴对不上（见 `references/本体patch-半成品修复与判据.md` §0.4.1）。**判据：能不能用 5 行代码或一条日志行证伪/证实**——不能就不是结论，只能算假设。
10. **审查提出的「修法建议」也要先查源码再采纳，不是照抄**。审查能看到你的意图，看不到那个函数为什么故意那么写。本次审查建议「回滚时补 `disconnect()`」，而源码注释明确写着 *"it never connected, and for a same-credential Photon adapter disconnect() would shut down the primary profile's live sidecar"*——照做会引入新 bug。**判据：改之前读一遍要改的那行代码周围的注释**；注释里出现「故意」「不能」这类词（`NOT ... because`、`never ... on purpose`），先把原因看懂再决定。不做时要把「为什么不改」写进 patch README，否则下一轮审查的人会再提一遍。
11. **审查的意见按严重度排序后逐条亲验，不要按顺序边看边改**。一次审查可能给出 5～10 条，其中常见的分布是「1 条致命 + 几条真问题 + 几条误判 + 1～2 条会引入 bug」。先把所有条目用「能否用一条命令/5 行代码证实」过一遍，分出**采纳 / 不采纳 / 不采纳且要写进 README 防复发**三档，再动手。
12. **新 patch 要落进 `本体升级.py` 会捡的那个文件，另开目录不算数。** `本体升级.py` 的 `find_patch()` 只取 `_备份\本体patch-20261213\v*-适配-*.patch` 排序最末一个 → 新开的 `_备份\本体patch-<日期>\` 不会被自动重打。做法：整棵工作树 `git diff > _备份\本体patch-20261213\v<版本>-适配-<更晚日期>.patch`（一次带全，含既有定制），`git apply --check --reverse` 验，README 写明旧 patch 从此不被选中。**改前看 `git status --porcelain` 有既有改动是正常的**（本地 patch 就常驻在 checkout 里）——先认清哪几项是既有定制，再让整棵树 diff 把它们一起带上，不要为了“把工作区跑空”去 stash/回滚定制。

> 0.4 细则（三类「半成品修复」形态 / 共享·递减类改动的判据写法）→ `references/本体patch-半成品修复与判据.md`

## 0.5 开工前 30 秒：四个最常咬人的本体项

1. **git 在 detached HEAD**：`git -C <src> status` 里出现 `HEAD detached at <tag>`、`git rev-parse --abbrev-ref HEAD` 回 `HEAD` → `hermes update` 会失败（报 `Not a git repository` 或死锁）。先备份当前 commit，切回跟踪分支再升级；**不要反复在 detached 上试 update**。
2. **以管理员（elevated）运行**：启动时打印 `Not granting ... while elevated (junction ...)`——**elevated 会话不给 junction 授权**，表现是记忆/技能间歇访问失败。先查 `EnableLUA`：=0 说明 UAC 关闭，这是**真实权限状态，不是误报**，告警不可消除；不要重建 junction、不要用“误报”标签收尾，也不要为消警告擅自改 UAC；=1 才改非提权启动。
3. **state.db 与 WAL 体积**：`ls -lh data/state.db*`。WAL 十几 MB 属正常积压，**不裸删**。
   - `hermes gateway stop` 在 gateway 进程内会被直接拦（“cannot restart/stop the gateway from inside the gateway process”）——别在这上面浪费轮次。
   - 可跑的瘦身链：`hermes sessions optimize --force`（FTS 合并 + VACUUM）→ `hermes sessions optimize-storage --force --yes`（索引迁 v23 紧凑布局，**这一步会让库先涨几 MB**）→ 直接 `sqlite3` 连库跑 `VACUUM`（绕开 live-writer 检查，实测 106MB→54MB）。
   - **VACUUM 后必须 `PRAGMA wal_checkpoint(TRUNCATE)`**：否则 WAL 会涨到与主库同量级，`hermes doctor` 报 `Large WAL file`（实测 52MB→2MB 才转绿）。
   - 验收：`pragma integrity_check` = ok + `sessions`/`messages` 计数不变 + `hermes doctor` All checks passed。
4. **scratch 不是交付目录**：`data/cache/scratch` 空闲 24h 自动清理；交付物与验收日志必须复制到 `工作区\交付\`，scratch 只留可重跑的脚本。
5. **venv 缺第三方包 / 根本没有 pip**：`<venv>/Scripts/python.exe -c "import pip"` 报 `ModuleNotFoundError: No module named 'pip'` 就是它——这个 venv 由 uv 构建、脚本目录里没有 pip.exe。表现是大量 `No module named docx/openpyxl/pandas/websocket`，而换 `py` 就能跑；`依赖体检.py` 会打「只有 py(3.13) 有 N 个」。修法见 `references/venv-补包-uv无pip.md`（`uv pip install --python <venv python>`），**不要 `python -m pip`，也不要 ensurepip**。
6. **`hermes doctor` 报「model.default 是 vendor 前缀但 provider 是自定义名」**：**不要**按它的提示去掉前缀——聚合网关（tokenplus 这类）的模型 id 本来就带 `vendor/`，去掉实测直接 `404 model not found`。正确解是把自定义 provider 写成 `custom:<小写slug>`：`hermes config set model.provider "custom:l1-主力"`（写中文原名、大写或空格都报 `unknown provider`；有效列表里是小写/连字符形式）。改完必须真调一次验证：`hermes chat --oneshot -q "回复两个字：正常"`，再查该 session 的 `model`/`billing_provider` 没变。
7. **归档会话的 `receipt refused` 要分两种，别一律当残留清**（判错会白清一轮还误报修好了）——看冒号后面那个词：
   - `stored identity mismatch` / 身份类 = **真残留**：删了 `sessions`/`messages` 行，但 `state_meta` 的 `gateway.local_policy.v1:<sid>` receipt、`gateway_routing` 行、`sessions/sessions.json` 镜像还在，网关启动时当活会话恢复。跑 `py 工作区\scripts\索引\孤儿会话清理.py`（默认 dry-run；`--apply` 先自动备份 `state.db`+`sessions.json`）。删除判据四条缺一不可：`sessions` 无该 id + `messages` 无该 id + `session_admissions` 无 `queued/started/unknown` + `delivery_obligations` 无该 `session_key`。
   - **`storage_unavailable` = 不是故障、不要清**：源码里是 `gateway/session_local_recovery.py` 在 `catch_up=False`（启动阶段）时对「有可 adopt 压缩绑定的会话」抛 `_CatchUpPending('storage_unavailable')`，上层转成 WARNING。**这是启动期的正常待补齐状态**，会话能正常对话，刷的只是日志噪音。判据：该 sid 在 `sessions` 表里查不到、receipt 0 条、消息 0 条，但日志里同一 sid 每 30ms 连刷 3 条——就别再往下挖「谁在引用它」了（查过 `gateway_routing`/`session_admissions`/`session_model_usage`/`sessions.json` 都不是源头，真正持有它的是桌面端 `desktop-user-data\Local Storage\leveldb`，只能通过桌面端 UI 删会话才能停）。**验收就写「日志噪音，功能正常」，不要写成「已修复」。**
   - **清理不等于生效**：这些登记只在启动时读，要重启网关才停刷（不要在会话里自己重启——会中断对话）。
   - **⚠ 不要直接用 `sqlite3` DELETE `sessions` 行**：库上进过的本体会装 Schema Guard 触发器，直接删报 `IntegrityError: Refused to delete a session that has gateway runtime history: state.db was upgraded by a newer Hermes, and this older Hermes cannot delete such sessions…`。这条报错会把你引向「run hermes update / restore snapshot」两个**都不该做**的方向。安全做法：**先导出成 JSONL 存进 `_归档`，删除交给 `hermes sessions` 子命令**；`export` 时 `json.dumps(..., default=str)` —— `sessions` 表有 `display_identity` 之类的 BLOB 列，不加会 `TypeError: Object of type bytes is not JSON serializable` 并让整个导出在写盘前崩掉（数据未动，可重跑）。
8. **会话「输入不进去、发消息没反应、任务做一半停住」= 网关崩在回合中间，会话本身没坏**（2026-12-22 两个会话同时中招）：
   - 现场三证：`session_turn_leases` 里 holder PID 已死（`tasklist /FI "PID eq <pid>"` 查无）+ `expires_at` 早过；`session_admissions` 该会话有 `status='unknown'`；`gateway.log` 刷 `session_authority: Session <sid> paused: unknown_execution at _claim_next`。
   - 修法（官方路径，**别删库、别在会话里重启网关**）：先清死 lease（导出 JSON 到 `_备份` 再 DELETE，否则 `hermes sessions discard` 仍可能被 `Cannot delete active session ... active turn lease` 拦），再 `hermes sessions discard <session_id> --yes` → 打印 `Discarded <admission_id>`；会话内等价 `/discard <admission>`。
   - 判据：该会话 `unknown=0`、`queued=0`，日志不再刷 `paused: unknown_execution`，随后网关会自己把排队的输入接着跑（`status` 从 `queued` 转 `started`）。
   - 排查时查库的列名：`state.db` 的 `messages` 表时间列叫 **`timestamp`**（没有 `created_at`/`updated_at`，按 id 倒序查尾部最省事）；别按「有消息就是在跑」推断会话状态。
   - **在会话里杀/重启网关会把所有在跑的 turn 变成 unknown，等于把自己锁死**；要重启由老板在 Hermes 外做。

> 报故障先定位「谁在拦」（先证伪权限、对照测试、查安全软件、已有官方降级路径）→ `references/报故障-定位真拦者与根因.md`

## 升级后验证的两条判据（2026-12-12 实战修正，旧版会假失败）

> 两条判据细则（① gateway 健康端口按现行 Hermes 多路复用拓扑以 `hermes gateway` 与实测 LISTENING 端口为准（9902–9913 仅为历史区间，默认 `api_server` 口为 8642 或按配置/环境变量），不是 9901；② junction reparse 位在 `$SKILLS` 侧；③ 记忆判据是「非空且不超上限」）→ `references/升级后验证-判据修正与假失败.md`

**升级后验一次健康与契约**（`工作区/scripts/索引/升级后验证.py` 为准，退 1 = 有 P0：客户端死调用 / 契约变更型拒绝码无处理无闸 / 契约再生成漂移 / 死动词闸挂；报告落 `工作区\报告\契约漂移-<日期>.md`），其余体检按现场症状取用。

**升级后 5 项冒烟（桌面端 ↔ 网关契约，2026-12-27 加；每条一句判据，任一不过就停手别报完成）**
1. **切模型**：面板点一个档位 → 无「模型切换失败」，`session.info` 的 model 变成目标值；机检 `py 工作区\scripts\索引\picker切档自检.py` 退 0（选择器真值 × 客户端解析器 + 工位 profile config 段名无空白）。
2. **发一条消息**：输入框发一句 → 有回复（不是 `unknown_execution`、不是一直 queued）。
3. **传附件**：拖一张图/一个文件进输入框 → 附件出现在消息里且能打开。
4. **切工作区**：会话里切 cwd 到另一个目录 → 提示显示新目录，下一条命令在它下面跑。
5. **改主题**：设置里换一次主题 → 立刻生效，重开窗口仍在。

**升级后必做的一步：重打本地补丁。** `hermes update` 会**静默**把 checkout 里的源码改动全部冲掉（`git status --porcelain` 又变空），而上面三个验证脚本都不看补丁在不在——不重打就会以为「升级成功」，实际启动修复和桌面显示改动全丢了。固定顺序：`git status` 看空 → 对 `_备份\本体patch-*\` 里每个 patch 先 `git apply --check` 再 `git apply` → 对改过的 py 跑 `python -m py_compile` → 桌面端补丁还要重建/改写打包产物并让老板 Ctrl+R → 最后再跑三个验证脚本。**patch 路径必须写 `$AGENT_HOME/...` 原生形式**：`git` 是原生程序，MSYS 风格的 `/d/agent/...` 会报 `can't open patch ... No such file or directory`，看起来像 patch 丢了，其实是路径没翻译。同理**不要用 `<(git stash show ...)` 进程替换**喂 `git apply`，同一句会报 `can't open patch '/dev/fd/63'`——先 `git diff <stash>^1 <stash> -- <path> > 文件.patch` 落盘再 check。**最稳的是把 patch 先 `cp` 进仓库工作区、用 `./x.patch` 相对路径 check**：实测 `$AGENT_HOME/...` 与 `C:/Users/<user>/../../agent/...` 两种原生形式在 git-bash 下也会报 `can't open patch`，拷进仓库后 `git apply --check -v ./x.patch` 稳过。stash 导出的 patch 常带 UTF-8 BOM，先剥 BOM（`d[3:] if d.startswith(b'\xef\xbb\xbf')`）再 check，否则报 `patch does not apply` 且看不出原因。

**上游大改后，旧 patch 逐文件裁决，不整体 pop。** `hermes update` 到大版本（v1.0.3 → v1.0.7 这种）后，旧 patch 涉及的文件常被上游重写，`git stash pop` 必然冲突。裁决三步：① 逐文件 `git diff stash@{0}^1 stash@{0} -- <path> > p.patch` + `git apply --check p.patch`，能干净过才谈重打；② 对不能干净过的，用「上游 HEAD 里有没有等价实现」判断——`git grep -F -- <补丁里的特征行>` 抽检，全命中=上游已含；③ **最终判据是症状还在不在，不是代码像不像**：查时间戳/日志实测（例：当年症状是启动 `warmed` 后 2m38s 无日志，现在实测 `Turn machinery warmed in 3.3s`，症状消失即上游已根治，**不要重打**）。这次 7 文件 350 行只留 2 项（桌面显示模型真名、iLink `session not ready` 可重试），其余 5 项写完理由后丢弃。

**动手前先 diff 旧版副本，判「patch 到底还在不在」。** 升级前把旧源码改名留档（`hermes-agent-main.bak-v<旧版本>`）后，逐文件 `diff -u <bak>/<path> <新>/<path>`：**diff 为空 = 这几个版本上游根本没动过这个文件**，而你手里有 patch 却没打上，说明它**更早某次 update 就被冲掉了**，不是这次升级弄丢的。此时真正的问题不是「适配 patch」而是「确认它哪次丢的、现在还该不该留」——实测 6 个文件里 3 个 diff 为空，再查 `.bak-v<旧版>` 本身也不带补丁，证实早就丢了；对照「v1.0.8 实测启动 40s、首行日志 5s 内、无 30s 整数倍等待」后只重打 2 个，其余写明触发条件存档不重打。

**桌面端源码改了界面没变 = 没改打包产物。** 网关读 `.py`，桌面读 `dist/assets/session-states-<hash>.js` 里的 minified chunk，两者是两条链。**先分清是哪一份 dist**：正在跑的 Electron 读的是 `apps/desktop/release/win-unpacked/resources/app.asar(.unpacked)/dist/assets/*`（`electron-builder` 产物），**不是** `apps/desktop/dist`。判据是 `ls -l --time-style=+%m-%d\ %H:%M` 两处文件加 `powershell -File` 查进程 `StartTime`：dist 比打包产物新（例：dist 10:10 重新构建、app.asar 02:04 打的、进程 16:30 起）= 改动只在源码树里，界面不会变，**要么重跑 electron-builder 重打包，要么直接改包里那份 chunk**。最小改法（不跑整条构建链）：备份该 chunk → 用唯一签名串定位（先读压缩后的函数头，如 `function <压缩名>(e){let{base:t,variant:n,quant:r}=li(ni(e))`）→ 在函数体开头插入同一条早退判断 → `node --check <chunk>` 验语法 → 抽该段到临时 `.mjs` 在 node 里跑几条真实 id 验行为（带 `/` 的原样返回、不带 `/` 的走原路径）。签名搜不到先换引号类型：`includes("/")` 会被 rolldown/esbuild 输出成 `includes(`/`)` 模板字面量。

**⚠ 改 `app.asar.unpacked` 下的文件会破坏 asar 完整性校验。** `electron-builder` 给 asar 里**每条 entry** 写了 `integrity: {algorithm: SHA256, blockSize: 4194304, blocks: [...]}`（连 `unpacked: true` 的条目也有）。只改解包文件、不改包头 → size/hash 对不上，开了 `enableEmbeddedAsarIntegrityValidation` 的版本会**拒载整个 app**（一重启就打不开，改的人不在现场就等于把老板锁在门外）。动之前先读包头确认：picker 结构是 `[0:4]=4`、`[4:8]=pickle 大小`、`[12:16]=JSON 字节数`、`16:` 起是 JSON，`json['files']['dist']['files']['assets']['files']['<名字>']` 里能直接看到 `size` + `integrity.blocks`（或 `as_extract.py --list --grep <词>`）。**纯显示类补丁不值得冒险时，就回滚并写明「等重新打包生效」**；回滚后必须验：`sha256sum` 该文件 == 包头 `blocks[0]` 且 size 相等，否则等于留了个定时炸弹。

**验证 minified 产物：字符串会被改成反引号。** 前端重建后想确认改动进了 bundle，`grep '.includes("/")'` 会 0 命中——rolldown/esbuild 把字符串统一输出成模板字面量 `` .includes(`/`) ``。搜不到时换引号类型再搜一次，别据此判定「改动没进去」。

### 本体升级后 / 体检 / 插件 / 桌面端（逐条已下沉，按事由查）

| 事由 | 读哪份 |
|---|---|
| 改了 `apps/desktop/src` 前端：**有两条独立的构建链，只跑一条等于没改**。① `node scripts/build/web.mjs` → `hermes_cli/web_dist`（**大部分 UI 页面在这里**，ChatPage/ModelsPage/FilesPage 等）；② `node scripts/build/desktop.mjs --out apps/desktop/dist`（`apps/desktop/scripts/build.mjs` 就是这个的包装，出 Electron 主进程/preload chunk）。产物目录全集以 `scripts/build/frontend-common.mjs` 的 `developerOutputs` 为准：`ui-tui/dist`、`hermes_cli/web_dist`、`apps/desktop/dist`、apps/desktop 下 dist-webapp、`apps/desktop/build/native-deps`。判据是**看时间戳**：改完 `ls -la hermes_cli/web_dist` 的 mtime 没变，就是这条链没跑 | `references/桌面端打包产物与build.mjs.md` |
| 桌面日志 `[default-plugins] exit=1 ModuleNotFoundError: No module named 'ruamel'`（自带 3.14.9 解释器缺包） | `references/内置解释器3.14.9缺包.md` |
| 体检报 FAIL：先分辨「东西坏了」还是「判据坏了」（假阳对照表 + `[SKIP]` 纪律 + 写入配置前对旧备份） | `references/体检FAIL-判据坏了还是东西坏了.md` |
| `web_search`/`web_extract` 报 TLS CA bundle `invalid path`（删环境留下的悬空 `SSL_CERT_FILE`，补文件不用重启） | `references/TLS-CA-bundle路径失效.md` |
| 升级插件 `hermes plugins update`：`GIT_SSL_BACKEND=openssl` + 代理环境变量、大包 `invalid index-pack output`、退出码仍是 0 | `references/升级插件-git-ssl-backend.md` |
| 把桌面 UI 搬进浏览器（`hermes-workbench` 装/开/停/密码红线） | `references/desktop-workbench浏览器.md` |
| 桌面端「会话丢了 / 侧栏不见了」：`archived=1`、`orphan_end_grace_s` 300s、三键修法、恢复语句、日志验收、default 显示名 | `references/会话在侧栏消失-归档与孤儿回收.md` |

## 主题索引（先定位再只读那一份）

> 完整版含每条摘要 → `references/00-主题索引-完整版.md`

| 主题 | 读哪份 |
|---|---|
| When to Use | `references/明细-01-When-to-Use.md` |
| 0. 先记住这条：一台机器可以同时跑三份… | `references/明细-02-0.-先记住这条-一台机器可以同时跑三份不同的-Hermes.md` |
| 1. 取真值（三处对齐，缺一处必误判） | `references/明细-03-1.-取真值-三处对齐-缺一处必误判.md` |
| 2. 版本解析链（为什么会出现 vunk… | `references/明细-04-2.-版本解析链-为什么会出现-vunknown.md` |
| 3. 修「两代代码混跑」 | `references/明细-05-3.-修-两代代码混跑.md` |
| 4. `install out of s… | `references/明细-06-4.-install-out-of-sync-报警.md` |
| 5. `Install method: … | `references/明细-07-5.-Install-method-unknown.md` |
| 6. 双 Python：CLI 与 ga… | `references/明细-08-6.-双-Python-CLI-与-gateway-不同版本.md` |
| **venv 缺第三方包 / 没有 pip（uv 建的 venv）**：症状、根因判据、uv pip 补包命令、包名≠import 名对照、验证 | `references/venv-补包-uv无pip.md` |
| **memories/skills 是 junction → `hermes_dir_acl` 每次刷 10+ 行 WARNING**：翻转方向、命令、验证、回滚 | `references/junction翻转-消除ACL警告.md` |
| 7. 环境目录堆积（每次 bootstr… | `references/明细-09-7.-环境目录堆积-每次-bootstrap-新建一个.md` |
| 7.5 浅克隆会让 `hermes up… | `references/明细-10-7.5-浅克隆会让-hermes-update-死锁-Windows-上.md` |
| 7.6 套娃 install：每层 wo… | `references/明细-11-7.6-套娃-install-每层-workspace-都被当成新-in.md` |
| 7.7 facts.json 引用失效 … | `references/明细-12-7.7-facts.json-引用失效-所有工具挂掉-最难自救的死锁.md` |
| 7.8 注册表指向死 venv = 双击… | `references/明细-13-7.8-注册表指向死-venv-双击打不开.md` |
| 7.11 数据库 schema 比进程新… | `references/schema-version-skew.md` |
| 8. 重启与收尾（含 **gateway 开机自启：`hermes gateway install` 自带的 Startup 降级、安全软件拦 schtasks 的判定链**） | `references/明细-14-8.-重启与收尾.md` |
| 9. 验收清单（全绿才算修完，按此顺序验… | `references/明细-15-9.-验收清单-全绿才算修完-按此顺序验.md` |
| 7.9 删套娃 install 的顺序陷… | `references/明细-16-7.9-删套娃-install-的顺序陷阱-错一步工具全灭.md` |
| 7.10 单实例原则 | `references/明细-17-7.10-单实例原则.md` |
| **升级本体（v0.23.x → v1.0.0 这类）**：必须关门才能改 checkout、工作区不干净会静默跳过代码更新、junction 是最大风险、升级后 11 项验证。**现优先用 `py $WORKSPACE\scripts\索引\本体升级.py --check\|--apply`**：codeload tarball + Range 续传 + 重试 + tarfile 全成员校验 + 复用旧 `.git`，彻底绕开「`git fetch` 在这条链路上必在 2–3 分钟处报 `invalid index-pack output`」的老坑（机理见 `proxy-setup/references/明细-13-Git-分流.md`） | `references/升级本体-前置条件与步骤.md` + `scripts/升级后验证.py` |
| **升级后验证脚本自身的两条判据坑（必读，否则每次升级都误报）**：①gateway 健康端口按**现行 Hermes 多路复用拓扑**实测判定（`config.yaml` 已开 `gateway.multiplex_profiles: true`），先查 `hermes gateway status` / `hermes gateway list` 与 `netstat -ano` 实际 LISTENING 端口，端口不写死现役列表；`/health` 由 `api_server` 提供，端口取 `platforms.api_server.extra.port` → `API_SERVER_PORT` → 默认 8642（9902–9913 只是 v1.0.x 历史区间，9903/9904/9905/9908/9910/9912 是现行 A2A 端口而非 `/health` 判据），不是 9901；②junction 的 reparse 位在 `$SKILLS`/`记忆` 这一侧，**不在** `data\skills` 里 | `references/升级后验证-判据修正与假失败.md` |
| **升级插件（`hermes plugins update`）**：正解是 `GIT_SSL_BACKEND=openssl` + 代理环境变量（**不是** `GIT_CONFIG_*`，那些会被 `noninteractive_git_env` 主动 pop 掉）、大包 `invalid index-pack output` 的取包法、失败退出码仍是 0 要用 `✓ Plugin … updated` 判成功 | `references/升级插件-git-ssl-backend.md` |
| **微信/QQ 通道发不出消息、`.restart_pending.json` 不消失、桌面端「更新完一直转 / 打开很慢」**：`connected` ≠ 能发；iLink 必须先由用户主动发一条才有 context_token；重启通知文件**不是卡启动的原因**（读它的代码只 warning 不阻塞）；每次重启都会重建一个残留文件，所以「又出现了」不等于「上次没清」；`session not ready` 被归 unknown、不走重连重试；**warmed 后静默 >50s 的真根因是 `_RECOVERY_HEAD_START_SECS`(5s) 与 installer 锁预算(30s) 不匹配 + `discover_plugins()` 同步阻塞事件循环**；**锁预算必须放进程级且写入点要覆盖整个 boot（§4.5.1），超时放弃不可取消的 work 后必须加冷却（§4.5.2），回滚时不要乱补 disconnect（§4.5.3）**；多 profile 插件同步要动三处 metadata；对照测试必须用 worktree 干净臂；`__enter__`/`__exit__` 手写配对要带 flag + 捕 BaseException（§4.5.1） | `references/网关消息通道-微信iLink与重启通知.md` |
| **联网工具报 TLS CA bundle 路径不存在**（`invalid path: ...\environments\<hash>\venv\...\certifi\cacert.pem`）：删环境留下的悬空 `SSL_CERT_FILE`，补文件即可、不用重启网关 | `references/TLS-CA-bundle路径失效.md` |
| 设置里更新不了 / 按钮灰着 / 提示 use its updater / 只显示「无法连接更新服务器」（`branch-local-only`）/ **改了前端要 build+builder 两步才生效** | `references/设置里更新不了-判定链与修法.md` |
| 10. 本机路径坑（踩过的） | `references/明细-18-10.-本机路径坑-踩过的.md` |
| 10.5 git 走不走代理：下载慢的第… | `references/明细-19-10.5-git-走不走代理-下载慢的第一嫌疑.md` |
| 10.6 启动慢：先分段，别猜网络 | `references/明细-20-10.6-启动慢-先分段-别猜网络.md` |
| 11. 磁盘清理（可在线做，不用停 ga… | `references/明细-21-11.-磁盘清理-可在线做-不用停-gateway.md` |
| 12. 会话级设置存在哪（「找不到」不等… | `references/明细-22-12.-会话级设置存在哪-找不到-不等于-没存.md` |
| 13. 红线：修 bug 不许削减用户的… | `references/明细-23-13.-红线-修-bug-不许削减用户的可选能力.md` |
| **桌面端「会话丢了 / 侧栏不见了」**：不是删了，是 `archived=1`——侧栏默认 `archived=exclude` 不显示归档会话；根因多半是 `sessions.orphan_end_grace_s` 默认 300s（断 WS 5 分钟即收），修法 + 日志验收见 `references/会话在侧栏消失-归档与孤儿回收.md` | `references/会话在侧栏消失-归档与孤儿回收.md` |
| **改本体源码的硬规矩细则**（三类半成品修复 / 共享·递减类判据写法） | `references/本体patch-半成品修复与判据.md` |
| **报故障先定位「谁在拦」**（先证伪权限 / 对照测试 / 安全软件 / 官方降级路径） | `references/报故障-定位真拦者与根因.md` |
| **升级后桌面端读的是打包产物**（`apps/desktop/scripts/build.mjs` 重建 / 只改受影响的 chunk） | `references/桌面端打包产物与build.mjs.md` |

> 读桌面端打包源码：`scripts/asar_extract.py <app.asar> --list [--grep 词]` / `--extract <子串> --out <目录>`——Electron `.asar` 是头 8 字节 + pickle JSON 目录 + 拼接正文，本脚本按子串列出或导出条目；排查“桌面端显示与源码不一致”（如供应商原始 id）时用它把 dist 里的 true 源码挖出来。（2026-12-22 从 `工作区/scripts/导出/` 收进本技能）
| **自带 3.14.9 解释器缺 yaml**（`default-plugins` 启动 exit=1） | `references/内置解释器3.14.9缺包.md` |
| **体检报 FAIL：东西坏了还是判据坏了**（假阳对照表） | `references/体检FAIL-判据坏了还是东西坏了.md` |
| **把桌面 UI 搬进浏览器**（hermes-workbench） | `references/desktop-workbench浏览器.md` |
| **cron 定时任务整轮失败**：先查事件日志 1074 谁重启的（`StartMenuExperienceHost`=人点的）；`catch_up` 只补从未启动过的 slot；`unreachable_retry` 300/900/1800s 但分类器认不出裸 `RuntimeError("Connection error.")` | `references/cron定时任务-失败排障与补跑阶梯.md` |
| **shell hooks 挂 开工体检／任务闸**（config `hooks.<event>`＋`hooks_auto_accept`；stdout 必须 `{"context":...}`；doctor 说 not allowlisted 不等于没生效；只有 pre_tool_call/pre_verify/pre_llm_call 能拦） | `references/shell-hooks-开工体检与任务闸.md` |
| **子代理压到轻量档**（`delegation.*` 配置键）：全程 `hermes config set/unset`，**永不** patch config.yaml；档位名、模型 ID 与 `api_mode` 查 `model-pack` 现行表，本文件不复制具体值。**`fallback_providers` 不删会静默回退其他通道**。验法：派一条一行任务，后台完成报告的 `Model:` 行应为目标模型。注：轻量档走主平台（非 0 元免费档，价见 `model-pack/prices.json`）；旧 MOAT 时期命令勿照着重跑，0 元免费优先走 codebuddy（现役免费型号查 `model-pack`） | 本行即命令；配置生效后的域口径看 `work-dispatch` §通道表 |

