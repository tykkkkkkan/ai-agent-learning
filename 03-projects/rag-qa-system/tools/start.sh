#!/usr/bin/env bash
# 一键起项目：Milvus(Docker) → FastAPI 8000 → Streamlit 8501（已在跑的就不重复起）
# 用法：bash tools/start.sh
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PY="$ROOT/backend/.venv/Scripts/python.exe"
LOG="$ROOT/backend"

# 1) Milvus（3 个容器：etcd + minio + standalone）
if ! curl -s -m 3 http://localhost:9091/healthz >/dev/null 2>&1; then
  echo "起 Milvus ..."
  (cd "$ROOT/deploy/milvus" && docker compose up -d >/dev/null)
  for _ in $(seq 1 30); do
    curl -s -m 2 http://localhost:9091/healthz >/dev/null 2>&1 && break
    sleep 2
  done
fi

# 2) 后端 FastAPI（模型首次加载慢，健康检查先过）
if ! curl -s -m 3 http://127.0.0.1:8000/api/health >/dev/null 2>&1; then
  echo "起后端 8000 ..."
  (cd "$ROOT/backend" && PYTHONPATH= nohup "$PY" -m uvicorn app.main:app --port 8000 > "$LOG/uvicorn.log" 2>&1 &)
  for _ in $(seq 1 30); do
    curl -s -m 2 http://127.0.0.1:8000/api/health >/dev/null 2>&1 && break
    sleep 2
  done
fi

# 3) 前端 Streamlit
if ! curl -s -m 3 http://127.0.0.1:8501/ >/dev/null 2>&1; then
  echo "起前端 8501 ..."
  (cd "$ROOT" && PYTHONPATH= nohup "$PY" -m streamlit run frontend/app.py --server.headless true --server.port 8501 > "$LOG/streamlit.log" 2>&1 &)
fi

echo "后端 http://127.0.0.1:8000/docs ｜ 前端 http://127.0.0.1:8501"
