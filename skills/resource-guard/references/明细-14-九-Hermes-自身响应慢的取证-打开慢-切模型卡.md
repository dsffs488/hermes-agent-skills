## 九、Hermes 自身响应慢的取证（打开慢 / 切模型卡）

机器不卡、但「点开界面慢」「切模型卡得飞起」时，先分清是**库胖**还是**每次现算**——两条路治法完全不同，别混。

### 9.1 打开慢 → 先量 state.db，别先怀疑电脑

```bash
ls -la Hermes/data/state.db* 2>/dev/null | awk '{printf "%-46s %7.1fMB\n",$9,$5/1048576}'
ls -la Hermes/data/*.bak Hermes/data/state.db.pre-update* 2>/dev/null | awk '{printf "%-46s %7.1fMB\n",$9,$5/1048576}'
hermes sessions stats        # 会话数 / 消息数 / Database size
```

判据是**每条消息的体积**，不是文件总量。实测 28 会话 / 4678 消息 / 94MB ≈ 20KB/条 ⇒ 胖，且胖在索引不在正文（`messages_fts_trigram_*` 系列给每条消息建 3-gram）。同规模库正常在 20–30MB。

三处可回收，按风险递增：
1. **`-wal` 不受控增长**（实测 22.9MB）：活体可做 `pragma wal_checkpoint(TRUNCATE)`，不停机、不改数据。
2. **整库副本**（`state.db.pre-update-*` / `.bak`，实测两份共 74MB）：update 跑通且 `pragma quick_check` ok 之后就是冗余；**删前必须问老板**，它是不可再生的回滚点。
3. **索引段膨胀**：走 §三之三 的 `optimize`（活体）／`optimize-storage` + `optimize`（须完全退出 Hermes，运行中会拒绝并列持有 PID，禁 `--force`）。

降级手法：`dbstat` 并非每个构建都有（会报 `no such table: dbstat`）。此时按表计行数 + `select length(content) ... order by 1 desc limit 5` 找最大的几条消息，同样能分辨「正文胖」还是「索引胖」。

### 9.2 切模型卡 → 量两个函数，再 profile

```bash
cd Hermes/src/hermes-agent-main && python - <<'PY'
import time
from hermes_cli.inventory import load_picker_context, build_model_options_payload
t=time.time(); ctx=load_picker_context(); print('ctx', round(time.time()-t,2))
t=time.time(); p=build_model_options_payload(ctx, explicit_only=True); print('payload', round(time.time()-t,2))
PY
```

实测节奏：`load_picker_context` 0.64s、`build_model_options_payload` **3.01s**、同进程第二次 0.64s ⇒ 瓶颈是**每个新进程都要现算一次**，不是网络断也不是磁盘慢。

定位用 `cProfile` 按 cumulative 排序，看 `_apply_capabilities` → `warm_nous` / `_resolve_nous_pricing`：它给**目录里每个模型**逐条查 reasoning caps 与价格，模型越多越慢（实测 70 次调用＝70 个 Nous 模型）。

病因写在代码里：`hermes_cli/models_pricing.py` 的 `_NOUS_CATALOG_TTL_SECONDS = 300.0` —— Nous 目录**只有 5 分钟信任期**，一过期就重拉全目录；且该常量**不读 config、不读环境变量**，只能改源码。

先算清一个比值再决定治哪头：**实际能用的模型数 ≪ 目录模型数**时（以当次目录与 `model-pack` 现行档为准），每次刷新都是纯浪费。两条治法，改前报备：
- **拉长 TTL**（一行 `300 → 3600`）：卡顿降到缓存量级；代价是改 Hermes 源码、升级被覆盖——所以把常量名记在技能里，升级后先查这一行。
- **缩目录**：先确认 org policy 过滤是否真生效（匿名读时 `nous_policy_allowed_ids` 不过滤）；**不要**去写 `providers.*.models` 白名单，picker 对某些 provider 显式不设上限，写了也不生效。

### 9.3 量退出码的坑（本技能「先测量」原则的反面教材）

`cmd | tail -n 2; echo $?` 拿到的是 **tail 的**退出码，永远 0——会把「退 1 拦住」的闸判成「通过」。必须先重定向到文件再单独取：

```bash
python x.py > /tmp/o.txt 2>&1; echo "退$?"; tail -5 /tmp/o.txt
```

同类：`/usr/bin/time` 在 MSYS/git-bash 里常不存在（静默无输出），计时用 Python 的 `time.time()`。

### 9.4 每轮回复越来越慢 → 量会话上下文，不是机器也不是库

症状：机器不卡、切模型不卡，但**同一个长会话里每问一句都变慢**，越往后越明显。

```python
# $HERMES_DATA\state.db（只读打开）
import sqlite3
c = sqlite3.connect('file:$HERMES_DATA/state.db?mode=ro', uri=True)
for r in c.execute("SELECT id,model,input_tokens,output_tokens,cache_read_tokens "
                   "FROM sessions ORDER BY last_activity_at DESC LIMIT 3"):
    print(r)   # 单轮上下文 ≈ cache_read_tokens / 该会话请求轮数
```

**判据**：单轮上下文 **> 20 万 token 就该收口**（实测 69 亿 tokens / 3 万次请求 ≈ 22.7 万/次）。累计 `cache_read_tokens` 超 3000 万即属长会话。

**机制（为什么要单独诊）：缓存命中只省费用，不省时间。** 每次生成前的 prefill 仍要把全部上下文过一遍，上下文越长首 token 越晚。所以会出现「很便宜但很慢」——实测一个滚了几十轮工具输出的会话累计吃 4280 万缓存读 token，**整场只花 1.33 元，却慢到没法用**。拿钱去解释慢，方向就错了。

**处方**：
1. **一个大活一个会话**。方案讨论、落地改文件、验收审查各自开新会话——它们共享的上下文很少，合在一起等于每问一句重读前面全部工具输出。
2. 收口前先写交接：`python 工作区\scripts\索引\任务检查点.py --set "<已完成的资产 + 待办 + 坑>"`，新会话第一件事 `--show` 读回来，不靠记忆。
3. 别用「减少工具输出」硬撑——把长工具输出落盘成文件、只读摘要，比压字数有效得多。

**与 §9.1/§9.2 的分工**：库胖 → 打开慢；picker 现算 → 切模型卡；上下文长 → **每轮回得慢**。三者症状像、根因不同，先分清再动手。
