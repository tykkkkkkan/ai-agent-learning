"""A/B 对照：上下文压缩有没有用（同一套 30 题）。

A 组 base     : retrieve top8 原样
B 组 compress : compress_chunks（句子级：只留含问题词/数字的句子）

用法：PYTHONPATH= backend/.venv/Scripts/python.exe backend/scripts/eval_ab_compress.py
"""
import json
import os
import random
import re
import sys
import time

import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.context import compress_chunks  # noqa: E402
from app.services.generator import _cfg, generate  # noqa: E402
from app.services.retriever import retrieve  # noqa: E402

ROOT = r"D:/01-项目/rag-knowledge-qa"
TESTSET = os.path.join(ROOT, "data/eval/testset_100.json")
OUT = os.path.join(ROOT, "data/eval/ab_compress.json")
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
    res = {"base": [], "compress": []}
    chars = {"base": 0, "compress": 0}
    t0 = time.time()

    for it in sample:
        q = it["question"]
        hits = retrieve(q, top=TOP)
        comp = compress_chunks(hits, q)
        chars["base"] += sum(len(c["content"]) for c in hits)
        chars["compress"] += sum(len(c["content"]) for c in comp)

        for mode, chunks in (("base", hits), ("compress", comp)):
            g = generate(q, chunks)
            jd = judge(q, ctx_text(chunks), g.get("answer", ""))
            res[mode].append({"id": it["id"], **jd})
        print(it["id"], "base", res["base"][-1].get("correct"), "compress", res["compress"][-1].get("correct"),
              "| chars", sum(len(c["content"]) for c in hits), "->", sum(len(c["content"]) for c in comp), flush=True)

    n = len(sample)
    print(f"\n题数 {n} | 耗时 {time.time() - t0:.1f}s")
    for mode in ("base", "compress"):
        c = sum(1 for r in res[mode] if r.get("correct"))
        h = sum(1 for r in res[mode] if r.get("hallucinated"))
        print(f"{mode:<8} correct {c / n:.3f} ({c}/{n}) | hallucinated {h / n:.3f} ({h}/{n})")
    print(f"总字符 {chars['base']} -> {chars['compress']} ({chars['compress'] / chars['base']:.2f}x)")

    json.dump({"res": res, "chars": chars}, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("写出", OUT)


if __name__ == "__main__":
    main()
