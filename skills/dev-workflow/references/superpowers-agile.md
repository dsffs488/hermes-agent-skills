# Superpowers 方法论蒸馏（obra/superpowers，MIT，2026-10-15 摘）

来源 https://github.com/obra/superpowers 三个技能：writing-plans / dispatching-parallel-agents / verification-before-completion。原技能含 Claude Code 专属工具链（worktree slash command 等），不整包装，只取跨框架通用的硬规则。与公司章程派工规则并行适用（章程管"派给谁"，本文件管"怎么派、怎么算完"）。

## 1. 写计划（writing-plans）
- 计划写给"没见过这个代码库/需求的人"执行：他唯一不可能自己知道的是**你做过什么决定**——哪些文件、什么命名与签名、spec 里取的哪些值、哪些测试证明哪个任务。把这些写死在计划里，其余留白让他做惯用选择。
- 任务切成 bite-sized（一步一验）；DRY/YAGNI/频繁提交。
- 范围检查：spec 覆盖多个独立子系统→拆成多份计划，每份独立可交付可测。
- 动手前先画文件结构图（分解决策在这一步锁死）。

## 2. 并行派工（dispatching-parallel-agents）
- 核心：**一个独立问题域 = 一个子代理**，并发跑。多个失败若互不相关（不同测试文件/不同子系统），串行排查纯浪费。
- 子代理不继承你的会话历史——context 要现场组装、给全（这正是 delegate_task 的 context 字段纪律）。
- 相关/互相依赖的问题交给单个代理；只有能并行的才并行。
- 反面纪律（Cognition 补条）：不要让多个子代理并行**写**相互依赖的产物——动作隐含决策，冲突决策=坏结果；并行的应该是"调查/读取"，串行收口"写入"。

## 3. 完工前验证（verification-before-completion）
铁律：**没有本条消息内新鲜跑出的验证证据，禁止声称任何"完成/通过/修好了"**。
声明前五步门：①找出能证明该声明的命令 ②完整跑它 ③读全输出+退出码+失败计数 ④输出确实支持声明 ⑤才允许声明；跳过任一步=说谎不是验证。
- "测试过了"需要测试命令输出 0 failures，上次运行/按理说=不算。
- "修好了"需要复现原症状的用例现在过，改了代码假定修好=不算。
- 子代理报成功≠成功：以 VCS diff/落盘文件/回读为准（对应本环境 = 外部写入必回读，见系统 external_state_verification）。
- delegation 批次头部横幅与任务状态可互相矛盾（如「SUBAGENT MODEL REJECTED…全部失败」横幅配 completed 任务+实际落盘产物）：**横幅是系统自述不是事实**，先核声明产物在盘上/可回读再决定补派，防止把已完成的活重跑一遍。
