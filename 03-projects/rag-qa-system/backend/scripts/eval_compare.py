"""小样对照实验：A 纯向量 / B 纯 BM25 / C RRF 融合（30 题小测试集）。

BM25 用内存版（jieba 分词 + rank_bm25.BM25Okapi），临时验证用，不动 Milvus。
分词结果缓存在 data/eval/bm25_tokens.pkl，第二次跑就快了。

用法：PYTHONPATH= backend/.venv/Scripts/python.exe backend/scripts/eval_compare.py
"""
import glob
import json
import os
import pickle
import sys

import jieba
from rank_bm25 import BM25Okapi

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.retriever import dense_search

ROOT = r"D:/01-项目/rag-knowledge-qa"
CHUNKS = os.path.join(ROOT, "data/chunks")
TESTSET = os.path.join(ROOT, "data/eval/testset_small.json")
TOKENS_CACHE = os.path.join(ROOT, "data/eval/bm25_tokens.pkl")  # 本脚本自己写的本地缓存，不是外部文件
RRF_K = 60
TOP = 20


def load_corpus():
    ids, texts = [], []
    for f in glob.glob(os.path.join(CHUNKS, "*", "*.json")):
        for c in json.load(open(f, encoding="utf-8")):
            ids.append(c["chunk_id"])
            texts.append(c["content"])
    return ids, texts


def get_tokens(texts):
    if os.path.exists(TOKENS_CACHE):
        return pickle.load(open(TOKENS_CACHE, "rb"))
    toks = [list(jieba.cut(t)) for t in texts]
    pickle.dump(toks, open(TOKENS_CACHE, "wb"))
    return toks


def rrf_fuse(rankings, k=RRF_K, top=TOP):
    score = {}
    for ranking in rankings:
        for r, cid in enumerate(ranking, 1):
            score[cid] = score.get(cid, 0.0) + 1.0 / (k + r)
    return [c for c, _ in sorted(score.items(), key=lambda x: -x[1])[:top]]


def metrics(list_of_ids, gold):
    rank = list_of_ids.index(gold) + 1 if gold in list_of_ids else 0
    gdoc = gold.split("_")[0]
    doc_hit = any(x.split("_")[0] == gdoc for x in list_of_ids[:5])
    return {
        "hit1": int(rank == 1),
        "rec5": int(1 <= rank <= 5),
        "mrr": 1.0 / rank if rank else 0.0,
        "doc5": int(doc_hit),
    }


def main():
    ids, texts = load_corpus()
    print("语料", len(ids), "条，分词中…")
    toks = get_tokens(texts)
    bm25 = BM25Okapi(toks)

    items = json.load(open(TESTSET, encoding="utf-8"))
    groups = {"A 纯向量": [], "B 纯BM25": [], "C RRF": []}

    for it in items:
        q = it["question"]
        gold = it["gold_chunk_id"]

        dense_ids = [h["chunk_id"] for h in dense_search(q, k=TOP)]
        scores = bm25.get_scores(list(jieba.cut(q)))
        top_idx = scores.argsort()[::-1][:TOP]
        bm_ids = [ids[i] for i in top_idx]
        fused = rrf_fuse([dense_ids, bm_ids])

        groups["A 纯向量"].append(metrics(dense_ids, gold))
        groups["B 纯BM25"].append(metrics(bm_ids, gold))
        groups["C RRF"].append(metrics(fused, gold))

    n = len(items)
    print(f"\n题数 {n}   (k={TOP}, RRF k={RRF_K})")
    print(f"{'组':<10} {'Hit@1':>7} {'Recall@5':>9} {'MRR':>7} {'R@5同文档':>9}")
    for g, ms in groups.items():
        print(f"{g:<10} {sum(m['hit1'] for m in ms) / n:>7.3f} "
              f"{sum(m['rec5'] for m in ms) / n:>9.3f} "
              f"{sum(m['mrr'] for m in ms) / n:>7.3f} "
              f"{sum(m['doc5'] for m in ms) / n:>9.3f}")


if __name__ == "__main__":
    main()
