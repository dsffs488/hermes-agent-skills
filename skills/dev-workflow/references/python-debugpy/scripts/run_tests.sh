#!/usr/bin/env bash
# run_tests.sh — python-debugpy 最小测试入口
# 有 pytest 用 pytest；没有就用标准库 unittest。
set -euo pipefail
if python -m pytest --version >/dev/null 2>&1; then
  exec python -m pytest -q "$@"
fi
echo "[run_tests] pytest 未安装，退回 unittest discover" >&2
exec python -m unittest discover -v "$@"