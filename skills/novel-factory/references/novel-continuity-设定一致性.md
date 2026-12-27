<!-- 原创技能 novel-continuity（2026-11-20 并入；逐字保留下沉） -->

## 原 `novel-continuity`（2026-11-20 并入）

> 蒸馏技法卡与维护设定档都是生产线伞的子功能（老板 2026-11-20 令合并）

### 原文

批量写作最大的损耗不是文笔，是崩设定。一本 30 万字的书分 20 次生成，模型每次只看得到局部，人物位置、持有物、称谓、没回收的伏笔必然漂移。本技能强制用文件做外部记忆。

## 目录约定（每本书一个目录）

```
books/<book_id>/
  meta.json            # 平台、语种、目标字数、每章字数区间、题材标签
  bible/
    characters.json    # 人物：姓名/别名/外貌/立场/关系/禁忌（不能写什么）
    world.md           # 世界观硬规则、力量/社会体系、不可违反项
    timeline.md        # 时间线，标注章节锚点
    glossary.json      # 中外译名对照，出海书必填
    state.json         # 【关键】截至最新章的状态快照
  chapters/ch001.md    # 章节正文，三位以上编号，零填充
  plans/ch001.md       # 该章的章节计划（写正文前必须有）
```

## state.json 必填字段

```json
{
  "last_chapter": "ch042",
  "pov": "林昭",
  "characters": {"林昭": {"location": "临安城西", "state": "左臂伤未愈", "knows": ["密信内容"]}},
  "open_threads": [{"id": "T007", "desc": "玉佩去向", "opened_at": "ch012"}],
  "resolved_threads": ["T003"],
  "do_not_repeat": ["ch038 已写过雨夜告别，不得再写同类场景"]
}
```

## 硬性流程

1. **写章前**：必读 `meta.json`、`bible/characters.json`、`bible/world.md`、`bible/state.json`。不读就动笔视为违规。
2. **先出计划**：写 `plans/chNNN.md`，列本章目标、出场人物、时间地点、推进/回收哪些伏笔、章末钩子。计划未落盘不得写正文。
3. **写正文**：只依据已落盘状态推断，禁止凭印象补设定。需要新增设定时，先改 `bible/`，再写正文。
4. **写章后**：立刻更新 `state.json`（位置、伤势、知情状态、新开/已收伏笔、`last_chapter`），并在 `do_not_repeat` 里记一句本章用过的强意象，防止批量生成时反复套用。
5. **交付前**：跑 `novel-factory` 技能里的章节质检脚本 `check_chapters.py`，全绿才算可出货。

## 并行产出的铁律

- 同一本书**禁止并发写 `state.json`**。按卷串行，或让每章先写自己的 `plans/` 与 `chapters/`，最后由一个进程统一合并状态。
- 多本不同的书可以并行，但 `bible/glossary.json` 若共用术语表，需只读不写。
- 章节编号一经分配不复用；废弃章节改名 `chNNN.abandoned.md` 留档，不要删号，否则编号连续性校验会误报。

## 出海书额外要求

- 所有专有名词先在 `glossary.json` 定死中英对照，正文与译本都只能查表，不得临场另译。
- 中文版和英文版各维护一份 `state.json`；情节可以相同，但称谓、敬语、时间表达按目标市场单独记。

