---
name: markdown-to-docx-annotation
description: "markdown 转带批注 docx（pandoc + XML 注入）。"
whenToUse: "要把 markdown 转成带批注的 docx、走 pandoc 加 XML 注入并保留批注锚点时用。"
---

# markdown→带批注 docx（pandoc + docx XML 注入）

## When to Use

- 多篇 markdown 合并成一份 Word 交付（书稿/报告/合集）。
- 用户要求「在 word 中逐条标注（批注/高亮/附录）」，而源文是 markdown 或已生成的 docx。
- 无 pandoc/vbnet 环境，需要现拉 pandoc 并控制中文路径与落位。

触发：把一本书/一批 markdown 合成 Word 交付；或要在既有 docx 里逐条插入批注/高亮/附录（用户要"在 word 中标注"）。

## 流程

1. **pandoc 拿法**（本机无 pandoc）：GitHub release zip 走代理下载，解到 scratch 英文路径：
   ```bash
   export https_proxy=http://127.0.0.1:7892 http_proxy=http://127.0.0.1:7892
   curl -sL --max-time 300 -o pandoc.zip https://github.com/jgm/pandoc/releases/download/3.12/pandoc-3.12-windows-x86_64.zip
   unzip -o -q pandoc.zip   # 得到 pandoc-3.12/pandoc.exe
   ```
   不加代理会 exit 28 超时（直连 GitHub release 走不通）。
2. **中文路径下的读写一律交 Python execute_code**：MSYS bash 对 `D:\下载` 这类中文路径列目录/写文件都失败；pandoc.exe 是原生程序，中文路径参数也不可靠 → 中间产物(合并 md、docx)全部放 scratch 英文路径，最后一步再用 PowerShell `Copy-Item` 落到中文目标目录（PowerShell 对中文路径的 Copy-Item/Move-Item 可靠，Get-ChildItem 不可靠）。
3. **合并 md → docx**：`pandoc combined.md -f markdown+raw_html -t docx --toc --toc-depth=1 --metadata title=xxx --metadata lang=zh-CN -o out.docx`。
   - `lang=zh-CN` 会报 "Could not load translations for zh-CN"，无害、忽略。
   - 章间分页用 `\newpage`（pandoc 认这个 raw LaTeX-ish 标记生成分页）。
4. **批注注入**：不用 python-docx（execute_code 沙箱里没有；terminal 的 python3 有，但直接改 XML 更稳）。做法 = zipfile 解 `word/document.xml` → 按 `</w:p>` 切段、每段用 `<w:t[^>]*>([^<]*)</w:t>` 拼文本 → 在锚点段后插入自定义 `<w:p>`（黄色底纹 `w:shd fill="FFF3CD"` + 左边框 + 红字"【助手标注】"）→ 其余 zip 成员原样写回。
   - 脚本模板：`scripts/annotate_docx.py`（本技能目录下，拷到 scratch 改路径即可跑）。

## 坑（都踩过）

- **锚点撞车**：章末"来源/引用"区会复述条目原文，锚短语第一次出现可能在上一章末尾 → 标注插错章。修法：查锚短语的全部出现位置（`re.finditer`），确认哪一次落在条目本位（前一个编号标题是本条目号、且上下文含"成本："），或直接把锚取成条目**标题**里的独特片段而不是引文。
- **附录插在 sectPr 之后**会破坏 body 结构（sectPr 必须是 body 最后一项）→ 先 `pop` 含 `<w:sectPr` 的片段、追加附录后再 append 回去。
- 校验三件套：`ET.fromstring(document.xml)` 验结构 + 数 marker 出现次数 + 逐处打印"落点章"（跟踪最近的 Heading1 段）。
- 成件大小与原文比对：pandoc 出来的 docx 约等于正文 UTF-8 字符数（本机 77 万字符 → 914 KB）。

## 配套：多路并行审读长文档

- 72 万字符的书 + 4 路并行子代理（GLM-5.3-Flash）审读会**烧掉账号额度**：跑到一半 `HTTP 402 当前账户余额不足` → 子代理卡死到超时（单次 1h47m）。教训：长文审读先估 token（72 万中文字符 ≈ 40 万+ tokens 单向输入），分批(≤2 路)或先抽条目标题+证据等级定位可疑条目、只深读可疑条目，再上子代理扩面。
- 并行审读的产出要**落盘 JSON 再合并**，别只留在子代理回执里。
