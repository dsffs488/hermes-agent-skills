# HopWriter 上传章节与申签（可执行通道）

签约是钱线的唯一入口，而平台前端有两处会把自动化卡死：上传弹窗点不动、申签接口名猜不到。本文给的是实测能跑通的两条路。

> token 取法：`localStorage.getItem('access-token')`（约 53 字符）。
> `api.hopwriter.com` **直连即可**，不需要代理；带代理反而偶发 SSL EOF。
> 所有请求头：`Authorization: Bearer <token>`、`Accept: application/json`，POST 另加 `Content-Type: application/json`。

## 一、先看门槛：不够章数连申签按钮都不给

```
GET /refactored-api/fiction/meet-signing-condition
```

返回数组，每项关键字段：

| 字段 | 含义 |
|---|---|
| `isSignable` | 当前能否申签 |
| `isChapterCountMet` | 章数是否达标（0 = 不达标） |
| `requiredChapterCount` | 门槛章数——**每本书单独定，不能按类型名猜**（实测见过 `短篇` 类要 30 章、也见过 `短篇` 类只要 10 章）。以 API 返回值为准 |
| `signRejectCount` | 历史被拒次数 |
| `maxApplySignCount` | 重申次数上限（通常 34） |

**判据**：书不在 `meet-signing-condition` 数组里 ⇒ 卡片上没有 `Reapply Contract` 按钮，点哪里都没用。缺章的书补到 `requiredChapterCount` 后刷新页面按钮才出现。被拒后无法重申，八成是章数不达标，**不是账号被封或冷却期**。

**⚠ 别把「够 10 章」当默认门槛**：本 session 实测 HSW 建成 `sizeType=1 短篇` 却 `requiredChapterCount=30`、`chapterCount=10`、`isChapterCountMet=0` `isSignable=false`——稿子改得再好也投不进去，差的是 20 章不是文笔。**动手改稿前必先调 `meet-signing-condition` 确认这本书当前 isSignable；不可申签就先别投入改稿，直接把 `requiredChapterCount - chapterCount` 的缺口和老板说清，让他决定补章还是转投无门槛平台（Inkitt 之类）。**

**⚠ 线上章数 ≠ 本地存稿库存——判断「还要写几章」前必须先查本地**：后台 `chapterCount` 只反映「已上传到平台」的章数，不代表「已经写完」的章数。本 session 实测 HSW 线上显示 10 章，据此以为要补写 20 章，结果本地章节目录 (`$WORK_DIR\写作\Hopwriter7-HisSwornWitness\chapters\`) 已完整 30 章 6 万词，只是 11–30 章写好了没上传——差点白写 20 章。**凡遇到「差 N 章」缺口，先 `ls`/`wc -w` 本地章节目录确认到底有没有存稿、总词数多少，再决定是补写还是补传。**

**⚠ 存稿可能在 `$AGENT_HOME` 家目录之外**（如上述 `$FILES\…`）：按家目录红线，**别在原位改/删**，处理时先复制一份到 `$AGENT_HOME` 内再动。

## 二、上传章节：走 API，不要碰弹窗

前端 Upload 弹窗里的 `Upload` 按钮在多层 `.n-modal` 结构下事件被吞：JS `click()`、`dispatchEvent`、坐标点击全部零网络请求，弹窗也不关。别在这上面耗时间。

```
GET  /refactored-api/fiction/chapter/list?fictionId=<fictionId>&page=1&page_size=50
     → data.list[].{id, idx, title, words, status_text, user_updated_at}、data.total、data.draft_chapters

GET  /refactored-api/fiction/chapter/get?chapterId=<chapterId>
     → data.{id, title, content, idx, words, fiction_id, status_text, ...}
     注意参数名是 chapterId（写成 id= 会 404；写成 chapter_id 会 422）

POST /refactored-api/fiction/chapter/save
     body: {fictionId, chapterId, title, content}   → 更新该章，返回同一个 chapter_id
     body: {fictionId, title, content}              → 新建一章，追加到末尾
```

验证更新：POST 返回的 `data.chapter_id` 必须等于传入的 `chapterId`；随后 `chapter/get` 回读 `content` 开头与结尾，确认是新稿而不是旧稿。

**新建前先查 idx**：`chapter/list` 里的 `idx` 集合就是已存在的章号，按它跳过已传的，避免重复建章把章号顶乱。

**每章词数硬限制 300–4000**，超了上传成功但编辑看不到；上传前先按 `len(content.split())` 门控。

**⚠ 新建章（POST save 不带 chapterId）只存成草稿，不是上线了**：返回 `chapter_id` 后 `chapter/list` 里该章 `status=1`、`status_text=Unpublished`、`audited_at=null`。发布两条路，走任一条即可：

- **API（免浏览器）**：`POST /refactored-api/fiction/chapter/submit-audit`，body `{fictionId, idx}` → `{code:200}`，状态 `Unpublished` → `Pending Review`（见 `oversea-publish/references/hopwriter-operations.md` §发布章节）
- **UI（本轮实测约 10 秒过审）**：`#/stories` → 含书名卡片点 `Edit` → 弹窗左侧点该章行（叶子节点 `textContent === 'Chapter N  Title'`）→ 按钮栏出现 `Publish` → 弹窗 `Confirm` → 状态变 `Under Review` → 自动过审 `status=5` `Published`、`audited_at` 落值。同栏还有 `Publish all` / `Save as draft`

**真值回读**（弹窗文字不算证据）：`chapter/list?fictionId=…&page=1` 第 1 条 = 新章 idx 且 `status=5` / `Published` / `audited_at` 非空；`fiction/get` 的 `chapterCount`、`words` 同步增加，`lastAuthorUpdatedAt` 更新为当天。

`chapter/list` 的 `page_size` 不生效（固定 20 条/页，最新在前，用 `data.total` 翻完）——见 `oversea-publish/references/hopwriter-operations.md` §分页坑。

## 三、平台正文格式：单换行分段

`content` 用 `\n` 分隔段落（不是 `\n\n`）。从 markdown 稿转过去时按 `\n\n` 切段、再用 `\n` 拼回；反过来把 `\n\n` 直接塞进去，线上会出现空行翻倍或段落塌陷。

标题与正文分离：`title` 字段放章节名（自带「Chapter N」前缀），`content` 不要重复标题行。`Author's note:` 这类首行注释属于 `content`，改写正文时必须原样保留在首行。

## 四、申签：只能走 UI，五步流程

申签接口名是前端变量拼接，`/fiction/apply-sign`、`/fiction/sign/apply`、`/fiction/signing/apply` 等直猜的全是 404。**不要继续猜，直接点卡片上的 `Reapply Contract`**。

弹窗五步，每步底部按钮位置固定（右下角，Confirm/Next 在同一 x）：

| 步 | 内容 | 动作 |
|---|---|---|
| 1 | Type of Contract | 选 **Exclusive**（老板红线：一律签独家）。两个选项各有一个 `Go for it`，取**第一个**（坐标 x 更小的那个） |
| 2 | Select editor | 选**原责编**（书卡片上的 Book Editor）——他拒过稿、知道这本书，比随机分配强。radio 是 `.n-radio__label` |
| 3 | Book information | 通常已预填（封面/章数/字数），直接 Next |
| 4 | Personal information | **平台账号里已存**：真实姓名拼音、笔名、生日、国籍、城市、证件正反面图、签名图、邮箱。**先读表单 value 再用**，一个字段都不要自己编 |
| 5 | Submit | `Confirm` → 显示 “Submitted successfully / Awaiting a decision” |

第 4 步若某张证件图缺失，让老板提供文件——身份材料不能代为填写或编造。

## 五、提交后必做真值回读（弹窗不算证据）

```
GET /refactored-api/fiction/list?page=1&page_size=10
```

看这本书的：

| 字段 | 审核中应有的值 | 被拒时的值 |
|---|---|---|
| `signStatus` | **2** | 5 |
| `processStatusLabel` | **Signature under review** | Signing failed |
| `editorName` | 选中的编辑 | — |

`signApplyAt` / `signingStartAt` 可能仍为 null（要等编辑受理后才填），**不能拿它判失败**。

## 六、页面白屏的处理

反复 reload 同一个标签后 Vue 可能挂载失败：`document.title` 正常、`body.innerText` 长度为 0、卡片数 0。此时 reload 无效，**开一个干净标签**：

```python
ver = json.load(urllib.request.urlopen("http://127.0.0.1:<port>/json/version"))
ws = websocket.create_connection(ver["webSocketDebuggerUrl"], suppress_origin=True)
ws.send(json.dumps({"id": 1, "method": "Target.createTarget",
                    "params": {"url": "https://www.hopwriter.com/#/stories"}}))
```

然后 `Cdp(..., target_id=<新 targetId>)` 连新标签（`工作区/scripts/fanqie/cdpkit.py` 已支持 `target_id=` 参数）。同域 localStorage 共享，登录态不会丢。

页面首屏要等：卡片区常常要 8–15 秒才渲染出 7 张 `article.work-card`，`body` 有时先出 450 字符的空壳。**轮询卡片数**比等固定秒数可靠。

## 八、签约书的更新义务：§4.4 一个月死线

合同 §4.4「超过一个月不更新可能下架」→ 死线 = `lastAuthorUpdatedAt` + 30 天。**已签约的书停更是钱线第一位事故**，每日盘点第一行就要打它的「最后更新日 / 停更天数 / 死线 / 版税」。

- 巡检：`py 工作区\scripts\写作\签约书巡检.py`（已接进 `每日赚钱.py`，停更 ≥7 天退 2；`--json` 结构化；落盘 `工作区\_数据\签约书巡检.json`）
- 已签约真值：`fiction/list` 里 `signType==2` 或 `signStatus==3`（别用 DOM 文案 / `signingStartAt` 判）
- 停更天数用 `lastAuthorUpdatedAt`（`YYYY-MM-DD HH:MM:SS` 字符串），版税用 `royaltyIncome`（$ 计）
- token 存 `工作区\_数据\hop_tok.json`（`token` + `ua`）→ 直接 `urllib.request` 打 `api.hopwriter.com`，**不用开 9334 浏览器**（巡检和盘点走这条）

**账本里一条是 blocked ≠ 这本书没活干**：账本写「等编辑回信」时，书本身仍可能「停更 20 天 / 本地存稿没传 / 死线快到了」——盘点只读账本状态就会报「没有可推动的」。下结论前先按上面查一遍签约书实状态；以「已签约」排钱线第一位 → `references/交付口径与钱线巡检.md`。

## 九、拉回线上章节正文（改稿对象）：优先走 `chapter/get` API

要把某章拉回本地改稿，**首选第二节的 `GET /refactored-api/fiction/chapter/get?chapterId=`**（拿 `content` 字段，一次到位、干净）。

**不要用「点卡片→点章节→刮 innerText」这条路**——它在 SPA 编辑器里极不稳（本 session 实际踩过）：点 `article.group` 里的 `Edit` → 再点 `li.flex` 章节行，页面会先导航回 `#/overview`，正文 DOM 时快时慢；用固定 `sleep` 大概率抓到空壳或 `<style>` 的 CSS 文本。若实在只能用界面刮（API 拿不到），唯一靠得住的写法是**轮询等待正文出现**，不要等固定秒数：

```jso
// 反复执行直到返回非空；用该章特有专名（角色名/地名）作命中词，别用泛词
(()=>{const all=[...document.querySelectorAll('div,p,section,main')];
  const pr=all.filter(e=>{const t=(e.innerText||'');
    return t.length>800 && (t.includes('Obregón')||t.includes('Marisol'));});
  return pr.length? pr[pr.length-1].innerText : '';})()
```

而且**点开的若是书详情页的简介区，innerText 可能拿到的是 synopsis 而不是正文**（本 session 中第 2 章就误抓成简介）——命中词必须用*该章独有*的细节（如看守所地址 “80 29th Street”、章内物件），不能只用主角名（每章都有）。
