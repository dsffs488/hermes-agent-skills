# 技能写审批门（GM 自审 SOP）

启用：config.yaml `skills.write_approval: true`（2026-10-15 老板指定 GM=审批人）。curator 同时开 `consolidate: true`（重叠窄技能自动合并，bundled/hub 技能不动、归档可恢复、永不自动删）。

## 机制（源码核实）
- 开启后所有 skill_manage 写（前台/后台/curator 一律）不直接落盘，staged 为 `pending/skills/<id>.json`（payload=完整操作+summary）。工具返回「Staged for approval」属正常，勿重复提交（会重复入队）。
- GM 审批动作用 python 调框架自带处理器：
  `from hermes_cli.write_approval_commands import handle_pending_subcommand`
  - 看队列：`handle_pending_subcommand('skills', ['pending'])`
  - 看全量 diff：`handle_pending_subcommand('skills', ['diff', '<id>'])`
  - 批准：`handle_pending_subcommand('skills', ['approve', '<id>'])` 或 `['approve','all']`（逐单审完才许 all）
  - 驳回：`handle_pending_subcommand('skills', ['reject', '<id>'])`

## 审批五查（全过才批）
1. 触发词清晰：description 首行自带使用场景，不是名词堆。
2. 合并优先：能进伞技能/域技能就不新开顶层技能。
3. 归位正确：T1 常驻 / T2=skills/ondemand/ / 细则进伞技能 references/<主题>/。
4. 无凭据：payload 里无明文 key/token/密码（红线公理3）。
5. frontmatter 机检：yaml 可解析 + 有 name + 有闭合 ---。

## 节奏
每次收工三件套时清 pending 队列，积压>0=欠账；curator 的 [auto] 件优先人工细审（它是 LLM 产的合并）。

## 硬约束与坑（2026-10-15 实战实证）
1. **description 硬上限 60 字符**（新技能 create）：超了整批 abort 并回滚，报 `Description is N chars — new skills must fit the 60-char system-prompt budget`。写法=触发词在前、一句话、句号收尾；细节全部搬进正文。
2. **批量 op 原子性**：一个 pending 单里任一 op 失败 → 全批回滚，队列**保留**该单。修好根因后先 `reject` 旧单再重提，别在旧单上反复 `approve`（会一直失败）。
3. **能按名 patch 的只有“注册技能”**：注册名 = 技能目录最后一段。伞技能 `references/<主题>/SKILL.md` 下的文件（如 `media-gen/references/ai-image-generation`）**不是注册技能** —— `skill_manage(action='patch', name='ai-image-generation')` 会报 not found，甚至误指向其他 profile 的同名技能。**这类文件用 `patch` 工具直改**（属已授权范围，仍按审批五查自查）。
4. **patch 锚点用文件内唯一的 H1 行**最稳（可跨技能批量，一个 pending 单放几十个 patch op）；全文重写只在万不得已时用。
5. **pending 单里的技能名不得带分类前缀**（2026-10-15 实证）：队列显示 `qianwen-official/qianwen-video-generation` 这种带前缀名 = 提交时用错了名，approve 必报 `Skill '…' not found in active profile` → 整批回滚、队列留单。**注册名 = 技能目录最后一段**（裸名 `qianwen-video-generation`）；`assets.create_dir` 建的分类目录只影响磁盘路径，不进注册名。修法：`reject` 旧单 → 按裸名重新 `skill_manage` 提交。
6. **队列里有“假失败”单**：`diff` 显示 `(patch would fail: Could not find a match for old_string)` 的单，approve 时可能恰好成功（若同批另一单先落盘改了该行）——**失配的最好先 diff 看清再批；先 `reject` 后重提是最稳路径**，反复 approve 只是白跑。
7. **批量 op 里改 `references/` 文件必须显式带 `file_path`**（2026-10-15 实证）：skill_manage 的 patch op 默认目标 = `SKILL.md`——想改 `references/*.md` 却漏填 `file_path`，锚点在 SKILL.md 里不存在 → 报 `operations[N] (patch on '…') failed: Could not find a match for old_string` → **整批回滚**。**判定特征：报错指向 operations[k]，而你用 Python 核过该 old_string 在目标文件里唯一存在 = 就是漏了 file_path。**失败单会留在 pending 队列（内容已回滚），修好后先 `reject` 旧单再重提。`file_path` 用相对技能目录的路径，如 `references/skill-approval-gate.md`。
8. **`write` 只允许四个顶目录**（2026-10-15 实证）：`file_path` 首段只认 `assets` / `references` / `scripts` / `templates` —— 写 `evals/x.json` 报 `File must be under one of: assets, references, scripts, templates` → **整批 abort**（含同批其他技能的 patch 全部回滚）。**评测用例（evals）统一放 `references/evals/<技能名>.json`**。
9. **abort 可能伴随回滚失败 → 必须立刻核目录**（2026-10-15 实证）：本批 abort 时 `ROLLBACK FAILED for 'model-pack'`，报 `[WinError 32] 另一个程序正在使用此文件`（目录被占用），快照留在 temp `skill_batch_*`。**abort 后三查**：①`glob('<技能>*')` 看有无残留 `<技能>.rollback-broken`；②`rglob` 比对文件清单与字节数是否与快照一致；③读 SKILL.md 关键版本号确认未半写。占用根因=杀毒/索引/另一 pending 正在写盘；确认无损后 `reject` 旧单再重提。