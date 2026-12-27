# 番茄短故事平台机制实测（2026-08-29）

## 核心机制：存草稿 = 提交签约评估（重大）
- 短故事编辑页「存草稿」按钮 = 把草稿提交进**签约评估通道**（不是纯保存）
- 实测：fill 标题 + 正文 + 存草稿后，草稿箱条目消失 → short_article/list 出现正式条目，状态「编辑评估中，请耐心等待」/「已通过评估，请及时签约」
- 流程：提交评估 → 编辑评估（2-3 天）→ 通过=待签约（用户后台点签约）→ 恭喜签约
- 结果：2026-08-29 四本短篇全签约成功（含两本悬疑）——悬疑长篇难签但短故事悬疑能签，短故事是悬疑题材签约突破口
- 草稿箱列表显示「未命名草稿」= 标题没保存成功（标题用 keyboard.type 不生效，必须 `locator.fill()`）

## 接口清单（cookie 直连，fanqie_api.py fetch）
- 列表：`/api/author/short_article/list/v0/?page_index=0&page_count=20` → data.item_list[]，含 word_number/sign_status_text/multi_title/item_id
- 草稿详情：`/api/author/short_article/edit/v1/?item_id=<id>` → data 含 content(HTML)/category/thumb_uri/word_number
- 分类列表（id 体系）：`/api/author/short_article/get_category_list/v1/` → data.category_list[]
- 抖音热榜（风向标）：`/api/author/short_article/douyin_hot_list/v0/` → data.item_list[]（书名/作者/分类/内容开头/字数）
- 草稿保存接口：`POST /api/author/short_article/cover/v0/`（body=aid&app_name&item_id&content，content 为 HTML）——名字叫 cover 实际是正文保存
- 图片上传：`POST /api/author/data/upload_pic_v1/v0`（multipart）
- 长篇 book_list：`/api/author/homepage/book_list/v0/`（作品名字/状态）

## 导出已上架短故事正文 + 跨平台内容比对（2026-12-17 实测）

- **`edit/v1/?item_id=` 不只给草稿：已签/已发布的短故事一样能取到 `content`（HTML）**。导出全部在架短篇：`GET /api/author/short_article/list/v0/?page_index=0&page_count=50` → 每条的标题在 **`multi_title`（数组，不是 `title`）**、字数 `word_number`、状态 `sign_status_text`（`恭喜你成功签约` / `文章已通过内容评估，可去签约管理申请签约` / `安全评估中，请耐心等待`）。
- 导出落盘：`content` 去标签 + `html.unescape` → 存 `NN_<标题>.txt`（首行标题）＋ `_manifest.json`（item_id/标题/字数）。
- **双投/跨平台内容层比对判据**：把两边每篇转成 8-gram 字符集（去空格标点），重合率 = |A∩B| / min(|A|,|B|)，**>20% 视为同一作品改写**。全量示例：15×83=1,245 组跑完 1.3 秒，最高 0.12% → 无冲突。
- **标题级比对只能降级参考，不能当结论**：标题相似 59% 的两篇，内容 8-gram 只有 0.05%。没有正文时写「仅标题级，内容层待补」；把正文导出来补跑后才算结案。
- **本地合集条目 ≠ 逐篇登记**：`平台查重.py` 拿单篇去查必报「登记表里没有」（退 1）、拿合集名必报「冲突」（退 1）——两个方向都是假信号，短故事要逐篇登记（规则见 `novel-factory` SKILL.md「开书第一步」）。

## 常用分类 category_id（get_category_list 实测）
- 主分类：纯爱=1012、悬疑惊悚=1385、古风世情=1139、都市日常=261、现言甜宠=395、婚姻家庭=1379、女生生活=1380、男生生活=1381、虐心婚恋=1383、青春虐恋=1382、男生情感=1384、女性成长=1048、玄幻仙侠=1013、宫斗宅斗=246、男频衍生=1016、女频衍生=1015、年代=79、其他=31、古言甜宠=394、男频脑洞=1572、女频脑洞=1573、民国旧影=1575、古言虐恋=1574、历史古代=273
- 情节：先婚后爱=265、追妻火葬场=616、追夫火葬场=1387、破镜重圆=475、暗恋=482、重生=36、穿越=37、打脸逆袭=1389、民间奇闻=933、推理=61、无限流=70、规则怪谈=851、系统=19
- 情绪：救赎=620、虐文=95、甜宠=96、爽文=597、惊悚=322、先虐后甜=759
- 角色：白月光=615、霸总=892、青梅竹马=387、病娇=380、替身=470
- 背景：古代=758、现代=757、豪门世家=473、家庭=125、职场=127、校园=4、娱乐圈=43

## UI 操作要点（编辑器 publish-short/{id}）
- 标题：`locator("textarea.serial-textarea").fill(title)`——fill 触发完整事件，keyboard.type 不保存
- 分类弹层：点「请选择作品分类」(`.publish-short-category-select-text-placeholder`) → 弹层 `.publish-short-category-select-item` 一级分类 → 选完自动出二级/三级 → ESC 关闭
- 封面：文本「封面制作」→「本地上传」→ input[type=file] set_input_files → 「确认上传」；建议尺寸 600*800、jpg/png/jpeg ≤5MB（900x1200 需先 resize）
- 封面/分类/试读属发布设置链路，草稿态保存不稳定——能填就填，填不上就给用户指引（发布时 30 秒）
- 注意：每次脚本重开页面，未点存草稿的修改全丢——务必单会话内完成修改+存草稿

## 发布设置（下一步）
- 主分类必选+最多 8 个标签；试读比例 ≥30%；封面 600x800
- 存草稿后进评估，评估中不可删除/修改（cant_modify_reason=签约评估中不可修改）

## 微头条自荐（引流）
- 今日头条域（toutiao.com），番茄作者的微头条需**头条独立登录态**（fanqie cookie 不覆盖）；browser-use CLI 在 Windows 可能不可用，别依赖它取登录态
- 规则：每天 ≤10 条；审核不过=删除重发（勿修改）；配「文字截图」可规避重复发文限制
- 文案包模式：钩子式文案×N + 正文开头截图（PIL 生成，cover_gen.py 同款字体做法）——可参考 $WORK_DIR\小说\短故事\微头条文案包.docx
- 拉热榜看风向：douyin_hot_list 接口（22 条，重生/复仇/打脸占 64%，开头 100 字定生死）

## 长篇创建限制（2026-05-22 新规）
- 单账号每日限创建 1 部长篇，每月最多 3 部；Lv.2/Lv.3 每日发布 <2 万字
- 多本长篇同日创书会撞限制——分批或汇总告知用户
