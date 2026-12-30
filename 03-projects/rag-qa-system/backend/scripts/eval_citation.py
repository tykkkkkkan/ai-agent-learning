"""引用溯源评测（30 题）：citation_ok / 句子覆盖率 / 引用支持率 / citation_fixed。

- citation_ok   : citations 里有编号指向 gold 同文档
- sentence_cov  : 答案句子里带 [n] 的比例
- support_rate  : 被引用的资料是否真的支持那句话（LLM 裁判）
- fixed         : 校验后 citations 被改过的比例

用法：PYTHONPATH= backend/.venv/Scripts/python.exe backend/scripts/eval_citation.py
"""
import json
import os
import random
import re
import sys
import time

import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.prompts import arrange  # noqa: E402
from app.services.generator import _cfg, generate  # noqa: E402
from app.services.retriever import retrieve  # noqa: E402

ROOT = r"D:/01-项目/rag-knowledge-qa"
TESTSET = os.path.join(ROOT, "data/eval/testset_100.json")
OUT = os.path.join(ROOT, "data/eval/eval_citation.json")
TOP = 8

SUPPORT = """你是评分员。下面给出一条【问题】、一段【回答】（句末带 [n] 引用）与被引用的【资料】。
逐条检查：每个被引用的资料是否真的支持它被标注的那句话？
只输出 JSON：{{"all_supported": true/false, "unsupported": ["..."], "reason": "不超过 20 字"}}

【问题】{q}
【回答】{a}
【引用资料】
{s}"""


def judge_support(q, answer, cited):
    key, base = _cfg()
    s = "\n".join(f"[{i}] {c['content'][:400]}" for i, c in cited)
    r = requests.post(f"{base}/chat/completions", timeout=90,
                      headers={"Authorization": f"Bearer {key}"},
                      json={"model": "deepseek-flash", "temperature": 0, "max_tokens": 1200,
                            "messages": [{"role": "user", "content": SUPPORT.format(q=q, a=answer[:800], s=s)}]})
    r.raise_for_status()
    txt = r.json()["choices"][0]["message"]["content"] or ""
    m = re.search(r"\{.*\}", txt, re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except Exception:
        return None


def cov(answer: str) -> tuple[int, int]:
    """(带引用的句子数, 总句子数)"""
    sents = [x.strip() for x in re.split(r"(?<=[。！？!?])\s*|\n", answer or "") if x.strip()]
    sents = [s for s in sents if re.search(r"[\u4e00-\u9fff]", s)]
    if not sents:
        return 0, 0
    with_mark = sum(1 for s in sents if re.search(r"\[\d+\]", s))
    return with_mark, len(sents)


def main():
    items = json.load(open(TESTSET, encoding="utf-8"))
    random.seed(20261231)
    sample = random.sample(items, 30)
    rows = []
    t0 = time.time()

    for it in sample:
        q, gold = it["question"], it["gold_chunk_id"]
        hits = retrieve(q, top=TOP)
        ordered = arrange(hits)
        g = generate(q, hits)

        cited_pairs = [(i, ordered[i - 1]) for i in g.get("citations", []) if 1 <= i <= len(ordered)]
        cited = [c for _, c in cited_pairs]
        ok = any(c["chunk_id"].split("_")[0] == gold.split("_")[0] for c in cited)
        with_mark, total = cov(g.get("answer", ""))
        sup = judge_support(q, g.get("answer", ""), cited_pairs) if cited_pairs else {"all_supported": None}
        rows.append({"id": it["id"], "citation_ok": ok, "with_mark": with_mark, "sents": total,
                     "support": (sup or {}).get("all_supported"), "fixed": g.get("citation_fixed"),
                     "answer": g.get("answer", "")[:120]})
        print(it["id"], "cite_ok", ok, "cov", f"{with_mark}/{total}",
              "support", (sup or {}).get("all_supported"), flush=True)

    n = len(rows)
    print(f"\n题数 {n} | 耗时 {time.time() - t0:.1f}s")
    print(f"citation_ok  {sum(r['citation_ok'] for r in rows) / n:.3f}")
    tm = sum(r["with_mark"] for r in rows); ts = sum(r["sents"] for r in rows)
    print(f"句子覆盖率   {tm / max(1, ts):.3f} ({tm}/{ts})")
    sp = [r["support"] for r in rows if r["support"] is not None]
    print(f"引用支持率   {sum(bool(x) for x in sp) / max(1, len(sp)):.3f} ({sum(bool(x) for x in sp)}/{len(sp)})")
    print(f"citation_fixed {sum(1 for r in rows if r['fixed'])}/{n}")

    json.dump(rows, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("写出", OUT)


if __name__ == "__main__":
    main()
