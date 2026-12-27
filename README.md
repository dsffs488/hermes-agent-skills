# hermes-agent-skills

给 Hermes Agent 用的一套**技能库**（skill = 带脚本的 Markdown 工作流）。作者把自用的一套体系脱敏后开源，回馈社区。

> 脱敏说明：本仓只保留通用方法论类技能，**个人业务类（客户报价结算、账号运营、个人资产、邮箱/微信取证、代理订阅等）已剔除**；路径用占位符（`$HERMES_DATA`、`$WORKSPACE`、`$SKILLS`、`$AGENT_HOME`、`$WORK_DIR`、`$VAULT`），跑之前请替换成你自己的目录。

## 目录

- `skills/<name>/SKILL.md` — 技能入口（frontmatter: `name` / `description`；正文是触发条件与做法）
- `skills/<name>/scripts/` — 该技能的确定性脚本（Python / PowerShell）
- `skills/<name>/references/` — 细则、样本、子技能
- `scripts/secret-scan.sh` — 提交前扫描（key/token/手机号/邮箱/本机路径）

## 怎么用

1. 把 `skills/*` 拷到你的 Hermes 数据目录：`$HERMES_DATA/skills/`
2. 重启会话，技能按 `description` 自动被检索加载
3. 脚本按 `py <绝对路径>` 调（Windows 上 `py` 指 3.13），先看每个技能的 `SKILL.md` 再跑

## 技能一览（22 个）

| 技能 | 作用 |
|---|---|
| `charter-gate` | 项目章程：立项边界/验收口径/预算/停机线，active 才能拆卡。 |
| `dev-workflow` | 开发工作流：写方案/验证 spike/系统化调试/MCP 构建/桌面 DOM 自动化。触发：写实施计划、做技术验证、排查难复现的 bug、搭 MCP server、桌面 DOM 自动化。技能沉淀走 skill-forge。 |
| `en-novel-serial` | Use when 英文小说出海连载生产：立项、并行派工写正文、主agent机检、交发布件。 |
| `finish-gate` | 任务闸门：每轮必须以完成/等待/阻塞三态之一收尾，禁止干一半悄悄停下；完成前必须查在办账本与检查点无未完成项。触发：收尾、完成、交付、等待、卡住、没干完、半途停下、插话打断。 |
| `hardware-buy` | Use when 买电脑/设备选型或装本地AI工具：GPU红线、镜像源、venv隔离。 |
| `kanban-bus` | Use when 查任务进度/派工/看板卡住。看板即派工总线。 |
| `media-gen` | AI生图(ComfyUI/通义万相)/PS合成/AI音乐(ACE-Step/海绵)一站式。 |
| `memory-system` | 记忆与上下文：会话开读 L0、新事实按四层落盘、先检索事实库再读；长会话压缩与 checkpoint。触发：记一下/记住/以后都用/上次说的/查历史/整理记忆/库很乱/压缩上下文/交接。⚠技能库的沉淀与体检走 skill-forge。 |
| `model-pack` | 模型包：档位真值、换档一条命令、查价、硬规则；细则在 references。 |
| `novel-factory` | 小说生产线伞技能：立项与平台登记查重、写正文与去AI味、机检门禁、docx 交付、番茄/七猫/晋江发布与对账。只做路由与硬规则，做法细则在 references/ 子技能按需读。 |
| `obsidian-notes` | Obsidian 知识库维护：入库规则、内容审计与重构、插件、台账。要记笔记、审库、重构结构、装插件时用。 |
| `office-fix` | Office 文件疑难修复：docx/xlsx 的 zip 级微创（改 XML 别重排版）、WPS DISPIMG 内嵌图提取、损坏文件修复、渲染后逐页验收。触发：Office 打不开/图显示不出来/排版被改坏/要嵌图。 |
| `qm-style-gate` | 七猫短故事过文风门禁：qm_style_gate.py 的判据、常见不通过原因与改法。投七猫短故事前自检时用。 |
| `resource-guard` | 内存吃紧、机器卡死、进程堆积的取证与清理：查占用、清残留、压缩会话库、防复发。机器变慢或卡死时用。 |
| `security-review` | 按信任边界做安全审计：找真漏洞、给源证据与复现、给最小修复；默认只给指导不自动全审。审代码、权限或密钥暴露时用。 |
| `skill-forge` | 把做过一次的任务沉淀成可复用技能；整理技能库（超长、断链、重复 description、过期候选）。触发：沉淀/复盘/这套流程存一下/以后都这么干/要不要做成技能。 |
| `station-roster` | 经理编制与派工：6 工位、任务→工位路由、看板建卡、招人算账、防自己干硬闸。 |
| `system-audit` | Use when 体系该不该动/价格变了/本体升级后。一条命令查全套。 |
| `team-protocol` | 经理协同协议：拆卡判据、六要素任务书、锁、台账、防撞。多工位协同前必读。 |
| `vision-fallback` | 看图任务的方法与坑：主模型说「看不了」时怎么证伪、omni 与 OCR 怎么分工、幻觉和置信度怎么防。触发：看图/读图/截图/视觉不可用/模型不支持图片/版面判断/红框圈在哪；纯 PDF/扫描件取字走 ocr-and-documents，本文只管「模型看不了图」的兜底。 |
| `win-ops` | Windows 终端/装工具/GUI 自动化/蓝屏与崩溃 dump 取证/显示故障/磁盘整理一站解决。触发：终端怪问题、装软件、模拟点击、蓝屏或崩溃取证、显示异常、清理磁盘。机器变慢、内存吃紧、进程堆积走 resource-guard。 |
| `work-dispatch` | 派活总则：自己干还是派、派给谁、任务书与验收；含经理/子代理不工作诊断。 |

## 设计取向（为什么这么写）

- **单一真值**：模型档位、价格、门禁这类会变的东西，只在配置里存一份，文档只写指针——抄副本就是事故的开始。
- **能算的用脚本，不调模型**：机检、计数、比对一律 Python；模型只做判断与写作。
- **派工按产物去向**：机械活自带答案的脚本干；短结论派便宜模型；要迭代的落卡给"工位"。
- **三道收尾态**：完成 / 等待 / 阻塞——禁止干一半悄悄停下。

## 许可

MIT（见 `LICENSE`）。欢迎提 issue 与 PR。

## 未开源的技能与理由

本仓只收 2026-12-27 重写过的自建技能（22 个）；如需看未入库技能名单见本节。

未纳入本仓的技能分三类（以下只列技能名与类别理由，不含任何密钥、邮箱地址、token、内网地址或账号名）：

### 1. 个人业务/账号类（不公开）

- `asset-book`（个人资产台账与报数流程）
- `construction-settle`（工程结算，含客户与项目报价/结算数据口径）
- `fanqie-ops`（番茄平台账号运营）
- `oversea-publish`（海外平台账号发布）
- `platform-pick`（面向个人项目的平台选择口径）
- `social-posting`（社交账号发布运营）
- `wechat-export`（微信聊天/账号数据导出）
- `mail-ops`（邮箱账号运维）
- `qiniu-maas`（七牛 MaaS 账号模型服务）
- `proxy-setup`（本机代理订阅与直连配置）
- `office-install`（与本机 Office 部署环境绑定的安装/卸载流程）

理由：直接绑定个人资产、客户业务数据、平台账号运营或本机特定环境，不属于通用方法论，按本仓脱敏原则不公开。

### 2. 含本机账号/凭证流程（硬要求剔除）

- 重点点名（与第 1 类重叠，不重复计数）：`mail-ops`、`qiniu-maas`。
- 同属此类流程、一并剔除：`social-posting`、`fanqie-ops`、`oversea-publish`、`wechat-export`、`proxy-setup`（均见第 1 类名单）。

理由：这些技能的流程涉及账号地址（邮箱/平台后台/服务接入地址等）以及凭证读取流程（密钥、登录态、cookies、令牌从哪里读、怎么注入脚本）。按「不把密钥暴露到社区」的硬要求，连同账号地址与凭证读取链路整体剔除，只做通用指针的也不单独入库。

### 3. Hermes 内置/第三方技能（非自建，不入仓）

- `autonomous-ai-agents/*`
- `productivity/*`
- `research/*`
- `software-development/*`
- `web/*`
- `humanizer`（已核实目录存在）

理由：属于 Hermes 自带或上游第三方捆绑技能（非作者自建体系产物），有其各自的归属与许可证来源，不复制进本自建技能仓。

### 4. 分类占位目录（不是技能）

- `apple`、`creative`、`media`、`note-taking`、`social-media`：这 5 个目录下只有 `DESCRIPTION.md`、没有 `SKILL.md`，是分类说明占位，不算技能。

合计核对：本机技能顶层目录 **44 个** = 本仓收录 **22 个** + 未开源 **22 个**（业务/账号类 11 + 第三方自带 `humanizer` 1 + 第三方技能组 5 + 分类占位目录 5）。
