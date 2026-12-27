---
name: anthropic-office-lessons
description: "Anthropic 官方 office 四件套方法论吸收笔记。"
whenToUse: "要参考 Anthropic 官方 office 四件套方法论与踩坑清单时用。"
---

# anthropic-office-lessons（Anthropic官方office四件套吸收笔记）

来源：anthropics/skills 的 docx/xlsx/pptx/pdf 四技能（2026-10-11 调研）。⚠️ LICENSE=Proprietary（源码可见非MIT），**只吸收方法论与踩坑清单，不搬代码**。引用其脚本处仅作“参考实现”提示，若日后要移植需先看清许可演进。

## 一、xlsx 公式交付铁律（报价单直接相关）

1. **openpyxl 写公式无缓存值**：写完不重算，pandas / `load_workbook(data_only=True)` / 预览器读到的全是 None。所以“LibreOffice headless 转换重算”必须是出件流水线的一步（我们已有此实践），但要补一条：**重算成功退出码≠文件干净**——`errors_found` 状态也是退出码 0，必须解析 JSON 的 status 字段判清白。“你引入的错误和你继承的错误长得一模一样”——怀疑是旧错要先拿原始文件 data_only 加载对比证明。
2. **先写 2~3 条公式核对取数正确，再铺满整表**。绿色的重算只证明公式“能算”，不证明“算对”——off-by-one 的范围或错行引用会产出毫无报错的错数文件。
3. **新函数兼容红线**（openpyxl 原样写 XML、Excel 内部存前缀，UI 隐藏前缀）：TEXTJOIN/CONCAT/IFS/SWITCH/MAXIFS/MINIFS 必须写成 `_xlfn.TEXTJOIN` 等带前缀形式，裸写=#NAME?。XLOOKUP/XMATCH/SORT/FILTER/UNIQUE/SEQUENCE **一律禁用**：动态数组函数在 openpyxl 写的文件里没有 spill 元数据，只有区域左上角有值，且校验会报 0 错误放过残缺结果。查找用 INDEX+MATCH；排序/筛选/去重在 Python 里做完再落单元格。
4. LibreOffice 解析不了的公式会被**小写回写**——诊断 #NAME? 时的肉眼信号。
5. **跨文件外部引用会丢数据**：`='[1]Returns Analysis'!$B$2` 里 `[1]` 指向磁盘上另一个工作簿。openpyxl 重存先剥缓存值→LO 重算解析不到→#NAME? 并删光链接。改这类文件前先把相关单元格的值从原文件抄出来。
6. 编辑既有工作簿=**遵守它的约定**（凌驾一切通用准则）：先找它的输入格区（字体色/填充色标记），只写输入区，已有公式一格不动；用户的 tab 名/表头/公式写法逐字照办，再优雅的重构算另一道题。
7. 每个假设和硬编码数字要写在**读者看得见**的地方（批注/说明列），不能只在交付说明里。

## 二、docx OOXML 底层编辑（批注/替换类脚本的坑）

8. **Word 把一段文本打碎在几十个 `<w:r>` 里**（修订 id、拼写检查 proofErr、rsid 属性），直接对 document.xml 做查找替换/正则不可靠——目标串经常跨 run。正确顺序：先合并相邻且 `<w:rPr>` 相同的 run、剥 rsid/proofErr，再替换（官方 merge_runs.py 为参考实现；我们的 md→批注 docx 注入链路同样适用）。
9. **批注是六件套不是单文件**：word/comments.xml + commentsExtended + commentsIds + commentsExtensible + people + document.xml.rels 关系 + [Content_Types] 声明 + 锚点 paraId，缺一样 Word 打开就报修复。自查批注注入产物按这张清单点验。
10. 接受全部修订别手写 XML——走 LibreOffice 宏（官方 accept_changes.py 思路）或直接产出干净文本。
11. 库无关的 OOXML 常识（python-docx/docxtpl 同样吃用）：表格列宽要**表级 columnWidths + 每格 width 双写**（DXA 单位，百分比宽在 Google Docs 碎）；列表禁手打 `•` 字符，用 numbering 定义；PageBreak 必须包在 Paragraph 里；分隔横线用段落下边框，不拿表格单元冒充；TOC 只认内置 HeadingLevel（自定义标题样式须补 outlineLevel）。

## 三、pptx（powerpoint 技能补则）

12. 复制/新增 slide 不只是塞 XML——rels、content types、presentation.xml 的 sldIdLst 全套簿记（官方 add_slide.py 思路）；删 slide 后要跑清理，把失联的 media/rels 删净再封包，否则文件虚胖且校验报错。
13. 模板衍生 deck 的校验要**对着模板做基线**（--original 思路）：模板自带的 schema 病不算你引入的。

## 四、pdf 表单两-pass（接扫描件/合同套打时有用）

14. 填表先分流：有可填充域走表单域 API；**无域平 PDF 走注释法**（文本+图形注释定位）；两条路都保留坐标盒检查 + 生成“验证图”（渲染叠加框回看）做视觉回归，不盲发。

## 五、技能写作方法论（对我们全库适用）

15. description 是触发工程：第三人称 “Use this skill any time…”，先枚举触发场景（含用户口语化提及文件名，如‘下载夹里那个xlsx’），**再显式写 DO NOT trigger**（划清与近邻任务的边界防误抢）。与我们 frontmatter 机检并用。
16. SKILL.md 骨架=开头一张 **Task→Approach 路由表**（create/edit/read 三条路各用什么工具），然后只写 footgun 清单不复述教程——模型本来就会 API，缺的是地雷位。资源大文档外挂按需读（progressive disclosure，顶层元数据 ~100 token 内、正文 <500 行）。
17. 环境预装声明要前置：“已预装，别先装，直接 import；失败才装”——省每个任务一轮浪费。
18. 校验器设计：返回 JSON status + error_summary（类型→命名单元格清单，带截断计数），每条失败点名修复动作；只“真正没跑到”才非零退出。
