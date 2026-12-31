"""最终检索链路评测（testset_100）：按生产链路打分，而不是单模块。

生产链路（app/services/pipeline.py）：
  槽位识别 → 按学校过滤（school == 认出来的校名）
           → Multi-Query 改写 3 条 → 原问题 + 3 条各 hybrid top20 → RRF 合并 → rerank → top5

对照组（05-评测记录 D 组）：不过滤、不改写，hybrid top20 → rerank → Hit@1 .670 / R@5 .970 / MRR .805

用法：PYTHONPATH= backend/.venv/Scripts/python.exe backend/scripts/eval_final.py
      ... eval_final.py --no-rewrite      # 只看「加学校过滤」的收益
      ... eval_final.py --no-filter       # 只看改写的收益
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.query_rewrite import multi_query  # noqa: E402
from app.services.reranker import rerank  # noqa: E402
from app.services.retriever import hybrid_search, rrf_merge  # noqa: E402
from app.services.slots import extract  # noqa: E402

TESTSET = r"D:/01-项目/rag-knowledge-qa/data/eval/testset_100.json"
OUT = r"D:/01-项目/rag-knowledge-qa/data/eval/eval_final.json"
TOP = 20


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--testset", default=TESTSET)
    ap.add_argument("--no-rewrite", action="store_true")
    ap.add_argument("--no-filter", action="store_true")
    ap.add_argument("--save", action="store_true")
    args = ap.parse_args()

    items = json.load(open(args.testset, encoding="utf-8"))
    hit1 = rec5 = mrr = doc5 = 0.0
    fails = []
    t0 = time.time()
    for it in items:
        q, gold = it["question"], it["gold_chunk_id"]
        slots = extract(q)
        flt = f'school == "{slots["school"]}"' if (slots["school"] and not args.no_filter) else None

        rws = [] if args.no_rewrite else multi_query(q, 3)
        qs = [q] + [x for x in rws if x and x != q]
        hit_lists = [hybrid_search(x, k=TOP, flt=flt) for x in qs]
        cands = rrf_merge(hit_lists, top=TOP) if len(hit_lists) > 1 else hit_lists[0]
        ranked = rerank(q, cands, top_n=None)
        ids = [x["chunk_id"] for x in ranked]

        rank = ids.index(gold) + 1 if gold in ids else 0
        if rank == 1:
            hit1 += 1
        if 1 <= rank <= 5:
            rec5 += 1
        if rank:
            mrr += 1.0 / rank
        if any(x.split("_")[0] == gold.split("_")[0] for x in ids[:5]):
            doc5 += 1
        else:
            fails.append(it["id"])

    n = len(items)
    tag = ("filter" if not args.no_filter else "no-filter") + "+" + ("rewrite" if not args.no_rewrite else "no-rewrite")
    res = {"tag": tag, "n": n, "hit1": round(hit1 / n, 3), "recall5": round(rec5 / n, 3),
           "mrr": round(mrr / n, 3), "doc5": round(doc5 / n, 3), "fails": fails,
           "seconds": round(time.time() - t0, 1)}
    print(f"[{tag}] {n} 题 | Hit@1 {res['hit1']} | Recall@5 {res['recall5']} | MRR {res['mrr']} "
          f"| R@5同文档 {res['doc5']} | {res['seconds']}s")
    print("没进 top5 的:", ",".join(fails))
    if args.save:
        all_res = {}
        if os.path.exists(OUT):
            try:
                all_res = {r["tag"]: r for r in json.load(open(OUT, encoding="utf-8"))}
            except Exception:
                all_res = {}
        all_res[tag] = res
        json.dump(list(all_res.values()), open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("已写", OUT)


if __name__ == "__main__":
    main()
