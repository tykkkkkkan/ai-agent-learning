"""上下文管理：去重（dedupe）、压缩（compress）—— 给 prompt 之前的候选 chunk 做处理。"""


def _bigrams(t: str) -> set:
    return {t[i:i + 2] for i in range(len(t) - 1)}


def jaccard(a: str, b: str) -> float:
    """字符 2-gram 的 Jaccard 相似度（0~1）"""
    A, B = _bigrams(a), _bigrams(b)
    if not A or not B:
        return 0.0
    return len(A & B) / len(A | B)


def dedupe(chunks: list[dict], thresh: float = 0.8) -> list[dict]:
    """内容重复的只留排名最高的那条（按传入顺序，先到先留）。

    chunks 要带 content；返回保留下来的列表，顺序不变。
    """
    out = []
    for c in chunks:
        text = c.get("content") or ""
        if all(jaccard(text, o.get("content") or "") < thresh for o in out):
            out.append(c)
    return out
