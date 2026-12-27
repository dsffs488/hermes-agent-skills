# Hopwriter 线：一本书的批产与建书

平台参数是会变的外部事实，动手前重读官网首页奖励区与建书表单，本文件只留结构与判断口径。

## 平台参数（快照，用前核对）

- **签约单位是整本**，不是连载章节。Book Length 三档：Short Story（完结时 ≤50 章，收入走 Short Story Pass 分成）、Medium（51–150 章）、Long（151+）。30 章 / 6 万词是 Short Story 的常规量级。
- 阅读变现：第 9 章起锁，前 8 章免费；付费+广告+打赏 50% 分成。
- 奖励（签约后生效，条款随定制合同浮动）：新书奖 ≤$500（签约且 30 天内满足更新要求）、写作奖 ≤$2,000（每月 ≥50,000 词，签约后前 6 个月）、完本奖 ≤$4,000、Book Test ≤$6,000（年版税 >$3,000）。
- **产能门槛由此反推**：5 万词/月 ≈ 1,700 词/天；一本 30 章 6.4 万词正好是一个月的量，也是一次签约冲刺的量。选题阶段就把「这本书几周写得出 5 万词」算进去，再决定开不开。
- **签约前发不了章节**：编辑口径是 chapters must be signed before publishing，所以合法顺序固定为 建书 → 传完 30 章（状态 Unpublished(N)）→ 申请签约 → 签约后批量发布。别指望先发布养读者。
- 封面（建书表单原文约束）：PNG/JPG，**600×800，3:4，<500KB**。

## 生产节奏（实测量级）

4 批 × 3–4 章并行，每批 8–12 分钟，立项到 30 章完稿约 2 小时 / 65k 词。并发 4 路在本机稳定；出现「整批同一时刻 stall 在等模型响应」才降到 2 路重派。

目录形状：`bible.md` / `chapters/chNN_slug_en.md` / `qc.py` / `做docx.py` / `投稿物料.md` / `cover/`。

## 封面

- 横向居中排版的封面脚本若按 2:3 写死（1600×2400），把 **W 改成 1800、H 保持 2400** 即得 3:4 —— 所有元素按 `W/2` 居中、纵向坐标全部硬编码，改宽度不需要重排任何位置。改 H 则要重算每一处 y。
- 出图后两级缩放（1800×2400 → 900×1200 → 600×800）再压 JPEG；quality 95 一般落在 80KB 级，远低于 500KB 上限。
- **用缩略图尺寸自查次级文字**：主标题和作者名必须稳；系列名 / 类型标签 / 印章内小字在小图下会退化成纹理，属可接受的风格化取舍。若平台编辑反馈过「缩略图看不清」，优先放大这三处（并减小字距），不要靠加粗主标题解决。

## 建书表单（Naive UI，`#/story/form`）

字段：封面 / Book Title / Language / Main Characters / Target Audience（novel channel）/ Rating / Book Length / Genre / Tags / Synopsis（≤5,000 字符）/ 是否参加征文。

- **Tags 规则**：总数 4–10 个，Plot setting、Identity of protagonists、Character of protagonists 三组各至少 1 个。
- **征文不占位**：征文奖励是签约完成后才生效，新书创建时一律不勾，避免把未签约的书挂进活动。
- **文本输入用原生 setter**，`Input.insertText` 在 `scrollIntoView` 之后经常落空（回读是空串）：
  ```js
  const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
  setter.call(el, 'The Widow Clause');
  el.dispatchEvent(new Event('input', { bubbles: true }));
  el.dispatchEvent(new Event('change', { bubbles: true }));
  ```
  每填一个字段立刻回读 `el.value` 确认，别等最后点 Confirm 才发现整表没落值。
- **文件**：`DOM.setFileInputFiles`（cdpkit 的 `upload('input[type=file]', [path])`）可用；选完只是 blob 预览，提交时才真正上传，所以预览出现 ≠ 已上传。
- **下拉选单（`.n-base-selection`）已验证可用**，但两类控件手法不同：
  - Language / Target Audience / Rating / Book Length 四个普通下拉：JS `click()` 展开即可
  - Genre 是**多选弹窗**（`.n-checkbox`，几十项）：必须用真实鼠标（`Input.dispatchMouseEvent` mouseMoved→pressed→released）才能打开
  - 选值时**一律过滤可见项** `.filter(x => x.getBoundingClientRect().height > 0)`，所有 option 常驻 DOM，不过滤会选到别的下拉的值
- **Tags 弹窗只有第一组要真实鼠标**：Plot setting 组的 checkbox 用 JS `click()` 返回成功但 `checked` 不变；切到 Identity / Character 组 JS 又正常。切页签**不丢已选**，可以逐组做。

### 建书四个会静默失败的坑

1. **`lead_roles`（Main Characters）上限 50 字符**。超了接口返 `422 The lead roles may not be greater than 50 characters`，**页面不显示任何错误**，Confirm 点了像没反应。判据：Confirm 后 URL 还在 `#/story/form`，在页面里 hook `window.fetch` 就能看到 422 body。填 3 个人名（约 43 字符）安全。
2. **输入框索引会错位**。`querySelectorAll('input')[0]` 不一定是 Book Title（页面顺序变了就全填错，曾把书名写进人物框）。**按 placeholder 定位**：`book name` / `lead roles` / `synopsis` / `current word count` / `estimated total word count` / `referee`。
3. **章节标题不能带冒号以外的特殊符号，文件名更不能带冒号**。`Chapter 4: Sunday, 9:10` 这类标题落盘时 Windows 静默截断成 **0 字节文件**（整章内容丢失且不报错）。文件名统一去冒号（`_910` / `_340`），docx 里的标题行保留原样。落盘后必须 `os.path.getsize` 全量扫一遍，小于 5KB 的当异常。
4. **上传入口不在详情页**。`#/story/detail?fictionId=` 只有 `Apply for Contract` / `Edit` / `Upload`，但真正能用的是 `#/stories` 列表页书卡片上的 Upload。`DOM.setFileInputFiles` 前**必须先 `DOM.getDocument` + `DOM.querySelector('input[type=file]')` 拿 nodeId**；只用 `Runtime.evaluate` 的 objectId 转 `DOM.requestNode` 会得到 nodeId=0，文件塞不进去且不报错。

### 章节真值走 API，不靠翻页面

Token 在页面 `localStorage['access-token']`，必须以页面上下文 fetch 并带 `Authorization: Bearer <token>`（新标签直接访问 `api.hopwriter.com` 会返 `Unauthorized`）：

```js
const tk = localStorage.getItem('access-token');
const H = {Authorization: 'Bearer ' + tk};
// 列表：total / publish_chapters / draft_chapters + 每章 idx/title/words/status
fetch('https://api.hopwriter.com/refactored-api/fiction/chapter/list?fiction_id=<FID>&page=1&per_page=100', {headers: H})
// 正文：唯一有效的正文接口，其余路径全 404
fetch('https://api.hopwriter.com/refactored-api/fiction/chapter/get?chapter_id=<CHAPTER_ID>', {headers: H})
```

**追加章节后必须验 `idx` 连续性 + `prev_id`/`next_id` 链**，确认新章没覆盖旧章。卡片文案有缓存延迟，以这里的数字为准。

## 站点路由与登录态判读

- 首页 `#/` 是营销落地页，**未登录也长这样**，不能拿它判登录态（会误判成掉登录）。
- 直接进 `#/stories` 看有没有自己的书、`#/messages` 看消息数与内容，这两处才是登录态的真判据。
- 常用路由：`#/stories` 作品页（New Story 按钮在页头右侧）、`#/story/form` 建书表单、`#/messages` 消息中心。
