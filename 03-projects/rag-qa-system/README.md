# rag-knowledge-qa

考研院校招生信息问答（2024–2026 年，先做 30 所院校）。用户问「复旦 2025 年计算机专硕复试线多少、招多少人、考什么科目」，系统从收录的官方文档里检索、回答，并给出可核对的原文出处。

状态：**开发中 · 骨架**（2026-12-28）：需求与方案已落盘，后端 FastAPI 骨架和 `/api/health` 跑通，数据与检索未开始。

## 目标技术栈

FastAPI · Milvus · BGE-M3 · BGE-Reranker-v2-m3 · DeepSeek · LangGraph · RAGAs · Streamlit

## 目录

| 文件 | 说明 |
| --- | --- |
| `00-项目启动文件.md` | 原始需求（原文照录）+ 环境核实 + 干活规矩 |
| `01-业务需求.md` | 业务背景、用户、目标、成功标准、范围、约束 |
| `02-产品需求.md` | PRD v2：F-01~F-10 规格、页面状态、验收 AC-01~AC-10、非功能、待定问题 |
| `03-技术方案.md` | 技术方案 + 实现详解：架构、选型、数据、接口、切分/检索/改写等每步怎么做 |
| `04-数据源清单.md` | 江浙沪 21 所目标院校清单 + 已收文件 + 待办 |
| `99-学习理解.md` | 每步一行：学到什么 / 改了什么 / 证据 / commit |

## 跑起来（后端）

```bash
cd backend
py -3.12 -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python -m uvicorn app.main:app --port 8000
# 打开 http://127.0.0.1:8000/api/health → {"status":"ok"}
```

## 记数口径

指标只写真实测评结果。目标值（Recall@5 提升 15% 之类）在没跑出对照实验前不充当结论。

## 同步

本地目录 `D:\01-项目\rag-knowledge-qa`，GitHub 镜像在 `tykkkkkkan/ai-agent-learning` 的 `03-projects/rag-qa-system/`。

每步学完先在 `99-学习理解.md` 补一行，然后：

```bash
bash tools/sync-to-github.sh "docs(rag-qa-system): 这一步学了什么"
```
