# 番茄后台：已发布章节更新 + 推荐评估入口（操作级）

「推荐评估被拒→整改→同步回平台→重新评估」链路的后台侧操作。改完本地 docx 只是第一步，把已发布章节更新到平台才能让评估读到新内容。

## 推荐评估入口（找"重新评估"按钮）

- 页面路径：`fanqienovel.com/main/writer/book-info/<book_id>`（**不是** book-recommend / book-manage，那两个 404）
- 推荐评估状态是 book-info 页里的一个 **tab**：DOM 选择器 `.book-info-tabs-item`，文本"作品推荐"（其余 tab：作品信息/签约管理/福利信息）
- 点"作品推荐"tab 后页面显示评估状态："评估未通过 + 剩余次数 + 重新评估按钮"（button.by-btn-primary 文本"重新评估"）
- 每次评估结果 1-3 天出；改完内容**等 2-3 天再点**，一次只点一次

## 已发布章节更新：先确认接口真相，别以为有捷径

- `/api/author/edit_article/v0/` 是 **GET 读取**接口（返回 title + content HTML），**不是更新接口**——别拿它当保存入口
- 章节管理页每章行有 `publish/<item_id>/` 编辑链接（`/main/writer/<book_id>/publish/<item_id>/`），更新已发布章节走这个 UI

## 编辑页（publish/<item_id>/）结构

- 正文编辑器是 **ProseMirror**（contenteditable div，选择器 `.ProseMirror`）；页面里多个 ProseMirror，正文那个是 innerText 长度>100 的（其余是 AI 工具面板的占位编辑器）
- 标题输入框 val 为章节标题；"正文字数 XXXX" 字段显示当前字数
- 按钮："下一步" → 弹发布确认

## 填正文的方法（Playwright/page.evaluate）

```javascript
// 清空并填入新正文（本地 docx 提取的段落）
const target = Array.from(document.querySelectorAll('.ProseMirror'))
    .find(m => (m.innerText||'').length > 100) || document.querySelector('.ProseMirror');
const txt = decodeURIComponent(escape(atob(b64)));  // b64 = base64(正文全文)
target.innerHTML = '';
txt.split('\n').forEach(ln => { const p=document.createElement('p'); p.textContent=ln; target.appendChild(p); });
target.dispatchEvent(new InputEvent('input', {bubbles:true, inputType:'insertText', data:''}));
```

- 填完页面"正文字数"字段会更新（React 状态被 input 事件触发）——用这个验证填对了
- innerHTML 注入的是本地明文正文（自己 docx 的内容），非外部输入，无 XSS 风险；安全扫描误报可忽略

## 发布确认弹窗链路（多弹窗，需逐层点）

点"下一步"后出现 `.arco-modal` 系列弹窗，常见两层：
1. **错别字检测拦截**："发布提示：检测到你还有错别字未修改，是否确定提交？"——footer 有"取消"+primary"提交"按钮。这是文本变化的自动检测，不是真错别字，直接点提交
2. **有话说是/否**：`get_speak_popup` 接口询问是否带"有话说"（作者的话）一起发布——选否/跳过
- 弹窗按钮定位：`document.querySelector('.arco-modal-footer')` 内找 primary 按钮点击
- **注意**：click() 用 evaluate 触发可能被 React 事件吞掉，若点击后无 POST、页面字数没变=没保存成功；用 Playwright locator（`page.locator('button:has-text("提交")')`）点击更可靠
- 提交成功的标志：出现"发布成功/审核中"提示，或重新加载编辑页看到字数变成新值（服务器端已存）

## 高效路径：直接调 publish_article 接口批量更新（优先用这个，别逐章点 UI）

已发布章节更新有**专门接口**，UI 逐章点弹窗链路太脆弱，能填好 body 就直接 POST：

- 接口：**POST `/api/author/publish_article/v0/?aid=2503&app_name=muye_novel&msToken=<token>`**
- body：`aid=2503&app_name=muye_novel&item_id=<章节item_id>&book_id=<book_id>&content=<URL编码的<p>段HTML>&volume_id=<卷id>&volume_name=<URL编码卷名>&from=edit`
- **必须带 volume_id/volume_name**，否则报 `-2 缺少书籍卷相关参数`；volume_id 从 `/api/author/volume/volume_list/v1` 拿
- item_id 从 `/api/author/chapter/chapter_list/v1` 拿（每章对应自己 item_id）
- content 是 `<p>段落</p>` 拼接的 HTML（同 cover_article 格式），不是纯文本
- 已封装的批量脚本：`$WORK_DIR\小说\scripts\batch_update_fulllevel.py`（吃第N章.docx→更新前N章，可传数字参数改范围），每章间 sleep 1.2 秒

**⚠️ `code==0` ≠ 真正落库，必须读回平台内容验证**：publish_article 返回 `code==0` 可能内容并没有更新到读者端/评估端（实测脚本 15 章全报成功，但随后拉章节列表各章字数仍是旧值）。这可能是接口走异步/补丁队列未生效，或漏了某字段。**批量更新后绝不能只信返回码，要读回验证**：
- 验证法：重新拉 `/api/author/chapter/chapter_list/v1` 看各章 `word_number` 是否变成改后字数；或重载该章 `publish/<item_id>/` 编辑页看"正文字数"
- 若字数未变而接口返回 0，说明接口调用本身不够（可能仍需完整 UI 弹窗链路提交，或接口需更多字段/审核状态）——停手别硬试更多批，改走单章 UI 复核

**注意 `chapter_list` 分页是倒序**：第 0 页返回的是最新章节（最后 20-60 章），要看 ch1 等前部章必须翻页（page_index 递增）或用编辑页单章验证——验证前 15 章别只查第 0 页而误判"字数没变"。

**⚠️ 每日字数上限（硬限制）**：接口返回 `code=-1019 "提交字数超出每日上限"` = 今天的推送字数额度用完了。**不是 bug，是平台配额**——当天继续点/重试都无效，必须**等次日额度重置再跑**。用户会提醒"每天上传有字数限制"。先压后扩、控净增量能省额度。

## 大坑：单章手动 UI 更新脆弱，15 章逐章点=低效易卡

- 每章要填正文+下一步+错别字确认+有话说是/否，全链路弹窗多，自动点击任一环失效就停在半路（表现为：提交后重载编辑页字数仍是旧值）
- 已发布章节批量更新前先想清楚：值不值得全量重推，还是只改评估最看重的前 N 章（如前15章）
- 若 UI 自动点击反复失败，停手别硬试——换路径（用户手动更新/先问用户当日上传额度），避免在评估窗口期反复提交触发风控

## 批量提交后的审核窗口（2026-09-12 实测）

批量 publish_article 成功后，整本书会进入**内容审核**状态：

- `edit_article/v0` 返回 **`-2014 "作品信息审核中，请勿重复提交"`** = 提交已收下、正在审，**不是失败**。此时**别再重试提交**（会再吃 -2014/触发风控），等审核过了再看结果
- 审核期间 `chapter_list` 的 `word_number` 可能还是旧值、编辑页可能加载不完整——都是中间态，不代表更新失败
- **重新评估不必等审核完成**：实测提交后直接点"重新评估"成功——页面状态从"评估未通过"变为 **"推荐评估中 / 平台会对申请推荐的作品做综合评估，评估结果将在1-3天内反馈"**。这个文案变化是**评估发起成功的唯一确证标志**（点了按钮没报错但状态仍显示"评估未通过"=没点成功，需重试）
- 点"重新评估"按钮用 `page.evaluate` 触发 click 即可（`Array.from(document.querySelectorAll('button')).find(b=>b.innerText.trim()==='重新评估').click()`），**点击后无弹窗、无 POST 也正常**——判定成功只看页面状态文案是否变"推荐评估中"

## 相关

- 每日上传/章节数有平台限制；推大量改稿前先确认当日额度（用户提醒："每天上传有字数限制，今天已经交了很多章节"）
- fanqie_sync_drafts.py 的 cover_article 只覆盖草稿箱，**不管已发布章节**——已发布章节更新必须走 publish UI 或确认专门接口
