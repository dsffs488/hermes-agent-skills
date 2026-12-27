---
name: fanqie-short-story
description: 番茄短故事全流程：草稿箱/签约评估/封面/微头条。
whenToUse: "要走番茄短故事全流程、草稿箱签约评估封面或微头条时用。"
category: content
---

# 番茄短故事全流程（写作→签约→引流）

## 触发
- 写番茄短故事/短篇（超短 8k-2.49w / 中短 2.5w-10w）
- 短篇进番茄草稿箱/签约评估/查状态
- 短故事封面生成、微头条自荐引流

## 平台规则速查
- 单篇完结一次性上传；设试读节点≥30%（选强钩子后，关系解锁量）；分成 10:0
- 保底通道=邮箱投稿（绿色通道 fanqiexiaoshuoduangushi@bytedance.com，3-5 工作日；超短责编柳莫辞/小舟/九山，中短责编满春/七月）；活动（千字万金/IP金品/回响/哥伦布）必须邮箱投稿过编辑评估才算，后台自发不算福利
- **存草稿=提交签约评估**：编辑页「存草稿」把草稿送进评估通道（编辑评估→通过=待签约→用户点签约）。实测全批次签约成功（12/12=100% 签约率，悬疑/家庭/复仇多题材）——悬疑长篇难签但短故事悬疑能签，短故事是悬疑题材签约突破口。数据汇报口径：短故事线报签约率+累计签约字数
- 长篇创建限制（2026-05-22 新规）：单账号每日 1 部长篇/月 3 部，撞限制就汇总告知用户

## 写作管线（脚本 $WORK_DIR\工具\脚本\小说\）
- gen_short.py（设定 json→分节正文 txt+docx，断点续跑，--provider silicon|deepseek，use_headers 控制小标题）
- expand_short.py（单节扩写补字，保事实加血肉，--section --target）
- purge_short.py（AI腔精准清理：只改毒句≥2或禁词密度>6的段，对话台词保留，--dry 预览）——禁词1个短段触发密度阈值≠有问题，勿全量改
- short_qc.py（整篇+按标题切分质检）；按标题切分会把正文「第X条」误判成节（工具误报）
- build_docx.py（txt→docx，**中文排版**：首行缩进2字符 firstLineChars=200/宋体小四/1.5倍行距/标题黑体，Word/WPS 均认）
- 结构经验：女频超短=1.2w/12节（节尾钩子），中短=2.5w+/14节倒计时（第7天→第0天）结构；生成后中短普遍 2.3-2.4w 需扩写补足

## 短故事草稿箱/后台（实测 2026-08-29，细节见 references/fanqie-short-story-api.md）
- cookie 直连模式：fanqie_api.py（fanqie_cookies.json，从番茄后台登录态导出，免 9222）
- 接口：short_article/list（状态/字数/sign_status_text）、edit/v1（草稿详情含 category/content）、get_category_list/v1（分类 id 体系）、douyin_hot_list/v0（热榜风向）、cover/v0（POST 存正文）、upload_pic_v1（封面上传 multipart）
- 短故事独立草稿箱路由：/main/writer/short-manage（管理页）、short-draft（草稿箱）、publish-short/（新建/编辑页，**打开即自动创建一个 0 字空草稿**）、preview-short/{id}
- ProseMirror 正文注入：直接 set value 无效 → 剪贴板粘贴（grant clipboard 权限 + navigateor.clipboard.writeText + 聚焦 + Ctrl+V）；type() 只用于短输入（标题）
- 常用分类 id：纯爱=1012、悬疑惊悚=1385、古风世情=1139、都市日常=261、现言甜宠=395、古代=758、现代=757、救赎=620、虐文=95、甜宠=96、豪门世家=473
- ⚠️ UI 坑：①标题必须 `textarea.serial-textarea` 用 **fill()**（keyboard.type 不保存，列表显示「未命名草稿」）②每次重开页面未存草稿的修改全丢，务必单会话内改完+存草稿 ③封面/分类/试读属发布设置链路，草稿态保存不稳定，填不上就给用户指引（发布时 30 秒）
- ⚠️ **sync_short_draft.py 填标题用 keyboard.type → 实测不保存**（2026-09-01 同步 5 篇后 multi_title 全空）。同步后必须查 edit 接口 multi_title 字段核验，空就用 fill_draft.py 补标题（fill() 才保存）。核验脚本模式：page.on(response) 抓 short_article/edit 的 multi_title + category
- ✅ **分类填写实测（2026-09-01，fill_draft.py 旧类名失效）**：分类弹层是多组标签选择器，分组=主分类/情节/角色/情绪/背景，内联点选生效、**无确定按钮，ESC 关闭即保存**；占位符文本可能是默认分类（如"婚姻家庭"）而非"请选择作品分类"，点选前先点掉已选标签。选项类名 `.publish-short-category-select-item` 仍有效。专用脚本 set_short_cats.py（批量：点占位→点标签→ESC→存草稿）
- 草稿箱接口与字段：`short_article/draft_list/v0`（草稿列表，multi_title 在 edit 接口不在 list）、`short_article/edit/v0?item_id=`（草稿详情：multi_title/category/content）；list 接口 fields：item_id、sign_status_text、multi_title、word_number（⚠️是 word_number，不是 word_count）、read_count、can_delete。签约台账一条命令全量查（fanqie_api cookie 直连、book_id 传空串、免 9222）：`fq.fetch('/api/author/short_article/list/v1?aid=2503&app_name=muye_novel&page_index=0&page_count=30', book_id='')` 取 data.item_list；签约成功文本='恭喜你成功签约'
- 同步脚本：sync_short_draft.py（新建+标题+正文+存草稿）、fill_draft.py（补标题/分类/封面，**分类选择器旧类名已失效，用 set_short_cats.py**）、probe_short_api.py
- 通用 SPA 操作：找菜单/按钮用 evaluate 遍历 DOM 按 innerText+className；页面路由变化看 page.url；抓后端接口用 page.on(response) 过滤 api/author

## 封面生成（硅基 Kolors 路线）
- TokenPlan 万相 image 可能 AccessDenied.Unpurchased（账号未购模型）；DashScope 按量 key 可能失效——**兜底=硅基 Kolors**（Kwai-Kolors/Kolors，1024²，几分钱/张，烧硅基付费余额）
- cover_gen.py 全流程：Kolors 生图→中心裁剪 3:4→PIL 叠中文书名（黑体白字描边，逗号断两行字号自适应）→900x1200 封面.jpg 进作品文件夹
- ✅ **改名时封面不重新生图**：底图存 `D:\下载\封面底图\new_N.png`，书名变动只需 `from cover_gen_new5 import compose; compose(底图, 输出, 新书名, tag)` 重叠文字（2026-09-01 实测，秒级完成）
- 上传版需 resize 600x800（平台建议尺寸，jpg/png ≤5MB）
- BL 封面构图克制（背影/伞/间隔），悬疑封面暗调不血腥（番茄审核忌血腥）

## 微头条自荐（引流）
- ⚠️ **微头条是标准交付项，不是可选项（用户 2026-09-01 问"微头条做了吗"——批次收尾忘做被点名）**：每批成品交付前必须给每篇配好 微头条\ 子文件夹（文案+3图），与 docx/封面同步完成
- 片段图生成脚本：**scripts/gen_weitt5.py**（2026-09-01 实测）——填好 PLAN（目录名+三段文本+3条文案）一次跑 5 篇：手机截图样式（浅灰白底/状态栏/自动换行），片段1/2/3=正文开头钩子/转折点/金句结尾。文本从正文 txt 抽原句，别新写（太像 AI）
- 文案要按正文原句抽：开头钩子/转折/金句结尾三段，钩子式×3 + #题材 标签
- 头条域 toutiao.com，需**头条独立登录态**（fanqie cookie 不覆盖）；无登录态就给文案包+发布指引，或用户开 Edge 9222 后接管
- 规则：每天 ≤10 条；审核不过=删除重发（勿修改）；配「文字截图」规避重复发文限制
- 文案包模式：钩子式文案×N + 正文开头截图（PIL 生成手机截图样式）——模板见 $WORK_DIR\小说\短故事\微头条文案包.docx
- 热榜风向（douyin_hot_list 实测 22 条）：重生/复仇/打脸占 64%，开头 100 字定生死，冲突要「日常+离谱」；纯爱/BL 不在这个榜（走另一流量池）

## 目录规范 · 样本模板（2026-09-14 用户明示"留一个当样本，后面整理都参考他"）

短故事目录**完整版标准结构**（能当模板的，后续作品照此建）：

```
<书名（超短|中短）>/
├── 正文.docx
├── 设定.json
├── 封面.jpg
├── 微头条/
│   ├── 微头条文案.txt
│   ├── 片段1.jpg
│   ├── 片段2.jpg
│   └── 片段3.jpg
└── (可有 交付说明.md / 微头条文案包.docx)
```

- 正文.docx + 设定.json + 封面.jpg + 微头条/（文案+3图）= **四件套齐全才算完整版**
- 已发布/挂掉的短故事只留一个结构最全的做样本，其余归档至 `_归档\小说-已删\`
- 新书立项时以样本目录骨架为模板，复制结构替换内容

### 目录规范（日常遵行）
- 每篇作品文件夹**只留** `正文.docx + 封面.jpg`，正文只交付 word
- 微头条内容放 `微头条\` 子文件夹：微头条文案.txt + 片段1/2/3.jpg（**至少 3 张配图**，取正文开头钩子/转折点/金句结尾三段做手机截图样式）
- 设定.json/正文.txt/.bak/.progress.json 等中间产物一律归档 `_源文件\<书名>\`；根目录不堆杂项
- 文案/文档交付用 **docx/txt**（用户 md 打不开）；每篇微头条文案 3 条，未签约的标注"待签约后再发"
- 排版 docx 已含：首行缩进2字符/宋体小四/1.5倍行距/标题黑体（build_docx.py）

## 规则
- 对外发布/签约操作由用户亲自执行，AI 准备内容+同步草稿+给指引
- 用户明确要求「直接存在番茄草稿先」=授权 AI 创建草稿/提交评估（非发布）
- 长篇（novel-workflow 领域）扩写后 AI 味回升：deslop_check 出现■重级章用 purge_docx.py 二次清理（只改毒句≥2或密度>8段，台词保留；段均句>5但禁词低=长段落误判非 AI 腔，保留）
