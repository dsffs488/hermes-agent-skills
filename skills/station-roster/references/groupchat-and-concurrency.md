# 多会话并发 + 群聊（群聊命令与四个硬预算 / 6 个群清单 / 并发与重启规矩）

> 来源：`station-roster/SKILL.md` 原 §五「多会话并发 + 群聊（2026-12-09 加）」364–460 行**原样下沉**（2026-12-18 技能瘦身，零删改）。
> 什么时候看：要在群里发话（`群聊ws.py`）、查 6 个群成员与用途、多个会话同时活着防撞车、自开新会话交接、重启 gateway 前查 running、同一 profile 浏览器类任务串行 → 看本文件。**群聊只当通知栏，协同走看板**（结论在 `../SKILL.md` §五 指针行）。

## 五、多会话并发 + 群聊（2026-12-09 加）

### 群聊（命令建群/发言，不用点 UI）

两种方式：

**A. 直接改库（仅限网关重启后生效）**
```
python 工作区/scripts/索引/群聊.py list|add|set|rm
```
⚠ 改完要重启 gateway 才在桌面端显示（网关有内存缓存）。

**B. 走网关 API（立即生效，推荐）**
```
python 工作区/scripts/索引/群聊ws.py list
python 工作区/scripts/索引/群聊ws.py say 审稿线 "@jiaodui 今日任务：..."
python 工作区/scripts/索引/群聊ws.py log 小说线 --limit 20
```

**三个坑（2026-12-09 实测，踩一个就 403/4001）：**
1. ticket 走 **WebSocket 子协议** `hermes-gateway-ticket.<ticket>`，不是 URL 参数。
2. ticket **一次性**：同一进程连两次，第二次 403。每次 rpc 都要重新 `hermes gateway attach --json`。
3. `groups.send` 的 payload 必填 **text + thread_id**（`_USER_PAYLOAD_FIELDS`），只给 text 报 `invalid_params`。

`@handle` 会触发该成员接话（resolve_mentions）；消息落在 room log 里，桌面端和成员都看得到。

**结论（2026-12-10 老板拍板）：群聊不能当协同工具，只能当通知栏。**

老板原话：「我之前方案是通过 Hermes 自带的群聊，但能力非常差，效果不好。」核对机制后原因成立：3 轮 / 10 条 / 2 次续接全是硬编码，且群聊**没有任务状态、挂不了交付物、没有依赖关系**——五个经理在没有状态的地方互相 @，只会互相打断。

**协同走看板，群聊只发一句话通知**：卡完成 / 需要拍板 / 卡撞车，每条不超过 2 行。真正要讨论用 `a2a_call` 点对点（一次性问答、300 秒超时），或直接写 `kanban_comment`（持久，几十分钟后还读得到）。

今天（12-10）实证：一张 triage 卡 → 自动拆 4 张（审计×2 并行 → 修正 → 校对复核 → 收尾），三个工位、65 分钟走完，**一条群消息都没发**。协同能力来自 `parents` 依赖 + 卡 comment + result/summary，不来自聊天室。

**群聊的四个硬预算（写死在插件里，不是故障也不是配置项）**：

| 上限 | 值 | 到顶后的界面文案 |
|---|---|---|
| 轮次 | **3 轮** | 「已达到轮次上限」（或 `Reached the round limit`） |
| 消息 | **10 条** | 「已达消息上限」 |
| 续接 | **2 次** | 防 @ 链把整场预算吃光 |
| 历史窗口 | 200 条 / 32,000 字符 | 超出按「最旧优先丢弃」截断 |

- 定义在 `$AGENT_HOME/Hermes/src/hermes-agent-main/apps/desktop/src/plugins/hermes-bots/group-chat.ts`（`GROUP_CHAT_MAX_ROUNDS` / `MAX_MESSAGES` / `MAX_CONTINUATIONS`），源码注释明说「做成可配置是上游待办」，**目前没有配置项，改只能改前端源码重打包桌面端**——属动本体，不做。
- 到顶不是错：**再发一条消息就重置预算**。老板问「已达到轮次上限是什么意思」时就这么答，别让他去翻设置。
- 判据：bot 互相接话没完没了 → 这是设计好的刹车，不是失控；想让他们多聊，靠人再推一句，不靠调参数。

### 6 个群（2026-12-19 待清理快照，现行群清单以 state.db `hosted_rooms` 现查为准）

| 群 | 成员（库中实况） | 用途 / 裁撤后状态 |
|---|---|---|
| **交付审** | default + 校对 + 墨白 + 福海 + ~~luban~~（5） | 每个交付件过一遍，老板可 @ 任一经理。**库里仍挂已裁撤的 luban** → 待网关重启窗口 `群聊.py set 交付审 default jiaodui mobai fuhai` |
| **工程线** | default + ~~luban~~ + ~~suanzi~~ + ~~chouqu~~ + ~~paiban~~（5） | 一笔结算：拆量→算→抽→出件→审。**全员已裁撤、12-18 停用**；库中 `disbanded_at` 仍为空 → 待 `群聊.py rm 工程线` |
| **小说线** | default + 墨白 + 写手 + 校对（4） | 批量章节：写→质检→发布准备 |
| **出海线** | default + 福海 + 写手 + 校对（4） | 本地化→审→平台准备 |
| **夜间批** | 写手 + ~~抽取 chouqu~~ + ~~算子 suanzi~~（3，总经理不在） | 批量干活，早上看 room log。**抽取/算子已裁撤** → 待 `群聊.py rm 夜间批` |
| **财务线** | default + ~~caiwu~~ + 墨白（3） | caiwu 已裁撤 → 待 `群聊.py rm 财务线`（钱线口径由总经理/墨白直接对） |

> ⚠ 裁撤后别在这 4 个群里 @ 已裁工位（成员回合会全败）；改名单/解散要重启 gateway 才在桌面端生效；**别删隐藏群会话**（删除围栏会让群聊永久单向，见台账 B18）。
> `群聊.py add/set` 已按**在役 profile** 校验成员名，写入已裁撤的名字会直接退 2。

> ⚠ **群聊只当通知栏**（见上「群聊只能当通知栏」）：群已从工作流降级为通知栏，项目管理改走「板 + 章程 + 卡」，`station-roster` 里的项目表已换成 `板 slug` 那一栏。

### 并发
- 同一批任务拆多卡、不同 assignee，并行跑
- 写同一文件的卡必须串行（卡上写「锁：<文件>」）
- 主会话只编排，不并发写
- 并发上限：profile 工位同时 3 个，超出排队

**多个会话同时活着时（老板两边都开着）——卡在跑就是锁。** 建卡前先 `看板.py --running`，同一本书 / 同一输出目录已有 running 卡就别重建。实测：两个会话各自建了「同一本书第 1–3 章」的卡，后建的那张自己识别出撞车并关闭，避免了两个写手互相覆盖 `chapters/`。三条规矩：①建卡前查 running 有无同名/同书；②交接单只写「做到哪一步 + 下一步」，新会话只做没做的；③同一文件不许两边同时改，改前看 mtime。

**自己开新会话（不用点 UI）**：

```
python 工作区\scripts\索引\会话.py list           # 列会话
python 工作区\scripts\索引\会话.py new "标题"     # 新建（session.create）
```

两条硬边界（实测）：
- **不能用 API 往会话里塞一条用户消息**——`session.mutate` 只支持 archive/delete/edit_policy/effort，没有「追加消息」。
- 所以「交接」靠两样东西：**SOUL 的「现在在哪」带交接单指针**（新会话一跑就会看到）+ **老板切过去说一句话触发**。想交接就把交接单写到 `工作区\_tmp\交接单-*.md`，别指望剧本式推送。

判据：交接单写「做到哪一步 / 下一步是什么 / 哪张卡在跑」，**不写「我打算」**；新会话开场四步＝读交接单 → `看板.py --running` → `账本.py list` → `进化体检.py`。

**⚠ 重启 gateway = 杀死所有 running worker（exit 130 owner admission interrupted）**

2026-12-09 实测：校对卡的 worker 跑了 737 秒后被 `hermes gateway restart --yes` 打断，卡转 blocked/gave-up，要重跑。

规矩：
1. 重启前先查 `select count(*) from tasks where status='running'`；非 0 就等或接受重跑。
2. 需要上线新 profile（改 config）时，凑到**没有 worker 在跑**的窗口一起做。
3. 重启后立即 `kanban_unblock` 被杀的卡，别让它停在 blocked。

**⚠ 同一个 profile 的浏览器类任务必须串行**

2026-12-09 实测：墨白同时跑「5 本审核状态」和「四场比赛规则」两张卡，两张都要登录 Hopwriter（同一个 Edge 调试实例端口 9334），会互相踩。

规矩：同一工位的卡只要都写「登录态/浏览器」→ 只能一张 running，后一张 `kanban_block(kind='needs_input')` 人工或等前一张完成后放。判据：卡 body 里出现 `hop.py` / `番茄.py` / `browser` / `登录态` 字样。

