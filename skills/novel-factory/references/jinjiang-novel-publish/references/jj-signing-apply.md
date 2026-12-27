# 晋江申签申请实操（2026-09-01 实测）

## 入口
- 后台【写作】菜单 →「我要签约」= https://my.jjwxc.net/backend/contract.php
- 页面需先点击「电子签约合同」（js: sign_blockUI()）才会弹出 blockUI 实名验证弹窗

## 实名验证弹窗
- 输入框：`input[name=signidcardtrim]`（type=text 可见），`showidcard` 是 hidden 同步框
- 证件号由用户本人提供（如 [已下架，见 _设定\晋江签约材料\]），本地脚本传参填充，**不打印到日志**
- 验证成功 → 弹窗关闭，申签表单（textareas）才渲染出来；失败提示「请输入完整的证件号」

## 表单字段（textarea name → 含义）
| name | 含义 | 字数限制 |
|---|---|---|
| articlebrief | 文章简纲 | 50-300字 |
| persona | 主角人设特点 | ≤50字 |
| innovate | 文章创新之处 | ≤50字 |
| novelhighlight | 吸引读者看点 | ≤50字 |
| good | 擅长题材+保证更新时间 | - |
| novelOtherText | 申签文是否外发的补充说明 | |
| workcontentText | 工作是否与写作有关的说明 | |
| signOtherText | 其他平台发布过 的说明 | |
| prioritynote | 优先权条款 说明 | |
| exclusiveText | 独家保证 说明 | |

## radio 组（value 语义）
| name | 选项 |
|---|---|
| adult | 1=已成年 / 0=未成年 |
| novelOtherRadio | 1=申签文在其他网站发布过 / 0=否 |
| workcontentRadio | 1=工作与写作有关 / 0=无关 |
| signOtherRadio | 1=其他平台发布/连载/签约过 / 0=否 |
| prioritytype | 1=其他平台协议有优先权条款 / 2=无 |
| exclusiveRadio | 1=可以保证五年晋江独家 / 0=不能保证 |

## 文本输入
- authortruename（真实姓名，实名自动带出）、card（证件号，脱敏）、carddeadline（证件有效期 年-月-日）
- phone / authorPhone（本人手机号）、emergencyuser / relationauthor / emergencyphone（紧急联系人，不可填本人）
- 上传手持证件照（用户本人操作或提供图片路径）

## 数据敏感度分级
- **AI 可填**：简纲/人设/创新/看点/擅长题材、选签约文章、已成年、申签文未外发、工作与写作无关
- **AI 可填但需如实告知**：signOtherRadio=是（用户番茄有连载+签约短故事）→ signOtherText 填「曾在番茄小说发布连载作品并签约短故事，均非独家限制」
- **必须用户拍板**：prioritytype（番茄协议有无优先权）、exclusiveRadio（晋江五年独家=不能再更番茄，影响现行连载）
- **必须用户提供**：证件有效期、本人手机号、紧急联系人、手持证件照

## 袭写文本模板（本会话通过审阅的版本）
### 简纲（228字）
沈家千金沈念被真千金沈明珠当场戳穿身份、扫地出门，身无分文流落江桥。她用仅剩的钱盘下一家濒临倒闭的甜品店，凭招牌栗子挞重开"椰朵"，从首日排队到直播翻盘，把一家小店做成排队网红、连锁品牌。真千金三番上门踩店、抢生意，她迎头痛击，越斗越强；商界新贵陆知行被她的手艺和倔强吸引，从供货合作到并肩创业，暗中替她追查身世——一把银勺上的刻字，指向沈家藏了多年的秘密。当她终于站回沈家门前，才发现"假千金"三个字背后另有隐情，而真正抛弃她的人，正等着她回去亲手翻盘。

### 人设（50字踩线）
沈念：被扫地出门的假千金，手艺过硬，嘴硬心软，靠栗子挞翻身；陆知行：甜品少东家，冷面热心，暗中护她。

### 创新点（41字）
美食经营×真假千金×身世悬念三线缝合，女主靠手艺和商业头脑逆袭，每章一个爆单钩子。

### 看点（33字）
真假千金打脸爽感，直播翻盘出圈，不靠男人靠手艺，排队爆单商战密集。

### 擅长题材+更新时间
擅长现代都市、美食经营、真假千金类题材；可日更3000字左右，稳定连载。

## 脚本
- $WORK_DIR\小说\scripts\jj_sign_*.py（verify/fill 系列），playwright 连 CDP 9222
- CSS 选择器坑：radio 的 value 选择器必须带引号 `input[name="adult"][value="1"]`，裸数字值非法
- 填 textarea 用本地脚本原生 setter + input/change 事件（playwright fill 对部分 form 也可以，React 受控组件用 setter 稳）
