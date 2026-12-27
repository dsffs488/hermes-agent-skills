# 故事DNA提炼
## 职责
在任何重写之前，先把"必须保留的"和"可以重建的"分开。
## 输入
- 原始小说/大纲/点子（必需）；
- 可选：必须保留的角色、结局、背景、能力。
## 工作流程
1. 把故事压缩成一句话。
2. 识别主角想改变什么、什么在阻止这个改变。
3. 区分设定装饰与因果规则，只保留后者为 canon。
4. 标记主角的优势（金手指）及其边界：它做不到什么、不能预测什么、不能控制什么。
5. 找到能支撑数百章的"可重复张力引擎"。
6. 标记不可协商的 canon 与可丢弃元素。
## 质量门槛
- 主角欲望不能等于"变强"，必须回到"力量为什么对他重要"的人性原因；
- 阅读承诺（reading_promise）脱离设定列表也必须成立；
- 结局必须从早期引入的核心问题生长出来，不能凭空收尾。
## 失败模式
- 设定倾倒 → 继续压缩；
- 只有力量没有故事 → 恢复力量背后的人性动机；
- 优势无边界 → 定义金手指不能携带、预测、控制的东西。
## 输出
```yaml
story_dna:
  one_sentence_story: ""
  protagonist:
    identity: ""
    initial_state: ""
    desire: ""
    fear: ""
    false_belief: ""
    edge: ""
    limitation: ""
  core_conflict: ""
  core_question: ""
  reading_promise: []
  must_keep: {}
  expendable_elements: []
  escalation_engine: ""
  ending_direction: ""
completion:
  status: completed
  next_stage: 叙事机制重构
  blocking_issues: []
```
将 story_dna 保存为 `output/novel-project/01_story_dna.md`。信息充分时不要以提问收尾；只有缺失信息会导致根本性错误时才写入 blocking_issues。
