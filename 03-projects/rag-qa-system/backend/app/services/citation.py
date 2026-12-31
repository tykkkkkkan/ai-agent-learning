"""引用溯源后处理：校验模型给的引用编号、补齐、映射回 chunk 元数据（sources）。

model 的原始输出不可全信：
  - citations 里可能有越界的编号（只有 8 条却引用 [9]）
  - answer 里出现的 [k] 可能不在 citations 里（反之亦然）
这里统一按「有序的 chunk 列表（编号 1..n 就是 prompt 里的编号）」做校验。

sources 里的字段对齐 PRD F-04（出处区）：原文片段 / 文档名 / 发布机构 / 年份 / 位置。
"""
import re

from app.services.docmap import doc_name

MARK = re.compile(r"\[(\d+)\]")
SNIPPET = 120


def extract_markers(answer: str) -> list[int]:
    return [int(x) for x in MARK.findall(answer or "")]


def build_sources(citations: list[int], ordered_chunks: list[dict]) -> list[dict]:
    out = []
    for i in citations:
        c = ordered_chunks[i - 1]
        out.append({
            "index": i,
            "chunk_id": c.get("chunk_id", ""),
            "school": c.get("school", ""),
            "year": c.get("year", ""),
            "doc_type": c.get("doc_type", ""),
            "doc_name": doc_name(c.get("doc_id", "")),
            "title_path": c.get("title_path", ""),
            "page": int(c.get("page") or 0),
            "snippet": (c.get("content") or "")[:SNIPPET],
        })
    return out


def validate(answer: str, citations: list, ordered_chunks: list[dict]) -> dict:
    """返回 {citations: 合法编号(升序), sources: [...], fixed: 是否被改过}"""
    n = len(ordered_chunks)
    raw = [c for c in (citations or []) if isinstance(c, int) and 1 <= c <= n]
    marks = [m for m in extract_markers(answer) if 1 <= m <= n]
    merged = sorted(set(raw) | set(marks))
    fixed = merged != sorted(set(citations or []))
    return {"citations": merged, "sources": build_sources(merged, ordered_chunks), "fixed": fixed}
