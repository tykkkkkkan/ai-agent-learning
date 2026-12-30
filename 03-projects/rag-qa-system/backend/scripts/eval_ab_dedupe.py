"""A/B 对照：上下文去重有没有用（同一套 30 题）。

A 组 base   : retrieve top8 原样
B 组 dedupe : retrieve top20 → dedupe(0.8) → 取前 8

用法：PYTHONPATH= backend/.venv/Scripts/python.exe backend/scripts/eval_ab_dedupe.py
"""
import json
import os
import random
import re
import sys
import time

import requests
import yaml

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.context import dedupe  # noqa: E402
from app.services.generator import _cfg, generate  # noqa: E402
from app.services.retriever import retrieve  # noqa: E402

ROOT = r"D:/01-项目/rag-knowledge-qa"
TESTSET = os.path.join(ROOT, "data/eval/testset_100.json")
OUT = os.path.join(ROOT, "data/eval/ab_dedupe.json")
TOP = 8

JUDGE = """你是评分员。下面是【问题】、【资料】（模型当时拿到的全部资料）、【模型回答】。
判断两点：
1. 模型回答是否正确回答了问题（结论和资料一致）→ correct
2. 模型回答里有没有【资料】里没有的内容（编造）→ hallucinated
只输出 JSON：{{"correct": true/false, "hallucinated": true/false, "reason": "不超过 20 字"}}

【问题】{q}
【资料】{g}
【模型回答】{a}"""


def judge(q, ctx, ans):
    key, base = _cfg()
    r = requests.post(f"{base}/chat/completions", timeout=90,
                      headers={"Authorization": f"Bearer {key}"},
                      json={"model": "deepseek-flash", "temperature": 0, "max_tokens": 1500,
                            "messages": [{"role": "user", "content": JUDGE.format(
                                q=q, g=ctx[:6000], a=ans[:1500])}]})
    r.raise_for_status()
    txt = r.json()["choices"][0]["message"]["content"] or ""
    m = re.search(r"\{.*\}", txt, re.S)
    if not m:
        return {"correct": None, "hallucinated": None, "reason": "parse fail"}
    try:
        return json.loads(m.group(0))
    except Exception:
        return {"correct": None, "hallucinated": None, "reason": "json fail"}


def ctx_text(chunks):
    return "\n".join(f"[{i}] {c['content']}" for i, c in enumerate(chunks, 1))


def main():
    items = json.load(open(TESTSET, encoding="utf-8"))
    random.seed(20261231)
    sample = random.sample(items, 30)
    res = {"base": [], "dedupe": []}
    dropped_total = 0
    t0 = time.time()

    for it in sample:
        q = it["question"]
        hits20 = retrieve(q, top=20)
        base8 = hits20[:TOP]
        ded = dedupe(hits20)[:TOP]
        dropped_total += len(hits20[:TOP]) - len(ded)

        for mode, chunks in (("base", base8), ("dedupe", ded)):
            g = generate(q, chunks)
            jd = judge(q, ctx_text(chunks), g.get("answer", ""))
            res[mode].append({"id": it["id"], **jd})
        print(it["id"], "base", res["base"][-1].get("correct"), "dedupe", res["dedupe"][-1].get("correct"),
              "| 去重后条数", len(ded), flush=True)

    n = len(sample)
    print(f"\n题数 {n} | 耗时 {time.time() - t0:.1f}s | 一共丢掉 {dropped_total} 条重复")
    for mode in ("base", "dedupe"):
        c = sum(1 for r in res[mode] if r.get("correct"))
        h = sum(1 for r in res[mode] if r.get("hallucinated"))
        print(f"{mode:<7} correct {c / n:.3f} ({c}/{n}) | hallucinated {h / n:.3f} ({h}/{n})")

    json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("写出", OUT)


if __name__ == "__main__":
    main()
