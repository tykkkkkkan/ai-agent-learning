"""幻觉检测评测：30 题生成答案后逐句 NLI 核验。

指标：
  句子支持率  supported / total
  有「无依据句」的题占比
输出被标无依据的句子明细方便看。

用法：PYTHONPATH= backend/.venv/Scripts/python.exe backend/scripts/eval_hallucination.py
"""
import json
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.prompts import arrange  # noqa: E402
from app.services.generator import generate  # noqa: E402
from app.services.hallucination import check  # noqa: E402
from app.services.retriever import retrieve  # noqa: E402

ROOT = r"D:/01-项目/rag-knowledge-qa"
TESTSET = os.path.join(ROOT, "data/eval/testset_100.json")
OUT = os.path.join(ROOT, "data/eval/eval_hallucination.json")
TOP = 8


def main():
    items = json.load(open(TESTSET, encoding="utf-8"))
    random.seed(20261231)
    sample = random.sample(items, 30)
    rows = []
    t0 = time.time()

    for it in sample:
        q = it["question"]
        hits = retrieve(q, top=TOP)
        ordered = arrange(hits)
        g = generate(q, hits)
        h = check(g.get("answer", ""), ordered)
        rows.append({"id": it["id"], "q": q, "answer": g.get("answer", ""),
                     "supported": h["supported"], "total": h["total"], "sentences": h["sentences"]})
        print(f"{it['id']} supported {h['supported']}/{h['total']}", flush=True)

    n = len(rows)
    tot = sum(r["total"] for r in rows)
    ok = sum(r["supported"] for r in rows)
    bad_q = sum(1 for r in rows if r["supported"] < r["total"])
    print(f"\n题数 {n} | 耗时 {time.time() - t0:.1f}s")
    print(f"句子支持率 {ok / max(1, tot):.3f} ({ok}/{tot}) | 有无依据句的题 {bad_q}/{n}")

    print("\n--- 被标无依据的句子 ---")
    for r in rows:
        for s in r["sentences"]:
            if not s["supported"]:
                print(r["id"], s["label"], s["score"], "|", s["sentence"][:80])

    json.dump(rows, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("写出", OUT)


if __name__ == "__main__":
    main()
