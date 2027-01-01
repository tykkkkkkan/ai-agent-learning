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
FIELDS = ["chunk_id", "school", "year", "doc_type", "kind", "title_path", "content",
          "doc_id", "page"]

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
            "doc_id": e.get("doc_id", ""),
            "page": e.get("page", 0),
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
    # 标量过滤要挂在每一路上（挂在 hybrid_search 的 kwargs 上会被忽略，别的学校会漏进来）
    req_kw = {"filter": flt} if flt else {}
    reqs = [
        AnnSearchRequest(data=[vec], anns_field="dense_vector",
                         param={"metric_type": "COSINE", "params": {"ef": EF_SEARCH}}, limit=k, **req_kw),
        AnnSearchRequest(data=[query], anns_field="sparse",
                         param={"metric_type": "BM25"}, limit=k, **req_kw),
    ]
    kw = dict(collection_name=COLLECTION, reqs=reqs, ranker=RRFRanker(k=60),
              limit=k, output_fields=FIELDS)
    return _to_rows(get_client().hybrid_search(**kw))


def retrieve(query: str, top: int = 5, k: int = 20, flt: str | None = None) -> list[dict]:
    """检索总入口：hybrid 召回 top k → rerank 精排 → top"""
    from app.services.reranker import rerank

    cands = hybrid_search(query, k=k, flt=flt)
    return rerank(query, cands, top_n=top)


def rrf_merge(hit_lists: list[list[dict]], k: int = 60, top: int = 20) -> list[dict]:
    """多路结果按 RRF（1/(k+rank)）合并：改写出来的几条问法各查一遍，再合成一份候选。

    跟 Milvus 内置 RRFRanker 一个算法，只是这次合并的是我们自己在外面跑的多路查询。
    """
    score: dict[str, float] = {}
    pool: dict[str, dict] = {}
    for hits in hit_lists:
        for rank, h in enumerate(hits, 1):
            cid = h["chunk_id"]
            score[cid] = score.get(cid, 0.0) + 1.0 / (k + rank)
            pool.setdefault(cid, h)
    return [pool[c] for c, _ in sorted(score.items(), key=lambda x: -x[1])[:top]]


def retrieve_multi(query: str, rewrites: list[str] | None = None, top: int = 8,
                   k: int = 20, flt: str | None = None) -> list[dict]:
    """主链路用的检索：原问题 + 改写各查一遍 → RRF 合并 → rerank（用原问题打分）→ top。

    改写为空时退化成 retrieve()，所以 has rewrite 与否只是多一路少一路。
    """
    from app.services.reranker import rerank

    qs = [query] + [q for q in (rewrites or []) if q and q != query]
    if len(qs) == 1:
        return retrieve(query, top=top, k=k, flt=flt)
    hit_lists = [hybrid_search(q, k=k, flt=flt) for q in qs]
    cands = rrf_merge(hit_lists, top=k)
    return rerank(query, cands, top_n=top)
