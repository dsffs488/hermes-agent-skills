## Worker crash / repeated spawn give-up：GM direct 收口 SOP

- **整批并行写手同时 stall 在「等模型响应」= 并发超限，不是内容问题（2026-10-21 实证）**：4 路子代理（写 ch33–40）全部在 **245 秒同一时刻**被 `Operation interrupted: waiting for model response` 中断，api_calls 6–15、**盘面零产出**（一章未落）。
  - 识别：多条结果同一时间戳 + 同一中断措辞 + 都是「刚读完文件就卡」，且上一批 5 路并行能跑完 ⇒ 偶发并发/供应商 stall，别当成 art 写不出来。
  - 处置：**降并发到 2 路重派**（不是重试 4 路），工单里加三条防超时纪律：①只读章纲对应节 + 圣经 + 一章文风样本，**不要扫全库**；②**一章写完立即落盘**再写下一章（防“攒四章一起写”导致零产出）；③单章控在窗中部（1,250–1,380）不压线。
  - 同源教训：子代理“读了一堆文件但没写一个字节”是这个失败模式的特征，别把它们的中间探索当进展。

- 收到 `worker crashed (pid gone)` + `gave up after repeated spawn failures pid exited code 1` **不等于活没干完**，严禁直接重做正文。先做盘面勘察：worker 大概率崩前已全量交付——正文三件、其自有 verify/xbook8 证据 txt、payload 扩段、台账 drafted 行都可能已落盘；逐项独立复算，全绿即封。
- GM 收口三件套=封版 comment（数字全部机检现抄，标注 "GM direct, not worker self-seal"）+ 台账 SEALED 定点化 + `kanban_complete` 由 GM 侧代执并带结构化 metadata（worker 进程已死，卡不会自己闭合）。
- worker 全弧 verifier 报 FAIL 先做归因核对=flags 落在哪些章号：若全部位于已封旧批章（新条款如 lastsent 逐字覆盖、date 恰一次追溯触发），裁定为口径追溯假红——已封批次以封版当时口径为准，新条款只对未来批生效，不作定罪项；本批章段自有证据文件 PASS 0 FAIL 即正文门已过。
- 定点 SEALED 化两条硬坑：①台账真实行尾先探再替换（QQ 台账纯 LF、LC 台账 CRLF——用错 split 串会静默 0 行匹配，`assert changed==1` 必须放在 open-write 之前，0 命中只报错不毁文件）；②写后完整性检查用台账全形串（台账实际写 `comments 254/255`，用短形 `'comment 255'` 检查会误报旧 SEALED 行丢失）。
