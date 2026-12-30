"""上下文管理：去重（dedupe）、压缩（compress）—— 给 prompt 之前的候选 chunk 做处理。"""
import re

import jieba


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


def _qterms(query: str) -> set:
    return {w for w in jieba.cut(query) if len(w.strip()) >= 2 or w.strip().isdigit()}


def compress_text(text: str, qterms: set, min_len: int = 120) -> str:
    """句子级压缩：留「含问题词」或「含数字」的句子；太短的不动；压不动就原文"""
    if len(text) <= min_len:
        return text
    sents = [x.strip() for x in re.split(r"(?<=[。！？；\n])", text) if x.strip()]
    if len(sents) <= 2:
        return text
    scored = []
    for i, sen in enumerate(sents):
        hit = sum(1 for w in qterms if w in sen)
        digit = 1 if re.search(r"\d", sen) else 0
        scored.append((hit * 2 + digit, i, sen))
    keep = [x for x in scored if x[0] > 0] or scored[:2]
    keep.sort(key=lambda x: x[1])
    out = "".join(x[2] for x in keep)
    return out if len(out) < len(text) * 0.7 else text


def compress_chunks(chunks: list[dict], query: str) -> list[dict]:
    """返回新的 list，每条的 content 被压过（不改原对象）"""
    qterms = _qterms(query)
    out = []
    for c in chunks:
        d = dict(c)
        d["content"] = compress_text(c.get("content") or "", qterms)
        out.append(d)
    return out
