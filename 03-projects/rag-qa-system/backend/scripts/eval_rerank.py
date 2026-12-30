"""评测 D 组：hybrid top20 → BGE-Reranker-v2-m3 精排 → top5（100 题）。

对照 C2（hybrid 直接 top20 的 .890 / .780）。

用法：PYTHONPATH= backend/.venv/Scripts/python.exe backend/scripts/eval_rerank.py
"""
import argparse
import json
import os
import sys
import time

from pymilvus import AnnSearchRequest, MilvusClient, RRFRanker

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.embedder import embed_texts  # noqa: E402
from app.services.reranker import rerank  # noqa: E402

MILVUS_URI = "http://localhost:19530"
COLL = "rag_chunks_v2"
TESTSET = r"D:/01-项目/rag-knowledge-qa/data/eval/testset_100.json"
TOP = 20


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--testset", default=TESTSET)
    ap.add_argument("--show-fail", type=int, default=5)
    args = ap.parse_args()

    c = MilvusClient(uri=MILVUS_URI)
    items = json.load(open(args.testset, encoding="utf-8"))

    hit1 = rec5 = mrr = doc5 = 0.0
    fails = []
    t0 = time.time()
    for it in items:
        q, gold = it["question"], it["gold_chunk_id"]
        vec = embed_texts([q])[0]
        reqs = [AnnSearchRequest([vec], "dense_vector", {"metric_type": "COSINE"}, TOP),
                AnnSearchRequest([q], "sparse", {"metric_type": "BM25"}, TOP)]
        h = c.hybrid_search(COLL, reqs=reqs, ranker=RRFRanker(k=60), limit=TOP,
                            output_fields=["chunk_id", "school", "year", "doc_type", "content"])
        cands = [dict(x["entity"]) for x in h[0]]
        ranked = rerank(q, cands, top_n=None)
        ids = [x["chunk_id"] for x in ranked]

        rank = ids.index(gold) + 1 if gold in ids else 0
        if rank == 1:
            hit1 += 1
        if 1 <= rank <= 5:
            rec5 += 1
        if rank:
            mrr += 1.0 / rank
        gdoc = gold.split("_")[0]
        if any(x.split("_")[0] == gdoc for x in ids[:5]):
            doc5 += 1
        elif len(fails) < args.show_fail:
            fails.append((it, [x["chunk_id"] for x in ranked[:3]]))

    n = len(items)
    print(f"题数 {n} | top{TOP}→rerank | 耗时 {time.time() - t0:.1f}s")
    print(f"D rerank  Hit@1 {hit1 / n:.3f} | Recall@5 {rec5 / n:.3f} | MRR {mrr / n:.3f} | R@5同文档 {doc5 / n:.3f}")
    for it, top3 in fails:
        print("FAIL", it["id"], it["question"][:40], "gold", it["gold_chunk_id"], "-> top3", top3)


if __name__ == "__main__":
    main()
