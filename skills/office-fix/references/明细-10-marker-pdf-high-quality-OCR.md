## marker-pdf (high-quality OCR)

```bash
# Check disk space first
python scripts/extract_marker.py --check

pip install marker-pdf
```

> **本机现状（2026-12-22 实测）**：`marker` **未安装**（`py -c "import marker"` → ModuleNotFoundError），装齐含 PyTorch+模型约 3–5GB。只为取一次文字层就用上面 pymupdf 轻路径，别为一次性任务装 GB 级依赖；跑本脚本前先 `py -m pip install marker-pdf`。

**Via helper script**:
```bash
python scripts/extract_marker.py document.pdf                # Markdown
python scripts/extract_marker.py document.pdf --json         # JSON with metadata
python scripts/extract_marker.py document.pdf --output_dir out/  # Save images
python scripts/extract_marker.py scanned.pdf                 # Scanned PDF (OCR)
python scripts/extract_marker.py document.pdf --use_llm      # LLM-boosted accuracy
```

**CLI** (installed with marker-pdf):
```bash
marker_single document.pdf --output_dir ./output
marker /path/to/folder --workers 4    # Batch
```

---
