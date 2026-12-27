## 敏感数据物理清零 SOP（2026-10-10 实测，清身份证号三轮才清完的教训）
明文藏点比想象多：state.db/memory_store.db 消息表（content/tool_calls/reasoning 都要扫）、FTS/trigram 影子索引、state-snapshots、.curator_backups\blobs、sessions/*.json、logs、浏览器 profile 的 Login Data(**breached 表**)/Web Data(autofill、autofill_edge_field_values)、memory-backups\*.md、技能 references。铁律：
1. 清洗命令里禁止拼明文——命令回显会写进消息表=自我污染，永远清不完。用 chr 码运行时拼接或写 .py 脚本执行（脚本源文件不含明文）。
2. SQL REPLACE+LIKE 会静默漏（collation/索引）；逐行 fetch+python str.replace 才可靠；FTS 索引清完必须 `INSERT INTO x(x) VALUES('rebuild')`，收尾 VACUUM + wal_checkpoint(TRUNCATE)；WAL 未 checkpoint 前字节仍在 -wal 文件里。
3. 验收=python 字节级 rb-read re-grep（不走 shell grep，shell 命令本身又把明文写回消息表），全部文件 hits=0 才算完。
4. 域内细则=gm-manager-routing 红线 5.5。
