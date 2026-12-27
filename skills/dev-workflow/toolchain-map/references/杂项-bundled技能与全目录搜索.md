# 杂项-bundled技能与全目录搜索（自 SKILL.md 下沉，2026-12-19）

### 经理 profile 的 bundled 技能副本要 opt-out

每个 profile 默认会带一份本体自带的英文技能副本（apple/media/productivity/... 约 2.2 MB）；11 个工位加起来十几 MB，且这些技能跟业务无关。**opt-out 的办法是在 profile 根建 `.no-bundled-skills`（一行说明文字即可），再删 `skills/` 下的技能目录**（保留 `.bundled_manifest`/`.curator_*` 等元数据）。删前 `du -sh profiles/*/skills` 确认哪些是真副本、哪些只有元数据。

### 全目录搜技能会撑爆上下文：先定位再读，不要先扫全库

.hub 下有 `index-cache/`，里面放的是云端技能索引的本地缓存（十万条级、单文件千万字符量级；源 `https://hermes-agent.nousresearch.com/docs/api/skills-index.json`，TTL 6 小时，删了下次搜索自动重下）。对它做一次 content 搜索（`search_files` 指根目录，或 shell `grep -rn <词> $SKILLS`），会把整份索引当命中结果吐回来——实测一次约 5500 万字符，**真实回答被淹没，而且这一轮上下文已经烧掉了**。

规则：
- **搜索词已知属于哪个技能 → 直接指向那个技能目录**（`search_files(pattern=..., path='$SKILLS/<技能名>/')`），不要从根开始。
- **确实要全库** → 用 `file_glob='*.md'` 并把 `.hub` 排除在外；不要不设过滤地整树搜。
- **只是想知道「有没有记过」** → 先读目标 SKILL.md 正文（几百行、便宜），比全库搜更快也更准。
- 已经扫爆了：**不要再跑一次同样的搜索**，直接缩小到具体子目录重来；把结论写进回复时只写命中那条，不要把洪流贴回去。

同一个思路也适用于任何带生成索引的目录（`.hub`、`.git`、`node_modules`、`__pycache__`）：**索引文件不是内容，永远先排除再搜**。
