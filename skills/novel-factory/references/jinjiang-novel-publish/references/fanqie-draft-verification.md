# 番茄草稿箱核查方法（2026-09-03 验证，咒术回战80章实例）

场景：正文标题修复/同步后，用户问"番茄草稿箱弄好了吗"——需要实际核验草稿箱，不能只看本地 sync_state。

## 接口（与 novel-workflow 技能中记载一致，本文件为实测补充）
- 草稿箱：`/api/author/chapter/draft_list/v1?aid=2503&app_name=muye_novel&book_id=<id>&page_index=N&page_count=15&msToken=...`
  - 返回 data.draft_list（不是 item_list）；total_count 在 data 里
- 已发布：`/api/author/chapter/chapter_list/v1`（同参数），**只返回已发布章节**（display_status/article_status=1）

## 实测坑
- ⚠️ **page_count 最大 15**：传 50 报「服务器开小差了，请稍后再试」假失败（fq.fetch 和 page.evaluate 都撞）；用 15 分页翻到空即全量。页面自身请求就是 page_count=15+msToken，照抄即可
- ⚠️ 直接 fetch 需带 msToken 参数（fq.fetch 会自动拼，page.evaluate 手动拼）
- ⚠️ 接口路径是 `/api/author/chapter/draft_list/v1`，不是 `/api/author/draft/draft_list/v1`（后者 -998 JSON 解析错）
- 初始化：先 goto `https://fanqienovel.com/main/writer/chapter-manage/<book_id>?type=2` 拿到会话/msToken，再拉

## 全量核验公式
- 草稿章节号 ∪ 已发布章节号 == 本地 1..N，才叫"全部弄好"
- 实例：咒术回战 7680374876909095998 → 68 草稿（第8-80章）+ 12 已发布（第1-7、11-15章）= 80 全齐
- 同步后必跑标题体检：草稿标题须匹配 `^第\d+章`，无 X 占位 / ## 残留 / 单字标题 / 章号出范围

## 可复用脚本
- `$WORK_DIR\小说\scripts\fanqie_check_drafts.py`（playwright+fanqie_api：拉全量草稿→章号覆盖比对→标题异常扫描）
