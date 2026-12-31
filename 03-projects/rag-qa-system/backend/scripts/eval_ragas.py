"""RAGAs 自动评估（ragas 0.4）：faithfulness / context_precision / context_recall。

数据：从 testset_100 里挑有参考答案（answer 字段）的题，n 题；每题走真流程：
  retrieve(top8) → generate → 得到 answer；contexts = 模型看到的 8 条资料；reference = 该题的标准答案
LLM 用 DeepSeek（key 从 Hermes config 读，不打印）。

用法：PYTHONPATH= backend/.venv/Scripts/python.exe backend/scripts/eval_ragas.py --n 10
"""
import argparse
import json
import os
import random
import sys
import time

from openai import AsyncOpenAI
from ragas import evaluate
from ragas.dataset_schema import EvaluationDataset, SingleTurnSample
from ragas.llms import llm_factory
from ragas.metrics._context_precision import ContextPrecision
from ragas.metrics._context_recall import ContextRecall
from ragas.metrics._faithfulness import Faithfulness

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.prompts import arrange  # noqa: E402
from app.services.generator import _cfg, generate  # noqa: E402
from app.services.retriever import retrieve  # noqa: E402

ROOT = r"D:/01-项目/rag-knowledge-qa"
TESTSET = os.path.join(ROOT, "data/eval/testset_100.json")
OUT = os.path.join(ROOT, "data/eval/eval_ragas.json")
TOP = 8


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=10)
    args = ap.parse_args()

    items = json.load(open(TESTSET, encoding="utf-8"))
    pool = [x for x in items if x.get("answer")]
    random.seed(20261231)
    sample = random.sample(pool, min(args.n, len(pool)))
    print("可评题(有参考答案):", len(pool), "| 抽", len(sample))

    samples = []
    t0 = time.time()
    for it in sample:
        q = it["question"]
        hits = retrieve(q, top=TOP)
        g = generate(q, hits)
        ordered = arrange(hits)
        samples.append(SingleTurnSample(
            user_input=q,
            response=g.get("answer", ""),
            retrieved_contexts=[c["content"] for c in ordered],
            reference=it["answer"],
        ))
        print(it["id"], "ok", flush=True)

    key, base = _cfg()
    client = AsyncOpenAI(api_key=key, base_url=base)
    llm = llm_factory("deepseek-flash", client=client)
    metrics = [Faithfulness(llm=llm), ContextPrecision(llm=llm), ContextRecall(llm=llm)]

    ds = EvaluationDataset(samples=samples)
    res = evaluate(ds, metrics=metrics)
    print("\n=== RAGAs ===")
    print(res)
    df = res.to_pandas()
    print(df)
    df.to_csv(OUT.replace(".json", ".csv"), index=False)
    print("耗时", round(time.time() - t0, 1), "s")


if __name__ == "__main__":
    main()
