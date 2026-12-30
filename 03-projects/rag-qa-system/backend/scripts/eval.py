"""评测：跑测试集，量检索指标（Recall@5 / MRR / Hit@1）。

用法（项目根目录）：
    PYTHONPATH= backend/.venv/Scripts/python.exe backend/scripts/eval.py
    ... --testset data/eval/testset_small.json --k 20
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.retriever import dense_search  # noqa: E402

ROOT = r"D:/01-项目/rag-knowledge-qa"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--testset", default=os.path.join(ROOT, "data/eval/testset_small.json"))
    ap.add_argument("--k", type=int, default=20, help="每题取多少条算排名")
    ap.add_argument("--show-fail", type=int, default=5)
    args = ap.parse_args()

    items = json.load(open(args.testset, encoding="utf-8"))
    hit1 = rec5 = mrr = 0.0
    doc5 = 0
    fails = []
    t0 = time.time()

    for it in items:
        hits = dense_search(it["question"], k=args.k)
        ids = [h["chunk_id"] for h in hits]
        gold = it["gold_chunk_id"]
        rank = ids.index(gold) + 1 if gold in ids else 0
        if rank == 1:
            hit1 += 1
        if 1 <= rank <= 5:
            rec5 += 1
        if rank:
            mrr += 1.0 / rank
        gdoc = gold.split("_")[0]
        if any(h["chunk_id"].split("_")[0] == gdoc for h in hits[:5]):
            doc5 += 1
        elif len(fails) < args.show_fail:
            fails.append((it, hits[:3]))

    n = len(items)
    print(f"题数 {n} | k={args.k} | 总耗时 {time.time() - t0:.1f}s ({(time.time() - t0) / n * 1000:.0f} ms/题)")
    print(f"Hit@1 {hit1 / n:.3f} | Recall@5 {rec5 / n:.3f} | MRR {mrr / n:.3f} | Recall@5(同文档) {doc5 / n:.3f}")

    for it, top3 in fails:
        print(f"\n[FAIL] {it['id']} {it['question']}  gold={it['gold_chunk_id']}")
        for i, h in enumerate(top3, 1):
            print(f"   top{i} {h['score']:.3f} {h['chunk_id']} {h['school']} {h['year']} {h['doc_type']} | {h['content'][:70].replace(chr(10), ' ')}")


if __name__ == "__main__":
    main()
