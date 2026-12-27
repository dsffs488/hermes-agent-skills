#!/usr/bin/env bash
# 提交前扫描：key/token/手机号/邮箱/本机路径（模板路径 $USER / <user> / 用户名 不算）
set -u
PAT='sk-[A-Za-z0-9]{16,}|gh[pousr]_[A-Za-z0-9]{20,}|Bearer [A-Za-z0-9._-]{20,}|[A-Za-z0-9._%+-]+@(gmail|qq|163|outlook)[.]com|(?<![0-9.])1[3-9][0-9]{9}(?![0-9.])|[A-Za-z]:[\\/]Users[\\/](?!(?:Public|Default|Default User|All Users)[\\/]?)[A-Za-z0-9][A-Za-z0-9._-]+|[A-Za-z]:[\\/]agent'
HITS=$(rg -n -P -e "$PAT" --glob '!scripts/secret-scan.sh' --glob '!.git/**' . | grep -vE '\$USER|<user>|<USER>|用户名' || true)
if [ -n "$HITS" ]; then
  echo "$HITS"
  echo "!! 命中敏感模式，先脱敏再提交"; exit 1
else
  echo "OK 未发现敏感模式"; exit 0
fi
