# 历次裁定正典（en-novel-serial 的按需参考）

> 触发：改大纲制式/弧尾文书制式/生成或派生验证器/跨书查重口径/修 payload 之前读本文件。

- **大纲制式（Arc9 起）**：`_aNN_gen.py` 计划表 → outline → `_arcNN_truth.py` 再生 truth → 双 checker；标题改动必须改计划表再生成，禁手抄改表；checker 必备 gate=全弧标题子句跨章去重（lowercase exact clause 不得出现两次）；母卡端点算术可能错，以严格 +7 链为真值。
- **弧尾/文书制式**：QQ 弧尾=prose 双栏 log（"The log counts ... day N of the <arc> arc" + 末行 "The rail reads every county paper twice..."），禁套 LC 式冒号判据；LC artifact 允许全大写 ART 文档头（匹配大小写不敏感）；LC 独立词 "arc" 与 amendment 作普通名词均合法，违例只认进度计数式与 `Amendment+数字`；register 串按 truth 句号切句整句比对，拆词命中不算在位。
- **验证器与修复卡**：Arc8 起正文批验证器=`qq8_fresh.py`/`lc8_fresh.py`（同目录 sed 换弧生成），新弧生成后先拿已封版章校准；当日 date 锚制式违例（ALL-CAPS 命中而正文无小写当日锚）=派 micro 修复卡，不整批打回。
- **改后同步核验**：核 payload 必须定位到该章 entry（全库 grep 旧短语会被其他章合法句假报残留）；payload/verifier 生成器 last-writer-wins，双卡并发重跑会互相覆盖（重跑前看 mtime 或串行）；句内等词替换的字数净差应等于短语词数算术，gate 以复算新词数为准。跨书 8-gram 唯一正式口径=`re.findall(r"[a-z']+")`（lower、剥行首 #、双向、打印 grams 总数、N=8、范围=新章 ∩ 对侧全库）；三口径互证与 notes 铁律见上文各节。
