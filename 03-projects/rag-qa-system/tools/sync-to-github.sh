#!/usr/bin/env bash
# 把本项目（md + backend/ + frontend/ + tools/）同步到 ai-agent-learning/03-projects/rag-qa-system 并推送
# 用法：bash tools/sync-to-github.sh "可选 commit message"
set -euo pipefail

REPO="https://github.com/tykkkkkkan/ai-agent-learning.git"
SRC="D:/01-项目/rag-knowledge-qa"
MSG="${1:-docs(rag-qa-system): 同步项目一}"
DST_DIR="03-projects/rag-qa-system"

cd "${TMPDIR:-/tmp}"
if [ ! -d "aal-sync/.git" ]; then
  git clone -q --depth 1 "$REPO" aal-sync
fi
cd aal-sync
git fetch -q --depth 1 origin main
git reset -q --hard origin/main

WORK=$(pwd)
rm -rf "$DST_DIR"
mkdir -p "$DST_DIR"

# 排除虚拟环境、缓存、原始数据和日志；其余整份镜像过去
(cd "$SRC" && tar cf - --exclude=.git --exclude=.venv --exclude=__pycache__ \
  --exclude=.pytest_cache --exclude=data --exclude=volumes --exclude='*.log' .) \
  | (cd "$WORK/$DST_DIR" && tar xf -)

git add -A
if git diff --cached --quiet; then
  echo "无变更，没推"
  exit 0
fi

git -c core.quotepath=false commit -q -m "$MSG"
GIT_TERMINAL_PROMPT=0 git push -q origin main
echo "已推送 $(git log --oneline -1)"
