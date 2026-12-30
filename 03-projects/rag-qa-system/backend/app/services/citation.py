"""引用溯源后处理：校验模型给的引用编号、补齐、映射回 chunk 元数据（sources）。

model 的原始输出不可全信：
  - citations 里可能有越界的编号（只有 8 条却引用 [9]）
  - answer 里出现的 [k] 可能不在 citations 里（反之亦然）
这里统一按「有序的 chunk 列表（编号 1..n 就是 prompt 里的编号）」做校验。
"""
import re

MARK = re.compile(r"\[(\d+)\]")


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
            "snippet": (c.get("content") or "")[:80],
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
