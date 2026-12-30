"""BGE-Reranker-v2-m3 交叉编码器精排。

和向量的区别：它不是把 query / doc 各自变成向量比余弦，而是把 (query, doc) 拼在一起
过一遍分类头，输出一个相关度分数——所以贵、但更准，只用来精排 top20 → top5。

用法：
    from app.services.reranker import rerank
    ranked = rerank(query, candidates, top_n=5)   # candidates: list[dict]，要带 content
"""
import torch
from sentence_transformers import CrossEncoder

MODEL_PATH = r"D:/01-项目/rag-knowledge-qa/data/models/bge-reranker-v2-m3"
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
BATCH = 8
MAX_LEN = 512

_model = None


def get_model():
    global _model
    if _model is None:
        kw = {"model_kwargs": {"torch_dtype": torch.float16}} if DEVICE == "cuda" else {}
        _model = CrossEncoder(MODEL_PATH, device=DEVICE, max_length=MAX_LEN, **kw)
    return _model


def rerank(query: str, candidates: list[dict], top_n: int | None = 5) -> list[dict]:
    """给每个候选算 rerank_score，按分数从高到低排；top_n=None 则返回全部。"""
    if not candidates:
        return []
    m = get_model()
    pairs = [(query, c["content"]) for c in candidates]
    with torch.no_grad():
        scores = m.predict(pairs, batch_size=BATCH, show_progress_bar=False)
    for c, s in zip(candidates, scores):
        c["rerank_score"] = float(s)
    out = sorted(candidates, key=lambda x: -x["rerank_score"])
    if DEVICE == "cuda":
        torch.cuda.empty_cache()
    return out[:top_n] if top_n else out
