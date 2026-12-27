# 番茄新书全量逐章发布：sync建草稿 + now发布脚本两件套（2026-10-04 实证 40/40）

## When to Use
当新书建书完成后需要批量提交发布全部章节时。深夜订单书 7692464777037106238 首战 40/40 成功。

## 两件套架构（均 $WORK_DIR/工具/脚本/小说/，python3 运行）
1. **fanqie_sync_shenye.py（建草稿）**：new_article/v0 建草稿 + cover_article/v0 灌标题/正文，载荷=scratch\shenye_payloads.json，状态文件 sync_state_*.json；跑前 get_volumes/draft_map 防重复。
2. **fanqie_publish_now_shenye.py（即时发布）**：playwright 页面五步（下一步→提交→仅基础检测→AI否→确认发布），标识符匹配按钮；验证发布请求体校验 timer_time≤now+120s 否则 abort（防误设定时，定时血泪见 fanqie-timer-intercept.md）；用法 `python3 fanqie_publish_now_shenye.py [起] [止]`。

## 铁律/坑
1. **playwright 只在 python3**：本机 `python` 无 playwright，跑必用 python3。
2. **listener 移除 API**：本版 playwright 用 `page.remove_listener("request", fn)`，不认 `.off()`——四处核对勿漏一处（一处残留即尾部崩 process 并使该次退出码=1）。
3. **发布成功判定口径（定案）**：提交=确认发布 POST（publish_article 请求体捕获）；过审=chapter_list（data 键是 `item_list`）出现该章。**已提交未过审的章留在 draft_list**——终审时要 pub、draft 两表合并核 40 章，勿把「在草稿箱」误判为发布失败。
4. **关键步骤超时兜底**：第二个弹窗慢（错别字检测），等待 <7s 会 skip；首次可对单章试跑定等待参数。
5. **进发布页会自动建空草稿**（item_id 形如 769xxxx，num=0）——残留无害，但对拍时别攞进章节映射。
6. **write 大文件可能拼接污染**（utf-4 双头+乱缀）：落盘后必须 head 自检行数和首行；发现污染 rm 重写别 patch。
7. **分批跑别捌900s**（每章≈50s）：39 章前台跑会超时被 SIGKILL——用 terminal(background=true) + process_manage 轮询；中断无害，state 文件断点续跑（done 清单+pub 基线自动跳过）。
8. **调好等待后先单章试跑**（如 1 1）验证全链，再放全量。
9. **标题铁律**：正文 docx 无标题行（首段即正文）→标题取自章纲 json 映射，发布标题=`第%d章 %s`；终审时 pub+draft 标题与章纲全对拍。
10. **终审脚本模式**：chapter_list（item_list）+draft_list（draft_list） 双列表合并集 → 命令行单行输出；execute_code 多行输出会塌缩，结论用 print 单行 json。

## 现状台账（2026-10-04）
- 深夜订单：1-10 已过审（item_list），11-40 已提交待审（draft_list）；空草稿 7692466235195261 残留无害。
- 后续新书复用改常量：BOOK_ID、SRC（载荷）、STATE 文件名三处。