# 网关消息通道：微信 iLink 与 `.restart_pending.json`

> 触发：微信/QQ 通道没收到消息、启动通知发不出去、`gateway_state.json` 里 `platforms.weixin.state` 显示 connected 但实际收不到、或 `data/.restart_pending.json` 一直不消失。

## 1. 先分清「连接」与「能发」——这是两个东西

`gateway_state.json` 里的 `platforms.weixin.state: "connected"` **只说明长轮询（getupdates）连上了**，不代表能主动下发。iLink 的下发能力是绑定在**会话上下文**上的，两者可以同时成立：连上了，但发不出去。

判据：看 `gateway.log` 里有没有这两行连在一起出现：

```
[Weixin] session expired for <peer>; retrying without context_token
[Weixin] send failed to=<peer>: iLink sendmessage session not ready: ret=-2 errcode=None errmsg=prepare failed
```

`ret=-2` + `prepare failed` + `the user must send the bot a message first (or re-pair)` = **不是 bug，是平台机制**。

## 2. 根因：iLink 必须先由用户主动发一条消息

iLink Bot API 的下发要求回显该 peer 的 `context_token`，而 `context_token` **只能从用户发来的 inbound 消息里拿到**。所以：

- 用户从没给 bot 发过话 → 服务端没有可用会话 → 任何主动推送（启动通知、cron 推送）都失败。
- 用户长期没互动、token 过期 → 同样失败。

插件本身已经做了降级（`adapter.py` 的 `_send_text_chunk`：遇到 `-14` 或 `-2 prepare failed` 会**去掉 context_token 重发一次**，iLink 接受无 token 的退化发送）。**当无 token 那次也被拒**，说明服务端确实认为会话不存在——只能靠用户打开微信发一句话。

**处理**：让老板在微信里给 bot 任意发一句话，然后立即验证：

```bash
hermes send --list                      # 先确认目标在列表里
hermes send -t weixin -q "通道自检"      # 退出码 0 + 微信收到 = 通道活了
```

`hermes send` 成功时**静默退出、exit 0**，不打印任何东西；要证据就 `--json`。

## 3. `.restart_pending.json` 是什么、什么时候可以清

网关重启前写一个「待补发的重启通知」到 `data/.restart_pending.json`：

```json
{"requested_at": <epoch>, "via_service": true, "detached": false, "delivered_targets": []}
```

`delivered_targets: []` = 一个都没送达。如果消息通道不通（见 §2），这个文件会**一直留着**，而且下次重启还会再试、再失败。

**处理**：确认通道已通（§2 的 `hermes send` 成功）之后，把旧文件改名留档而不是删除——`mv data/.restart_pending.json data/.restart_pending.json.stale-<日期>`。留着是为了下次重启时对比：如果新文件又被写出来且 `delivered_targets` 仍为空，说明通道问题没真解决。

**不要**：直接删掉当没事。它是通道健康的唯一持久证据。

**也不要**：把它当「卡启动」的根因去关 `gateway_restart_notification`。关掉只是不再发这条通知，那 30 秒量级的启动静默（§4.1）照旧存在，反而丢掉下次排查用的证据。

### 3.1 微信这类 `session not ready` 被归为 unknown，不会自动重试

网关的「只等重连才重试」判据 `gateway/delivery_ledger.py::is_reconnect_only()` 只认两个精确字符串：`send_path_degraded`、`relay routing metadata unavailable`。微信的 `iLink sendmessage session not ready: ret=-2 … prepare failed` **不在其中**，`classify_send_error()` 也归到 `unknown`（它的 `transient` 只匹配 connecterror/network/broken pipe 这类）。

后果（不影响启动，只影响重试策略）：这条重启通知和 `.restart_pending.json` **没有定时重试、也不会随平台重连补发**，只留残留文件。所以看到残留是**预期行为**，不是新 bug。

**因此每次重启都会重建一个 `.restart_pending.json` 并留下来**——重复出现别当成「同一个文件一直没清」，去看 §4 的时序证据。

## 4. 桌面端「更新完一直转」的排查顺序（先读日志定因，别急着杀进程）

**`data/.restart_pending.json` 残留不等于卡启动。** 它是「补发上线通知」的记录：读它的 `run_notifications.py::_replay_pending_planned_restart_notification` 发不出去只打一条 warning 并保留文件；写它的 `gateway/restart_notice.py` 注释写明 *never blocks the restart*。Windows 上 `gateway_windows.restart()` 在 stop 之后、start 之前写它，所以**每个经它重启的进程都会留下这个文件**，微信通道长期发不出（§2）就永远清不掉。看到它别直接当根因。

桌面端每 ~70s 超时重试、`gateway.log` 停在 `Turn machinery warmed` —— 这两条**都不是「卡住」的证据**，读法见下。顺序：

1. `cat data/gateway_state.json`（默认 profile；其他 profile 在 `data/profiles/<名>/gateway_state.json`）看 `gateway_state` / `restart_requested` / `pid` / `updated_at`。**`updated_at` 在走、`gateway_state: running` 就是活的**，桌面端的重试只是它自己的等待，别打断。
2. 拉 `gateway.log` 的时间线，认三个锚点：`Starting Hermes Gateway` → `Turn machinery warmed` → `Gateway running with N platform(s)` + `Press Ctrl+C to stop`。**只有第三段出现才算 ready**；桌面端的 `[backend] Hermes gateway is ready` 是它侧面的确认。
3. `warmed` 之后**紧跟** `Previous gateway life (pid=… ) exited UNCLEANLY (… a process kill issued by the agent or one of its descendants)` 且时间对得上 → 那个进程是被外部 taskkill 掉的（更新/修复脚本、或上一步手杀的），不是它自己死锁。
4. ready 之后仍无响应才动进程：先 `hermes gateway restart`，别直接 taskkill。
5. 再按 §2 验一遍**能不能真发消息**——别把 connected 当能发。

### 4.1 ready 之后、`Press Ctrl+C` 之前有一段天然静默，判据靠时长

`_start_finish_wiring` 里 `await asyncio.sleep(1.0)` + 每次 adapter 发送的 `_startup_restore_drain_timeout_secs`（默认 30s）+ warmup 上限（默认 20s）都在这一段，正常时**什么日志都不打**，几十秒静默不说明问题。只有这两条能定性：

- 静默超过「drain timeout + warmup timeout + 秒级开销」（默认 ≈50s）→ 背后确实有东西在等；
- 出现 `Boot-path sends still running after Ns` / `Startup-restore gate released after Ns` → 某个发送或 resume 超时，进后台继续。

### 4.2 桌面端超时与 70s 间隔从哪看

`data/logs/gui.log`（`session relay: gateway unavailable for … gateway_starting:deadline` / `gateway reachable`）和 `data/logs/desktop.log`（`Gateway starting (deadline)`、`[backend] Hermes gateway is ready`、`renderer.gateway.connect +Nms`）。`gateway_starting:deadline` 是**等待方**超时，不是网关故障——对照 gateway.log 的锚点再下结论。

### 4.3 报故障前先定「谁杀的」

两个进程（最近两次启动）混在一个日志里时，`warmed` 与 `UNCLEANLY` 的时间差能直接说明「上一个进程是被外部终结的」。修复动作用**版本号 + 时间戳**定位，不要只说「PID xxx 一直停在 starting」——PID 会被回收，也会被后来的修复动作换掉，说错了整段排查就白做。

### 4.4 时序证据的取法：日志行时间戳 + 启动清单文件

判定「谁先谁后」只用两个来源，别用 PID 或 `gateway_state.json` 的 `restart_requested` 当证据（前者会被回收，后者是当下状态不是历史）：

- **每行日志自己的时间戳**：`gateway.log` 每行前缀是精确到毫秒的真实时间，`warmed` 与下一条日志的差就是要报的静默时长。逐行比对，不要用「我印象里它停在这儿」。
- **`data/gateway-starts.log`**：一行一个 epoch 浮点数，按追加顺序＝启动次数。`python -c "import datetime;[print(datetime.datetime.fromtimestamp(float(x))) for x in open('data/gateway-starts.log')]"` 换算成时刻，就能数出「本次更新一共起了几次进程」——次数比时间更能说明「是不是被反复重启拖了很久」。

**报告要给的三个数**：①每次启动的时刻 ②warmed → 下一条日志的静默秒数 ③默认预算（drain 30s + warmup 20s = 50s）——静默**超过 50s** 才算「背后确实在等」，50s 以内是正常的无日志段（§4.1）。把实测值和预算并排写，结论才立得住。

## 4.5 真根因：`_RECOVERY_HEAD_START_SECS` 与 installer 锁预算不一致

> 定位顺序是 §4 的四步，这一节是四步走到「静默超 50s」之后要读的那一层。

**症状**：`gateway.log` 里 `Turn machinery warmed` 之后，**到下一行日志之间静默 2 分钟以上**，随后出现 `Plugin install for this profile's platforms continues beside the start`，再被 `exited UNCLEANLY`。桌面端日志是 `backend.error +71039ms`（**71 秒**，不是 135 秒），超时后重启并杀掉旧进程。

**根因**（`gateway/run_platform_reconcile.py`）：

```python
recovery = _recover_beside_start()          # 开线程跑
await asyncio.wait({recovery}, timeout=_RECOVERY_HEAD_START_SECS)   # 原来 5.0 秒
```

外层等 5 秒就放弃，但线程内部进 `gateway_start_lock_budget()` 后在 `installer_lock` 上等 **30 秒**（`_GATEWAY_START_LOCK_WAIT`）。两者不匹配 → 主流程已放弃、线程还在等、**整个进程一条日志不打**。

**关键读法**：那行 `Plugin install ... continues beside the start` 出现在 `Starting Hermes Gateway` **之前**（`run_bootstrap.py:1025`），所以它属于**同一个进程**，不是新进程——它只是终于从 5 秒等待里出来了。

**叠加因素**：
- `run_adapters.py` 的 `discover_plugins()` 是同步函数却在协程里裸调 → 阻塞事件循环（心跳/日志全停，这就是「零日志」而不是「慢日志」）
- `_start_secondary_profiles_parallel` 的 per-profile 串行循环**无外层超时**，且 `_renew_systemd_boot_during_prep` 每步主动延长 systemd 期限（等于关掉看门狗）
- **`gateway_start_lock_budget()` 的 30s 预算存在 ContextVar 里，而 ContextVar 是线程局部的** → 主线程设的预算对每个 `to_thread` 工作线程不可见，11 个 profile 各拿一份新的 30s（实测：主线程 `set()` 后新线程读到 `None`）
- `config_loader.py` 加载 YAML 时**顺手同步调 `discover_plugins()`**，这发生在首行日志之前 → 首行日志前零日志的真凶

**修法**（本地 patch 存 `_备份/本体patch-<日期>/`）：
1. **锁预算改进程级**（模块变量 + `threading.Lock`），不能放 ContextVar；`startup_lock_wait()` 优先读进程级 deadline（没有时才回落 ContextVar）。**判据**：4 个线程隔 1 秒依次问，应 `30.0→29.0→28.0→27.0` 同步递减；改前每次都 30.0。**注意**：单次快照看起来都是 30.0 并不代表没共享——要看递减。
2. `recover_plugins_for_start` **默认不等待**（加 `block_until_recovered` 参数，只有 `config is None` 才等）——它跑在 `Starting Hermes Gateway` 之前，任何等待都是零日志静默。配套：调用方 bootstrap 侧要保留 `if _recovered and config is None:` 这个条件——调用方自己传了 config 时重读会覆盖掉它自己的判定。
3. **整个 boot 外层套一次 `gateway_start_lock_budget()`**（不只是包 recovery 那一次调用）——详见 §4.5.1，这是“预算只对设定它的 with 有效”的直接后果。
4. bootstrap 里在 `load_gateway_config_for_runner()` 之前先 `start_background_plugin_discovery()`（官方为此设计的入口），让配置加载内部的同步 discover 变成 join 而非执行。前置条件：`safe_worker_enabled()` 为 False（否则它直接返回，退化为原行为）。
4. `discover_plugins()` → `await asyncio.to_thread(discover_plugins)`（`to_thread` 会复制 contextvar，profile scope 仍生效；已实测）。
5. per-profile 准备包 **`asyncio.timeout(300)`**（不是 `wait_for`，见下），超时入 `transient_failed` 交 reconcile watcher；**watcher 重试路径 `_start_one_profile_adapters` 也要套同一超时**，否则 watcher 自己被卡死还持着 `_reconcile_lock`；**再加 90s 冷却**（§4.5.2），否则重试会去抢那个超时后仍在跑的后台任务手里的锁。`wait_for`/`asyncio.timeout` 超时抛 `CancelledError`（BaseException），会被 `_prepare_one_profile_adapters` 自己的 `except BaseException: batch.rollback()` 捕获回滚——**资源不泄漏，已实测**。
6. `Gateway running` 前四处无超时 await（room worker / heartbeat / hooks / **`build_channel_directory`**）各包 `_wait_bounded_or_release`（不取消语义）。注意 `_wait_bounded_or_release` 原实现只给 `pending` 加回调，**`done` 里的异常会静默丢弃**——用 `ensure_future` 包后必须给 `done` 分支补上 report。

**`asyncio.timeout` 与 `asyncio.wait_for` 读同一个时钟**（这条纠正过一个流行误判）：3.13 的 `wait_for` 内部就是 `async with timeouts.timeout(timeout)`，两者都读 `loop.time()`。所以「测试用假时钟，`wait_for` 看不到、`asyncio.timeout` 看得到」是**错的**——用 `python -c "import asyncio,inspect;print(inspect.getsource(asyncio.wait_for))"` 一眼可证。

真凶不在时钟，在**超时值本身**：把一个用假时钟模拟「105 秒准备」的测试卡在 60s 上限，假时钟推进再快也还是会被判定超时。实测症状 `test_slow_multi_platform_single_profile_prep_renews_systemd_boot_deadline` 报 `assert 0 == 3` + `Preparing profile 'solo' took longer than 60s`，**把 60 提到 300 就好了**。

那还要不要 `asyncio.timeout`？要，理由是别的：它能被嵌套且保留区分得开的取消原因。**别再用「时钟不同」当理由**——写错理由比不写更害人，下一轮有人照它去改会白改。

**超时值要是 backstop，不是预算**：300s 起。正常慢启动靠 `_renew_systemd_boot_during_prep` 逐步续期；设 60s 会误杀合法的多平台首连（3 平台 × 35s = 105s）。开放 `HERMES_SECONDARY_PREP_TIMEOUT` 环境变量覆盖（`<=0` 关闭）。

**改完要自查两条自己引入的新坑**（都真实踩过）：

- **`_wait_bounded_or_release` 只处理 `pending` 的失败**。它 `asyncio.wait` 之后只给超时那一支挂 `late` 回调；`done` 里的 task 若抛异常会**被静默吞掉**——而这正是原代码 `await` 直调时能看到的东西。把 `await foo()` 改成 `ensure_future(foo())` + 这个 helper 时，必须补 `else: report = self._late_failure_callback(...); for t in done: report(t)`，否则等于把异常丢掉换来了超时。
- **`asyncio.to_thread` 会复制 contextvar，但不会复制 `threading.local()`**。搬同步函数进线程前先确认它要的 scope 是 contextvar 实现的（本项目 `_profile_runtime_scope` → `bind_state` 是），否则 profile scope 会丢。

### 4.5.1 进程级预算只在「设定它的那个 `with` 还活着」时有效（修一半等于没修）

把锁预算从 ContextVar 改成了进程级模块变量——**这一步只对了一半**。预算的写入点是 `gateway_start_lock_budget()` 这个 contextmanager，**退出时就清空**。而 secondary profile 的 `recover_left_core_in` 跑在 `run_adapters.py`（boot 的后面），根本不在那个 `with` 里，于是**每个 profile 又各自回到「全新 30 秒」**——原始症状原封不动。

**正确写法**：在 boot 最外层（`run_bootstrap._start_gateway_runtime` 的 `try:` 之前）进一次预算，整个启动期间不退出：

```python
_boot_lock_budget = gateway_start_lock_budget()
_boot_lock_budget.__enter__()
try:
    ...  # 整个启动
except ...:
    ...
finally:
    _boot_lock_budget.__exit__(None, None, None)   # 包在 try/except 里，别遮住启动自己的退出码
```

**验证判据**（必须真测，不能看代码说“应该共享”）：主线程进预算后 `sleep(2.0)`，再问 `startup_lock_wait(gateway_start=True)`——减少的量必须**等于**实际经过的时间（减 2.00s）。**判据要写呈「递减量 == 经过时间」，不能写「看起来小于 30」**：两者差别很大，前者才证明共享同一截止时刻。

```python
t0 = time.monotonic(); first = startup_lock_wait(gateway_start=True)
time.sleep(2.0); after = startup_lock_wait(gateway_start=True)
got = []  # 同一时刻从子线程问
threading.Thread(target=lambda: got.append(startup_lock_wait(gateway_start=True))).start()
assert abs((first - after) - (time.monotonic() - t0)) < 0.3   # 递减量 == 经过时间
assert abs(after - got[0]) < 0.05                              # 主子线程读数一致
```

**两个写错的判据（都真实踩过，别再写）**：①「11 个线程各问一次，总和应 < 60」——错，每个读到的是**剩余量**，同一时刻都接近 30，总和自然 330；②「最后一个读到的应 < 29」但自己只 sleep 了 0.05s×11——错，总耗时不到 0.6s，读到 29.5 本来就是正常的。**判据要和被测的量对得上**，否则你会去「修」一个本来正确的东西。

退出后要回到 30.0（无残留）。

**`__enter__`/`__exit__` 手写配对的三个安全点**（少一个就会在启动失败时永久抬高后续所有调用）：

```python
b = gateway_start_lock_budget()
entered = False
came_in = False
try:
    b.__enter__(); came_in = True; entered = True   # ① 不要放在 try 之前，否则 __enter__ 抛异常就永远进不了 finally
    ...
except BaseException:                               # ② 捕 BaseException 不是 Exception：SystemExit(75) 是启动的常规退出码
    raise
finally:
    if came_in and entered:                         # ③ 用 flag 而不是靠「反正有 finally」
        try: b.__exit__(None, None, None)
        except Exception: logger.debug(...)         # 不让清理异常盖掉启动自己的退出码
```

**同类错法**：只包住 `recover_left_core_at_gateway_start` 那一次调用（原来就只包了那里）——那只能保证 launch home 不超时，管不到 11 个工位。

### 4.5.2 超时后需要冷却，否则重试去抢同一个锁

`asyncio.timeout` 取消的是**外层 await**，`to_thread` 里的活**照跑不误**（`to_thread` 不可取消）。所以超时瞬间，那个 `recover_left_core_in` 很可能还挂在 installer 锁上；而 reconcile watcher 每 30s 就重试一次 → **重试去抢同一把锁，再烧一遍预算**，等于把「卡 300 秒一次」换成「每 30 秒卡一次」。

**修法**：给超时的 profile 记一个冷却（90s，大于 watcher 30s 的 tick），冷却期内跳过重试：

```python
_SECONDARY_PREP_COOLDOWN_SECS = 90.0
# 超时处: self._note_secondary_prep_timeout(profile_name)
# watcher 入口: if self._secondary_prep_cooling_down(profile_name): return 0
```

**这条的通用规则**：凡是「用超时放弃一个 *不可取消* 的后台工作」，都要问「**放弃后谁会再去碰同一个资源**」。做不到取消就加冷却，或者把资源句柄交出去。

### 4.5.3 回滚资源时的「显然该做」未必对：先搜源码注释

超时回滚（`batch.rollback`）只解 claim、**不 disconnect**，看起来像泄漏，很容易得出「补一个 `_safe_adapter_disconnect`」的建议。

**照做会引入新 bug**：`run_adapters.py` 里那段函数注释明确写着 *"NOT disconnected: it never connected, and for a same-credential Photon adapter **disconnect() would shut down the primary profile's live sidecar**"* —— `_prepare_one_profile_platform` 只**构造** adapter、不调 `connect()`，没有连接需要断；而 Photon 这类共享凭据的 adapter 一旦 disconnect 会关掉主 profile 正在用的 sidecar。

**规则**：改「构造/准备」阶段的回滚逻辑前，先把那个函数和它调用的构造函数的 docstring 读一遍——「它到底是构造还是连接」决定回滚该做什么，而这个区别往往就写在注释里。看到「这里故意不断开」之类的话，先搞清楚为什么，再决定要不要改。把「为什么不改」也写进 patch 的 README，否则下一轮审查的人（包括自己）会再提一遍。

**同理：审查者（包括子代理 / codebuddy）的每条建议都要先验证再采纳，不能照单全收。** 审查的价值在于提得准，不在于提得多。本次实测两种都遇到了：

- **对且关键、自己没发现的**：进程级预算只在 `with` 存活期间有效（§4.5.1）——这是真 bug，我自己完全漏了。这种必须修。
- **错、照做会引入新 bug 的**：建议给 rollback 补 `disconnect()`（上面这条）。
- **理由错但对了一半**：审查说「`wait_for` 和 `asyncio.timeout` 读不同时钟」——理由错（两者都读 `loop.time()`），但它指向的「我那段注释写错了」是对的。这种情况**改注释、别改代码**。

**处置动作**：每收到一条审查意见，先 `grep` / 读源码定位到具体行，能跑一个 5 行验证就跑。验证后分三类记录：已修 / 不采纳+理由 / 理由错但结论对。**不要只回复「已修复」**——下一轮没人知道哪些真验过。

**相关**：`batch.rollback` 的 `checkpoint` 参数是「从第几个 staged 项开始回滚」——只回滚本次 profile 新增的那些，不要以为它回滚全部。

**patch 必须单独存档**：这些都在本体源码里，`hermes update` 原地覆盖。改完立刻 `git diff > _备份/本体patch-<日期>/<名>.patch`，并在同目录写一份「改了什么 / 为什么 / 怎么重打 / 怎么验证」的 README——下次更新后复查只靠记忆是接不上的。

**判据**：看到「warmed 后长时间静默」，先量 `warmed → 下一行日志` 的秒数。超过 50 秒（drain 30 + warmup 20 的合计）就不是配置等待，是有 await 卡住了。

## 4.6 测试环境五条坑（会让人误判「我的改动弄坏了」）

### 坑一：`py` 的 pytest 缺 `pytest-asyncio`
所有 async 测试报 `async def functions are not natively supported`。装 `pytest-asyncio==1.4.0`（与 `pyproject.toml` 对齐）。

### 坑二：`INTERNALERROR: TEST BUG: file I/O against the REAL hermes home`（最坑，会骗人）

**症状**：pytest 不报 failure 详情，而是 `INTERNALERROR` 崩在 traceback 渲染，末尾：
```
AssertionError: TEST BUG: file I/O against the REAL hermes home: ...\venv\Lib\site-packages\ruamel\yaml\main.py
```
`-q` 下只显示数字（如 `18 failed, 1 passed`）——**真实失败数被夸大了，真因被吞了**。

**根因**：`tests/home_io_guard.py` 的 `_INTERPRETER_PREFIXES` 白名单在**模块导入时**从 `sys.path` 里的 `site-packages` 算好。本机上 `py` 是 Hermes 包装器，启动时剥掉 Hermes venv 的 site-packages（日志 `dropped Hermes-owned PYTHONPATH entries`），于是 `ruamel/yaml` 从 venv 加载但它**不在 `sys.path` 里** → 不在白名单 → pytest 为渲染 traceback 去 `stat` 它，被当成「读真实 home」→ 崩。

**修法（不改仓库）**：建 `sitecustomize.py` 把 venv 的 site-packages 加回 `sys.path`，用 `PYTHONPATH` 指向它：
```python
# $AGENT_HOME/_tmp_scripts/sitecustomize.py
import os, sys
_V = r"$HERMES_DATA\installs\<key>\environments\<gen>\venv\Lib\site-packages"
for _p in (_V, os.path.join(_V,"win32"), os.path.join(_V,"win32","lib")):
    if os.path.isdir(_p) and _p not in sys.path:
        sys.path.append(_p)
```
跑：`PYTHONPATH="$AGENT_HOME/_tmp_scripts" py -m pytest ...`

**为何不能写在测试/conftest 里**：白名单在 `home_io_guard` **模块导入时**就固化了；conftest 导入早于任何测试代码。必须 `sitecustomize` 在解释器启动阶段注入。

**别浪费轮次去换 `--tb=` 参数**（本次实测全部失败）：`--tb=short` / `--tb=line` / `--tb=native` / `--tb=no -rf` **全部**撞同一个 `INTERNALERROR`。因为崩的不是「渲染哪一种格式」，而是 `linecache.getlines()` 被 monkeypatch 截住——pytest 只要试图**读源码文件**（任何 traceback 风格、甚至只读 assertion 源行）就会触发。去掉 `-p no:terminal`（会把它自己的参数干掉）和 `-p no:cacheprovider` 都不管用。

**正确反应是直接上 `sitecustomize`，不要试第三种 traceback 模式。** 另一个可行的确认手段（不修环境就能拿到真实失败）：用 `importlib` 直接 import 测试模块、手动调函数，绕开 pytest 的 traceback 渲染：
```python
spec = importlib.util.spec_from_file_location("m", "tests/.../test_x.py")
spec.loader.exec_module(m)   # 需要 fixture 的会拿不到参数 → 只能跑无 fixture 的
```
但它对带 `tmp_path`/`monkeypatch` 的测试无能为力（会报缺 fixture），所以**最终还是要修环境**。

**验证有效的判据**：同一文件从 `18 failed` → `19 passed`，且能看到真实 assertion 而非 `INTERNALERROR`。

### 坑三：`git stash` 被拦，做对照要用 worktree
```bash
cd $AGENT_HOME/Hermes/src/hermes-agent-main
git worktree add --detach $AGENT_HOME/_baseline HEAD
```
**注意**：bash 里 `cd /d/agent/...` 后 git 可能拼成 `D:/d/agent/...`（多一层）；用 `$AGENT_HOME/...` 原生路径写死。用完 `git worktree remove --force <path>`。

### 坑四（教训）：修完环境后一定要重跑那个失败的测试

本次真实教训：`home_io_guard` 把环境问题伪装成 `18 failed`，我差点以为是自己的改动。修好 `sys.path` 后才发现真实的失败只有 **1 个**，而且正是我的改动造成的（60s 硬超时截断了一个用假时钟模拟 105s 准备的测试）。

**我改对了结果、但写错了理由**：当时我把转绿归因到「`asyncio.timeout` 能看到假时钟、`wait_for` 看不到」，实际两者都走 `loop.time()`（见 §4.5 的纠正）。真正让那条测试转绿的是**把 60 秒上限提到 300 秒**。教训：**归因要能用一个 5 行代码验证**（`inspect.getsource(asyncio.wait_for)` 就够了），验不了就别把机制写成结论——错的因果会跟着技能传给下一轮。

**判断「失败是我的改动引起的还是本来就坏」，必须有对照臂**：在干净 worktree 上跑同一套测试，两边失败集合比对。没有对照臂就写「测试全绿」是假的——整套跑不完时正确的说法是「N 个单测文件通过 + 整套被环境问题中断」。

**逐文件跑测试的循环写法**（`INTERNALERROR` 会在汇总阶段中断整个目录，`--tb=no` 绕不过）：写个脚本逐文件 `subprocess.run([py,'-m','pytest',f,...])`，收 `/passed|failed/` 判 OK/FAIL/INTERNAL，结果落 JSON 再 diff 两个臂。

### 坑五：`test_platform_plugin_install_race.py` 在负载高的机器上偶发（上游测试脆弱）

**症状**：`test_a_gateway_start_beside_the_default_pass_installs_once_and_reports_no_failure` 时而过时而过，不固定。

**这是上游测试自身的时序脆弱，不是你的改动**。判据：
- **干净基线 worktree 也会失败，而且失败的是同一个测试。** 本次在无任何改动的 `git worktree` 上连跑 4 轮实测 `PASS / PASS / FAIL / …`，失败项就是它——这是最硬的证据，比「两边都是 1 failed」更强。
- 该测试全程调 `lcm.recover_at_startup`，**不经过** `recover_plugins_for_start`。
- 它的机制是三个子进程靠信号文件握手（`wait_for("installing")` / `wait_for("pending")` / `wait_for("placed")`），`wait_until(timeout=60)` + `subprocess.run(timeout=120)`，**没有余量缓冲**。

**负载高时必偶发**：本机同时跑网关门进程（600MB+）+ 多个 pytest（10+ python 进程）时，60 秒握手超时。

**判定方法（照做，别只跑一次就下结论）**：写个循环脚本跑 N 轮，逐轮打印 `PASS/FAIL` 与失败测试名并统计分布；同时在干净 worktree 上跑同样 N 轮。**要求的是「同一测试在两边都失败」，不是「两边失败数相同」**——数量巧合不算证据。

### 坑六：把模块常量改成惰性求值后，测试间的「直接赋值」开始漏水

把 `_CONSTANT = f(other_module._X)` 改成惰性函数 `def _bound(): return f(other_module._X)` 时，要意识到**语义变了**：常量在 import 时固化（monkeypatch 无效），惰性求值**每次读现状**（monkeypatch 生效）。后者才是对的，但会暴露一个原本被掩盖的测试卫生问题：

上下游测试里有 `other_module._X = 600.0` 这种**直接赋值**（不是 `monkeypatch.setattr`），跑完不还原。常量版看不出来（import 时已经固化）；惰性版一改，后续测试全读到 600。症状是「**单个跑通过、整套跑偶发失败**」。

**处置顺序**：
1. 先确认不是自己的改动：那个测试是否走你改的那条路径。本次那个失败测试调的是 `recover_at_startup`，**根本不经过我改的 `recover_plugins_for_start`**，可当场排除。
2. `grep -n "_X = " tests/<目录>/*.py` 找直接赋值点，看它在哪个测试里、后面有没有还原。
3. **不要为此回退惰性求值**——那是为了修真 bug。选项：给那个测试加 `try/finally` 还原，或在你的包裹函数里加范围限制。治本是把直接赋值改成 `monkeypatch.setattr`（自动还原）。
4. 报结论时说清「单个过、整套偶发」和「已确认不经过我的改动路径」——别把没定论的事写成「测试全绿」。

**判据**：做了「常量→惰性」这类求值时机变更后，必须跟一次**同文件的整套连续跑**（不是只跑单条）；单条通过不代表整套干净。

## 5. 微信插件的会话缓存

`adapter.py` 有个磁盘级 `context_token` 缓存，按 `account + peer` 键。检查/失效它的两个地方：

- 代码里 `self._token_store._cache.pop(self._token_store._key(account_id, chat_id), None)`（会话过期时会自动清该 peer 的条）。
- 重启网关会重新 `restored N context token(s)`，日志里能看到恢复了几条。

如果重启后仍报 `session expired`，说明缓存里的 token 服务端已不认——**不是本地缓存脏**，是会话真的失效了（回到 §2）。

## 6. 插件升级

iLink 通道频繁掉线/发不出时，先看 `hermes plugins check-updates` 里 `weixin` 有没有更新（适配器会随上游修 iLink 协议变化）。升级方法与代理坑见 `references/升级插件-git-ssl-backend.md`。升级后网关会自动热加载插件，不用重启。

### 6.1 判断「插件是不是旧了」：比对 `plugin.yaml` 的 `version:`，不要用 git sha

多 profile 部署下，**同一个插件在每个 profile 的 `plugins/<名>/` 下各有一份拷贝，版本可以不同**。`hermes plugins check-updates` 只报**当前 profile** 的；工位（agent profile）的插件版本要手工查：

```bash
grep -H "^version" data/plugins/weixin/plugin.yaml data/profiles/*/plugins/weixin/plugin.yaml
```

- **权威版本号是 `plugin.yaml` 的 `version:` 字段**，`git rev-parse HEAD` 或 clone 出来的上游 HEAD sha 都不是——上游仓库里的 `version:` 才是人能读的真值。
- **`plugin.yaml` 的版本号相同，`adapter.py` 也可能不同**（上游在两个版本之间改过内部实现却没 bump）。要判「代码是否一致」就 `sha256` 比字节；要判「只有换行符差异」就两边都 `.replace('\r','')` 再逐行比——Windows checkout 的 CRLF 会让 `diff` 报出一堆假差异，`difflib.unified_diff` 在去掉 `\r` 之后给你 0 行才是真一致。
- 目录长度/行数相同不代表一致（本次实测 1697 行对 1697 行，但 sha 不同、内容差一个函数）。

**判定谁更新时按这个顺序**：①两边 `version:` 谁大 ②version 相同就比 `adapter.py` 的 sha ③sha 不同再 `difflib` 看去掉 `\r` 后的差异行数，0 行＝只是换行符，非 0＝真差异。

### 6.2 把一个插件从 default 同步到全部工位（实测做法）

`hermes plugins update` 只动当前 profile。工位那份要手工同步，否则升级后长期留旧版（不影响工位发消息，但是一个会越拖越大的版本分叉）。

**改前先备份整个工位插件目录**（原地覆盖，无自动回滚）：
```bash
for p in <工位列表>; do cp -r data/profiles/$p/plugins/<名> _备份/工位<名>-<旧版>-<日期>/$p; done
grep -H "^version" _备份/工位<名>-<旧版>-<日期>/*/plugin.yaml   # 确认备份里确实是旧版
```

**同步要动三处，缺一处就只改了文件、元数据还指着旧 sha**：
1. 插件目录文件（跳过 `__pycache__`，子目录整体重建，别逐文件拷——上游会加/删测试文件）
2. 每个工位的 `plugins/<名>/.hermes-catalog.json`（`sha` + `installed_at`）
3. 每个工位的 `plugins/.install-metadata.json` → 该插件的 **`catalog.pin` / `catalog.sha` / `revision` 三个字段**（与 `references/升级插件-git-ssl-backend.md` 里手工兜底的口径一致）

**验收不能只看 `plugin.yaml`**：逐工位同时验三个值——`version:` 相等、`adapter.py` 的 sha256 与 default 一致、`metadata.revision` 等于新 sha。只验第一个会漏掉「版本号对、代码不同」这种最典型的分叉。

**改 metadata 时用 `json.load` + `json.dump` 整文件重写**，写完必须回头确认**其他插件的条目还在、没被截断**（一个 profile 的 metadata 里挂着多个插件，写坏它比插件旧版严重得多）。
