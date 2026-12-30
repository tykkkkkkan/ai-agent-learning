"""评测查询改写（Multi-Query）：口语测试集（30 题）。

两组：
  baseline       : 原样 retrieve = hybrid top20 → rerank → 排名
  +MultiQuery    : multi_query(q, 3) 出 3 条改写 → [原问题]+3条 各 hybrid top20
                   → 自己 RRF 合并成 top20 → rerank（用原问题）→ 排名

用法：PYTHONPATH= backend/.venv/Scripts/python.exe backend/scripts/eval_rewrite.py
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.query_rewrite import multi_query  # noqa: E402
from app.services.reranker import rerank  # noqa: E402
from app.services.retriever import hybrid_search  # noqa: E402

TESTSET = r"D:/01-项目/rag-knowledge-qa/data/eval/testset_oral.json"
TOP = 20
RRF_K = 60


def rrf_merge(id_lists, k=RRF_K, top=TOP):
    score = {}
    for ids in id_lists:
        for r, cid in enumerate(ids, 1):
            score[cid] = score.get(cid, 0.0) + 1.0 / (k + r)
    return [c for c, _ in sorted(score.items(), key=lambda x: -x[1])[:top]]


def metric(ids, gold):
    rank = ids.index(gold) + 1 if gold in ids else 0
    gdoc = gold.split("_")[0]
    return (int(rank == 1), int(1 <= rank <= 5), 1.0 / rank if rank else 0.0,
            int(any(x.split("_")[0] == gdoc for x in ids[:5])))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--testset", default=TESTSET)
    args = ap.parse_args()

    items = json.load(open(args.testset, encoding="utf-8"))
    groups = {"base": [], "multi": []}
    t0 = time.time()

    for it in items:
        q, gold = it["question"], it["gold_chunk_id"]

        c1 = hybrid_search(q, k=TOP)
        r1 = rerank(q, c1, top_n=None)
        groups["base"].append(metric([x["chunk_id"] for x in r1], gold))

        rws = multi_query(q, 3)
        all_hits, id_lists = {}, []
        for qq in [q] + rws:
            hs = hybrid_search(qq, k=TOP)
            id_lists.append([h["chunk_id"] for h in hs])
            for h in hs:
                all_hits.setdefault(h["chunk_id"], h)
        merged = [all_hits[i] for i in rrf_merge(id_lists) if i in all_hits]
        r2 = rerank(q, merged, top_n=None)
        groups["multi"].append(metric([x["chunk_id"] for x in r2], gold))
        print(f"{it['id']} base {groups['base'][-1][1]} multi {groups['multi'][-1][1]} | {q[:36]} | 改写:{len(rws)}", flush=True)

    n = len(items)
    print(f"\n题数 {n} | 耗时 {time.time() - t0:.1f}s")
    print(f"{'组':<10} {'Hit@1':>7} {'Recall@5':>9} {'MRR':>7} {'R@5同文档':>9}")
    for g, ms in groups.items():
        print(f"{g:<10} {sum(m[0] for m in ms) / n:>7.3f} {sum(m[1] for m in ms) / n:>9.3f} "
              f"{sum(m[2] for m in ms) / n:>7.3f} {sum(m[3] for m in ms) / n:>9.3f}")


if __name__ == "__main__":
    main()
