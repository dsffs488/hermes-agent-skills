> ⛔ 历史参考：`D:\Hermes` 已于 11-14 删除，勿照跑。
# 番茄建书流程（AI 代办，2026-09-05 实测打通）

登录态可用时（browser-edge MCP 自动带用户 Edge 登录态）AI 可完成建书全流程，拿到 book_id 后登记 `$WORK_DIR\工具\脚本\小说\fanqie_sync_drafts.py` 的 BOOKS 表即可推草稿箱。发布仍必须用户亲做。封面生成+上传见文末。

## 入口

1. `browser_navigate` → `https://fanqienovel.com/main/writer/`（作家专区；已登录时无"登录"按钮）内置 browser_navigate 已不存在，现行是 browser_exec
2. 页面有"创建新书"；点进去后有 tooltip 两个入口：
   - **创建书本**（书本信息已备好，先建书再发文）← 我们走这个
   - 去写章节（先发文后补信息，另一条路）
3. 表单页 URL：`/main/writer/create?enter_from=home`

## 表单字段（实测）

| 字段 | 限长 | 注意 |
|---|---|---|
| 书本名称 | ≤15字（含标点，计数13/15） | 中文全角冒号占1 |
| 目标读者 | 男频/女频 单选 | **先选它，标签选项才出现** |
| 阅读标签 | 主分类必选且只能选1个；主题/角色/情节最多各选2；签约后不能改 | 弹层分区：主分类/主题/角色/情节；搜索框可过滤 |
| 主角名 | 每个≤5字，共2个位置 | 番茄主角名2个 |
| 作品简介 | 50-500字 | 计数365/500 实测；换行会被填表单吞掉 |
| 封面 | 可后补 | 不影响建书 |

## 标签选法（男频惊悚无限流参考）

- **主分类**：悬疑灵异（惊悚类书的番茄主分类）
- **主题**：规则怪谈 + 悬疑
- **情节**：无限流 + 惊悚游戏

注意："无限流"归在**情节**区不是主分类（搜索"无限流"确认分区再点）；"悬疑灵异"才是主分类。

## 关键操作

- 弹层是 arco-modal，点选项后点底部"确认"（disabled 直到选满主分类）；标签弹层会拦截背后页面点击，先确认弹层关闭再继续
- 表单填完点"立即创建" → 跳到 `/main/writer/book-info/<book_id>?type=1` → **book_id 从 URL 取**（形如 7682068870542134334）
- 建书成功页面提示"书籍信息待审核，发布章节后统一送审" = 正常（番茄先发文后审书）
- **文本字段用 JS native setter 一次填满（browser_evaluate），比逐个 fill_form 快且稳**：浏览器环境无对立 fill_form 工具、或想一把填齐时，用 `Object.getOwnPropertyDescriptor(INPUT/TEXTAREA.prototype,'value').set` 触发 React onChange（直接赋 `.value` 提交会丢），再 dispatch `input`+`change` 事件；男频 radio value=1 要 `click()`（radio 靠 click 触发 onchange，set value 不选中）。
- **标签分两个字段、各自独立弹层，别混**：表单有"阅读标签"和"内容标签"两个 select-view。男频书实测：`阅读标签`=角色类（大佬/单女主…）+部分情节，`内容标签`=主分类+主题+情节+情感+人设+世界观。**每个字段要点开它自己的弹层选对应分区、各自"确认"**——一次把主分类/主题/情节全选进一个弹层，另一个字段仍是空的。主分类=required 必选1，其余可空。
- **标签弹层选区方法**：点 `.select-view`（找文本含"请选择"那个）打开弹层 → 对每个分区标题（主分类/主题/情节…，找 `children.length===0` 的叶子节点文本）向上找含 `.category-choose-item-title` 的容器 → 对每个目标标签名找对应 `.category-choose-item-title` 点 click（已选则跳过，用 closest '[class*=active/selected/checked]' 判断）→ 点"确认"关弹层。选完再用 evaluate 读两个 select-view 的 textContent 确认回写。
- **file chooser modal 卡死时，传一张占位图示推进**：表单里误触封面选择会让浏览器挂起 file chooser，所有工具报 "does not handle modal state" 阻断后续操作。**上传一张任意图（先 `python -PIL` 生成 600x800 PNG 到 `C:\Users\$USER\.playwright-mcp\`）消费掉 file chooser**（browser_file_upload paths=[该图]），再按需取消剩余 modal（空 paths 会取消）。占位图同时可当临时封面，正式封面后续替换。
- **提交建书：点"立即创建"按钮（未 disabled 说明 required 字段齐了），HTTP 成功则 URL 跳 `/main/writer/book-info/<book_id>`——立即从 location.href 抓 book_id 登记，别闭眼以为一定建成就停了（重名/占名额可能停在原地报错）。

## 完成验证

- 草稿箱页：`/main/writer/chapter-manage/<book_id>?type=2`（type=2 是草稿箱 tab），页面显示"共N篇草稿"即同步成功
- `fanqie_sync_drafts.py` 推送后**必须浏览器独立核验草稿箱**（脚本自报成功50 也可能有水分；草稿箱页见得到章节列表才作数）

## 登记脚本

`fanqie_sync_drafts.py` 的 BOOKS 表加一条：
```python
"<key>": {"book_id": "<book_id>", "dir": "<书目录名>", "sub": "正文_txt", "match": "draft_match_<key>.json", "titles": "设定/50章章纲.json"},
```
子目录是 `正文_txt`（txt 稿）时 `sub` 要显式写；`titles` 指向章纲相对路径让标题从章纲取（txt 首行=标题行）。

## 坑

- **建书入口点了没反应/no URL跳转 → 先查月度建书名额**：番茄限制每月（新建）长篇**3 部**。名额用满后“创建新书”按钮（`.write-button`）点击无任何路由跳转、不弹建书表单、页面停在原地也不报错——不是 UI 卡死，是后端按名额拒了。改排查顺序：①点创建新书→URL/弹窗没变化 ②立刻查本月已建几部书（`book-manage` 页数一下非完结未删的连载书，或问用户）③已满就等次月重置，素材先就位（正文/封面/简介/标签全备好，重置当天即可一键建）。别在 UI 细节上反复试锚点/坐标点——先排除名额。
- **番茄月度名额与“结算/上下架”状态无关**：已完结、推荐被拒、没热度的旧书仍占建书额度（实测满级大佬/惊悚面试等都挂着）；要腾额度只能删书或等次月，不能靠完结/停更释放。
- 简介里的换行符在 fill_form 填完后会被吞（snapshot 显示为空格分隔），这是网页行为不是填表错误，不影响提交
- cookie 直连模式（fanqie_cookies.json）与 browser-edge MCP 是两条登录通路；本流程走 MCP 时自动带真实 profile 登录态，无需手动导 cookie
- 建书接口不在现有 scripts 里（fanqie_api.py 只有 fetch/cover，无建书接口），建书用 browser-edge MCP 页面操作，不用脚本
- **browser_edge 的 browser_file_upload 只允许 C:\Users\$USER 及 .playwright-mcp 下的路径**——D 盘及其他盘的本地文件要先 cp 到 `C:\Users\$USER\.playwright-mcp\` 再传，否则报 "File access denied ... outside allowed roots"

## 封面生成与上传（2026-09-05 实测打通）

番茄封面规格：建议 600x800（3:4），jpg/png ≤5MB；实测 900x1200 也能传。生成用硅基 Kolors（`SILICONFLOW_API_KEY`，付费 key 在 $HERMES_DATA\.env）：

1. **底图**：POST `https://api.siliconflow.cn/v1/images/generations`，model=`Kwai-Kolors/Kolors`，prompt 里显式写"上方和下方留出大面积暗色空间用于书名，图片无任何文字"（否则底图自带乱字）；1024x1024 出图后裁中间 3:4 竖条（crop 750→900x1200 等效）再叠字
2. **叠字**（PIL）：底部暗渐变保证文字可读 + 书名两行大字黑描边 + 顶部小标签。**坑：PIL 新版 `draw.textbbox` 返回元组但 `textlength` 返回 float，封装 text_w() 时统一返回纯数字，调用处绝不能 `[0]` 下标**（先按旧脚本元组用法炸 int 不可下标，改 textlength 后残留 `[0]` 又炸 float 不可下标，两处都要清）
3. **上传**：建书后进书籍信息页 `/main/writer/book-info/<book_id>?type=1` → 点"修改"（URL 变 `isEdit=1`，编辑模式才有"选择封面"按钮）→ 弹出"本地上传/模板封面"对话框（本地上传 tab 已选中）→ **点"选择封面"不一定触发 file chooser，需先 `document.querySelector('input[type=file]').click()` 制造 Modal state，立刻 browser_file_upload**（浏览器处于 file chooser 挂起时其他工具全被 modal 拦截，`browser_find`/`evaluate` 都会报 does not handle modal state）
4. 对话框点"确定"（图片进预览，src 已传到 p0-reading-private.fanqienovel.com 即成功）→ 关对话框后**再点表单底部"立即修改"保存整表**（两步保存：对话框确定 ≠ 表单提交，漏点立即修改封面不生效）
5. 验证：返回 isEdit=0 页面，封面元素出现 `class="book-cover loaded"` + background-image 指向 novel-pic CDN 即生效；用 evaluate 取 `.muye-book-cover` 的 outerHTML 看 background-image URL 与上传预览一致

## 封面图生图 prompt 参考（微恐无限流）

"深夜电梯轿厢内景，六面金属壁全是镜面反射，镜中映着穿深色工装马甲、胸前挂工牌的年轻男人背影（工牌上只有数字0417），电梯楼层显示器亮着红色-18，地上一部屏幕碎裂的手机，屏幕里隐约有半张模糊人脸。镜面冷蓝与昏暗暖灯对比，压抑诡异的规则怪谈氛围，克制的恐怖，不血腥，无真鬼。主体居中构图，上方和下方留出大面积暗色空间用于书名。图片无任何文字。"——镜子母题是本作核心意象，封面底图用书的标志性物件/场景比用角色特写更贴微恐调性
