# rag-knowledge-qa

考研院校招生信息问答（2024–2027 年，覆盖 213 所院校；江浙沪 985/211 共 21 所的复试分数线，2025 年收录 20 所、2024 年收录 19 所）。用户问「复旦 2025 年计算机专硕复试线多少、招多少人、考什么科目」，系统从收录的官方文档里检索、回答，并给出可核对的原文出处。

状态：**可交付**（2027-01-01）：验收 AC-01~AC-10 10/10 通过，67,349 条 chunk 入库，FastAPI + Streamlit 一键起。

## 技术栈

FastAPI · Milvus 2.5（dense HNSW + 内置 BM25 稀疏索引）· BGE-M3 · BGE-Reranker-v2-m3 · DeepSeek · Streamlit · RAGAs

链路：查询理解（槽位/反问/列候选）→ 多查询改写 → 混合检索（向量 + BM25 → RRF）→ 学校标量过滤 → rerank → 上下文组装（LITM）→ 生成（JSON + 引用）→ 引用校验 / 幻觉检测 → 出处（文档名 · 页码 · 片段）

## 目录

| 文件 | 说明 |
| --- | --- |
| `00-项目启动文件.md` | 原始需求（原文照录）+ 环境核实 + 干活规矩 |
| `01-业务需求.md` | 业务背景、用户、成功标准、范围 |
| `02-产品需求.md` | PRD v2：F-01~F-10、验收 AC-01~AC-10、非功能 |
| `03-技术方案.md` | 技术方案 + 实现详解 |
| `04-数据源清单.md` | 院校清单 + 数据覆盖 |
| `05-评测记录.md` | 每次改动的评测数字（检索/改写/rerank/上下文/引用/幻觉/多轮/RAGAs） |
| `06-测试与交付.md` | 测试口径、按步骤归因的问题与处理、验收结果、复跑评测、交付清单 |
| `99-学习理解.md` | 每步一行：学到什么 / 改了什么 / 证据 / commit |
| `人工测试/` | 题库（Q01…）+ 批次截图与记录（真人怎么问、系统怎么回） |
| `backend/` | `app/` 服务、`scripts/` 数据与评测脚本、`tests/` pytest |
| `frontend/app.py` | Streamlit 聊天页 |
| `deploy/milvus/` | Milvus standalone docker-compose |
| `tools/` | `start.sh` 一键起、`acceptance.py` 验收、`sync-to-github.sh` 同步 |

## 跑起来

```bash
bash tools/start.sh          # Milvus(9091) → FastAPI(8000) → Streamlit(8501)
# 打开 http://127.05.0.1:8501 ；接口文档 http://127.0.0.1:8000/docs
```

手工起（等同 start.sh）：

```bash
cd deploy/milvus && docker compose up -d            # 1) Milvus
cd backend && PYTHONPATH= .venv/Scripts/python.exe -m uvicorn app.main:app --port 8000   # 2) 后端
PYTHONPATH= backend/.venv/Scripts/python.exe -m streamlit run frontend/app.py --server.port 8501   # 3) 前端
```

接口：`POST /api/ask` `{"question": "…（≤200 字）", "history": [{"q","answer"}], "top": 8}`
→ `{"found", "answer", "citations", "sources", "slots", "standalone", "question"}`，反问/列候选时带 `clarify` / `candidates`。

## 测试与评测

```bash
cd backend
PYTHONPATH= .venv/Scripts/python.exe -m pytest tests -q      # 34 条
PYTHONPATH= .venv/Scripts/python.exe ../tools/acceptance.py   # AC-01~AC-10（要后端在跑）
PYTHONPATH= .venv/Scripts/python.exe scripts/eval_final.py --save   # 最终检索链路 100 题
```

| 指标 | 数字 | 出处 |
| --- | --- | --- |
| 检索 100 题（最终链路） | Hit@1 .630 / Recall@5 .960 / MRR .779 | `data/eval/eval_final.json` |
| 口语 30 题 + MultiQuery | Recall@5 .900 → 1.000（旧评） | `05-评测记录.md` E 组 |
| 生成 30+10 | 见 `05-评测记录.md` 复跑一节 | `data/eval/gen_eval_small.json` |
| 接口耗时 | p50 4.1s / p90 7.0s | `data/eval/acceptance_report.json` |

## 数据（不进 git）

`data/raw`（2,099 文件 / 221 校）→ `chunks`（67,349）→ `rag_chunks_v2`（67,349 行，`reconcile_index.py` 对账 0 多 0 缺）。
模型：`data/models/{bge-m3, bge-reranker-v2-m3, erlangshen-nli}`。`data/meta.json` 给槽位用的学校/专业字典（`scripts/build_meta.py` 生成）。

## 同步

本地 `D:\01-项目\rag-knowledge-qa`，GitHub 镜像 `tykkkkkkan/ai-agent-learning` 的 `03-projects/rag-qa-system/`。
每步学完先在 `99-学习理解.md` 补一行，然后：

```bash
bash tools/sync-to-github.sh "docs(rag-qa-system): 这一步学了什么"
```
