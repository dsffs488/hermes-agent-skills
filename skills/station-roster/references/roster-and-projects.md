# 经理编制明细（组织架构 / 权限矩阵 / 项目制 / 工位明细表 / 招新工位算账）

> 来源：`station-roster/SKILL.md` 原 §一「编制表（11 工位）」＋原 §二「工位明细表」。**2026-12-18 裁撤 5 个工位（suanzi/chouqu/paiban 零真活、caiwu/luban 不活跃）→ 现编制 6 工位**，本文件已同步。
> 什么时候看：要查层级/权限矩阵/项目制与板 slug、每工位的模型与记忆目标/通道、a2a 与 comment 怎么选、新建/复活 profile 的验收、要不要新招一个工位 → 看本文件。花名册速查与接/不接红线在 `../SKILL.md` §一。
> 路径约定：本文件正文里凡写 `references/xxx.md`（沿原文未改）均相对技能根目录 `station-roster/`，即本目录的上一层。

## 一、编制表（6 工位；2026-12-18 前为 11）

### 组织架构（2026-12-09 老板定层级）

```
总经理（我）── 判断 / 拆卡 / 派工 / 验收 / 对话
├─ 经理（部级：有长久记忆，对一个域负责）
│  ├─ 业务经理：墨白 mobai（小说）｜福海 fuhai（出海）
│  ├─ 运维经理：阿衡 aheng（本体/记忆/技能/模型包，端口 9912）
│  ├─ 审核经理：校对 jiaodui（只挑错，不改稿）
│  └─ 外部经理：codebuddy CLI（独立意见，不共享记忆）
├─ 主管（科级：只对一张卡/一次任务负责）
│  ├─ 能力工位：写手 xieshou｜侦察 zhencha
│  └─ 子代理：delegate_task（一次性，上下文靠任务书）
└─ 工人（0 元）：Python / 脚本 / 批处理
```

**层级规则：**
- 经理对一个**域**负责，有长久记忆；主管只对**一张卡**负责，干完就散。
- **经理可以分配任务**（2026-12-09 老板定）：经理可以建卡、把活派给主管或工人——因为主管一个项目。
- 主管不建卡、不派工、不改口径；发现问题写 comment 报经理/总经理。
- 外部经理（codebuddy）只出意见，不执行、不共享记忆。
- 子代理（delegate_task）= 主管级，和写手/侦察同层，不是经理。
- 工人 = 能 Python 算的一律 Python（0 元）。

**权限矩阵：**

| 角色 | 建卡 | 派工 | 改口径 | 验收 |
|---|---|---|---|---|
| 总经理 | ✓ | ✓ | ✓ | ✓ |
| **经理** | ✓（只能派给主管/工人） | ✓ 本域内 | 本域内 | 本域交付 |
| 主管 | ✗ | ✗ | ✗ | 自检 |
| 工人 | ✗ | ✗ | ✗ | — |

经理建卡的限制：assignee 只能写主管（能力工位 `xieshou` 写手 / `zhencha` 侦察；原 算子/抽取/排版 已随 2026-12-18 裁撤）或工人；**不许把卡派给另一个经理**（避免跨域甩锅），跨域需求写 comment 报总经理。

**项目制：一个项目 = 一块板 + 一份章程 + 一组卡，经理牵头。**

> ⚠ 群聊只当通知栏、协同走看板，硬预算与命令见 `references/groupchat-and-concurrency.md`。

| 项目 | 牵头经理 | 配的主管 | 板 slug |
|---|---|---|---|
| 中文小说 | 墨白 | 写手 + 校对 | `novel` |
| 英文出海 | 福海 | 写手 + 校对 | `overseas` |
| 运维/本体/技能库 | 阿衡 | 校对 | `ops` |
| 交付审核（跨项目） | 校对 | —（直接向总经理） | 跟卡所在板 |

---

## 二、工位明细表

| 工位 | 类型 | 模型（以各 profile config.yaml 与 `model-pack` 为准） | 记忆目标 | 通道 |
|---|---|---|---|---|
| **校对** jiaodui | 审核 | L2 强判读档 | 2k | A2A **9905** / 看板 |
| **墨白** mobai | 业务 | L1w 写作档 | 2k | A2A 9903 / 看板 |
| **福海** fuhai | 业务 | L1w 写作档（英文线用写作专档） | 2k | A2A 9904 / 看板 |
| **阿衡** aheng | 运维 | L1 主力档（模型以 config.yaml 为准） | 2k | A2A 9912 / 看板 |
| **写手** xieshou | 能力 | L1w 写作档 | 1k | A2A **9908** / `ask.py -t write` |
| **侦察** zhencha | 情报 | L1 主力档 + browser | 1k | A2A **9910** / 看板 |

> **2026-12-14 配档原则（老板定）**：不按总分排，按「**某模型在某方面特别强 + 价格合适**」配。
> **2026-12-27 切回 TokenPlus（老板定，现行主平台）**：主平台＝**TokenPlus（词元优选）**（`https://api.tokenplus.cn/v1`，国内平台、直连不走代理，`NO_PROXY` 含 `api.tokenplus.cn`），六工位基底已全部切到 TokenPlus（已逐份核 `profiles/*/config.yaml` 的 `model.default` / `base_url`，全部指向 `api.tokenplus.cn`）。aheng/zhencha=L1 主力 `deepseek/deepseek-v4.1-flash-1214`（池内备选 `-1017`），fuhai/mobai/xieshou=L1w 写作 `z-ai/glm-5.3-flash`，jiaodui=L2 强判读 `xiaomi/mimo-v2.6-pro`。静态图读图 → L1w `glm-5.3-flash`，硬图 CAD/手写 → `moat-剩余` 段 `google/gemini-4-carbon`（非主平台、剩余算力用完即止），视频 → codebuddy `--model minimax-m4`。0 元免费优先 → codebuddy `kimi-k3.2-flash` / `hy4.1-flash`（老板 12-27 要求「多用 codebuddy」）。另两段：`moat-剩余`（用剩余算力、非主平台、用完即弃）与 `claude-形状`（MoAT `anthropic_messages`）；`千问MaaS` retired 保留不删。
> **贵模型只做定生死，不许拿去写普通东西**：L3 定生死按主 config 的 `l3-定生死`（默认 `moonshot-ai/kimi-k3.2-flash`，备选 `minimax/m4`）；价查 `技能/model-pack/prices.json`，档位评分真源＝`技能/model-pack/quality-evidence.json` + `配置/模型评分.json`（本表不抄单价、倍率与评分数字）。

> **「记忆目标」≠「记忆上限」**：表里 2k/1k 是目标值（v2.1 设计），**硬限由各 profile 的 `config.yaml` 决定**（份数现数）。判「超没超」看 config，不看本表。

> 阿衡 2026-12-09 复职为运维经理（管本体/记忆/技能/模型包），不再标「已退役」。给它派活的入口是台账 `$WORKSPACE/_数据/三样问题台账.md`，不是口头任务。

> 能力工位既是独立 profile（能进群聊、能干工具活），也可用 `ask.py` 点射（更快更便宜）。两条通道按任务选。

**a2a 与 comment 的分工（2026-12-09 实测）：**

- 经理**空闲**（卡上没有 running worker）→ `a2a_call` 直接下指令，最快。
- 经理**正在跑 worker** → `a2a_call` 会排 300 秒后超时（同 profile 会话被占），改用 `kanban_comment` 写卡，worker 干活时会读到——同样是命令方式，不用点 UI。
- **a2a 超时本身不是失败**：a2a 是**信箱**，消息已经投递，经理闲下来自然会看。超时后**不要反复重试**（重试只会再堵一次），改用 `kanban_comment` 落卡 + 在对应群里 `群聊ws.py say` 留一行即可。
- 同理：群里 @ 了经理但半天没回，也不是没收到——他在跑 worker；等卡收口再看 room log。
- 判据：查卡 `status='running'` 且 worker_pid 非空 → comment；否则 a2a。
> 记忆上限是**字符数**（`len(text)`），不是字节——中文 UTF-8 约 3 倍，别把 2k 字符当 2k 字节算。

> **新建 / 复活 profile 后必须验两件：记忆能被读到 + 记忆里的路径是真的。**
> ① 批量生成时 `USER.md` / `MEMORY.md` 常带着旧模板的路径错字（少一个字母就把「只在 `$AGENT_HOME` 内建文件」指向一个不存在的目录），落盘后 `grep -rn "D:\\\\gent" Hermes/data/profiles/*/memories/` 扫一遍，命中就批量改（改前备份到 `_备份/profile记忆-<事由>`），顺手把 `` `python 技能/...` `` 统一成 `` `py 技能/...` ``。
> ② `grep` 通过只证明文件对，还要实测加载：`hermes -p <名> chat --oneshot -q "直接回答：你的红线第一条是什么？原文引用，不要解释。" -t ""`（2 条消息、约 6 秒），能引用出记忆原文才算通。注意 profile 的会话写进 profile 自己的库，主库 `state.db` 里查不到这些消息，别因查不到就判“记忆没加载”。
> 新建工位的完整配方（create → config → .env 补 key → 拆 junction → SOUL → 重启 → 验收）见 `references/profile-provisioning.md`。

### 要不要新招一个工位（先算账，再动手）

老板只关心两件事：**收益和成本**。加个经理不是拍脑袋，先答三句：

1. **这活现在压着谁？** 只占每周一次的机械活 → 不招；天天占着我的判断时间、且属于同一个域 → 招。
2. **能不能复用退役/闲置的 profile？** 多半能：改 `model.default` + `platforms.a2a.extra.port` + 重写 SOUL 与 MEMORY，就完成复活，**零新增 profile 成本**。只有域完全不同才新建。
3. **月成本多少？** 按「每天调用次数 × 单次价 × 30」算，单次价必须现抓 `prices.json`。个位数元/月、能吃下一整类机械活 → 正收益。

判据：**招工位买的是「我的判断时间」，不是省钱。** 为了月省几块钱给判断型工位降档，改错返工的成本远大于差价。

例：阿衡复活 = 改端口 + 换模型，成本约 5 元/月，接走 20 条台账里 80% 的机械摊销。
