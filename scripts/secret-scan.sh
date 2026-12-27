#!/usr/bin/env bash
# 提交前扫描：key/token/手机号/邮箱/本机路径
set -u
PAT='sk-[A-Za-z0-9]{16,}|gh[pousr]_[A-Za-z0-9]{20,}|Bearer [A-Za-z0-9._-]{20,}|[A-Za-z0-9._%+-]+@(gmail|qq|163|outlook)[.]com|(?<![0-9.])1[3-9][0-9]{9}(?![0-9.])|[A-Za-z]:[\\/](Users|agent)'
if rg -n -P -e "$PAT" . ; then
  echo "!! 命中敏感模式，先脱敏再提交"; exit 1
else
  echo "OK 未发现敏感模式"; exit 0
fi
