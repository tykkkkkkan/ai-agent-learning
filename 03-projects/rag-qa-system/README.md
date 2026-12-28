# rag-knowledge-qa

基于企业文档的 RAG 知识问答系统。目标：多格式解析 → 混合检索（向量 + BM25 + RRF）→ 重排序 → 带引用生成 → 幻觉检测 → 多轮对话，配 100 题评测与 A/B 对照。

状态：**启动阶段**，需求与学习路线已落盘，代码未开始。

## 目标技术栈

FastAPI · Milvus · BGE-M3 · BGE-Reranker-v2-m3 · DeepSeek · LangGraph · RAGAs · Streamlit

## 目录

| 文件 | 说明 |
| --- | --- |
| `00-项目启动文件.md` | 原始需求（原文照录）+ 现场盘点 + 环境核实 + 干活规矩 |
| `02-学习进度.md` | 每步一行：学到什么 / 改了什么 / 证据 / commit |
| `01-项目蓝图.md` | 待写：架构、模块划分、里程碑 |

## 记数口径

指标只写真实测评结果。目标值（Recall@5 提升 15% 之类）在没跑出对照实验前不充当结论。

## 同步

本地目录 `D:\01-项目\rag-knowledge-qa`，GitHub 镜像在 `tykkkkkkan/ai-agent-learning` 的 `03-projects/rag-qa-system/`。

每步学完先在 `02-学习进度.md` 补一行，然后：

```bash
bash tools/sync-to-github.sh "docs(rag-qa-system): 这一步学了什么"
```
