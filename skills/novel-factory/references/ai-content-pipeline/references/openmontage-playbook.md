# OpenMontage 吸收笔记（AI视频生产系统方法论）

来源：github.com/calesthio/OpenMontage（2026-10-11 审查，84MB，AGPLv3）。**不整体安装**：依赖重（Remotion/Node+venv+75个API provider工具），且它是完整应用不是技能包；AGPL 代码不可搬入闭源产出，方法论自由吸收。本笔记=它的核心机制拆解，葬神棺/漫剧流水线开工时照此改造我们的管道。

## 一、总架构：agent-first，无代码编排器

它的哲学和我们一致：**AI agent 本身就是编排器**，Python 只提供工具和持久化。三层知识架构：
- **Layer 1 tools/**：每个工具自声明 capability/tier/stability/cost/依赖/fallback 链（如 dashscope_tts 的 fallback=[doubao_tts, elevenlabs_tts, piper_tts]），agent 查注册表选型；
- **Layer 2 skills/*.md**：项目惯例——“怎么用这些工具”的导演手册（core/creative/meta/pipelines 四类）；
- **Layer 3 pipeline_defs/*.yaml**：流水线清单——阶段序列、每阶段用什么 skill、允许什么工具、审查标准、成功门。
我们的 ai-content-pipeline 是扁平脚本，可借鉴这种“清单→导演手册→工具注册表”分离：改画风/改供应商只动 YAML 和 md，不动代码。

## 二、标准阶段序列（所有流水线同构）

`research → proposal → script → scene_plan → assets → edit → compose → publish`
每阶段一个 director skill（markdown 说明书）+ checkpoint。**research 是一等公民阶段**：写稿前先搜 YouTube/Reddit/新闻源收集观众问题和趋势角度——我们的漫剧开工前没这步，值得补（抖音爆款分镜节奏调研）。

## 三、Reviewer 自审门（精华，25KB）

每阶段完成后、checkpoint 前强制自审。批评质量按 CHAI 三轴（CMU/Harvard 研究）：
1. **Accurate**：每条发现必须指向具体 artifact 字段/行号/可见帧，指不出来就是在猜测——禁止幻觉式批评；
2. **Complete**：发现一个 critical 就同型扫描全文档“哪里还藏着同类错误”，抓一漏二比不审更坏；
3. **Constructive**：critical 必须附带具体修法（“字幕写'man on the right'，人在左；改成 'the man on the left'”），不只指出问题。
渲染后还有一轮 post-review：ffprobe 校验、抽帧、音频电平分析、**delivery promise 验证**（承诺“30秒横屏1080p”就逐条核），不过不发。
→ 直接可用：我们的漫剧成片交付前加同样的自检清单；novel-ops 章节质检也可套 CHAI 三轴。

## 四、Checkpoint 协议

每阶段产出写 JSON checkpoint（状态+决策日志+成本快照），支持断点续跑、人工审计。两开关定行为：`checkpoint_required` × `human_approval_default` → 打点+等人批 / 打点自动走 / 跳过。**每个创意决策都记录备选方案和置信度**——可追溯为什么选了这个分镜。预算治理写在清单里：budget_default_usd、max_revisions_per_stage、max_send_backs、max_wall_time_minutes，超了就拦。

## 五、character-animation 流水线（葬神棺最对口）

10 阶段：research→proposal→script→**character_design**（剪影/情绪/动作定义）→**rig_plan**（部件/枢轴/层级/约束/姿态）→scene_plan→assets→edit→compose(含QA)→publish。
铁律：“**不许把静图加动效冒充表演**——做不出真动作就上报 blocker 而不是偷偷降级”。角色资源断供时宁可停，不用假动作糊弄。

## 六、视频模型提示词库（可整块抄思路）

skills/creative/prompting/ 有 veo/sora/kling/hunyuan/ltx/grok 六家专属指南 + 通用词汇表。VEO 3.1 示例：14 组件结构（主体/动作/场景/机位/运镜/镜头光学/灯光/基调/艺术风格/…），甜点区 100–250 词，超了不再有帮助。万相可类似建一份“通义万相 prompting 规范”进我们 references。

## 七、安全审查结论

75 个文件含 API 客户端（openai/google/elevenlabs/dashscope等），全部从环境变量读 key（.env 模式），无偷传/无混淆；requirements 干净。真要跑：`git clone + make setup`（venv+Remotion npm），provider key 用现成的 DashScope=Token Plan key。届时建议独立目录跑，别并进 Hermes 技能库。
