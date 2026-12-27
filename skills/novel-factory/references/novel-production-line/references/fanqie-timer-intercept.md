# 番茄定时发布：UI 时间选择器是假阳性，必须拦截请求体改写 timer_time

适用：番茄作家后台"定时发布"流程（fq_scheduled_publish.py v3+，$WORK_DIR/工具/脚本/小说/）。

## 核心结论（2026-09-27 深夜实证，血泪换来的）
1. **UI 层改时间全部是假阳性**：原生 setter、键盘键入、点击 cell/li、程序化 scrollTop、真实鼠标滚轮（wheel+400ms×8 吸附）——全都能把回显改成目标时间，但 React 组件内部 value 不变，提交体 `timer_time` 恒为默认 00:00（1790524800 类值）。"UI 回显对了"判据不充分。
2. **唯一可靠法 = `context.route` 飞行中改写**：`fq.context.route("**/publish_article/**", interceptor)`，在 handler 里把请求体 `timer_time=旧值` 字符串替换为目标时间戳，`route.continue_(post_data=new_body)` 放行。已实证 164/165/166 三章全部成功。
3. **route handler 签名**：playwright 传 `(route, request)` 两参——Python 侧必须写 `def interceptor(*args)` 取 `args[0]`，写 `(route, hits=hits)` 闭包默认参数会被第二个位置参数覆盖导致 TypeError。
4. **Fanqie 封装没有 .context 属性**：先 `fq.context = fq.page.context` 再挂 route。
5. **提交成功判据**：拦截命中且 `new == 目标 ts`（toast 和 API 200 都不证明时间对）；**终验必须 API 复核** chapter_list 的 `timer_time` == 目标值 且 `display_status=10`（定时中）。
6. **重新提交遇 code=-3027 "审核中的章节不允许修改"**：刚提交的章有审核窗口，等审核完成（~几分钟到1小时，display_status 回到 10/4）再重试。
7. **走 UI 全流程仍必须**：AI-radio（"是否使用AI"=否）不选则提交卡死；错别字弹窗"提交"→"仅基础检测"→确认发布链路照旧。拦截只换请求体里的时间，不省 UI 步骤。
8. **时间戳换算**：本地东八区 `datetime.strptime(when).replace(tzinfo=timezone(timedelta(hours=8))).timestamp()`。
9. **chapter_list 字段名是 `item_list`**（无 chapter_list）；display_status：10=定时中，4=已发布。
10. 书号勿混：星海贪饕=7664546720365169689；7680374876909095998=咒术回战同人旧书（已完结，禁发）。操作前必须核对 book_id↔书名。

## 工具
- `fq_scheduled_publish.py` v3：拦截法 CLI，用法 `python fq_scheduled_publish.py <book_id> <start> <end> "yyyy-MM-dd HH:MM"`。
- `fq_status_peek.py`：单次快查三章 display_status+timer_time（终验工具）。
