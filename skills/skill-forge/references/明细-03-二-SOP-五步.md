## 二、SOP（五步）

### 第 1 步 · 找最近邻

```powershell
python $WORKSPACE\scripts\技能\skill_curator.py check
```

或在候选卡 `new` 时自动打印最近邻技能与重合度。

**重合度 > 0.85 → 不要新建，去改现有技能。**（`improve` 而不是 `create`）

### 第 2 步 · 四选一（AutoSkill 的决策）

| 判断 | 动作 |
|---|---|
| 现有技能已完全覆盖 | **discard** —— 什么都不做，最多给 L2 补一条事实 |
| 现有技能覆盖 80%，缺几个细节 | **improve** —— 直接改那个 `SKILL.md`，版本号 +1，账本记 `absorbed_into` |
| 两个旧技能其实是一件事 | **merge** —— 合成伞技能，旧技能移 `_off`，见技能 `memory-system` 的整理章 |
| 确实全新领域 | **create** —— 走第 3 步 |

### 第 3 步 · 建候选卡（不是直接建技能）

```powershell
python $WORKSPACE\scripts\技能\skill_curator.py new `
  --slug fanqie-daily-publish `
  --title "番茄日更发布" `
  --desc "番茄长篇日更：对账→选章→发布→终验。触发：更新番茄/今天更了没/发到第几章" `
  --body $WORKSPACE\_tmp\候选正文.md
```

- `--desc` 是**唯一凭据**：技能能不能被触发全靠它。写法＝"干什么 + 触发词"，触发词用老板的原话。
- 正文骨架：`## 触发` / `## 步骤`（可直接照做的命令）/ `## 坑` / `## 验收`（怎么证明成功）

**同一流程第二次用到时：**

```powershell
python $WORKSPACE\scripts\技能\skill_curator.py hit --slug fanqie-daily-publish
```

### 第 4 步 · 过门槛转正

```powershell
python $WORKSPACE\scripts\技能\skill_curator.py promote --slug fanqie-daily-publish --dry-run
python $WORKSPACE\scripts\技能\skill_curator.py promote --slug fanqie-daily-publish
```

**硬门槛（脚本会拦）：**

| 门槛 | 值 | 为什么 |
|---|---|---|
| `hit_count` | ≥ 2 | 只做过一次的不算"可复用"，单次踩坑进 L2 就够 |
| `description` | 非空 | 没有描述的技能永远不会被加载 |
| 正文长度 | ≥ 60 字符 | 太短不像流程 |
| 入口长度 | ≤ 15000 字符 | 超了要下沉 `references/` |
| slug 冲突 | 不能已存在 | 已存在就该走 improve |
| description 重合 | ≤ 0.85 | 防两个技能抢同一个触发词 |
| description 写法 | **单行** | `description: \|` 块写法在宿主严格解析 YAML 时**静默失效**（humanizer 曾是 42 个里唯一异类，2026-11-14 已修） |
| 语义门三问 | 全过 | 结构门只查形，这三问查**能不能用**：①描述里有没有能被老板原话命中的触发词？②步骤照着做能不能跑通（命令/路径可执行）？③有没有「怎么证明成功」的验收段？ |

转正动作：备份旧版到 `技能\_备份\<slug>-<时间>.md`（只留 1 份）→ 写 `技能\<slug>\SKILL.md`（`status: active`、`source: curator`）→ 删候选 → 记账。

### 第 5 步 · 报账

```powershell
python $WORKSPACE\scripts\技能\skill_curator.py ledger --tail 10
```

汇报只说三样：**新技能名 / 账本行 / 触发词**。不要说"我学到了很多"。

### 第 6 步 · 重建索引（写完必做，否则查询会骗你）

```bash
python $WORKSPACE\scripts\索引\技能索引.py build   # 465 个文件 → 工作区\_数据\技能库.db
```

`技能查询.py` 查的是那份 SQLite 快照，**不是实时扫盘**。新建技能、新增或修改 `references/` 文件后不重建，查询照旧命中不了，而且会输出一句极具误导性的话：

> 没找到「X」——可能技能库里确实没有，需要自己发明并沉淀。

**照这句行事就会再造一个重复技能。** 判据很简单：跑 `技能查询.py "<刚写进文件的关键词>"`，第一条命中应该是你刚改的那个文件标题；命中不了就是索引没重建，**不是知识不存在**。

同一条适用于：合并／改名／归档技能之后——`技能索引.py build` 是这些动作的收尾步骤，不是可选项。
