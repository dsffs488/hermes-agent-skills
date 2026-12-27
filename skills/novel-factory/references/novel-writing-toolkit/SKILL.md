---
name: novel-writing-toolkit
description: "小说线开源整合落地：敏感词自查/伏笔追踪/角色状态机/auditor门禁/伏笔发现五脚本（工具\\脚本\\小说\\）。"
whenToUse: "要用小说线五脚本做敏感词自查、伏笔追踪、角色状态与门禁时用。"
---

# novel-writing-toolkit

> 来源：开源学习 novel-writing 线整合（2026-09-23）。学习报告：`$WORK_DIR\工具\开源参考\学习报告\novel-writing.md`
> License：novel-master（MIT）✅已改造落地；词库 Apache-2.0 ✅直接用；AI_NovelGenerator/NovelForge（AGPL）⚠只借鉴思路不碰代码；ai-novel-lab 正文不引用只学 SOP。

## 落地脚本（`工具\脚本\小说\`，全部已冒烟验证）

| 脚本 | 防什么 | 用法 |
|---|---|---|
| `check_sensitive.py` | 发布后被平台锁 | `python check_sensitive.py <章节txt/docx/目录> --platform fanqie\|jinjiang`；exit 1=有阻断词 |
| `track_foreshadowing.py` | 伏笔烂尾 | `add/list/check/resolve/export` 五命令，数据在 `<书目录>\设定\追踪\伏笔.json` |
| `char_state.py` | 角色吃书/提前知情 | `init/update/show/bus/pull`，状态在 `<书目录>\设定\角色状态\<名>\state.json` |
| `auditor.py` | 章节设定崩坏 | `python auditor.py gate <书目录> <章号>`，四维检查 geo/foreshadow/dead/version，exit 1=BLOCK |
| `find_foreshadow.py` | 漏埋伏笔 | 正则起候选清单，人工确认后 `track_foreshadowing.py add` 登记 |
| `convert_wordlists.py` | — | 词库源更新时重跑的一次性转换工具 |

词库：`工具\脚本\小说\词库\`（houbb 主库 64,419 词 + 分类词表 + 白名单，见 词库说明.md）。

## 写作流水线新增两环（并入每章收尾）

写完一章 → ①`check_sensitive.py`（发布前必跑）→ ②`find_foreshadow.py` 扫新埋伏笔候选 → ③`char_state.py update`（角色状态+信息边界）→ ④`track_foreshadowing.py check <章>`（伏笔预警）→ ⑤`auditor.py gate`（门禁，BLOCK 则修完再交付）。

## 核心机制（自 novel-master/NovelForge/AI_NovelGenerator 提炼）

1. **伏笔数据模型**：编号 fp-001/类型/层级/埋入章/预期回收章/回收状态。check 预警窗口=预期章±2；超期 exit 1 阻断。
2. **角色信息边界（known_info_boundary）只增不减**：角色"当前知道什么"逐章追加，从机制上防"角色提前知道剧情"。
3. **版本化快照**：角色状态每次 update 前整体冻结进 snapshots[]，可回滚；auditor 校验版本单调性（防手改坏数据）。
4. **情节总线（plot bus）**：每章事实 `{chapter, facts:[{type,who,to,note}]}` 入总线；位移事实无"过渡"注记=geo red；死亡角色复现=red。
5. **正文抽取角色动态**（NovelForge 思路，AGPL⚠）：写完一章让 LLM 抽"谁在哪/关系变化/物品归属"回写角色卡——是手动 update 的自动化方向，后续可做。
6. **滚动摘要**（AI_NovelGenerator 思路，AGPL⚠）：下一章上下文=细纲+最近3章+全书 summary.md，不塞全文。
7. **写作前四步检索**（ai-novel-lab SOP）：章纲细纲 → progress 确认 → 最近3章 → summary.md，再动笔。
8. **敏感词口径**：政治/涉枪爆=最高优先级阻断；晋江对色情/广告特别敏感（--platform jinjiang 加强）；检测只拦已知雷区，发布前仍需人工通读；误报往 `词库\whitelist.txt` 加。

## 已知限制

- 平台机审词库不公开，脚本只能拦"已知雷区"。
- houbb 词库偏通用风控（大量网址/赌博词），网文场景可按 tags 精简；白名单机制防误伤。
- find_foreshadow 误报在所难免，只做候选起清单。
