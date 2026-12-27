---
name: office-file-forensics
description: "Use when checking Office file internals or macro warnings."
whenToUse: "要检查 Office 文件内部结构或宏告警原因时用。"
domain: productivity
triggers:
  - user asks whether an Office file contains macros or VBA or is malicious
  - a file-contains-macros or 未启用宏 warning appears and needs explaining
  - need to see what is inside an xlsx or docx without opening the app
  - downloaded Office file with suspicious or unknown origin
---

# Office File Forensics (xlsx/docx internals)

xlsx/docx are ZIP archives. Everything below works from git-bash with plain `unzip`/`sed` — no Excel/Word needed.

## Step 0: find the file

`grep` may return empty on Chinese paths (e.g. `D:\下载`). Fall back to `ls -la "D:/下载"` — see `windows-terminal` skill.

## Diagnosing "file contains macros" warnings

A `.xlsx` that pops "文件包含宏 / 未启用宏" may contain **no real VBA at all**. Verify:

```bash
unzip -l file.xlsx                  # look for xl/vbaProject.bin = REAL VBA macros
unzip -p file.xlsx xl/workbook.xml  # inspect <definedNames>
```

- **`xl/vbaProject.bin` present** → genuine VBA. Normal for `.xlsm`; if found in a plain `.xlsx`, it was smuggled in — treat as suspicious.
- **No `vbaProject.bin`** → the warning usually comes from a `<definedName>` containing an Excel 4.0 (XLM) macro function, classically `EVALUATE(#REF!)`. Old Excel/WPS templates leave these behind; Excel/WPS flags the file as "contains macros" but nothing executes. Safe to open with macros disabled.
- Typical companions: `externalReferences` + `#REF!` definedNames pointing at deleted sheets (multi-sheet template trimmed to one), and a `customXml/` directory.
- Provenance tell: `xmlns:dbsheet="http://web.wps.cn/et/2021/dbsheet"` in `workbook.xml` = WPS-created file. All-internal timestamps like 2012-07-02 are template birth dates, not modification times.
- **Kill the warning**: open file → 公式 → 名称管理器 → delete the `EVALUATE` name and any `#REF!` names → save. Warning stops; no data risk.

## Quick content dump (no app needed)

```bash
# xlsx: all cell text in one pass
unzip -p file.xlsx xl/sharedStrings.xml | sed 's/<\/si>/\n/g; s/<[^>]*>//g'
# sheet names + structure
unzip -p file.xlsx xl/workbook.xml

# docx: all body text
unzip -p file.docx word/document.xml | sed 's/<[^>]*>//g'
```

`&#10;` in output is a newline (cell-internal line break). Use this to verify what a file actually contains before deciding to touch it — e.g. a quote-form template whose real content differs from its filename.

## Open the file for the user

```bash
cmd //c start "" "D:/下载/文件.xlsx"   # first "" is the window-title placeholder, required
```

See `windows-terminal` skill for details and pitfalls.

## Pitfalls

- **No `vbaProject.bin` ≠ no warning** — the EVALUATE definedName case is the common false positive; explain it, don't claim the file is malicious.
- Don't open untrusted files with macros enabled; inspect the zip first, then advise.
- `read` auto-extracts xlsx text, but it does NOT show vbaProject.bin presence — always unzip -l for macro checks.
