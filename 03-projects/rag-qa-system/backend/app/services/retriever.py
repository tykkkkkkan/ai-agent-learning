"""检索第一路：向量（dense）检索。

返回统一格式 list[dict]：chunk_id / score / school / year / doc_type / kind / title_path / content
后面 BM25 那一路也照这个格式，RRF 就能直接按 chunk_id 合并。
"""
from pymilvus import MilvusClient

from app.services.embedder import embed_texts

MILVUS_URI = "http://localhost:19530"
COLLECTION = "rag_chunks"
EF_SEARCH = 64
FIELDS = ["chunk_id", "school", "year", "doc_type", "kind", "title_path", "content"]

_client = None


def get_client():
    global _client
    if _client is None:
        _client = MilvusClient(uri=MILVUS_URI)
    return _client


def dense_search(query: str, k: int = 20, flt: str | None = None) -> list[dict]:
    """query → 向量 → Milvus 找最像的 k 条。flt 是标量过滤表达式，可不传。"""
    vec = embed_texts([query], is_query=True)[0]
    kw = dict(
        collection_name=COLLECTION,
        data=[vec],
        limit=k,
        output_fields=FIELDS,
        search_params={"metric_type": "COSINE", "params": {"ef": EF_SEARCH}},
    )
    if flt:
        kw["filter"] = flt
    res = get_client().search(**kw)
    out = []
    for h in res[0]:
        e = h["entity"]
        out.append({
            "chunk_id": e.get("chunk_id", ""),
            "score": float(h["distance"]),
            "school": e.get("school", ""),
            "year": e.get("year", ""),
            "doc_type": e.get("doc_type", ""),
            "kind": e.get("kind", ""),
            "title_path": e.get("title_path", ""),
            "content": e.get("content", ""),
        })
    return out
