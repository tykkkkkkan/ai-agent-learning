"""检索层（统一走 rag_chunks_v2 = dense + BM25 两张都有的那张表）。

对外三个函数：
  dense_search(query, k, flt)   稠密检索：BGE-M3 向量 → Milvus HNSW
  hybrid_search(query, k, flt)  混合检索：dense + BM25 两路 → Milvus RRFRanker 融合
  retrieve(query, top)          总入口：hybrid top20 → BGE-Reranker 精排 → top5
返回统一 list[dict]：chunk_id / score / (rerank_score) / school / year / doc_type / kind / title_path / content
"""
from pymilvus import AnnSearchRequest, MilvusClient, RRFRanker

from app.services.embedder import embed_texts

MILVUS_URI = "http://localhost:19530"
COLLECTION = "rag_chunks_v2"
EF_SEARCH = 64
FIELDS = ["chunk_id", "school", "year", "doc_type", "kind", "title_path", "content"]

_client = None


def get_client():
    global _client
    if _client is None:
        _client = MilvusClient(uri=MILVUS_URI)
    return _client


def _to_rows(res) -> list[dict]:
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
    return _to_rows(get_client().search(**kw))


def hybrid_search(query: str, k: int = 20, flt: str | None = None) -> list[dict]:
    """dense + BM25 两路召回 → Milvus 内置 RRF 融合（k=60）→ top k"""
    vec = embed_texts([query], is_query=True)[0]
    reqs = [
        AnnSearchRequest(data=[vec], anns_field="dense_vector",
                         param={"metric_type": "COSINE", "params": {"ef": EF_SEARCH}}, limit=k),
        AnnSearchRequest(data=[query], anns_field="sparse",
                         param={"metric_type": "BM25"}, limit=k),
    ]
    kw = dict(collection_name=COLLECTION, reqs=reqs, ranker=RRFRanker(k=60),
              limit=k, output_fields=FIELDS)
    if flt:
        kw["filter"] = flt
    return _to_rows(get_client().hybrid_search(**kw))


def retrieve(query: str, top: int = 5, k: int = 20, flt: str | None = None) -> list[dict]:
    """检索总入口：hybrid 召回 top k → rerank 精排 → top"""
    from app.services.reranker import rerank

    cands = hybrid_search(query, k=k, flt=flt)
    return rerank(query, cands, top_n=top)
