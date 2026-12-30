"""评测 v2（Milvus 内置 BM25 + hybrid_search）：同一套 30 题。

三组：
  A2 dense（v2 的 dense_vector）
  B2 sparse（v2 的 BM25）
  C2 hybrid（hybrid_search + RRFRanker k=60）

用法：PYTHONPATH= backend/.venv/Scripts/python.exe backend/scripts/eval_hybrid.py
"""
import argparse
import json
import os
import sys
import time

from pymilvus import AnnSearchRequest, MilvusClient, RRFRanker

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.embedder import embed_texts  # noqa: E402

MILVUS_URI = "http://localhost:19530"
COLL = "rag_chunks_v2"
TESTSET = r"D:/01-项目/rag-knowledge-qa/data/eval/testset_100.json"
FIELDS = ["chunk_id", "school", "year", "doc_type", "kind", "content"]
TOP = 20


def ids_of(res):
    return [h["entity"]["chunk_id"] for h in res[0]]


def metric(rids, gold):
    rank = rids.index(gold) + 1 if gold in rids else 0
    gdoc = gold.split("_")[0]
    return (int(rank == 1), int(1 <= rank <= 5), 1.0 / rank if rank else 0.0,
            int(any(x.split("_")[0] == gdoc for x in rids[:5])))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--testset", default=TESTSET)
    args = ap.parse_args()
    c = MilvusClient(uri=MILVUS_URI)
    items = json.load(open(args.testset, encoding="utf-8"))
    groups = {"A2 dense": [], "B2 BM25": [], "C2 hybrid": []}
    t0 = time.time()

    for it in items:
        q = it["question"]
        gold = it["gold_chunk_id"]
        vec = embed_texts([q], is_query=True)[0]

        r = c.search(COLL, data=[vec], anns_field="dense_vector", limit=TOP,
                     output_fields=["chunk_id"], search_params={"metric_type": "COSINE", "params": {"ef": 64}})
        d_ids = ids_of(r)

        r = c.search(COLL, data=[q], anns_field="sparse", limit=TOP,
                     output_fields=["chunk_id"], search_params={"metric_type": "BM25"})
        b_ids = ids_of(r)

        reqs = [
            AnnSearchRequest(data=[vec], anns_field="dense_vector",
                             param={"metric_type": "COSINE", "params": {"ef": 64}}, limit=TOP),
            AnnSearchRequest(data=[q], anns_field="sparse", param={"metric_type": "BM25"}, limit=TOP),
        ]
        r = c.hybrid_search(COLL, reqs=reqs, ranker=RRFRanker(k=60), limit=TOP, output_fields=["chunk_id"])
        h_ids = ids_of(r)

        groups["A2 dense"].append(metric(d_ids, gold))
        groups["B2 BM25"].append(metric(b_ids, gold))
        groups["C2 hybrid"].append(metric(h_ids, gold))

    n = len(items)
    print(f"题数 {n} | k={TOP} | 耗时 {time.time() - t0:.1f}s")
    print(f"{'组':<12} {'Hit@1':>7} {'Recall@5':>9} {'MRR':>7} {'R@5同文档':>9}")
    for g, ms in groups.items():
        print(f"{g:<12} {sum(m[0] for m in ms) / n:>7.3f} {sum(m[1] for m in ms) / n:>9.3f} "
              f"{sum(m[2] for m in ms) / n:>7.3f} {sum(m[3] for m in ms) / n:>9.3f}")


if __name__ == "__main__":
    main()
